"""`Ops`: the ABI of generated code (ARCHITECTURE.md §10.1).

One instance per session, bound to ``__xoxo__`` in every namespace the shell executes
in. Words, `NAME=value` prefixes, redirections and pipelines (with captures and stdin
values) exist so far; the other methods say which milestone adds them.
"""

import shlex
import sys
from collections.abc import Callable, MutableMapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from xoxo.runtime.convert import exit_status, strip_text, to_stdin_bytes
from xoxo.runtime.expand import Part, expand_word
from xoxo.runtime.streams import TempFiles, destination, flush_std
from xoxo.runtime.subshell import subshell
from xoxo.runtime.types import (
    Command,
    CommandError,
    ExpansionError,
    Job,
    Redirect,
    Result,
)

if TYPE_CHECKING:
    from xoxo.runtime.session import Session


class _NoStdin:
    def __repr__(self) -> str:
        return "NO_STDIN"


NO_STDIN = _NoStdin()  # "no stdin value", since None is a value


def _capture_redirects(
    streams: Literal["out", "err", "both"], path: Path
) -> list[Redirect]:
    """The destination of `$(…)`: stdout, stderr, or both in the one file."""
    target = str(path)
    if streams == "err":
        return [Redirect(2, "w", target)]
    redirects = [Redirect(1, "w", target)]
    if streams == "both":
        redirects.append(Redirect(2, "dup", 1))
    return redirects


def _wire(
    cmds: Sequence[Command],
    joins: Sequence[Literal["|", "|&"]],
    stdin: Path | None,
    out: Path | None,
    err: Path | None,
) -> list[Command]:
    """The commands with the redirections that `|&`, captures and stdin values add.

    A command gets one for an fd only when it neither redirects that fd itself nor
    sends it into the pipe with `|&` (written redirections override the wiring).
    """
    last = len(cmds) - 1
    wired: list[Command] = []
    for index, cmd in enumerate(cmds):
        own = {r.fd for r in cmd.redirects}
        added: list[Redirect] = []
        piped_err = index < last and joins[index] == "|&"
        if piped_err and 2 not in own:
            added.append(Redirect(2, "dup", 1))
        if index == 0 and stdin is not None and 0 not in own:
            added.append(Redirect(0, "r", str(stdin)))
        if index == last and out is not None and 1 not in own:
            added.append(Redirect(1, "w", str(out)))
        # Every command appends to one file, but for a stderr that is in the pipe.
        if err is not None and 2 not in own and not piped_err:
            added.append(Redirect(2, "a", str(err)))
        wired.append(replace(cmd, redirects=(*cmd.redirects, *added)))
    return wired


def _write_here_strings(
    redirects: Sequence[Redirect], files: TempFiles
) -> tuple[Redirect, ...]:
    """The redirections with each here-string put in a temp file that stdin reads."""
    return tuple(
        Redirect(0, "r", str(files.new(to_stdin_bytes(f"{r.target}\n"))))
        if r.mode == "here"
        else r
        for r in redirects
    )


def _exactly_one(words: Sequence[str], what: str) -> str:
    """The only word of ``words``; anything else is an error about ``what``."""
    if len(words) != 1:
        raise ExpansionError(f"{what}: expands to {len(words)} words, expected one")
    return words[0]


def _display(cmds: Sequence[Command], joins: Sequence[str]) -> str:
    """The pipeline as one line, for messages."""
    parts = [shlex.join(cmds[0].argv)]
    for join, cmd in zip(joins, cmds[1:], strict=True):
        parts += [join, shlex.join(cmd.argv)]
    return " ".join(parts)


class _ExpansionEnv:
    """The session as word expansion reads it."""

    def __init__(self, session: "Session") -> None:
        self._session = session

    def env_str(self, name: str) -> str | None:
        return self._session.backend.env_str(name)

    def last_status(self) -> int:
        return self._session.last_result.rc


class Ops:
    """The operations generated code calls on ``__xoxo__``."""

    def __init__(self, session: "Session") -> None:
        self._session = session
        self._expansion_env = _ExpansionEnv(session)

    @property
    def env(self) -> MutableMapping[str, object]:
        """The backend's typed environment."""
        return self._session.backend.env

    def word(self, *parts: Part, glob: bool = True) -> list[str]:
        """Expand a word (SPEC §5.3): the parts of ARCHITECTURE.md §9.4.

        Several words come back for a list value or a glob; ``glob=False`` (the value
        of `NAME=value`) leaves glob characters alone.
        """
        return expand_word(parts, self._expansion_env, glob=glob)

    def redir(self, fd: int, op: str, target: str | list[str] | int) -> list[Redirect]:
        """The redirections that one written redirection stands for (SPEC §5.4).

        ``op`` is `<`, `<<<`, `>`, `>>`, `&>`, `&>>` or `dup` (``target`` is then the
        fd that ``fd`` is merged into); any other target must be exactly one string.
        A `<<<` string stays in the redirection: `run` puts it in a temp file.
        """
        if isinstance(target, int):
            return [Redirect(fd, "dup", target)]
        words = [target] if isinstance(target, str) else target
        word = _exactly_one(words, "redirection target")
        match op:
            case "<":
                return [Redirect(0, "r", word)]
            case "<<<":
                return [Redirect(0, "here", word)]
            case ">":
                return [Redirect(fd, "w", word)]
            case ">>":
                return [Redirect(fd, "a", word)]
            case "&>":  # stderr goes wherever stdout does (decision 28)
                return [Redirect(1, "w", word), Redirect(2, "dup", 1)]
            case "&>>":
                return [Redirect(1, "a", word), Redirect(2, "dup", 1)]
        raise ValueError(f"unknown redirection {op!r}")

    def cmd(
        self,
        argv: Sequence[str | list[str]],
        *,
        redirects: Sequence[list[Redirect]] = (),
        env: Sequence[tuple[str, str | list[str]]] = (),
    ) -> Command:
        """A command from expanded words: a word that expanded to a list is flattened.

        ``redirects`` are the results of ``redir``, in the order written. Each ``env``
        value must be exactly one string (decision 45).
        """
        words = [
            w for item in argv for w in ([item] if isinstance(item, str) else item)
        ]
        if not words:
            raise ExpansionError("the command expands to no word")
        prefixes: dict[str, str] = {}
        for name, value in env:
            values = [value] if isinstance(value, str) else value
            prefixes[name] = _exactly_one(values, f"{name}=")
        flat = tuple(r for group in redirects for r in group)
        return Command(tuple(words), flat, prefixes)

    def run(
        self,
        cmds: Sequence[Command],
        *,
        joins: Sequence[Literal["|", "|&"]] = (),
        capture: Literal["", "out", "err", "both"] = "",
        stdin: object = NO_STDIN,
        bang: bool = False,
    ) -> Result:
        """Run a pipeline to completion and set ``$?`` (ARCHITECTURE.md §10.1).

        Captures and a stdin value go through temp files; they are removed whatever
        happens. Raises ``SystemExit`` when the pipeline was an `exit` command.
        """
        if not cmds or len(joins) != len(cmds) - 1:
            raise ValueError("a pipeline needs one join between each pair of commands")
        feed = None if stdin is NO_STDIN else to_stdin_bytes(stdin)
        files = TempFiles(self._session.temp)
        try:
            out = files.new() if capture in ("out", "both") else None
            err = files.new() if capture in ("err", "both") else None
            stdin_file = None if feed is None else files.new(feed)
            with_files = [
                replace(c, redirects=_write_here_strings(c.redirects, files))
                for c in cmds
            ]
            wired = _wire(with_files, joins, stdin_file, out, err)
            flush_std()
            rcs = self._session.backend.start(wired, background=False).wait()
            result = Result(
                rcs[-1],
                rcs,
                None if out is None else files.text(out),
                None if err is None else files.text(err),
                _display(cmds, joins),
            )
        finally:
            files.discard()
        if bang:
            result = result.inverted()
        self._session.last_result = result
        status = self._session.backend.take_exit()
        if status is not None:  # the pipeline was `exit`: unwind like Python's exit
            raise SystemExit(status)
        return result

    def start(
        self,
        cmds: Sequence[Command],
        *,
        joins: Sequence[Literal["|", "|&"]] = (),
        capture: Literal["", "out", "err", "both"] = "",
    ) -> Job:
        """`p &`, `!(p)`: start the pipeline in the background and return its ``Job``.

        Steps (1)-(3) of ``run``; the job's ``wait`` does the rest: it reads and deletes
        the temp files, builds the ``Result`` and sets ``$?``, once (A§10.1). The job
        keeps the destination it started with: the descriptors are inherited here.
        """
        if not cmds or len(joins) != len(cmds) - 1:
            raise ValueError("a pipeline needs one join between each pair of commands")
        files = TempFiles(self._session.temp)
        try:
            out = files.new() if capture in ("out", "both") else None
            err = files.new() if capture in ("err", "both") else None
            with_files = [
                replace(c, redirects=_write_here_strings(c.redirects, files))
                for c in cmds
            ]
            wired = _wire(with_files, joins, None, out, err)
            flush_std()
            proc = self._session.backend.start(wired, background=True)
            status = self._session.backend.take_exit()
        except BaseException:
            files.discard()
            raise
        if status is not None:  # `exit &`: nothing to wait for
            files.discard()
            raise SystemExit(status)
        display = _display(cmds, joins)

        def finish() -> Result:
            try:
                rcs = proc.wait()
                result = Result(
                    rcs[-1],
                    rcs,
                    None if out is None else files.text(out),
                    None if err is None else files.text(err),
                    display,
                )
            finally:
                files.discard()
            self._session.last_result = result
            return result

        return Job(display, finish, lambda: proc.done)

    def feed(
        self,
        value: object,
        cmds: Sequence[Command],
        *,
        joins: Sequence[Literal["|", "|&"]] = (),
        capture: Literal["", "out", "err", "both"] = "",
        bang: bool = False,
    ) -> Result:
        """`v |$ p`: run the pipeline with ``value`` as its stdin (SPEC §8.3)."""
        return self.run(cmds, joins=joins, capture=capture, stdin=value, bang=bang)

    def capture(
        self,
        *thunks: Callable[[], object],
        streams: Literal["out", "err", "both"] = "out",
    ) -> str:
        """`$(L)`, `$(A; B)`, `$(-e L)`: what the lists write, as text (SPEC §4.1/§4.3).

        The thunks run in turn in a subshell whose ``streams`` go to a temp file: one
        file for `both`, so that the order is exact. The value of the last is a
        ``Result`` (the parser sees to it): a failed one raises ``CommandError``, a
        successful one gives the text written, without its trailing newlines. `exit`
        inside ends the lists with its status (``$(exit 3)`` fails). A stream that is
        not captured goes to the current destination.
        """
        files = TempFiles(self._session.temp)
        path = files.new()
        try:
            value = self._in_subshell(thunks, _capture_redirects(streams, path))
            text = files.text(path)
        finally:
            files.discard()
        if not isinstance(value, Result):
            raise TypeError(f"`$(…)` must end in a command, not {type(value).__name__}")
        if not value:
            raise CommandError(value)
        return strip_text(text)

    def result(
        self,
        thunk: Callable[[], object],
        *,
        capture: Literal["", "out", "err", "both"] = "",
    ) -> object:
        """`![L]`, `![-oe L]`: the ``Result`` of the list; it never raises on failure.

        Not a subshell: a `cd` inside stays. With ``capture``, the streams go to
        their own temp files while the list runs and become the ``.out`` and ``.err``
        of the result; a stream not captured goes to the current destination.
        """
        return self._capturing(thunk, capture)

    def subshell(
        self,
        *thunks: Callable[[], object],
        redirects: Sequence[list[Redirect]] = (),
        stdin: object = NO_STDIN,
        capture: Literal["", "out", "err", "both"] = "",
    ) -> object:
        """`( L ; M )`: the thunks in turn in a subshell with the redirections applied
        (SPEC §3.2); the value of the last. `exit` inside ends the group with its
        status as a ``Result``, without raising: ``(exit 3)`` is `<rc=3>`.

        As a stage of a chain (A§9.4), a ``stdin`` value is written to a temp file of
        the call that the group reads ahead of its own redirections, and ``capture``
        does what ``result`` does around the subshell.
        """

        def run() -> object:
            files = TempFiles(self._session.temp)
            try:
                flat = list(
                    _write_here_strings(tuple(r for g in redirects for r in g), files)
                )
                if stdin is not NO_STDIN:
                    feed = files.new(to_stdin_bytes(stdin))
                    flat.insert(0, Redirect(0, "r", str(feed)))
                return self._in_subshell(thunks, flat)
            finally:
                files.discard()

        return self._capturing(run, capture)

    def _capturing(
        self,
        thunk: Callable[[], object],
        capture: Literal["", "out", "err", "both"],
    ) -> object:
        """The value of ``thunk``; with ``capture``, its streams go to their own temp
        files meanwhile and become the ``.out`` and ``.err`` of a ``Result`` value."""
        if not capture:
            return thunk()
        files = TempFiles(self._session.temp)
        out = files.new() if capture in ("out", "both") else None
        err = files.new() if capture in ("err", "both") else None
        redirects = [
            Redirect(fd, "w", str(path))
            for fd, path in ((1, out), (2, err))
            if path is not None
        ]
        try:
            with destination(redirects):
                value = thunk()
            texts = (
                None if out is None else files.text(out),
                None if err is None else files.text(err),
            )
        finally:
            files.discard()
        return value.with_streams(*texts) if isinstance(value, Result) else value

    def _in_subshell(
        self, thunks: Sequence[Callable[[], object]], redirects: Sequence[Redirect]
    ) -> object:
        """Run the thunks in a subshell under ``destination(redirects)``; a
        ``SystemExit`` from `exit` (``run`` has cleared the backend's pending exit)
        becomes a ``Result`` with its status."""
        value: object = None
        with subshell(self._session.backend), destination(redirects):
            try:
                for thunk in thunks:
                    value = thunk()
            except SystemExit as leaving:
                status = exit_status(leaving)
                value = Result(status, (status,), cmd="exit")
        return value

    def check[T](self, value: T) -> T:
        """``value``, or a ``CommandError`` when it is a failed ``Result``: what a
        statement that must not fail is wrapped in (A§9.5, decision 18)."""
        if isinstance(value, Result) and not value:
            raise CommandError(value)
        return value

    def text(self, result: Result) -> str:
        """The output of a pipeline that ran to give a value: ``CommandError`` when it
        failed, else the text without its trailing newlines (SPEC §8.2)."""
        if not result:
            raise CommandError(result)
        return strip_text(result.out)

    def display(self, value: object) -> None:
        """What the REPL shows for an expression statement: ``sys.displayhook``, which
        skips None, binds `_` and may be replaced (A§10.1)."""
        sys.displayhook(value)

    def last(self) -> Result:
        """The result of the last pipeline: ``$?``."""
        return self._session.last_result
