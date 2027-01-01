"""The plumbing under the forms of ``semantics``: temp files, redirections that wire a
pipeline, alias resolution, the not-found line.

Nothing here says what a form means; ``semantics`` does.
"""

import os
import shlex
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from xoxo.runtime.aliases import THREADED, Group, resolve
from xoxo.runtime.backend import Proc
from xoxo.runtime.convert import report_exit, to_stdin_bytes
from xoxo.runtime.notfound import not_found_message
from xoxo.runtime.streams import Sink, TempFiles, flush_std
from xoxo.runtime.types import Command, Redirect, Result

if TYPE_CHECKING:
    from xoxo.runtime.session import Session


class _NoStdin:
    def __repr__(self) -> str:
        return "NO_STDIN"


NO_STDIN = _NoStdin()  # "no stdin value", since None is a value


def capture_redirects(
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


def _inherit(
    cmds: Sequence[Command],
    joins: Sequence[Literal["|", "|&"]],
    fds: Mapping[int, int],
) -> list[Command]:
    """The commands with the streams of the function alias thread that starts them, or
    of the job that they are.

    Descriptors 0-2 are the process's; the stage's are elsewhere (``Threaded.fds``),
    and a command follows them only when xonsh's predictor captures it. So each
    command is given `/dev/fd/N` redirections (paths, not ints: architecture.md,
    Experiments, E2): stdin for the first, stdout for the last, stderr for each whose
    stderr is not in the pipe; never for an fd that it redirects already (xonsh
    refuses two redirections of one fd).
    """
    last = len(cmds) - 1
    result: list[Command] = []
    for index, cmd in enumerate(cmds):
        own = {r.fd for r in cmd.redirects}
        piped_err = index < last and joins[index] == "|&"
        added = [
            Redirect(fd, "r" if fd == 0 else "a", f"/dev/fd/{n}")
            for fd, n in fds.items()
            if fd not in own
            and (fd != 0 or index == 0)
            and (fd != 1 or index == last)
            and (fd != 2 or not piped_err)
        ]
        result.append(replace(cmd, redirects=(*added, *cmd.redirects)))
    return result


def _exiting(
    stage: Callable[[], object] | None,
) -> Callable[[], object] | None:
    """`exit` in a subshell or group stage ends the stage with its status. (The stage
    is a subshell by the thread that the backend runs it on: ``subshell.Fork``.)"""
    if stage is None:
        return None

    def run() -> object:
        try:
            return stage()
        except SystemExit as leaving:
            status = report_exit(leaving)
            return Result(status, (status,), cmd="exit")

    return run


def stderr_file(cmd: Command) -> tuple[str, str] | None:
    """The file and mode that the written redirections send ``cmd``'s stderr to, or
    None for the current stderr: the last fd-2 redirection, or the last fd-1 one for
    `2>&1`."""
    own = [r for r in cmd.redirects if r.fd == 2]
    if not own:
        return None
    last = own[-1]
    if last.mode == "dup":
        own = [r for r in cmd.redirects if r.fd == 1 and r.mode in ("w", "a")]
        if not own:
            return None
        last = own[-1]
    if last.mode in ("w", "a"):
        return str(last.target), last.mode
    return None


def write_here_strings(
    redirects: Sequence[Redirect], files: TempFiles
) -> tuple[Redirect, ...]:
    """The redirections with each here-string put in a temp file that stdin reads."""
    return tuple(
        Redirect(0, "r", str(files.new(to_stdin_bytes(f"{r.target}\n"))))
        if r.mode == "here"
        else r
        for r in redirects
    )


def _display(cmds: Sequence[Command], joins: Sequence[str]) -> str:
    """The pipeline as one line, for messages."""
    parts = [cmds[0].shown or shlex.join(cmds[0].argv)]
    for join, cmd in zip(joins, cmds[1:], strict=True):
        parts += [join, cmd.shown or shlex.join(cmd.argv)]
    return " ".join(parts)


def _job_line(cmds: Sequence[Command], joins: Sequence[str]) -> str:
    """The pipeline as `jobs` lists it: ``_display``, with each command's redirections
    after its words."""
    parts: list[str] = []
    for join, cmd in zip(("", *joins), cmds, strict=True):
        words = [join, cmd.shown or shlex.join(cmd.argv)]
        parts += [*filter(None, words), *map(_redirection, cmd.redirects)]
    return " ".join(parts)


def _redirection(redirect: Redirect) -> str:
    """One redirection as it is typed: `> 'a b'`, `2>&1`, `<<< word`."""
    fd, mode, target = redirect.fd, redirect.mode, str(redirect.target)
    if mode == "dup":
        return f"{fd}>&{target}"
    operator = {"r": "<", "w": ">", "a": ">>", "here": "<<<"}[mode]
    return f"{'2' if fd == 2 else ''}{operator} {shlex.quote(target)}"


class Plan:
    """A pipeline ready to start: where its captures go, the temp files of its
    here-strings and stdin value, and the commands wired to them."""

    def __init__(
        self,
        session: "Session",
        cmds: Sequence[Command],
        joins: Sequence[Literal["|", "|&"]],
        capture: Literal["", "out", "err", "both"],
        stdin: object = NO_STDIN,
        fds: Mapping[int, int] | None = None,
        sink: Callable[[], Sink] | None = None,
    ) -> None:
        """``fds``: descriptors that stand for 0, 1 and 2 in the commands, a job's
        own (``semantics.start``); by default those of the thread's function
        alias. ``sink`` makes where a captured stream goes, by default a temp file
        of the plan's."""
        if not cmds or len(joins) != len(cmds) - 1:
            raise ValueError("a pipeline needs one join between each pair of commands")
        feed = None if stdin is NO_STDIN else to_stdin_bytes(stdin)
        self.files = TempFiles(session.temp)
        try:
            sink = sink or self.files.capture
            self.out = sink() if capture in ("out", "both") else None
            self.err = sink() if capture in ("err", "both") else None
            stdin_file = None if feed is None else self.files.new(feed)
            with_files = [
                replace(
                    c,
                    redirects=write_here_strings(c.redirects, self.files),
                    stage=_exiting(c.stage),
                )
                for c in cmds
            ]
            out = None if self.out is None else self.out.path
            err = None if self.err is None else self.err.path
            self.wired = _wire(with_files, joins, stdin_file, out, err)
            if fds is None and (threaded := THREADED.get()) is not None:
                fds = threaded.fds
            if fds:
                self.wired = _inherit(self.wired, joins, fds)
        except BaseException:
            self.files.discard()
            raise
        self.display = _display(cmds, joins)
        self.job_line = _job_line(cmds, joins)
        self._pipefail = session.options.pipefail

    def result(self, statuses: tuple[int, ...]) -> Result:
        """The ``Result`` of the run, with the bytes that were captured."""
        returncode = statuses[-1]
        if self._pipefail:  # the last command that failed, 0 when none did
            returncode = next((s for s in reversed(statuses) if s), 0)
        return Result(
            returncode,
            statuses,
            None if self.out is None else self.out.data(),
            None if self.err is None else self.err.data(),
            self.display,
            self.wired[-1].argv,
        )


def expand_aliases(
    session: "Session",
    cmds: Sequence[Command],
    joins: Sequence[Literal["|", "|&"]],
    *,
    whole: bool,
) -> tuple[list[Command], list[Literal["|", "|&"]]] | Group:
    """The pipeline with its text aliases expanded: a command alias is
    replaced, a pipeline alias spliced in; with ``whole``, an alias of several
    commands that is the whole pipeline comes back as a ``Group``."""
    if len(joins) != len(cmds) - 1:  # ``Plan`` says so
        return list(cmds), list(joins)
    return resolve(cmds, joins, session.backend.alias, whole=whole)


@contextmanager
def temporary_env(session: "Session", names: dict[str, str]) -> Iterator[None]:
    """``names`` set in the environment for the running thread; each is put back (or
    deleted when it was unset) on the way out, also after an exception."""
    with session.backend.override_env(names):
        yield


def report_not_found(session: "Session", proc: Proc, plan: Plan) -> None:
    """Write the not-found line where the command's stderr goes,
    before the captures are read, so that one sees it."""
    if proc.not_found is None:
        return
    name = proc.not_found_name or plan.wired[proc.not_found].argv[0]
    text = not_found_message(name, session.variables.namespace).encode()
    target = stderr_file(plan.wired[proc.not_found])
    if target is not None:
        path, mode = target
        try:
            with Path(path).open("ab" if mode == "a" else "wb") as file:
                file.write(text)
            return
        except OSError:
            pass
    flush_std()
    os.write(2, text)
