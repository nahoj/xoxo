"""Values that cross the backend seam and reach users."""

import subprocess
import threading
from collections.abc import Callable, Container, Generator, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:
    from xml.etree import ElementTree

_REPR_ERR_MAX = 40


def decode(data: bytes) -> str:
    """Process output as text: UTF-8, undecodable bytes kept as surrogate escapes."""
    return data.decode("utf-8", "surrogateescape")


def _bytes(data: str | bytes | None) -> bytes | None:
    return data.encode("utf-8", "surrogateescape") if isinstance(data, str) else data


# The user's converters (`@converter`), by name: `Result` and `Job` find them there.
_CONVERTERS: dict[str, Callable[[str], object]] = {}


# What `.jsonl()` and `.paths()` make of lines, on a `Result` and on a `Job`.
def _json_values(lines: Iterable[str]) -> Iterator[object]:
    import json

    for line in lines:
        if line.strip():
            yield json.loads(line)


def _paths(lines: Iterable[str]) -> Iterator[Path]:
    for line in lines:
        if line:  # `Path("")` is `.`
            yield Path(line)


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
    # A subshell or group stage (decision 203): the backend runs it as a function
    # alias in its own thread, with the stage's streams; its status is that of the
    # ``Result`` it returns (argv is only a name to show).
    stage: Callable[[], object] | None = field(default=None, compare=False, repr=False)


class NotCapturedError(AttributeError):
    """`.out` or `.err` of a ``Result`` whose stream was not captured: the message says
    which flag captures it. An ``AttributeError``, so ``getattr(r, "out", d)`` works."""


@dataclass(frozen=True, slots=True, eq=False, init=False)
class Result:
    """What a pipeline returns. True when it succeeded (``returncode`` is 0); never
    equal to an int or str.

    ``out`` and ``err`` are the captured streams, decoded and not stripped, ``raw_out``
    and ``raw_err`` the bytes; reading one that was not captured is an error, not None.
    The names follow xonsh's ``CommandPipeline`` and Python's ``CompletedProcess``.

    Converters read stdout as a value: ``.json()``, ``.lines()`` and the others below,
    and the user's own (``@converter``). They raise ``CommandError`` when the command
    failed.

    ```xoxo
    r = ![git rev-parse --abbrev-ref HEAD |-o]
    if r: print("on", r.out.strip())
    for path in ![git ls-files |-o].paths(): print(path.suffix)
    ```
    """

    returncode: int
    """The exit status of the last command; a signal ``n`` is 128+n."""
    pipestatus: tuple[int, ...]
    """The exit status of every command of the pipeline."""
    _stdout: bytes | None  # not `_out`: Python would suggest it for `.out` (an error)
    _stderr: bytes | None
    _streamed: bool  # stdout was given as it came (`Job.lines()`), and is not kept
    cmd: str
    """The pipeline as messages show it."""
    argv: tuple[str, ...]
    """The last command's words, aliases resolved: what ``parse`` reads."""

    # Either stream as ``str`` or ``bytes``. Users do not build a ``Result``.
    def __init__(
        self,
        returncode: int,
        pipestatus: tuple[int, ...] = (),
        out: str | bytes | None = None,
        err: str | bytes | None = None,
        cmd: str = "",
        argv: tuple[str, ...] = (),
        *,
        streamed: bool = False,
    ) -> None:
        for name, value in (
            ("returncode", returncode),
            ("pipestatus", pipestatus),
            ("_stdout", _bytes(out)),
            ("_stderr", _bytes(err)),
            ("cmd", cmd),
            ("argv", argv),
            ("_streamed", streamed),
        ):
            object.__setattr__(self, name, value)

    @property
    def raw_out(self) -> bytes:
        """The captured stdout as bytes; an error when it was not captured, or was
        streamed."""
        if self._streamed:
            raise NotCapturedError(
                "stdout was streamed (`.lines()`, `.chunks()`, …): it is not kept"
            )
        if self._stdout is None:
            raise NotCapturedError("stdout was not captured: write `![… |-o]`")
        return self._stdout

    @property
    def raw_err(self) -> bytes:
        """The captured stderr as bytes; an error when it was not captured."""
        if self._stderr is None:
            raise NotCapturedError("stderr was not captured: write `![… |-e]`")
        return self._stderr

    @property
    def out(self) -> str:
        """The captured stdout, decoded; an error when it was not captured."""
        return decode(self.raw_out)

    @property
    def err(self) -> str:
        """The captured stderr, decoded; an error when it was not captured."""
        return decode(self.raw_err)

    def __bool__(self) -> bool:
        return self.returncode == 0

    def check_returncode(self, ok: Container[int] = (0,)) -> None:
        """Raise ``CommandError`` when the exit status is not in ``ok``, the whole list
        of those accepted (by default, success only).

        ```xoxo
        r = ![grep -c TODO notes.txt |-o]
        r.check_returncode(ok=(0, 1))     # raises on 2, as `$ grep …` would
        print(r.out if r else "none")
        ```
        """
        # Returns None, not self: in `![…].check_returncode(ok=(0, 1))` as a statement,
        # a failed `Result` returned would be dropped, and raise (decision 188).
        if self.returncode not in ok:
            raise CommandError(self)

    def inverted(self) -> "Result":
        """The result of `! p`: success becomes failure and the reverse."""
        return Result(
            int(self.returncode == 0),
            self.pipestatus,
            self._stdout,
            self._stderr,
            self.cmd,
            self.argv,
            streamed=self._streamed,
        )

    def parse(self, parser: str | None = None) -> object:
        """The output as a list or dict, by jc: the parser named, or the one jc's magic
        syntax picks for ``argv``. An error when stdout was not captured, when no parser
        fits, or when jc is not installed."""
        from xoxo.runtime.jc_parse import parse

        return parse(self.out, self.argv, parser)

    def _output(self) -> bytes:
        """Stdout as a converter reads it: an error when it was not captured, then when
        the command failed."""
        data = self.raw_out
        self.check_returncode()
        return data

    def _convert(self, func: Callable[[str], object]) -> object:
        return func(decode(self._output()))

    def json(self) -> Any:
        """Stdout parsed as one JSON value."""
        import json

        return json.loads(decode(self._output()))

    def jsonl(self) -> list[Any]:
        """Each line of ``lines`` parsed as JSON; blank lines are skipped."""
        return list(_json_values(self.lines()))

    def lines(self) -> list[str]:
        """Stdout cut into lines, without their newline."""
        *lines, last = decode(self._output()).split("\n")
        if last:
            lines.append(last)
        return lines

    def path(self) -> Path | None:
        """The first line as a ``Path``, not stripped; ``None`` when there is no output
        or that line is empty."""
        lines = self.lines()
        return Path(lines[0]) if lines and lines[0] else None

    def paths(self) -> list[Path]:
        """Each line as a ``Path``, not stripped; empty lines are skipped."""
        return list(_paths(self.lines()))

    def yaml(self) -> Any:
        """Stdout parsed as one YAML document, by PyYAML's ``safe_load``. PyYAML does
        not come with xoxo: without it, an ``ImportError``."""
        text = decode(self._output())
        try:
            import yaml
        except ImportError:
            raise ModuleNotFoundError(
                "`.yaml()` needs PyYAML: install the package `pyyaml` in xoxo's "
                "environment"
            ) from None
        return yaml.safe_load(text)

    def toml(self) -> dict[str, Any]:
        """Stdout parsed as a TOML document."""
        import tomllib

        return tomllib.loads(decode(self._output()))

    def xml(self) -> "ElementTree.Element[str]":
        """Stdout parsed as XML: its root ``Element``, by ``xml.etree.ElementTree``."""
        from xml.etree import ElementTree

        # the bytes: an XML declaration may name another encoding than UTF-8
        return ElementTree.fromstring(self._output())

    if not TYPE_CHECKING:  # mypy still refuses an unknown attribute

        def __getattr__(self, name: str) -> object:
            func = _CONVERTERS.get(name)
            if func is not None:
                return partial(self._convert, func)
            # Also reached when a property raised (`NotCapturedError` is an
            # `AttributeError`): this raises its error again.
            return object.__getattribute__(self, name)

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
        err = decode(self._stderr or b"").strip()
        if not err:
            return f"<returncode={self.returncode}>"
        if len(err) > _REPR_ERR_MAX:
            err = err[:_REPR_ERR_MAX] + "…"
        return f"<returncode={self.returncode} err={err!r}>"


# What a ``Result`` has and a ``Job`` does not: a wait is never hidden in an attribute.
_RESULT_NAMES = frozenset(
    {"returncode", "pipestatus", "out", "err", "raw_out", "raw_err", "inverted"}
)


class Job:
    """A background pipeline (`p &`, `!(p)`). It is not a ``Result``: its truth value
    and the ``Result`` attributes are errors whose hint is `.wait()`, so that no wait
    is hidden in an attribute access.

    ```xoxo
    tests = !(make test)
    make lint
    if not tests.wait(): print("tests failed")
    ```

    It has the converters of a ``Result``: ``lines``, ``jsonl`` and ``paths`` give
    their values as the output arrives, the others wait for the job.
    """

    cmd: str
    """The pipeline as messages show it."""
    pid: int | None
    """The last process's pid, as bash's `$!`; None when the pipeline started none of
    its own (callable aliases run inside the shell). It is kept after the wait, when
    the system may have given it to another process."""

    def __init__(
        self,
        cmd: str,
        finish: Callable[[], Result],
        is_done: Callable[[], bool],
        pid: int | None = None,
        stream: Callable[[], Iterator[bytes]] | None = None,
        stop: Callable[[], None] = lambda: None,
    ) -> None:
        self.cmd = cmd
        self.pid = pid
        self._finish = finish
        self._is_done = is_done
        self._stream = stream  # stdout as it comes; None: not captured
        self._stop = stop  # ends the job's processes (SIGTERM)
        self._claimed = False
        self._waiting = threading.RLock()  # two threads may wait: one reads
        self._result: Result | None = None

    def wait(self) -> Result:
        """Read the job's captured streams to their end, wait for it and return its
        ``Result``; calling it again is harmless. Until then, or ``lines`` and the
        like, nothing reads them, and a job that fills a pipe is blocked."""
        with self._waiting:
            if self._result is None:
                self._result = self._finish()
            return self._result

    def chunks(self) -> Generator[bytes]:
        """The job's stdout in bytes, as it arrives, none of it kept; then waits for
        the job and raises ``CommandError`` if it failed, as `$(…)` does. Closed early,
        it ends the job's processes and waits for them, raising nothing. One reader
        per job."""
        if self._stream is None:
            raise NotCapturedError("stdout was not captured: drop `-O`")
        if self._claimed:
            raise RuntimeError("the job's output is streamed already: one reader")
        if self._result is not None:
            raise RuntimeError("the job was waited for: use `.wait().out`")
        self._claimed = True
        return self._read(self._stream())

    def _read(self, source: Iterator[bytes]) -> Generator[bytes]:
        finished = False
        try:
            yield from source
            finished = True
        finally:
            if not finished:
                self._stop()
            result = self.wait()
        if finished:
            result.check_returncode()

    def lines(self) -> Iterator[str]:
        """``chunks`` cut into lines, decoded, without their newline.

        ```xoxo
        for line in !(tail -f log).lines():
            if "ready" in line: break  # ends tail
        ```
        """
        return self._split(self.chunks())

    def jsonl(self) -> Iterator[Any]:
        """``lines`` parsed as JSON, one by one; blank lines are skipped."""
        lines = self._split(self.chunks())
        return self._closing(lines, _json_values(lines))

    def paths(self) -> Iterator[Path]:
        """``lines`` as ``Path``s, not stripped; empty lines are skipped."""
        lines = self._split(self.chunks())
        return self._closing(lines, _paths(lines))

    def json(self) -> Any:
        """``.wait().json()``: the whole output as one JSON value."""
        return self.wait().json()

    def path(self) -> Path | None:
        """``.wait().path()``: the first line as a ``Path``."""
        return self.wait().path()

    def yaml(self) -> Any:
        """``.wait().yaml()``: the whole output as YAML."""
        return self.wait().yaml()

    def toml(self) -> dict[str, Any]:
        """``.wait().toml()``: the whole output as TOML."""
        return self.wait().toml()

    def xml(self) -> "ElementTree.Element[str]":
        """``.wait().xml()``: the whole output as XML."""
        return self.wait().xml()

    @staticmethod
    def _closing[T](source: Generator[str], values: Iterator[T]) -> Generator[T]:
        """``values``, read from ``source``, which is closed with them: an error in one
        ends the job, as a `break` does."""
        try:
            yield from values
        finally:
            source.close()

    @staticmethod
    def _split(chunks: Generator[bytes]) -> Generator[str]:
        try:
            pending = b""
            for chunk in chunks:
                *whole, pending = (pending + chunk).split(b"\n")
                for line in whole:
                    yield decode(line)
            if pending:
                yield decode(pending)
        finally:
            chunks.close()

    @property
    def done(self) -> bool:
        """Whether the job has ended; reading it does not wait."""
        return self._result is not None or self._is_done()

    def __bool__(self) -> bool:
        raise TypeError("a Job has no truth value: use `.wait()` for its Result")

    def __getattr__(self, name: str) -> object:
        if name in _RESULT_NAMES:
            hint = f"use `.wait().{name}`, or `![…]` to run and wait"
            raise AttributeError(f"a Job has no `.{name}`: {hint}")
        func = _CONVERTERS.get(name)
        if func is not None:
            return lambda: self.wait()._convert(func)
        raise AttributeError(f"'Job' object has no attribute {name!r}")

    def __repr__(self) -> str:
        return f"<job {self.cmd!r} {'done' if self.done else 'running'}>"


def converter[F: Callable[[str], object]](func: F) -> F:
    """Make ``func``, which makes a value from a command's output, a converter of its
    name: ``r.name()`` on a ``Result``, ``j.name()`` on a ``Job`` (which waits).
    A converter of that name is replaced; any other name they have is a
    ``ValueError``, and so is a private one."""
    name = func.__name__
    taken = {*dir(Result), *dir(Job), *Job.__annotations__}
    if name.startswith("_") or name in taken:
        raise ValueError(
            f"a converter cannot be named `{name}`: `Result` or `Job` use that name, "
            "or it starts with `_`"
        )
    _CONVERTERS[name] = func
    return func


class CommandError(subprocess.CalledProcessError):
    """A failed command where failure is an error (`$(…)`, `|>`, scripts). A
    ``CalledProcessError``, so that Python code that handles one handles this, with its
    ``returncode``, ``cmd``, ``stdout`` and ``stderr``.

    ```xoxo
    try: head = $(git rev-parse HEAD)
    except CommandError as e: print("no commit:", e.returncode)
    ```
    """

    result: Result
    """The ``Result`` of the failed command."""

    def __init__(self, result: Result) -> None:
        # The slots, not the properties: a stream that was not captured is None here.
        out, err = (
            None if b is None else decode(b) for b in (result._stdout, result._stderr)
        )
        super().__init__(result.returncode, result.cmd, out, err)
        self.result = result

    def __str__(self) -> str:
        return f"{self.result.cmd}: exit status {self.result.returncode}"

    @property
    def exit_status(self) -> int:
        """What a script or a stage that this error stops exits with: ``returncode``,
        but 1 when that is 0 (refused by ``check_returncode(ok=…)``)."""
        return self.result.returncode or 1


class ExpansionError(Exception):
    """A word cannot be expanded: unset variable, no glob match, bad value."""


class RedirectError(ExpansionError):
    """A redirection target cannot be opened."""
