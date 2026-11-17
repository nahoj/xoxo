"""Values that cross the backend seam and reach users (ARCHITECTURE.md §6.4)."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Literal

_REPR_ERR_MAX = 40


@dataclass(frozen=True, slots=True)
class Redirect:
    """A redirection after expansion; what the backend receives."""

    fd: int  # 0, 1, 2
    mode: Literal["r", "w", "a", "dup", "here"]
    target: str | int  # a path; an fd for "dup"; the string of a here-string


@dataclass(frozen=True, slots=True)
class Command:
    """An expanded command: argv, redirections and `NAME=v` prefixes."""

    argv: tuple[str, ...]  # non-empty
    redirects: tuple[Redirect, ...] = ()
    env: Mapping[str, str] = field(default_factory=dict)  # detyped strings


class NotCapturedError(AttributeError):
    """`.out` or `.err` of a ``Result`` whose stream was not captured: the message says
    which flag captures it. An ``AttributeError``, so ``getattr(r, "out", d)`` works."""


@dataclass(frozen=True, slots=True, eq=False, init=False)
class Result:
    """What a pipeline returns. True when it succeeded; never equal to an int or str.

    ``out`` and ``err`` are the captured streams, decoded and not stripped; reading
    one that was not captured is an error, not None (SPEC §4.3): ``stream`` reads
    without raising.
    """

    rc: int  # last command; a signal n is 128+n
    rcs: tuple[int, ...]  # every command
    _out: str | None
    _err: str | None
    cmd: str  # display form of the pipeline, for messages

    def __init__(
        self,
        rc: int,
        rcs: tuple[int, ...] = (),
        out: str | None = None,
        err: str | None = None,
        cmd: str = "",
    ) -> None:
        for name, value in (
            ("rc", rc),
            ("rcs", rcs),
            ("_out", out),
            ("_err", err),
            ("cmd", cmd),
        ):
            object.__setattr__(self, name, value)

    @property
    def out(self) -> str:
        """The captured stdout; an error when it was not captured."""
        if self._out is None:
            raise NotCapturedError("stdout was not captured: write `![-o …]`")
        return self._out

    @property
    def err(self) -> str:
        """The captured stderr; an error when it was not captured."""
        if self._err is None:
            raise NotCapturedError("stderr was not captured: write `![-e …]`")
        return self._err

    def stream(self, name: Literal["out", "err"]) -> str | None:
        """A captured stream, or None when it was not captured."""
        return self._out if name == "out" else self._err

    def with_streams(self, out: str | None, err: str | None) -> "Result":
        """The same result with the text of the streams that were captured."""
        return Result(self.rc, self.rcs, out, err, self.cmd)

    def __bool__(self) -> bool:
        return self.rc == 0

    def inverted(self) -> "Result":
        """The result of `! p`: success becomes failure and the reverse."""
        return Result(int(self.rc == 0), self.rcs, self._out, self._err, self.cmd)

    def _key(self) -> tuple[object, ...]:
        return (self.rc, self.rcs, self._out, self._err, self.cmd)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Result):
            return self._key() == other._key()
        if isinstance(other, int | str):
            raise TypeError(
                f"cannot compare a Result with {type(other).__name__}; "
                "use .rc for the exit status"
            )
        return NotImplemented

    def __hash__(self) -> int:
        return hash(self._key())

    def __repr__(self) -> str:
        err = (self._err or "").strip()
        if not err:
            return f"<rc={self.rc}>"
        if len(err) > _REPR_ERR_MAX:
            err = err[:_REPR_ERR_MAX] + "…"
        return f"<rc={self.rc} err={err!r}>"


# What a ``Result`` has and a ``Job`` does not: a wait is never hidden in an attribute.
_RESULT_NAMES = frozenset(
    {"rc", "rcs", "returncode", "pipestatus", "out", "err", "stream", "inverted"}
)


class Job:
    """A background pipeline (`p &`, `!(p)`). It is not a ``Result``: its truth value
    and the ``Result`` attributes are errors whose hint is `.wait()`, so that no wait
    is hidden in an attribute access."""

    def __init__(
        self,
        cmd: str,
        finish: Callable[[], Result],
        is_done: Callable[[], bool],
    ) -> None:
        self.cmd = cmd
        self._finish = finish
        self._is_done = is_done
        self._result: Result | None = None

    def wait(self) -> Result:
        """Wait for the job and return its result; calling it again is harmless."""
        if self._result is None:
            self._result = self._finish()
        return self._result

    @property
    def done(self) -> bool:
        return self._result is not None or self._is_done()

    def __bool__(self) -> bool:
        raise TypeError("a Job has no truth value: use `.wait()` for its Result")

    def __getattr__(self, name: str) -> object:
        if name in _RESULT_NAMES:
            hint = f"use `.wait().{name}`, or `![…]` to run and wait"
            raise AttributeError(f"a Job has no `.{name}`: {hint}")
        raise AttributeError(f"'Job' object has no attribute {name!r}")

    def __repr__(self) -> str:
        return f"<job {self.cmd!r} {'done' if self.done else 'running'}>"


class CommandError(Exception):
    """A failed command where failure is an error (`$(…)`, `|>`, scripts)."""

    def __init__(self, result: Result) -> None:
        super().__init__(f"{result.cmd}: exit status {result.rc}")
        self.result = result


class ExpansionError(Exception):
    """A word cannot be expanded: unset variable, no glob match, bad value."""


class RedirectError(ExpansionError):
    """A redirection target cannot be opened."""
