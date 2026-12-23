"""What xoxo reads and changes in xonsh's job table, and what a ^C reaches that
xonsh's own handling does not (``ThreadProcs``).

Shared by the backend (starting a pipeline, the notices before a prompt), by the job
builtins (`jobs`, `fg`, `bg`, in ``xonsh_builtins``) and by the function aliases
(``xonsh_aliases``). Reserved to those three.
"""

import contextlib
import ctypes
import functools
import itertools
import os
import shlex
import signal
import threading
import time
from collections.abc import Callable, Iterator, Mapping
from typing import Any

from xonsh.procs import jobs as xonsh_jobs
from xonsh.procs import posix as xonsh_posix
from xonsh.procs.pipelines import CommandPipeline
from xonsh.procs.proxies import ProcProxyThread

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
# A command whose output Xonsh reads in a thread is a `PopenThread`, a wrapper: the
# lock is that of its `.proc`. The thread's own loop (`xonsh.procs.posix`, which
# imported the function by name) must not wait for the lock: the main thread holds it
# while the command runs, and the thread has its pipes to empty.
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
            lock = getattr(getattr(proc, "proc", None), "_waitpid_lock", None)
        if lock is None:
            return original(proc, hang, task, raise_child_process_error)
        if not lock.acquire(blocking=hang):
            # Someone else is reaping it: nothing is known yet, as for `poll()`.
            return {"backgrounded": False, "signal": None, "signal_name": None}
        try:
            return original(proc, hang, task, raise_child_process_error)
        finally:
            lock.release()

    proc_untraced_waitpid.xoxo_wrapped = True  # type: ignore[attr-defined]
    xonsh_jobs.proc_untraced_waitpid = proc_untraced_waitpid
    xonsh_posix.proc_untraced_waitpid = proc_untraced_waitpid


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


# While a command's output is read in a thread (`PopenThread`), xonsh disables the
# terminal's suspend key, then saves the terminal's state: `_return_terminal` puts the
# disabled state back after the thread had restored the key, and ^Z does nothing until
# the command line ends. So after any xonsh `$(…)`, such as atuin's in an
# `on_precommand` handler. Fixed by xonsh's branch `fix/suspend-key-after-capture`
# (T73.11, `backlog_xonsh/xonsh.md`): remove this once a release has it.
def install_suspend_key() -> None:
    original = CommandPipeline._return_terminal
    if getattr(original, "xoxo_wrapped", False):
        return

    @functools.wraps(original)
    def _return_terminal(pipeline: Any) -> None:
        original(pipeline)
        last = getattr(pipeline, "proc", None)
        if isinstance(last, xonsh_posix.PopenThread):
            last._restore_suspend_keybind()

    _return_terminal.xoxo_wrapped = True  # type: ignore[attr-defined]
    CommandPipeline._return_terminal = _return_terminal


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


# The key of a job table entry for the line that ``name_job`` gave it.
_LINE = "xoxo_line"


def name_job(number: int, line: str) -> None:
    """``line`` is what ``job_command`` shows for the job: xonsh keeps one flat list of
    words, where a redirection can no longer be told from an argument."""
    xonsh_jobs.get_jobs()[number][_LINE] = line


def add_thread_job(pipeline: Any, command: str) -> None:
    """The job of a background pipeline of threads only (`( L ) &`, `f &`), which
    xonsh leaves out of its table: put there, it has a number and `jobs` lists it. It
    has no process of its own: no pid and no process group to signal."""
    xonsh_jobs.add_job(
        {
            "cmds": [command],
            "pids": [],
            "status": "running",
            "obj": pipeline.proc,
            "bg": True,
            "pipeline": pipeline,
            "pgrp": None,
        }
    )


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
    """The job's command line as the shell would show it, without the `&`: the one
    ``name_job`` gave, else (a job that xonsh's own code started) its words."""
    if line := job.get(_LINE):
        return str(line)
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


# How long a stage's thread that ``interrupt`` took waits for its exception to arrive.
_DELIVERY = 0.05


class ThreadProcs:
    """The stages running in xonsh's threads, and the processes they started.

    A ^C does not reach them by itself. xonsh puts the processes in xoxo's own process
    group (not the pipeline's: it keeps the terminal with `less`, xonsh issue 4277), so
    a ^C sent to a pipeline's group misses them, and no signal reaches Python code in a
    thread. A foreground pipeline that ^C killed therefore sends them SIGINT itself and
    raises ``KeyboardInterrupt`` in the threads. The exception takes effect at the
    thread's next bytecode: not inside a blocking read or ``time.sleep``, which end
    first.

    ``run_subproc`` waits for a foreground pipeline, so the only moments to act are:

    - when xonsh adds its job (the pipeline is started: ``add_job``);
    - when its last process ends, or the last stage (xonsh then calls
      ``_close_prev_procs``, which joins the stages' threads for 3 s);
    - in the SIGINT handler of a stage's thread (``_signal_int``), which the main
      thread runs;
    - at each turn of the loop that waits for a threadable last stage
      (``_prev_procs_done``).

    What a ^C reaches is cut by ``since``, a ``snapshot`` taken before the pipeline
    starts. Each thread and process has the order of the stage it descends from, so that
    what an older job starts later is older than ``since`` too; a `&` job's is 0.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()  # a signal handler takes it too
        self._orders = itertools.count(1)
        self._procs: list[tuple[int, Any]] = []  # the finished ones go on each add
        # ident -> order, of the threads that run a stage. Not under ``_lock``: the
        # thread and ``interrupt`` take an entry with ``pop``, which is atomic, and a
        # thread that got its ``KeyboardInterrupt`` while taking a lock would keep it.
        self._threads: dict[int, int] = {}
        #: set while the main thread runs a foreground pipeline
        self.since: int | None = None

    def order(self) -> int:
        """For what this thread is starting: its own if it runs a stage, else new."""
        own = self._threads.get(threading.get_ident())
        return next(self._orders) if own is None else own

    @contextlib.contextmanager
    def interruptible(self, order: int) -> Iterator[None]:
        """Let ``interrupt`` raise ``KeyboardInterrupt`` in this thread, a stage's,
        during the block. Not in the main thread, which ^C reaches by itself."""
        ident = threading.get_ident()
        main = threading.current_thread() is threading.main_thread()
        if main or ident in self._threads:
            yield
            return
        self._threads[ident] = order
        try:
            yield
        finally:
            if self._threads.pop(ident, None) is None:
                # ``interrupt`` took it: the exception must arrive here at the latest,
                # not later, in xonsh's code.
                time.sleep(_DELIVERY)

    def add(self, pipeline: Any) -> None:
        order = self.order()
        with self._lock:
            self._procs = [(o, p) for o, p in self._procs if p.poll() is None]
            self._procs += [(order, p) for p in pipeline.procs if p and p.pid]

    def snapshot(self) -> int:
        """A ``since``: what starts from now on is after it."""
        return next(self._orders)

    def interrupt_threads(self, since: int) -> None:
        """``KeyboardInterrupt`` in the stages' threads that are after ``since``."""
        for ident, order in list(self._threads.items()):
            # the ``pop`` also makes it once per thread
            if order > since and self._threads.pop(ident, None) is not None:
                ctypes.pythonapi.PyThreadState_SetAsyncExc(
                    ctypes.c_ulong(ident), ctypes.py_object(KeyboardInterrupt)
                )

    def interrupt(self, since: int) -> None:
        """^C for what is after ``since``: the threads, then SIGINT to the processes
        that still run. The threads first, so that none reports its command's death."""
        self.interrupt_threads(since)
        with self._lock:
            procs = [p for o, p in self._procs if o > since and p.poll() is None]
        for proc in procs:
            with contextlib.suppress(OSError):  # gone meanwhile
                os.kill(proc.pid, signal.SIGINT)

    def follow(self, pipeline: Any, since: int) -> None:
        """For a pipeline with a stage that is a thread, while xonsh waits for it. xonsh
        leaves the terminal with the processes' group: once they have ended, ^C would
        reach nobody, so xoxo takes the terminal back. (Never giving it away would stop
        a command that reads it, as in `cat | f`.) A ^C that came before killed one of
        them."""
        processes = [p for p in pipeline.procs if not isinstance(p, ProcProxyThread)]
        if pipeline.term_pgid is None or not 0 < len(processes) < len(pipeline.procs):
            return
        if any(p.poll() is None for p in processes):
            return
        if getattr(pipeline, "xoxo_followed", False):
            return
        pipeline.xoxo_followed = True
        # not `_return_terminal`, which also restores the modes that a stage's command
        # (`less`) may have changed
        xonsh_jobs.give_terminal_to(os.getpgid(0))
        if any(p.returncode == -signal.SIGINT for p in processes):
            self._interrupt_once(pipeline, since)

    def _interrupt_once(self, pipeline: Any, since: int) -> None:
        if not getattr(pipeline, "xoxo_interrupted", False):
            pipeline.xoxo_interrupted = True  # one SIGINT for each process
            self.interrupt(since)

    def watch(self, pipeline: Any, since: int) -> None:
        """Interrupt the stages when the last process of ``pipeline`` ends killed by
        SIGINT, and ``follow`` it. Wraps ``_close_prev_procs`` on this pipeline."""
        close = pipeline._close_prev_procs

        def close_prev_procs() -> None:
            if getattr(pipeline.proc, "returncode", None) == -signal.SIGINT:
                self._interrupt_once(pipeline, since)
            self.follow(pipeline, since)  # before ``close`` waits for the threads
            close()

        pipeline._close_prev_procs = close_prev_procs


THREAD_PROCS = ThreadProcs()


def install_thread_procs(in_stage: Callable[[], bool]) -> None:
    """Have ``THREAD_PROCS`` see the pipelines that a stage's thread starts
    (``in_stage()`` is true in that thread), watch and follow the foreground ones of the
    main thread, and hear the ^C that the main thread gets while a stage runs."""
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

    signal_int = ProcProxyThread._signal_int

    # The handler of a stage's thread, when the main thread gets the ^C (no process to
    # die of it: the last stage is a thread). The terminal then sent it to xoxo's
    # process group, where the stages' processes are: only the threads are left.
    @functools.wraps(signal_int)
    def _signal_int(proxy: Any, signum: int, frame: Any) -> None:
        if THREAD_PROCS.since is not None:
            THREAD_PROCS.interrupt_threads(THREAD_PROCS.since)
        signal_int(proxy, signum, frame)

    ProcProxyThread._signal_int = _signal_int

    prev_procs_done = CommandPipeline._prev_procs_done

    @functools.wraps(prev_procs_done)
    def _prev_procs_done(pipeline: Any) -> Any:
        done = prev_procs_done(pipeline)
        main = threading.current_thread() is threading.main_thread()
        if main and THREAD_PROCS.since is not None:
            THREAD_PROCS.follow(pipeline, THREAD_PROCS.since)
        return done

    CommandPipeline._prev_procs_done = _prev_procs_done


def restore_sigint(handler: Any, pipeline: Any) -> None:
    """Put back the SIGINT ``handler`` that ``run_subproc`` found. A stage's thread
    installs its own, which only its ``wait`` removes, and xonsh waits for the last
    stage alone: ^C then no longer stopped Python code. A thread also puts back the
    one it found when it is collected, or waited for by `fg`: that one is forgotten."""
    for proc in () if pipeline is None else pipeline.procs:
        if getattr(proc, "old_int_handler", None) is not None:
            proc.old_int_handler = None
    signal.signal(signal.SIGINT, handler)


def ctrl_c_left_the_line_open(pipeline: Any) -> bool:
    """Whether ^C ended a last stage that is a thread and nothing ended the line of
    the terminal's `^C`: xonsh prints a newline only when it is the one that reaps a
    process killed by SIGINT, and then sets ``signal`` on it."""
    last = pipeline.proc
    return (
        isinstance(last, ProcProxyThread)
        and (last._interrupted or getattr(pipeline, "xoxo_interrupted", False))
        and not any(
            (getattr(p, "signal", None) or (None,))[0] == signal.SIGINT
            for p in pipeline.procs
        )
    )
