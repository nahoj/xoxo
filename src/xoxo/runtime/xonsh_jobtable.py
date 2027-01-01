"""What xoxo reads and changes in xonsh's job table, and what a ^C reaches that
xonsh's own handling does not (``ThreadProcs``).

Shared by the backend (starting a pipeline, the notices before a prompt), by the job
builtins (`jobs`, `fg`, `bg`, in ``xonsh_builtins``, which waits here for a job that is
threads) and by the function aliases
(``xonsh_aliases``). Reserved to those three.
"""

import contextlib
import ctypes
import functools
import itertools
import os
import shlex
import signal
import sys
import termios
import threading
import time
from collections.abc import Callable, Iterator, Mapping
from typing import Any

from xonsh.built_ins import XSH
from xonsh.procs import jobs as xonsh_jobs
from xonsh.procs import posix as xonsh_posix
from xonsh.procs.pipelines import CommandPipeline
from xonsh.procs.proxies import ProcProxy, ProcProxyThread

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


# xonsh gives the terminal with `tcsetpgrp(FD_STDERR, ...)`. In `$(... |-e)` or
# `![... |-e]` fd 2 is the capture's pipe: the call fails with ENOTTY, which xonsh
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


def close_redirects(spec: Any) -> None:
    """Close the shell's copy of the descriptors that the output redirections of
    ``spec`` name as `/dev/fd/N`: a capture ends when no one holds its pipe (decision
    2), and xonsh closes them when the pipeline ends, which for a job is at its
    `wait`."""
    for stream in (spec.stdout, spec.stderr):
        if str(getattr(stream, "name", "")).startswith("/dev/fd/"):
            stream.close()


def close_started_redirects(pipeline: Any) -> None:
    """``close_redirects`` for the commands of a background pipeline that have started
    and have copies of their own. A thread's are closed when it ends, a lazy one's
    (``lazy_specs``) once it has been waited for."""
    for spec, proc in zip(pipeline.specs, pipeline.procs, strict=False):
        if not isinstance(proc, ProcProxyThread | ProcProxy):
            close_redirects(spec)


def lazy_specs(pipeline: Any) -> list[Any]:
    """The specs of the commands that run only when the pipeline is waited for: an
    ``@unthreadable`` function alias, run on the main thread by ``ProcProxy.wait``."""
    return [
        spec
        for spec, proc in zip(pipeline.specs, pipeline.procs, strict=False)
        if isinstance(proc, ProcProxy)
    ]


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
    has no process of its own: no pid and no process group to signal, so `fg` waits
    for its threads (``wait_for_threads``) and there is nothing for `bg` to do."""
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
    # a stop that xonsh did not see: a SIGSTOP, a SIGTTIN of a `&` job
    if any(pid and _is_stopped(pid) for pid in job.get("pids", ())):
        return "Stopped"
    return "Running"


def _is_stopped(pid: int) -> bool:
    try:
        # WNOWAIT: the event stays for xonsh to read
        flags = os.WSTOPPED | os.WNOHANG | os.WNOWAIT
        return os.waitid(os.P_PID, pid, flags) is not None
    except ChildProcessError:  # reaped, or the shell's own pid
        return False


# How long a stage's thread that ``interrupt`` took waits for its exception to arrive.
_DELIVERY = 0.05
# How long one turn of the wait for a stage lasts.
_TURN = 0.05

# Whether ^C reaches a thread or a process, by its order.
Reached = Callable[[int], bool]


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

    - when its last process ends, or the last stage (xonsh then calls
      ``_close_prev_procs``, where ``end_stages`` waits for the other stages);
    - in the SIGINT handler of a stage's thread (``_signal_int``), which the main
      thread runs;
    - at each turn of the loop that waits for a threadable last stage
      (``_prev_procs_done``).

    What a ^C reaches is said by ``reached``: ``from_now`` for a foreground pipeline,
    ``job`` for `fg`. Each thread and process has the order of the stage it descends
    from, so that what an older job starts later is older than the pipeline too; a `&`
    job's stage has a negative one.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()  # a signal handler takes it too
        self._orders = itertools.count(1)
        self._procs: list[tuple[int, Any]] = []  # the finished ones go on each add
        # ident -> order, of the threads that run a stage. Not under ``_lock``: the
        # thread and ``interrupt`` take an entry with ``pop``, which is atomic, and a
        # thread that got its ``KeyboardInterrupt`` while taking a lock would keep it.
        self._threads: dict[int, int] = {}
        # `.order`, of this thread: its stage's, also once ``interrupt`` took it
        self._own = threading.local()
        #: set while the main thread runs a foreground pipeline
        self.reached: Reached | None = None

    def order(self) -> int:
        """For what this thread is starting: its own if it runs a stage, else new."""
        own = getattr(self._own, "order", None)
        return next(self._orders) if own is None else own

    def in_job(self) -> bool:
        """Whether this thread runs a `&` job's function alias (a negative order)."""
        return getattr(self._own, "order", 0) < 0

    @contextlib.contextmanager
    def interruptible(self, order: int) -> Iterator[None]:
        """Let ``interrupt`` raise ``KeyboardInterrupt`` in this thread, a stage's,
        during the block. Not in the main thread, which ^C reaches by itself."""
        ident = threading.get_ident()
        main = threading.current_thread() is threading.main_thread()
        if main or hasattr(self._own, "order"):
            yield
            return
        self._threads[ident] = order
        self._own.order = order
        try:
            yield
        finally:
            del self._own.order
            if self._threads.pop(ident, None) is None:
                # ``interrupt`` took it: the exception must arrive here at the latest,
                # not later, in xonsh's code.
                time.sleep(_DELIVERY)

    def add(self, pipeline: Any) -> None:
        order = self.order()
        with self._lock:
            self._procs = [(o, p) for o, p in self._procs if p.poll() is None]
            self._procs += [(order, p) for p in pipeline.procs if p and p.pid]

    def from_now(self) -> Reached:
        """What starts from now on."""
        since = next(self._orders)
        return lambda order: order > since

    def job(self, pipeline: Any) -> Reached:
        """What the stages of ``pipeline`` that are threads run."""
        idents = [getattr(p, "ident", None) for p in pipeline.procs]
        orders = {self._threads.get(i) for i in idents if i is not None}
        return lambda order: order in orders

    def interrupt_threads(self, reached: Reached) -> None:
        """``KeyboardInterrupt`` in the stages' threads that ``reached`` says."""
        for ident, order in list(self._threads.items()):
            # the ``pop`` also makes it once per thread
            if reached(order) and self._threads.pop(ident, None) is not None:
                ctypes.pythonapi.PyThreadState_SetAsyncExc(
                    ctypes.c_ulong(ident), ctypes.py_object(KeyboardInterrupt)
                )

    def interrupt(self, reached: Reached) -> None:
        """^C for what ``reached`` says: the threads, then SIGINT to the processes
        that still run. The threads first, so that none reports its command's death."""
        self.interrupt_threads(reached)
        with self._lock:
            procs = [p for o, p in self._procs if reached(o) and p.poll() is None]
        for proc in procs:
            with contextlib.suppress(OSError):  # gone meanwhile
                os.kill(proc.pid, signal.SIGINT)

    def follow(self, pipeline: Any, reached: Reached) -> None:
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
            self._interrupt_once(pipeline, reached)

    def _interrupt_once(self, pipeline: Any, reached: Reached) -> None:
        if not getattr(pipeline, "xoxo_interrupted", False):
            pipeline.xoxo_interrupted = True  # one SIGINT for each process
            self.interrupt(reached)

    def end_stages(
        self, pipeline: Any, reached: Reached, close: Callable[[Any], None]
    ) -> None:
        """``_close_prev_procs`` (``close``) for a foreground pipeline, which ends
        when all its stages have. A ^C that killed the last process interrupts the
        others. After ^Z nothing is done: `fg` ends the pipeline."""
        last = pipeline.proc
        if last is not None and last.poll() is None:
            if getattr(last, "suspended", False):
                return
        else:
            if getattr(last, "returncode", None) == -signal.SIGINT:
                self._interrupt_once(pipeline, reached)
            self.follow(pipeline, reached)  # before the wait for the threads
            self._wait_for_stages(pipeline, reached)
        close(pipeline)

    def _wait_for_stages(self, pipeline: Any, reached: Reached) -> None:
        """Wait for the stages before the last, as bash does: xonsh gives up after
        3 s each. From the last one, whose pipe nobody reads any more. A stopped
        stage ends the wait."""
        stages = list(zip(pipeline.specs[:-1], pipeline.procs[:-1], strict=False))
        for spec, proc in reversed(stages):
            for channel in spec.pipe_channels:
                channel.close_reader()  # a program that still writes gets SIGPIPE
            while proc is not None and proc.poll() is None:
                if getattr(proc, "suspended", False):
                    return
                if isinstance(proc, ProcProxyThread):
                    proc.join(_TURN)
                else:
                    xonsh_jobs.proc_untraced_waitpid(proc, hang=False)
                    time.sleep(_TURN / 10)
                self.follow(pipeline, reached)


THREAD_PROCS = ThreadProcs()


# Whether a ^Z came, for the active ``_ctrl_z`` block. Each block resets it: what was
# recorded outside one means nothing to it.
_ctrl_z_came = False


def _record_ctrl_z(*_: object) -> None:
    """The SIGTSTP handler of ``_ctrl_z``. It raises nothing: an exception would come
    anywhere at a second ^Z.

    A thread that sees a job's command stopped by SIGTSTP calls it too, before it
    continues the command: the terminal sent xoxo the same signal, which Linux discards
    at a SIGCONT if it is still pending. So a `kill -TSTP` of such a command also makes
    a waiting `fg` leave."""
    global _ctrl_z_came
    _ctrl_z_came = True


@contextlib.contextmanager
def _ctrl_z() -> Iterator[Callable[[], bool]]:
    """In the interactive shell, records a ^Z during the block. Gives what says whether
    one came, and sets the terminal's suspend character to ^Z again: a ``PopenThread``
    of xonsh's disables it, also one that the job starts meanwhile. Without a terminal
    no ^Z comes."""
    if not XSH.env.get("XONSH_INTERACTIVE"):
        yield lambda: False
        return

    global _ctrl_z_came
    _ctrl_z_came = False
    found: list[Any] = []  # the character before the first change

    def enable() -> None:
        with contextlib.suppress(termios.error):
            mode = termios.tcgetattr(0)
            character = mode[6][termios.VSUSP]
            if character != b"\x1a":
                found[:] = found or [character]
                mode[6][termios.VSUSP] = b"\x1a"
                termios.tcsetattr(0, termios.TCSANOW, mode)

    def check() -> bool:
        enable()
        return _ctrl_z_came

    old = signal.signal(signal.SIGTSTP, _record_ctrl_z)
    try:
        enable()
        yield check
    finally:
        signal.signal(signal.SIGTSTP, old)
        # a disabled one was a ``PopenThread``'s doing, which may have ended since:
        # putting it back would leave the shell with no ^Z
        if found and found[0] != b"\x00":
            with contextlib.suppress(termios.error):
                mode = termios.tcgetattr(0)
                mode[6][termios.VSUSP] = found[0]
                termios.tcsetattr(0, termios.TCSANOW, mode)


def wait_for_threads(pipeline: Any) -> int | None:
    """`fg` on a job that is threads: wait for them, on the main thread. None when all
    have ended; 130 or ``STOPPED`` when the user left, the job going on.

    The first ^C interrupts the job as a foreground stage (its commands, in xoxo's
    process group, got the terminal's SIGINT already) and the wait goes on; the second
    leaves. ^Z leaves: a thread cannot be stopped, so the commands that the terminal
    stopped are continued."""
    threads = [p for p in pipeline.procs if isinstance(p, ProcProxyThread)]
    interrupted = False
    left = None
    with _ctrl_z() as ctrl_z:
        while True:
            try:
                if ctrl_z():
                    os.killpg(os.getpgrp(), signal.SIGCONT)
                    left = STOPPED
                    break
                running = [t for t in threads if t.is_alive()]
                if not running:
                    break
                running[0].join(_TURN)
            except KeyboardInterrupt:
                if interrupted:
                    left = 128 + signal.SIGINT
                    break
                interrupted = True
                THREAD_PROCS.interrupt_threads(THREAD_PROCS.job(pipeline))
    if interrupted or left is not None:
        print(file=sys.stderr)  # after the terminal's `^C` or `^Z`
    return left


def _install_job_waitpid(in_stage: Callable[[], bool]) -> None:
    """The terminal's ^Z also stops the commands of a `&` job that is threads, and the
    thread that waits for one would take it as ended with status 148 and run the next.
    For such a job, a command stopped by SIGTSTP is continued and the wait goes on.
    Its whole process group is: what the command started is stopped too, and a job's
    processes are in xoxo's group."""
    original = xonsh_jobs.proc_untraced_waitpid

    def in_job_thread() -> bool:
        return in_stage() and THREAD_PROCS.in_job()

    @functools.wraps(original)
    def proc_untraced_waitpid(
        proc: Any,
        hang: bool,
        task: Any = None,
        raise_child_process_error: bool = False,
    ) -> Any:
        while True:
            info = original(proc, hang, task, raise_child_process_error)
            stopped = info["backgrounded"] and info["signal"] == signal.SIGTSTP
            # ``xoxo_job``: asked by a ``PopenThread``, which is no stage's thread
            popen = getattr(proc, "proc", proc)
            if not (stopped and (getattr(popen, "xoxo_job", False) or in_job_thread())):
                return info
            _record_ctrl_z()  # first: see there
            os.killpg(os.getpgrp(), signal.SIGCONT)
            proc.suspended = False
            proc.signal = None
            if task is not None:
                task["status"] = "running"
            if not hang:  # as when nothing has changed
                return {"backgrounded": False, "signal": None, "signal_name": None}

    xonsh_jobs.proc_untraced_waitpid = proc_untraced_waitpid
    xonsh_posix.proc_untraced_waitpid = proc_untraced_waitpid  # imported by name

    start = xonsh_posix.PopenThread.start

    # ``PopenThread.__init__`` calls it, in the thread that starts the command.
    @functools.wraps(start)
    def start_marked(thread: Any) -> None:
        thread.proc.xoxo_job = in_job_thread()
        start(thread)

    xonsh_posix.PopenThread.start = start_marked


def install_thread_procs(in_stage: Callable[[], bool]) -> None:
    """Have ``THREAD_PROCS`` see the pipelines that a stage's thread starts
    (``in_stage()`` is true in that thread), end and follow the foreground ones of the
    main thread, hear the ^C that the main thread gets while a stage runs, and keep a
    `&` job's commands going after ^Z. Have a thread close its redirections when it
    ends (``close_redirects``)."""
    original = xonsh_jobs.add_job
    if getattr(original, "xoxo_wrapped", False):
        return

    @functools.wraps(original)
    def add_job(info: Any) -> Any:
        pipeline = info.get("pipeline")
        if pipeline is not None and in_stage():
            THREAD_PROCS.add(pipeline)
        return original(info)

    add_job.xoxo_wrapped = True  # type: ignore[attr-defined]
    xonsh_jobs.add_job = add_job
    _install_job_waitpid(in_stage)

    run = ProcProxyThread.run

    @functools.wraps(run)
    def _run(proxy: Any) -> None:
        try:
            run(proxy)
        finally:
            if (spec := getattr(proxy, "spec", None)) is not None:
                close_redirects(spec)

    ProcProxyThread.run = _run

    signal_int = ProcProxyThread._signal_int

    # The handler of a stage's thread, when the main thread gets the ^C (no process to
    # die of it: the last stage is a thread). The terminal then sent it to xoxo's
    # process group, where the stages' processes are: only the threads are left.
    @functools.wraps(signal_int)
    def _signal_int(proxy: Any, signum: int, frame: Any) -> None:
        if THREAD_PROCS.reached is not None:
            THREAD_PROCS.interrupt_threads(THREAD_PROCS.reached)
        signal_int(proxy, signum, frame)

    ProcProxyThread._signal_int = _signal_int

    prev_procs_done = CommandPipeline._prev_procs_done

    @functools.wraps(prev_procs_done)
    def _prev_procs_done(pipeline: Any) -> Any:
        done = prev_procs_done(pipeline)
        main = threading.current_thread() is threading.main_thread()
        if main and THREAD_PROCS.reached is not None:
            THREAD_PROCS.follow(pipeline, THREAD_PROCS.reached)
        return done

    CommandPipeline._prev_procs_done = _prev_procs_done

    close_prev_procs = CommandPipeline._close_prev_procs

    # On the class: a pipeline of threads only has no job, so `add_job` never sees it.
    @functools.wraps(close_prev_procs)
    def _close_prev_procs(pipeline: Any) -> None:
        main = threading.current_thread() is threading.main_thread()
        if main and THREAD_PROCS.reached is not None:
            THREAD_PROCS.end_stages(pipeline, THREAD_PROCS.reached, close_prev_procs)
        else:
            close_prev_procs(pipeline)

    CommandPipeline._close_prev_procs = _close_prev_procs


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
