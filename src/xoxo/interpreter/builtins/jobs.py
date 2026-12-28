"""The builtins `jobs`, `fg` and `bg`, over ``Backend.jobs`` and ``Backend.resume``
(decision 115). bash's words and messages; the rules of the arguments are
``runtime.jobs``."""

import sys
from collections.abc import Sequence

from xoxo.runtime.backend import Backend
from xoxo.runtime.jobs import (
    BackgroundJobs,
    JobError,
    JobRow,
    job_line,
    resolve_job,
)

__all__ = ["bg_builtin", "fg_builtin", "jobs_builtin"]

Run = tuple[str | None, str | None, int]  # standard output, standard error, status


def jobs_builtin(backend: Backend, args: Sequence[str]) -> Run:
    """bash's `jobs`: one line per job that has not ended, oldest first."""
    rows = sorted(backend.jobs(), key=lambda row: row.number)
    lines = [job_line(r.number, r.mark, r.state, r.command) for r in rows]
    return "".join(f"{line}\n" for line in lines), None, 0


def _target(backend: Backend, name: str, args: Sequence[str]) -> tuple[JobRow, str]:
    """The job `fg` or `bg` (``name``) acts on: its row and command line (no ` &`).
    Raises ``JobError``."""
    rows = backend.jobs()
    number = resolve_job(name, list(args), [row.number for row in rows])
    row = next(row for row in rows if row.number == number)
    return row, row.command.removesuffix(" &")


def fg_builtin(
    backend: Backend, background: BackgroundJobs, args: Sequence[str]
) -> int:
    """bash's `fg`: prints the command line, resumes the job in the foreground and
    gives its status. A job that ended under it is not announced again; one that is
    threads and goes on gets the line of `bg`. Registered as a source: it runs on the
    main thread, which owns the terminal."""
    try:
        row, command = _target(backend, "fg", args)
    except JobError as error:
        print(error, file=sys.stderr)
        return 1
    print(command, flush=True)
    status = backend.resume(row.number, True)
    if all(other.number != row.number for other in backend.jobs()):
        background.forget(row.number)
    elif row.thread:
        print(f"[{row.number}]+ {command} &", flush=True)
    return status


def bg_builtin(backend: Backend, args: Sequence[str]) -> Run:
    """bash's `bg`: prints `[N]+ command &` and continues the job in the background."""
    try:
        row, command = _target(backend, "bg", args)
    except JobError as error:
        return None, f"{error}\n", 1
    if row.state == "Running":
        return None, f"bg: job {row.number} already in background\n", 0
    print(f"[{row.number}]{row.mark} {command} &", flush=True)
    return None, None, backend.resume(row.number, False)
