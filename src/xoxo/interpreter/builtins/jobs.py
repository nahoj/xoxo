"""The builtins `jobs`, `fg` and `bg`, over ``Backend.jobs`` and ``Backend.resume``
(decision 115). bash's words and messages; the rules of the arguments are
``runtime.jobs``."""

import sys
from collections.abc import Sequence

from xoxo.runtime.backend import Backend
from xoxo.runtime.jobs import JobError, job_line, resolve_job

__all__ = ["bg_builtin", "fg_builtin", "jobs_builtin"]

Run = tuple[str | None, str | None, int]  # standard output, standard error, status


def jobs_builtin(backend: Backend, args: Sequence[str]) -> Run:
    """bash's `jobs`: one line per job that has not ended, oldest first."""
    rows = sorted(backend.jobs(), key=lambda row: row.number)
    lines = [job_line(r.number, r.mark, r.state, r.command) for r in rows]
    return "".join(f"{line}\n" for line in lines), None, 0


def _target(backend: Backend, name: str, args: Sequence[str]) -> tuple[int, str, str]:
    """The job `fg` or `bg` (``name``) acts on: its number, mark and command line
    (no ` &`). Raises ``JobError``. A job in a thread is not one they can act on."""
    rows = backend.jobs()
    threads = {str(row.number) for row in rows if row.thread}
    if len(args) == 1 and args[0].removeprefix("%") in threads:
        raise JobError(f"{name}: {args[0]}: runs in a thread of the shell, no process")
    live = [row.number for row in rows if not row.thread]
    number = resolve_job(name, list(args), live)
    row = next(row for row in rows if row.number == number)
    return number, row.mark, row.command.removesuffix(" &")


def fg_builtin(backend: Backend, args: Sequence[str]) -> int:
    """bash's `fg`: prints the command line, resumes the job in the foreground and
    gives its status. Registered as a source: it runs on the main thread, which owns
    the terminal."""
    try:
        number, _, command = _target(backend, "fg", args)
    except JobError as error:
        print(error, file=sys.stderr)
        return 1
    print(command, flush=True)
    return backend.resume(number, True)


def bg_builtin(backend: Backend, args: Sequence[str]) -> Run:
    """bash's `bg`: prints `[N]+ command &` and continues the job in the background."""
    try:
        number, mark, command = _target(backend, "bg", args)
    except JobError as error:
        return None, f"{error}\n", 1
    print(f"[{number}]{mark} {command} &", flush=True)
    return None, None, backend.resume(number, False)
