"""Values that cross the backend seam and reach users."""

import subprocess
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


class Owning(str):
    """A word that owns temp files (`<(L)`, decision 197): the paths of the temp files
    the command that holds the word takes charge of and removes when it ends. The
    value of `<(L)` is one, owning its own file; a word made from one (`--f=<(L)`)
    owns the same files. It is a plain ``str`` otherwise."""

    temps: tuple[str, ...]

    def __new__(cls, text: str, temps: tuple[str, ...]) -> "Owning":
        word = super().__new__(cls, text)
        word.temps = temps
        return word


@dataclass(frozen=True, slots=True)
class Command:
    """An expanded command: argv, redirections and `NAME=v` prefixes."""

    argv: tuple[str, ...]  # non-empty
    redirects: tuple[Redirect, ...] = ()
    env: Mapping[str, str] = field(default_factory=dict)  # detyped strings
    shown: str = ""  # how a message names the command; "": its argv
    temps: tuple[str, ...] = ()  # the files of its `<(L)` words, removed when it ends
    # A group stage (decision 203): the backend runs it as a function alias in its own
    # thread, with the stage's streams; its status is that of the ``Result`` it
    # returns (argv is only a name to show).
    stage: Callable[[], object] | None = field(default=None, compare=False, repr=False)


class NotCapturedError(AttributeError):
    """`.out` or `.err` of a ``Result`` whose stream was not captured: the message says
    which flag captures it. An ``AttributeError``, so ``getattr(r, "out", d)`` works."""


@dataclass(frozen=True, slots=True, eq=False, init=False)
class Result:
    """What a pipeline returns. True when it succeeded; never equal to an int or str.

    ``out`` and ``err`` are the captured streams, decoded and not stripped; reading
    one that was not captured is an error, not None (language reference, Capture
    flags). The names follow xonsh's ``CommandPipeline`` and Python's
    ``CompletedProcess``.
    """

    returncode: int  # last command; a signal n is 128+n
    pipestatus: tuple[int, ...]  # every command
    _stdout: str | None  # not `_out`: Python would suggest it for `.out` (an error)
    _stderr: str | None
    cmd: str  # display form of the pipeline, for messages

    def __init__(
        self,
        returncode: int,
        pipestatus: tuple[int, ...] = (),
        out: str | None = None,
        err: str | None = None,
        cmd: str = "",
    ) -> None:
        for name, value in (
            ("returncode", returncode),
            ("pipestatus", pipestatus),
            ("_stdout", out),
            ("_stderr", err),
            ("cmd", cmd),
        ):
            object.__setattr__(self, name, value)

    @property
    def out(self) -> str:
        """The captured stdout; an error when it was not captured."""
        if self._stdout is None:
            raise NotCapturedError("stdout was not captured: write `![… |-o]`")
        return self._stdout

    @property
    def err(self) -> str:
        """The captured stderr; an error when it was not captured."""
        if self._stderr is None:
            raise NotCapturedError("stderr was not captured: write `![… |-e]`")
        return self._stderr

    def __bool__(self) -> bool:
        return self.returncode == 0

    def check_returncode(self) -> None:
        """Raise ``CommandError`` when it failed (``CompletedProcess``'s name)."""
        if self.returncode != 0:
            raise CommandError(self)

    def inverted(self) -> "Result":
        """The result of `! p`: success becomes failure and the reverse."""
        return Result(
            int(self.returncode == 0),
            self.pipestatus,
            self._stdout,
            self._stderr,
            self.cmd,
        )

    def _key(self) -> tuple[object, ...]:
        return (self.returncode, self.pipestatus, self._stdout, self._stderr, self.cmd)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Result):
            return self._key() == other._key()
        if isinstance(other, int | str):
            raise TypeError(
                f"cannot compare a Result with {type(other).__name__}; "
                "use .returncode for the exit status"
            )
        return NotImplemented

    def __hash__(self) -> int:
        return hash(self._key())

    def __repr__(self) -> str:
        err = (self._stderr or "").strip()
        if not err:
            return f"<returncode={self.returncode}>"
        if len(err) > _REPR_ERR_MAX:
            err = err[:_REPR_ERR_MAX] + "…"
        return f"<returncode={self.returncode} err={err!r}>"


# What a ``Result`` has and a ``Job`` does not: a wait is never hidden in an attribute.
_RESULT_NAMES = frozenset({"returncode", "pipestatus", "out", "err", "inverted"})


class Job:
    """A background pipeline (`p &`, `!(p)`). It is not a ``Result``: its truth value
    and the ``Result`` attributes are errors whose hint is `.wait()`, so that no wait
    is hidden in an attribute access.

    ``pid`` is the last process's, as bash's `$!`; None when the pipeline started none
    of its own (callable aliases run inside the shell). It is kept after the wait,
    when the system may have given it to another process."""

    def __init__(
        self,
        cmd: str,
        finish: Callable[[], Result],
        is_done: Callable[[], bool],
        pid: int | None = None,
    ) -> None:
        self.cmd = cmd
        self.pid = pid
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


class CommandError(subprocess.CalledProcessError):
    """A failed command where failure is an error (`$(…)`, `|>`, scripts). A
    ``CalledProcessError``, so that Python code that handles one handles this;
    ``.result`` is the ``Result``."""

    def __init__(self, result: Result) -> None:
        # The slots, not the properties: a stream that was not captured is None here.
        super().__init__(result.returncode, result.cmd, result._stdout, result._stderr)
        self.result = result

    def __str__(self) -> str:
        return f"{self.result.cmd}: exit status {self.result.returncode}"


class ExpansionError(Exception):
    """A word cannot be expanded: unset variable, no glob match, bad value."""


class RedirectError(ExpansionError):
    """A redirection target cannot be opened."""
