"""The meaning of each form: what ``Ops`` does when generated code calls it.

Each function here defines one form that the lowering emits (the golden cases in
``tests/cases/`` show which form each construct becomes), in terms of the helpers
below it: ``destination`` (file descriptors swapped for the extent of a ``with``,
decision 3), ``subshell`` (the state a command can change, restored afterwards),
``CapturePipes``, ``JobPipes`` and ``TempFiles``. ``pipeline`` holds the plumbing: how
a pipeline is wired to them, how aliases are resolved, how a missing command is
reported.
"""

import contextlib
import os
import pathlib
import signal
import sys
from collections.abc import Callable, Iterator, Sequence
from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING, Literal

from xoxo.runtime.aliases import RUNNING, THREADED, FunctionAlias, Group, Unaliased
from xoxo.runtime.convert import report_exit, strip_text, to_stdin_bytes
from xoxo.runtime.job_pipes import JobPipes
from xoxo.runtime.pipeline import (
    NO_STDIN,
    Plan,
    capture_redirects,
    expand_aliases,
    report_not_found,
    temporary_env,
    write_here_strings,
)
from xoxo.runtime.streams import (
    CapturePipes,
    TempFiles,
    destination,
    flush_std,
    job_streams,
)
from xoxo.runtime.subshell import subshell as _subshell
from xoxo.runtime.types import (
    Command,
    CommandError,
    Job,
    Owning,
    Redirect,
    Result,
    decode,
)

if TYPE_CHECKING:
    from xoxo.runtime.session import Session

type Join = Literal["|", "|&"]
type Capture = Literal["", "out", "err", "both"]
type Thunk = Callable[[], object]


def run(
    session: "Session",
    cmds: Sequence[Command],
    joins: Sequence[Join],
    capture: Capture,
    stdin: object,
    bang: bool,
) -> Result:
    """Run a pipeline to completion and set ``$?``.

    Captures go through pipes and a stdin value through a temp file; they are removed
    whatever happens, and so are the files of the commands' `<(L)` words (decision
    197).
    Raises ``SystemExit`` when the pipeline was an `exit` command.
    """
    temps = [t for c in cmds for t in c.temps]
    try:
        return _run(session, cmds, joins, capture, stdin, bang)
    finally:
        TempFiles(session.temp, temps).discard()


def _run(
    session: "Session",
    cmds: Sequence[Command],
    joins: Sequence[Join],
    capture: Capture,
    stdin: object,
    bang: bool,
) -> Result:
    resolved = expand_aliases(session, cmds, joins, whole=True)
    if isinstance(resolved, Group):
        return _run_group(session, resolved, capture, stdin, bang)
    if len(resolved[0]) > 1:
        resolved = [_as_stage(session, c) for c in resolved[0]], resolved[1]
    with _pipes(session) as pipes:
        plan = Plan(session, *resolved, capture, stdin, sink=pipes.new)
        with plan.files:
            flush_std()
            session.backend.sync_pwd()
            proc = session.backend.start(
                plan.wired, background=False, line=plan.job_line
            )
            report_not_found(session, proc, plan)
            statuses = proc.wait()
            if proc.stopped:
                session.stops += 1
            result = plan.result(statuses)
    if bang:
        result = result.inverted()
    session.last_result = result
    status = session.backend.take_exit()
    if status is not None:  # the pipeline was `exit`: unwind like Python's exit
        raise SystemExit(status)
    return result


# The builtins that change the shell they run in: as a stage of a pipeline or a job,
# each runs in a subshell, as any stage does (decision 203).
_IN_A_SUBSHELL = frozenset(
    {
        "exit",
        "quit",
        "EOF",
        "source",
        "source-xoxo",
        "source-xonsh",
        "source-bash",
        "source-zsh",
        "source-sh",
        "source-foreign",
    }
)


def _as_stage(session: "Session", cmd: Command) -> Command:
    """``cmd`` as `( CMD )` when it is one of ``_IN_A_SUBSHELL``, not redefined by the
    user; its redirections and `NAME=v` stay on the stage."""
    name = cmd.argv[0]
    if name not in _IN_A_SUBSHELL or cmd.stage is not None:
        return cmd
    if isinstance(name, Unaliased):
        return cmd
    if [d.kind for d in session.backend.definitions(name)[:1]] != ["builtin"]:
        return cmd
    alone = Command(cmd.argv)
    body = stage([lambda: run(session, [alone], (), "", NO_STDIN, False)])
    return replace(cmd, stage=body)


def _descendants(pid: int) -> list[int]:
    """The children of ``pid``, and theirs (Linux's /proc; none elsewhere)."""
    found: list[int] = []
    try:
        for task in os.listdir(f"/proc/{pid}/task"):
            text = pathlib.Path(f"/proc/{pid}/task/{task}/children").read_text()
            for child in map(int, text.split()):
                found += [child, *_descendants(child)]
    except OSError:
        pass
    return found


def _is_thread(session: "Session", cmd: Command) -> bool:
    """Whether the backend runs ``cmd`` in a thread of the shell: a subshell or group
    stage, or a function alias."""
    if cmd.stage is not None:
        return True
    name = cmd.argv[0]
    if isinstance(name, Unaliased):
        return False
    return isinstance(session.backend.alias(name), FunctionAlias)


def start(
    session: "Session",
    cmds: Sequence[Command],
    joins: Sequence[Join],
    capture: Capture,
    announce: bool,
) -> Job:
    """`p &`, `!(p)`: start the pipeline in the background and return its ``Job``.

    ``announce`` (`p &`): on an interactive session print `[N] PID` and record the
    job, so that the shell says before a later prompt that it ended.

    What ``run`` does up to the start; the job's ``wait`` does the rest: it reads the
    job's pipes, builds the ``Result`` and sets ``$?``, once. Nothing reads them
    before that, or before the job's stdout is streamed (``job_pipes``). The job keeps
    the destination it started with: the descriptors are inherited here, by a process
    for good; a job that is a thread is given copies (``streams.job_streams``). The
    temp files, those of the commands' `<(L)` words too, go when the job is waited
    for.
    """
    temps = [t for c in cmds for t in c.temps]
    try:
        resolved = expand_aliases(session, cmds, joins, whole=False)
        assert not isinstance(resolved, Group)
        resolved = [_as_stage(session, c) for c in resolved[0]], resolved[1]
    except BaseException:
        TempFiles(session.temp, temps).discard()
        raise
    # A thread follows the shell's descriptors: it is given its own, unless it starts
    # in a function alias's thread, which has its own already (``Plan``).
    in_threads = any(_is_thread(session, c) for c in resolved[0])
    threaded = THREADED.get() is None and in_threads
    pipes = JobPipes(threaded=in_threads)
    with job_streams() if threaded else contextlib.nullcontext() as fds:
        try:
            plan = Plan(session, *resolved, capture, fds=fds, sink=pipes.new)
        except BaseException:
            TempFiles(session.temp, temps).discard()
            pipes.close()
            raise
        plan.files.adopt(temps)
        try:
            flush_std()
            session.backend.sync_pwd()
            proc = session.backend.start(
                plan.wired, background=True, line=plan.job_line
            )
            report_not_found(session, proc, plan)
            status = session.backend.take_exit()
        except BaseException:
            plan.files.discard()
            pipes.close()
            raise
    if status is not None:  # `command exit &`: not a stage, nothing to wait for
        plan.files.discard()
        pipes.close()
        raise SystemExit(status)
    pipes.started()
    if announce and session.interactive and proc.job_number is not None:
        number = f"[{proc.job_number}]"
        if proc.pids:  # a thread has none
            number += f" {proc.pids[-1]}"
        # in one write: the job may print meanwhile
        print(f"{number}\n", end="", file=sys.stderr, flush=True)
        session.background.add(proc.job_number, proc, plan.job_line)

    def finish() -> Result:
        if proc.lazy:
            statuses = pipes.drain_during(proc.wait)
        else:
            pipes.drain()
            statuses = proc.wait()
        with plan.files:
            result = plan.result(statuses)
        session.last_result = result
        return result

    def stop() -> None:
        # The processes and what they started (`sh -c 'a; sleep 30'`), found first.
        pids = [*proc.pids, *(d for p in proc.pids for d in _descendants(p))]
        for pid in pids:
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGTERM)
        pipes.abandon(lambda: proc.done)

    pid = proc.pids[-1] if proc.pids else None
    stream = None
    if plan.out is not None:
        stream = partial(pipes.stream, plan.out)
    job = Job(plan.display, finish, lambda: proc.done, pid, stream, stop)
    pipes.owned_by(job)
    session.job_pipes.add(pipes)
    return job


def feed(
    session: "Session",
    value: object,
    cmds: Sequence[Command],
    joins: Sequence[Join],
    capture: Capture,
    bang: bool,
) -> Result:
    """`v |$ p`: run the pipeline with ``value`` as its stdin (language reference,
    Conversions)."""
    return run(session, cmds, joins, capture, value, bang)


def capture(
    session: "Session",
    thunks: Sequence[Thunk],
    streams: Literal["out", "err", "both"],
    subshell: bool,
) -> str:
    """`$(L)`, `$(A; B)`, `$(L |-e)`: what the lists write, as text (language reference,
    Running and capturing).

    The thunks run in turn in a subshell whose ``streams`` go to a pipe: one pipe
    for `both`, so that the order is exact. The text is all that was written until
    the last holder of the pipe has closed it. The value of the last thunk is a
    ``Result`` (the parser sees to it): a failed one raises ``CommandError``, a
    successful one gives the text written, without its trailing newlines. `exit`
    inside ends the lists with its status (``$(exit 3)`` fails). A stream that is
    not captured goes to the current destination.

    ``subshell=False`` is `${ L }`: the lists run in the current context, so a
    `cd` stays and `exit` leaves the shell (2026-11-22).
    """
    with _pipes(session) as pipes:
        pipe = pipes.new()
        value = _in_context(
            session, thunks, capture_redirects(streams, pipe.path), subshell=subshell
        )
        text = decode(pipe.data())
    return _captured(value, text, streams)


def procsub(session: "Session", thunks: Sequence[Thunk]) -> Owning:
    """`<(L)`: what ``capture`` does with stdout, but into a temp file, which is
    kept. The value is its path, which the word owns (``Owning``): the command that
    holds the word removes the file when it ends, else the session's temp dir does
    (decision 197). A failed list raises as `$(…)` does."""
    files = TempFiles(session.temp)
    path = files.new()
    try:
        value = _in_context(
            session, thunks, capture_redirects("out", path), subshell=True
        )
        _captured(value, files.text(path), "out")
    except BaseException:
        files.discard()
        raise
    return Owning(str(path), (str(path),))


def _captured(value: object, text: str, streams: Literal["out", "err", "both"]) -> str:
    """The text of a capture whose last list gave ``value``: an error when it failed."""
    if not isinstance(value, Result):
        raise TypeError(f"`$(…)` must end in a command, not {type(value).__name__}")
    if not value:
        # The error holds what the capture read; `$?` stays the pipeline's own
        # result.
        kept = (text, None) if streams != "err" else (None, text)
        raise CommandError(
            Result(
                value.returncode,
                value.pipestatus,
                kept[0],
                kept[1],
                value.cmd,
                value.argv,
            )
        )
    return strip_text(text)


def result(session: "Session", thunks: Sequence[Thunk], capture: Capture) -> object:
    """`![L]`, `![A; B]`, `![L |-oe]`: the lists in turn, and the ``Result`` of the
    last; it never raises on failure.

    Not a subshell: a `cd` inside stays. With ``capture``, the streams go to
    their own pipes while the lists run and become the ``.out`` and ``.err``
    of the result; a stream not captured goes to the current destination.
    """
    return _capturing(session, lambda: _in_turn(thunks), capture)


def uncaptured(session: "Session", thunks: Sequence[Thunk]) -> object:
    """`$[L]`, `$[A; B]`: what ``result`` does (the lists in turn, the ``Result`` of
    the last, never raising), with stdout and stderr on the session's own
    (``session.own_streams``, the descriptors it found at its start): whatever
    captures or redirections surround it, here or in a caller, its output reaches
    them. Standard input is unchanged. A session with no own streams
    runs it as ``result`` without capture."""
    if session.own_streams is None:
        return _in_turn(thunks)
    out, err = session.own_streams
    with destination([Redirect(1, "dup", out), Redirect(2, "dup", err)]):
        return _in_turn(thunks)


def subshell(
    session: "Session",
    thunks: Sequence[Thunk],
    redirects: Sequence[list[Redirect]],
    stdin: object,
    capture: Capture,
    bang: bool = False,
) -> object:
    """`( L ; M )`: the thunks in turn in a subshell with the redirections applied
    (language reference, Operators); the value of the last. `exit` inside ends the
    subshell with its status as a ``Result``, without raising: ``(exit 3)`` is
    `<returncode=3>`.

    As a stage of a chain, a ``stdin`` value is written to a temp file of
    the call that the subshell reads ahead of its own redirections, and ``capture``
    does what ``result`` does around the subshell. With ``bang`` (`! ( L )`) the
    ``Result`` is inverted and becomes ``$?``.
    """
    return _compound(session, thunks, redirects, stdin, capture, bang, subshell=True)


def stage(thunks: Sequence[Thunk]) -> Thunk:
    """The body of a subshell or a group that is a stage of a pipeline (decision
    203): the thunks in turn, the value of the last. The backend runs it in xonsh's
    thread, with the stage's streams, in a subshell (``subshell.Fork``)."""
    return lambda: _in_turn(thunks)


def block(
    session: "Session",
    thunks: Sequence[Thunk],
    redirects: Sequence[list[Redirect]],
    stdin: object,
    capture: Capture,
    bang: bool = False,
) -> object:
    """`{ L ; M }`: what ``subshell`` does, in the current context: a `cd` inside
    stays, and `exit` leaves the shell (2026-11-22)."""
    return _compound(session, thunks, redirects, stdin, capture, bang, subshell=False)


def check[T](value: T) -> T:
    """``value``, or a ``CommandError`` when it is a failed ``Result``: what a
    dropped value is wrapped in (decision 188). By type: a dropped
    ``subprocess.run(…)`` does not raise."""
    if isinstance(value, Result):
        value.check_returncode()
    return value


def text(value: Result) -> str:
    """The output of a pipeline that ran to give a value: ``CommandError`` when it
    failed, else the text without its trailing newlines (language reference,
    Conversions)."""
    if not value:
        raise CommandError(value)
    return strip_text(value.out)


def path(session: "Session", text: str) -> pathlib.Path:
    """The value of a p-string (`p"~/x"`): the path that ``text`` names, expanded as
    xonsh's p-strings are (`$NAME`, `~`), as a plain ``pathlib.Path`` (language
    reference, Path strings)."""
    return pathlib.Path(session.backend.expand_path(text))


def display(value: object, raises: bool = True) -> None:
    """What the REPL shows for an expression statement: ``sys.displayhook``, which
    skips None, binds `_` and may be replaced. Then the value is checked, as a dropped
    one is: a failed `Result` is shown, then raises."""
    sys.displayhook(value)
    if raises:
        check(value)


def _run_group(
    session: "Session", group: Group, capture: Capture, stdin: object, bang: bool
) -> Result:
    """Run an alias of several commands, or a function alias, as `{ L }` in the
    current context: its name is no alias meanwhile, and the command's `NAME=value`
    is set for the duration."""
    token = RUNNING.set(RUNNING.get() | {group.name})
    try:
        redirected = stdin is not NO_STDIN or any(r.fd == 0 for r in group.redirects)
        with temporary_env(session, group.env):
            value = block(
                session,
                [lambda: group.run(redirected)],
                [list(group.redirects)],
                stdin,
                capture,
            )
    finally:
        RUNNING.reset(token)
    outcome = value if isinstance(value, Result) else Result(0, (0,))
    if bang:
        outcome = outcome.inverted()
    session.last_result = outcome
    return outcome


def _compound(
    session: "Session",
    thunks: Sequence[Thunk],
    redirects: Sequence[list[Redirect]],
    stdin: object,
    capture: Capture,
    bang: bool,
    *,
    subshell: bool,
) -> object:
    def run() -> object:
        with _redirections(session, redirects, stdin) as flat:
            return _in_context(session, thunks, flat, subshell=subshell)

    value = _capturing(session, run, capture)
    if bang and isinstance(value, Result):  # `! ( L )`: the status is inverted
        value = value.inverted()
        session.last_result = value
    return value


@contextlib.contextmanager
def redirected(
    session: "Session", redirects: Sequence[list[Redirect]]
) -> Iterator[None]:
    """What `{ L } > f` does with its redirections, around the statements of a
    `{ … }` lowered inline."""
    with _redirections(session, redirects, NO_STDIN) as flat, destination(flat):
        yield


@contextlib.contextmanager
def _redirections(
    session: "Session", redirects: Sequence[list[Redirect]], stdin: object
) -> Iterator[list[Redirect]]:
    """The redirections of a subshell or group as ``destination`` takes them, with the
    temp files that they and a ``stdin`` value need, for the extent of the ``with``."""
    with TempFiles(session.temp) as files:
        flat = list(write_here_strings(tuple(r for g in redirects for r in g), files))
        files.adopt(  # `{ L } < <(M)`: the files of the targets
            t for r in flat if isinstance(r.target, Owning) for t in r.target.temps
        )
        if stdin is not NO_STDIN:
            flat.insert(0, Redirect(0, "r", str(files.new(to_stdin_bytes(stdin)))))
        yield flat


def _pipes(session: "Session") -> CapturePipes:
    """The pipes of a capture that this thread waits for."""
    if session.backend.in_job():  # a ^Z at the prompt is not about it
        return CapturePipes(lambda: 0)
    return CapturePipes(lambda: session.stops)


def _capturing(session: "Session", thunk: Thunk, capture: Capture) -> object:
    """The value of ``thunk``; with ``capture``, its streams go to their own pipes
    meanwhile and become the ``.out`` and ``.err`` of a ``Result`` value."""
    if not capture:
        return thunk()
    with _pipes(session) as pipes:
        out = pipes.new() if capture in ("out", "both") else None
        err = pipes.new() if capture in ("err", "both") else None
        redirects = [
            Redirect(fd, "w", str(pipe.path))
            for fd, pipe in ((1, out), (2, err))
            if pipe is not None
        ]
        with destination(redirects):
            value = thunk()
        texts = (
            None if out is None else out.data(),
            None if err is None else err.data(),
        )
    if not isinstance(value, Result):
        return value
    return Result(value.returncode, value.pipestatus, *texts, value.cmd, value.argv)


def _in_turn(thunks: Sequence[Thunk]) -> object:
    """The value of the last thunk, each run after the one before."""
    value: object = None
    for thunk in thunks:
        value = thunk()
    return value


def _in_context(
    session: "Session",
    thunks: Sequence[Thunk],
    redirects: Sequence[Redirect],
    *,
    subshell: bool,
) -> object:
    """Run the thunks under ``destination(redirects)``, in a subshell or not.

    In a subshell, a ``SystemExit`` from `exit` (``run`` has cleared the backend's
    pending exit) becomes a ``Result`` with its status. Without ``subshell`` (`{ L }`,
    `${ L }`) they run in the current context and `exit` is not caught.
    """
    if not subshell:
        with destination(redirects):
            return _in_turn(thunks)
    with _subshell(session.backend), destination(redirects):
        try:
            return _in_turn(thunks)
        except SystemExit as leaving:
            status = report_exit(leaving)
            session.last_result = Result(status, (status,), cmd="exit")
            return session.last_result
