"""Background jobs that the interactive shell announced.

Only `p &` at the prompt is announced; a `!(p)` job is a value. The table
here holds what is needed to say, before a later prompt, that one ended: bash's line.
"""

import signal
from collections.abc import Sequence
from dataclasses import dataclass

from xoxo.runtime.backend import Backend, Proc

_STATUS_WIDTH = 24  # bash pads the status to this column: `[1]+  Done` + spaces + cmd


@dataclass(frozen=True, slots=True)
class JobRow:
    """A job of the runtime's table, as data. ``mark``: `+`, `-` or a space. ``state``:
    bash's word (`Running`, `Stopped`). ``command``: the command line, with ` &` for
    a running background job. ``thread``: it runs in threads of the shell only, with no
    process of its own: it cannot be stopped."""

    number: int
    mark: str
    state: str
    command: str
    thread: bool = False


@dataclass(frozen=True, slots=True)
class _Announced:
    number: int
    proc: Proc
    cmd: str


def status_text(code: int) -> str:
    """bash's word for an end: `Done`, `Exit N`, or the signal's description when the
    status is 128+n (`Killed`, `Terminated`, …)."""
    if code == 0:
        return "Done"
    if code > 128 and code - 128 in signal.valid_signals():
        # macOS words it `Killed: 9`: keep what precedes the `:`.
        return (signal.strsignal(code - 128) or f"Exit {code}").split(":")[0]
    return f"Exit {code}"


def job_line(number: int, mark: str, state: str, cmd: str) -> str:
    """bash's line for a job: `[1]+  Stopped                 sleep 30`. ``state`` is
    `Running`, `Stopped` or ``status_text`` of an ended job; ``mark`` is `+`, `-` or a
    space; a running background job's ``cmd`` already ends with ` &`."""
    return f"[{number}]{mark}  {state:<{_STATUS_WIDTH}}{cmd}"


def notice_line(number: int, mark: str, code: int, cmd: str) -> str:
    """`[1]+  Done                    sleep 1`."""
    return job_line(number, mark, status_text(code), cmd)


class JobError(Exception):
    """A job argument of `fg`, `bg` or `disown` that names no job; the message is
    bash's."""


def resolve_job(name: str, args: Sequence[str], live: Sequence[int]) -> int:
    """The job number that `fg`, `bg` or `disown` (``name``) acts on: no argument or
    `+`, `%+`, `%%` is the current job, `-`/`%-` the previous one, `N`/`%N` job N.
    ``live`` holds the numbers of the jobs that have not ended, the current one
    first."""
    if len(args) > 1:
        raise JobError(f"{name}: too many arguments")
    arg = args[0] if args else "+"
    spec = arg.removeprefix("%") or "%"  # a lone `%` is `%%`
    if spec in ("+", "%"):
        if not live:
            raise JobError(f"{name}: no current job")
        return live[0]
    if spec == "-":
        if len(live) < 2:
            raise JobError(f"{name}: no previous job")
        return live[1]
    if spec.isdigit() and int(spec) in live:
        return int(spec)
    raise JobError(f"{name}: {arg}: no such job")


class BackgroundJobs:
    """The announced jobs that have not been reported as ended yet."""

    def __init__(self) -> None:
        self._jobs: list[_Announced] = []
        # forgotten while they ran: waited for once ended, to release their files
        self._silent: list[Proc] = []

    def add(self, number: int, proc: Proc, cmd: str) -> None:
        self._jobs.append(_Announced(number, proc, cmd))

    def forget(self, number: int) -> None:
        """Job ``number`` is not to be reported (`fg` saw it end, or it is disowned).
        Its statuses are still read once it has ended, as ``reap`` does."""
        for job in [j for j in self._jobs if j.number == number]:
            self._jobs.remove(job)
            self._silent.append(job.proc)
        self._release()

    def _release(self) -> None:
        for proc in [p for p in self._silent if p.done]:
            self._silent.remove(proc)
            proc.wait()

    def reap(self, backend: Backend) -> Sequence[str]:
        """The notice of each job that ended since the last call, oldest first. Reads
        the statuses; `$?` is not touched (nothing waited for the job)."""
        self._release()
        lines = []
        for job in [j for j in self._jobs if j.proc.done]:
            self._jobs.remove(job)
            code = job.proc.wait()[-1]
            lines.append(
                notice_line(job.number, backend.job_mark(job.number), code, job.cmd)
            )
        return lines
