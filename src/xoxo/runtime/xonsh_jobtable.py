"""What xoxo reads and changes in xonsh's job table.

Shared by the backend (starting a pipeline, the notices before a prompt) and by the job
builtins (`jobs`, `fg`, `bg`, in ``xonsh_builtins``). Reserved to those two.
"""

import functools
import os
import shlex
import signal
import threading
from collections.abc import Mapping
from typing import Any

from xonsh.procs import jobs as xonsh_jobs

# Status of a stopped (^Z) command, as in bash.
STOPPED = 128 + signal.SIGTSTP

# xonsh prints a `repr` of the job dict for every background start (`add_job`) when it
# is interactive. It cannot be made non-interactive for the start: that also skips the
# process group and terminal handling that `jobs`, `fg` and ^C rely on. So xonsh's
# `print_one_job` is wrapped once and silent while `start` runs a background pipeline
# (``SILENT.on``), and while `fg`/`bg` resume a job.
SILENT = threading.local()


def install_silent_job_print() -> None:
    original = xonsh_jobs.print_one_job
    if getattr(original, "xoxo_wrapped", False):
        return

    def print_one_job(*args: Any, **kwargs: Any) -> None:
        if not getattr(SILENT, "on", False):
            original(*args, **kwargs)

    print_one_job.xoxo_wrapped = True  # type: ignore[attr-defined]
    xonsh_jobs.print_one_job = print_one_job


# xonsh reaps the last process of a pipeline twice: the main thread's
# `proc_untraced_waitpid` (a raw `os.waitpid`, then `proc.returncode = ...`) and the
# `PrevProcCloser` thread's `proc.poll()`. When the main thread reaps first, the poll
# gets ECHILD and CPython's `Popen` sets `returncode = 0`, so under load a failed last
# command read as success (400 runs of a 3-command pipeline with 12 busy loops: 10
# wrong). Holding the `Popen`'s own lock across the waitpid and the assignment makes it
# one step: a concurrent `poll()` (non-blocking acquire) returns None and tries again.
def install_locked_waitpid() -> None:
    original = xonsh_jobs.proc_untraced_waitpid
    if getattr(original, "xoxo_wrapped", False):
        return

    @functools.wraps(original)
    def proc_untraced_waitpid(
        proc: Any,
        hang: bool,
        task: Any = None,
        raise_child_process_error: bool = False,
    ) -> Any:
        lock = getattr(proc, "_waitpid_lock", None)
        if lock is None:
            return original(proc, hang, task, raise_child_process_error)
        with lock:
            return original(proc, hang, task, raise_child_process_error)

    proc_untraced_waitpid.xoxo_wrapped = True  # type: ignore[attr-defined]
    xonsh_jobs.proc_untraced_waitpid = proc_untraced_waitpid


# xonsh gives the terminal with `tcsetpgrp(FD_STDERR, ...)`. In `$(... |-e)` or
# `![... |-e]` fd 2 is the capture's file: the call fails with ENOTTY, which xonsh
# ignores, and a child such as `bash -ic` stops itself (status 148). xoxo uses a
# descriptor of its own, as bash's `shell_tty` (decision 175).
def install_terminal_fd() -> None:
    try:
        fd = os.open("/dev/tty", os.O_RDWR | os.O_NOCTTY | os.O_CLOEXEC)
    except OSError:
        if not os.isatty(2):
            return
        fd = os.dup(2)
        os.set_inheritable(fd, False)
    block = (signal.SIGTTOU, signal.SIGTTIN, signal.SIGTSTP, signal.SIGCHLD)

    def give_terminal_to(pgid: int | None) -> bool:
        if pgid is None:
            return False
        old = signal.pthread_sigmask(signal.SIG_BLOCK, block)
        try:
            os.tcsetpgrp(fd, pgid)
            return True
        except ProcessLookupError:
            return False
        except OSError as e:
            if e.errno in (22, 25, 13):  # as xonsh: nothing to give, no tty, denied
                return False
            raise
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)

    xonsh_jobs.give_terminal_to = give_terminal_to


def status(code: int | None) -> int:
    """xonsh gives -n for a command killed by signal n; shells report 128+n."""
    if code is None:
        return STOPPED
    return 128 - code if code < 0 else code


def job_number(pipeline: Any) -> int | None:
    """The number xonsh gave the job of ``pipeline`` (None: it has no process)."""
    for number, job in xonsh_jobs.get_jobs().items():
        if job["pipeline"] is pipeline:
            return int(number)
    return None


def live_jobs() -> list[int]:
    """The numbers of the jobs that have not ended, the current one first. Not the
    foreground pipeline that is asking (see ``is_running_foreground``)."""
    jobs = xonsh_jobs.get_jobs()
    return [
        t
        for t in xonsh_jobs.get_tasks()
        if (job := jobs.get(t)) and alive(job) and not is_running_foreground(job)
    ]


def alive(job: Mapping[str, Any]) -> bool:
    obj = job.get("obj")
    return obj is not None and obj.poll() is None


def is_running_foreground(job: Mapping[str, Any]) -> bool:
    """A job that runs in the foreground, not stopped: the pipeline that a builtin like
    `jobs` belongs to (`jobs | wc -l`). xonsh starts a pipeline, which starts the
    builtin's thread, and only then adds the pipeline to its table: the builtin may see
    its own pipeline or not. As in bash, it must not count it. A stopped job (^Z) is
    not in this case, and nothing else runs in the foreground at the same time."""
    return not job["bg"] and job_state(job) == "Running"


def job_mark(number: int) -> str:
    """`+` for the current job, `-` for the previous one, else a space: xonsh's
    `format_job_string("posix")` rule over its task queue. A job that ended may
    already be gone from the queue (xonsh clears the dead ones when it starts the next
    job): it then counts as the most recent one, which is what a lone `p &` is."""
    jobs = xonsh_jobs.get_jobs()
    order = [
        t
        for t in xonsh_jobs.get_tasks()
        if t == number
        or (
            (job := jobs.get(t))
            and job["obj"].poll() is None
            and not is_running_foreground(job)
        )
    ]
    if number not in order:
        order.insert(0, number)
    if order[0] == number:
        return "+"
    return "-" if order[1] == number else " "


def job_command(job: Mapping[str, Any]) -> str:
    """The job's command line as the shell would show it, without the `&`."""
    words: list[str] = []
    for item in job["cmds"]:
        if item == "&":
            continue
        if isinstance(item, list):
            words.extend(
                " ".join(w) if isinstance(w, tuple) else shlex.quote(str(w))
                for w in item
            )
        else:
            words.append(str(item))
    return " ".join(words)


def job_state(job: Mapping[str, Any]) -> str:
    # xonsh says "stopped" once its job loop saw the stop, "suspended" before that
    if job["status"] in ("stopped", "suspended"):
        return "Stopped"
    return "Running"
