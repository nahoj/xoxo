"""What xoxo reads and changes in xonsh's job table.

Shared by the backend (starting a pipeline, the notices before a prompt) and by the job
builtins (`jobs`, `fg`, `bg`, in ``xonsh_builtins``). Reserved to those two.
"""

import contextlib
import functools
import os
import shlex
import signal
import threading
from collections.abc import Callable, Mapping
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
# descriptor of its own, as bash's `shell_tty`.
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


class ThreadProcs:
    """The processes that the stages running in xonsh's threads started.

    xonsh puts them in xoxo's own process group (not the pipeline's: it keeps the
    terminal with `less`, xonsh issue 4277), so a ^C, which the terminal sends to the
    foreground group, does not reach them. A foreground pipeline that ^C killed sends
    them SIGINT itself; the stage's next checked statement then fails and the stage
    ends. ``run_subproc`` waits for a foreground pipeline, so the only moments to act
    are when xonsh adds its job (the pipeline is started: ``add_job``) and when its
    last process ends (xonsh then calls ``_close_prev_procs``, which joins the stages'
    threads for 3 s).
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._procs: list[Any] = []  # Popens; the finished ones go on each add
        #: set while the main thread starts a foreground pipeline: what ``_procs`` held
        self.since: frozenset[int] | None = None

    def add(self, pipeline: Any) -> None:
        with self._lock:
            self._procs = [p for p in self._procs if p.poll() is None]
            self._procs += [p for p in pipeline.procs if p is not None and p.pid]

    def snapshot(self) -> frozenset[int]:
        """What is known now: ``interrupt`` leaves these alone."""
        with self._lock:
            return frozenset(id(p) for p in self._procs)

    def interrupt(self, since: frozenset[int]) -> None:
        """SIGINT to the processes added after ``since`` that still run."""
        with self._lock:
            procs = [p for p in self._procs if id(p) not in since and p.poll() is None]
        for proc in procs:
            with contextlib.suppress(OSError):  # gone meanwhile
                os.kill(proc.pid, signal.SIGINT)

    def watch(self, pipeline: Any, since: frozenset[int]) -> None:
        """Interrupt the stages' commands when the last process of ``pipeline`` ends
        killed by SIGINT. Wraps ``_close_prev_procs`` on this pipeline."""
        close = pipeline._close_prev_procs

        def close_prev_procs() -> None:
            if getattr(pipeline.proc, "returncode", None) == -signal.SIGINT:
                self.interrupt(since)
            close()

        pipeline._close_prev_procs = close_prev_procs


THREAD_PROCS = ThreadProcs()


def install_thread_procs(in_stage: Callable[[], bool]) -> None:
    """Have ``THREAD_PROCS`` see the pipelines that a stage's thread starts
    (``in_stage()`` is true in that thread) and watch the foreground ones of the
    main thread."""
    original = xonsh_jobs.add_job
    if getattr(original, "xoxo_wrapped", False):
        return

    @functools.wraps(original)
    def add_job(info: Any) -> Any:
        pipeline = info.get("pipeline")
        if pipeline is not None:
            if in_stage():
                THREAD_PROCS.add(pipeline)
            elif THREAD_PROCS.since is not None and not info.get("bg"):
                THREAD_PROCS.watch(pipeline, THREAD_PROCS.since)
        return original(info)

    add_job.xoxo_wrapped = True  # type: ignore[attr-defined]
    xonsh_jobs.add_job = add_job
