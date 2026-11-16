"""Values that cross the backend seam and reach users (ARCHITECTURE.md §6.4)."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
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


@dataclass(frozen=True, slots=True, eq=False)
class Result:
    """What a pipeline returns. True when it succeeded; never equal to an int or str."""

    rc: int  # last command; a signal n is 128+n
    rcs: tuple[int, ...] = ()  # every command
    out: str | None = None  # captured stdout, decoded, not stripped
    err: str | None = None  # captured stderr, decoded, not stripped
    cmd: str = ""  # display form of the pipeline, for messages

    def __bool__(self) -> bool:
        return self.rc == 0

    def inverted(self) -> "Result":
        """The result of `! p`: success becomes failure and the reverse."""
        return replace(self, rc=int(self.rc == 0))

    def _key(self) -> tuple[object, ...]:
        return (self.rc, self.rcs, self.out, self.err, self.cmd)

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
        err = (self.err or "").strip()
        if not err:
            return f"<rc={self.rc}>"
        if len(err) > _REPR_ERR_MAX:
            err = err[:_REPR_ERR_MAX] + "…"
        return f"<rc={self.rc} err={err!r}>"


class Job:
    """A background pipeline (`p &`, `?(p &)`); used from milestone M6."""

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


class CommandError(Exception):
    """A failed command where failure is an error (`$(…)`, `|>`, scripts)."""

    def __init__(self, result: Result) -> None:
        super().__init__(f"{result.cmd}: exit status {result.rc}")
        self.result = result


class ExpansionError(Exception):
    """A word cannot be expanded: unset variable, no glob match, bad value."""


class RedirectError(ExpansionError):
    """A redirection target cannot be opened."""
