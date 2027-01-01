"""The pipes of background jobs' captures (decision 2).

Nothing reads them before the job is waited for or its stdout streamed: a job whose
output is not read blocks on a full pipe, as a bash coproc. ``JobPipes`` are one
job's; ``OpenJobPipes`` are the session's that may still be open: it says when one of
them is blocked, and leaving the shell closes them.
"""

import os
import select
import sys
import threading
import time
import weakref
from collections.abc import Callable, Generator
from pathlib import Path

from xoxo.runtime.streams import Sink
from xoxo.runtime.types import Job

# How long one turn of a wait for data lasts: a stage's ^C arrives between two
# bytecodes only.
_TURN = 0.05
# How long, in seconds, a pipe that nothing reads is full before a warning says that
# its job is blocked; it is looked at five times as often. The tests shorten it.
BLOCKED_AFTER = 5.0


class _JobPipe:
    """One captured stream of a job. ``path`` names its write end for redirections;
    ``kept`` is what has been read and neither given nor streamed yet."""

    def __init__(self) -> None:
        read, write = os.pipe()
        os.set_blocking(read, False)  # another thread may have read what was there
        self.fd: int | None = read  # None once closed, at the end of the file or not
        self._write: int | None = write
        self.path = Path(f"/dev/fd/{write}")
        self.kept = bytearray()
        self.streamed = False

    def data(self) -> bytes | None:
        """What was read, once; None for a stream that was streamed."""
        return None if self.streamed else self.take()

    def take(self) -> bytes:
        data, self.kept = bytes(self.kept), bytearray()
        return data

    def read(self) -> None:
        if self.fd is None:
            return
        try:
            chunk = os.read(self.fd, 65536)
        except BlockingIOError:
            return
        if chunk:
            self.kept += chunk
        else:
            self.close()

    def hung_up(self) -> bool:
        """Whether nothing holds the write end any more."""
        if self.fd is None:
            return True
        ready = select.poll()
        ready.register(self.fd, select.POLLIN)
        return any(events & select.POLLHUP for _, events in ready.poll(0))

    def full(self) -> bool:
        """Whether a writer would block (Linux): no buffer of the pipe is free, which
        small writes reach below its capacity. Asked of a write end of its own, opened
        for the time of the question."""
        if self.hung_up():
            return False
        try:
            write = os.open(f"/proc/self/fd/{self.fd}", os.O_WRONLY | os.O_NONBLOCK)
        except OSError:  # no /proc, or no descriptor left: no warning
            return False
        try:
            ready = select.poll()
            ready.register(write, select.POLLOUT)
            return not any(events & select.POLLOUT for _, events in ready.poll(0))
        finally:
            os.close(write)

    def close_write(self) -> None:
        if self._write is not None:
            write, self._write = self._write, None
            os.close(write)

    def close(self) -> None:
        self.close_write()
        if self.fd is not None:
            read, self.fd = self.fd, None
            os.close(read)


class JobPipes:
    """The pipes of one job's captures."""

    def __init__(self, *, threaded: bool) -> None:
        """``threaded``: the job runs in threads of the shell, wholly or in part."""
        self._threaded = threaded
        self._pipes: list[_JobPipe] = []
        self._lock = threading.RLock()  # a signal handler closes them too
        self._reader: int | None = None  # the thread that waits or streams
        self._job: weakref.ref[Job] | None = None
        self.cmd = ""  # how the warning names the job
        self._full_since: float | None = None  # a pipe, unread
        self._warned = False

    def new(self) -> Sink:
        pipe = _JobPipe()
        self._pipes.append(pipe)
        return pipe

    def started(self) -> None:
        """The job holds its own copies of the write ends: ours are closed, so that
        the end of a file comes."""
        for pipe in self._pipes:
            pipe.close_write()

    def owned_by(self, job: Job) -> None:
        """``job`` alone can read them."""
        self._job = weakref.ref(job)
        self.cmd = job.cmd

    def drain(self) -> None:
        """Read every pipe to its end, keeping what comes."""
        self._reader = threading.get_ident()
        try:
            while self._open():
                self._turn()
        finally:
            self._reader = None

    def drain_during[T](self, work: Callable[[], T]) -> T:
        """``work()``, while another thread drains: what writes to the pipes runs only
        there."""
        reader = threading.Thread(target=self.drain, daemon=True)
        reader.start()
        result = work()
        reader.join()
        return result

    def stream(self, sink: Sink) -> Generator[bytes]:
        """What comes on ``sink``'s pipe, as it is asked for; the other pipes are read
        meanwhile, into memory. None of it is kept."""
        pipe = next(p for p in self._pipes if p is sink)
        pipe.streamed = True
        self._reader = threading.get_ident()
        return self._stream(pipe)

    def _stream(self, pipe: _JobPipe) -> Generator[bytes]:
        while True:
            self._reader = threading.get_ident()
            if pipe.kept:  # also what a `.wait()` inside the loop read
                with self._lock:  # another thread may be in `.wait()`
                    chunk = pipe.take()
                yield chunk
            elif self._open():
                self._turn()
            else:
                return

    def abandon(self, done: Callable[[], bool]) -> None:
        """A stream closed before its end, its job told to end: the streamed pipe is
        closed, so that a writer that goes on gets SIGPIPE, and the others are read
        until the job's processes have ended. What something they left behind writes
        afterwards is not waited for."""
        with self._lock:
            for pipe in self._pipes:
                if pipe.streamed:
                    pipe.close()
        while not done():
            self._turn()
        for _ in range(16):  # what has come: no more than a pipe holds
            if not self._turn(0):
                break
        self.close()

    def close(self) -> None:
        """Close the read ends: a writer gets SIGPIPE, or BrokenPipeError in a job's
        thread."""
        with self._lock:
            for pipe in self._pipes:
                pipe.close()

    def leave(self) -> None:
        """The shell is leaving, and waits for its threads: a job in threads that
        nothing reads would block for good. One that another thread reads is its."""
        if self._threaded and self._reader in (None, threading.get_ident()):
            self.close()

    def spent(self) -> bool:
        """Whether nothing is left to close. The pipes of a ``Job`` that is gone are
        closed here once no writer holds them: none is blocked, none can read."""
        if not self._open():
            return True
        if self._job is None or self._job() is not None:
            return False
        with self._lock:
            if not all(pipe.hung_up() for pipe in self._pipes):
                return False
            self.close()
        return True

    def may_block(self) -> bool:
        """Whether a warning may still be due: none was given, and something holds the
        write end of an open pipe."""
        with self._lock:
            return not self._warned and not all(p.hung_up() for p in self._pipes)

    def blocked(self, delay: float) -> bool:
        """Whether a pipe that nothing reads has now been full for ``delay`` seconds,
        as seen at each call: true once."""
        now = time.monotonic()
        with self._lock:
            read = self._reader is not None or any(p.streamed for p in self._pipes)
            if read or not any(pipe.full() for pipe in self._pipes):
                self._full_since = None
                return False
            if self._full_since is None:
                self._full_since = now
            if now - self._full_since < delay:
                return False
            self._warned = True
            return True

    def _open(self) -> bool:
        return any(pipe.fd is not None for pipe in self._pipes)

    def _turn(self, timeout: float = _TURN) -> bool:
        """Read what has come to the open pipes, waiting up to ``timeout`` seconds for
        it; whether something had."""
        ready = select.poll()
        pipes: dict[int, _JobPipe] = {}
        with self._lock:
            for pipe in self._pipes:
                if pipe.fd is not None:
                    pipes[pipe.fd] = pipe
                    ready.register(pipe.fd, select.POLLIN)
        events = ready.poll(timeout * 1000)  # not under the lock
        with self._lock:
            for fd, _ in events:
                pipes[fd].read()
        return bool(events)


class OpenJobPipes:
    """The session's job pipes that may still be open: a discarded ``Job`` keeps
    its own, as its output may still be written.

    On Linux, one thread watches them while one may block, and warns once of each job
    that a full pipe blocks."""

    def __init__(self, warn: Callable[[str], None]) -> None:
        """``warn`` shows a line to the user; it is called on the watching thread."""
        self._warn = warn
        self._jobs: list[JobPipes] = []
        self._lock = threading.RLock()
        self._watcher: threading.Thread | None = None

    def add(self, pipes: JobPipes) -> None:
        with self._lock:
            self._jobs = [p for p in self._jobs if not p.spent()]
            if pipes.spent():
                return
            self._jobs.append(pipes)
            if sys.platform == "linux" and self._watcher is None:
                self._watcher = threading.Thread(target=self._watch, daemon=True)
                self._watcher.start()

    def leave(self) -> None:
        for pipes in list(self._jobs):
            pipes.leave()

    def _watch(self) -> None:
        while True:
            time.sleep(BLOCKED_AFTER / 5)
            with self._lock:
                watched = [p for p in self._jobs if p.may_block()]
                if not watched:
                    self._watcher = None
                    return
            for pipes in watched:
                if pipes.blocked(BLOCKED_AFTER):
                    self._warn(
                        f"warning: job {pipes.cmd!r} is blocked: its output is not "
                        "being read (call .wait() or .lines())"
                    )
