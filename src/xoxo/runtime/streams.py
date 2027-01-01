"""Temp files, capture pipes and file descriptors.

``destination(redirects)`` is a context manager over file descriptors 0, 1 and 2 and
the only code that swaps the process's descriptors: see its docstring for the rules.
``job_streams`` copies them for a background job that is a thread.
``TempDir`` is one private directory per session, made on first use and removed by
``Session.close``; ``TempFiles`` are one pipeline's files, removed when it ends.
``CapturePipes`` are the pipes of one capture, read into memory as they are written.
"""

import fcntl
import itertools
import os
import select
import shutil
import stat
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager, suppress
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Protocol

from xoxo.runtime.aliases import THREADED, Threaded
from xoxo.runtime.types import Redirect, RedirectError, decode


class TempDir:
    """The private directory of a session, where stdin values, `<(L)` and the
    captures of jobs live.

    It is created on first use and removed by ``cleanup``, so a session that never
    needs a temp file leaves nothing behind.
    """

    def __init__(self) -> None:
        self._path: Path | None = None
        self._numbers = itertools.count()

    def temp_path(self) -> Path:
        """A fresh path in the directory (the file itself is not created)."""
        if self._path is None:
            self._path = Path(tempfile.mkdtemp(prefix="xoxo-"))
        return self._path / str(next(self._numbers))

    def cleanup(self) -> None:
        """Remove the directory and what is left in it."""
        if self._path is not None:
            shutil.rmtree(self._path, ignore_errors=True)
            self._path = None


class TempFiles:
    """The temp files of one pipeline, removed together."""

    def __init__(self, temp: TempDir, owned: Iterable[str] = ()) -> None:
        self._temp = temp
        self._paths: list[Path] = [Path(p) for p in owned]

    def __enter__(self) -> "TempFiles":
        return self

    def __exit__(self, *exc: object) -> None:
        self.discard()

    def new(self, content: bytes | None = None) -> Path:
        """A fresh path, holding ``content`` when given."""
        path = self._temp.temp_path()
        self._paths.append(path)
        if content is not None:
            path.write_bytes(content)
        return path

    def capture(self) -> "Sink":
        """A fresh file for the commands to write a captured stream to."""
        return _CaptureFile(self.new(), self)

    def adopt(self, paths: Iterable[str]) -> None:
        """Take charge of files made elsewhere (`<(L)`): removed with the others."""
        self._paths.extend(Path(p) for p in paths)

    def text(self, path: Path) -> str:
        """What a command wrote there, decoded; nothing if it never ran."""
        return decode(self.data(path))

    def data(self, path: Path) -> bytes:
        """What a command wrote there; nothing if it never ran."""
        return path.read_bytes() if path.exists() else b""

    def discard(self) -> None:
        """Remove the files that exist."""
        for path in self._paths:
            path.unlink(missing_ok=True)


class Sink(Protocol):
    """Where a captured stream goes: ``path`` for the redirections, and ``data``,
    what was written there, once the commands have been waited for."""

    @property
    def path(self) -> Path: ...

    def data(self) -> bytes: ...


@dataclass(frozen=True)
class _CaptureFile:
    path: Path
    files: TempFiles

    def data(self) -> bytes:
        return self.files.data(self.path)


# How long one turn of the wait for the end of a pipe lasts.
_TURN = 0.05


class CapturePipe:
    """The pipe of a capture that waits (decision 2): ``path`` names its write end for
    redirections, and a thread reads the other end into memory as it is written, so
    that no writer is held back."""

    def __init__(self, stops: Callable[[], int]) -> None:
        """``stops``: how many pipelines ^Z has stopped so far."""
        read, self._write = os.pipe()
        self.path = Path(f"/dev/fd/{self._write}")
        self._stops = stops
        self._stops_before = stops()
        self._data = bytearray()
        self._closed = False
        self._keep = True
        self._abandoned = False
        self._reader = threading.Thread(target=self._read, args=(read,), daemon=True)
        self._reader.start()

    def data(self) -> bytes:
        """What was written, up to the end of the file. The write end is closed here,
        and the end comes once the others that hold it (a background command, a job
        that is a thread) have closed theirs. After a ^Z, which leaves a stopped
        command holding it, what has come so far."""
        self._close_write()
        while self._reader.is_alive():
            # in turns: a stage's ^C arrives between two bytecodes only
            self._reader.join(_TURN)
            if self._stops() != self._stops_before:
                break
        return bytes(self._data)

    def close(self) -> None:
        """Give up what was not read: the read end is closed, so that a writer gets
        SIGPIPE. After a ^Z the pipe is read on, and what comes is dropped, so that
        `fg` lets the command end."""
        self._close_write()
        self._keep = False
        if self._stops() == self._stops_before:
            self._abandoned = True
            self._reader.join()

    def _close_write(self) -> None:
        if not self._closed:
            self._closed = True
            os.close(self._write)

    def _read(self, read: int) -> None:
        # polled, not blocked in `read`: ``close`` ends it without the end of the file
        ready = select.poll()
        ready.register(read, select.POLLIN)
        try:
            while not self._abandoned:
                if ready.poll(_TURN * 1000):
                    if not (chunk := os.read(read, 65536)):
                        return
                    if self._keep:
                        self._data += chunk
        finally:
            os.close(read)


class CapturePipes:
    """The pipes of one capture, closed together."""

    def __init__(self, stops: Callable[[], int]) -> None:
        self._stops = stops
        self._pipes: list[CapturePipe] = []

    def __enter__(self) -> "CapturePipes":
        return self

    def __exit__(self, *exc: object) -> None:
        for pipe in self._pipes:
            pipe.close()

    def new(self) -> CapturePipe:
        pipe = CapturePipe(self._stops)
        self._pipes.append(pipe)
        return pipe


def follow(path: Path, is_done: Callable[[], bool]) -> Iterator[bytes]:
    """What a running job writes to ``path`` (decision 204), as it is written: each
    read of up to 64 KiB; with nothing new, a pause of 10 ms unless the job is done,
    which ends it after one last read to the end. The file may not exist yet."""
    fd = None
    try:
        while True:
            done = is_done()  # asked before the read: what it wrote is read
            if fd is None:
                with suppress(FileNotFoundError):
                    fd = os.open(path, os.O_RDONLY)
            data = os.read(fd, 65536) if fd is not None else b""
            if data:
                yield data
            elif done:
                return
            else:
                time.sleep(0.01)
    finally:
        if fd is not None:
            os.close(fd)


def flush_std() -> None:
    """Flush Python's buffered stdout and stderr.

    Called before each pipeline starts, so that Python's own output and the children's
    do not interleave wrongly (E4).
    """
    sys.stdout.flush()
    sys.stderr.flush()


_OPEN_FLAGS = {
    "r": os.O_RDONLY,
    "w": os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
    "a": os.O_WRONLY | os.O_CREAT | os.O_APPEND,
}


@contextmanager
def job_streams() -> Iterator[dict[int, int]]:
    """The descriptors that a job which is a thread keeps: copies of 1 and 2 as they
    are, and `/dev/null` as 0, as a background command of a bash script has. They are
    closed on the way out: the backend has opened its own by then.

    Its commands are given them as `/dev/fd/N` paths, opened anew:

    - a regular file is set to append, here and so for every writer of it, or the
      job and the shell, each at its own offset, would write over one another;
    - a stream that cannot be opened by a path (a socket, a terminal of another
      user) is left out: the job's commands use the shell's of the time.
    """
    fds = {0: os.open(os.devnull, os.O_RDONLY)}
    try:
        for fd in (1, 2):
            with suppress(OSError):
                flags = os.O_WRONLY | os.O_APPEND | os.O_NOCTTY | os.O_NONBLOCK
                os.close(os.open(f"/dev/fd/{fd}", flags))
                if stat.S_ISREG(os.fstat(fd).st_mode):
                    old = fcntl.fcntl(fd, fcntl.F_GETFL)
                    fcntl.fcntl(fd, fcntl.F_SETFL, old | os.O_APPEND)
                fds[fd] = os.dup(fd)
        yield fds
    finally:
        for n in fds.values():
            os.close(n)


@contextmanager
def destination(redirects: Sequence[Redirect]) -> Iterator[None]:
    """Apply redirections to file descriptors 0, 1 and 2 for the extent of a ``with``.

    They are applied in the written order: `r` opens a file read-only onto the fd, `w`
    truncates one, `a` appends to one, and `dup` makes the fd another name for its
    target *as it is at that point* (`2>&1 > f` leaves stderr where stdout was).
    Children started inside inherit the swapped descriptors and so do ``print``,
    callable aliases and ``os.system`` (E4). Python's buffers are flushed at both ends;
    each fd is saved once and restored to what it was before, in reverse order, also
    when the body raises. A target that cannot be opened is a ``RedirectError``.

    Two cases (decision 176). In the process's own thread the descriptors are swapped.
    In a function alias that runs in xonsh's thread (``THREADED``) they are not, the
    process's being shared with the pipeline: the thread's own map (``Threaded.fds``)
    changes instead, the files are opened on new descriptors, closed on the way out,
    and ``Threaded.point`` makes ``sys.stdin``, ``sys.stdout`` and ``sys.stderr``
    follow.
    """
    if redirects and (threaded := THREADED.get()) is not None:
        with _in_thread(threaded, redirects):
            yield
        return
    flush_std()
    saved: dict[int, int] = {}
    try:
        for redirect in redirects:
            if redirect.fd not in saved:  # not inheritable, unlike the dup2 target
                saved[redirect.fd] = os.dup(redirect.fd)
            _apply(redirect)
        yield
    finally:
        flush_std()
        for fd, copy in reversed(saved.items()):
            os.dup2(copy, fd)
            os.close(copy)


@contextmanager
def _in_thread(threaded: Threaded, redirects: Sequence[Redirect]) -> Iterator[None]:
    """``destination`` in a function alias's thread: the thread's map of descriptors
    is changed, never the process's."""
    flush_std()
    fds = dict(threaded.fds)
    opened: list[int] = []
    undos: list[Callable[[], None]] = []
    token = None
    try:
        for redirect in redirects:
            if redirect.mode == "dup":
                target = int(redirect.target)
                fds[redirect.fd] = fds.get(target, target)
            elif redirect.mode == "here":
                raise ValueError("a here-string must be in a file first")
            else:
                n = _open(redirect)
                opened.append(n)
                fds[redirect.fd] = n
        token = THREADED.set(replace(threaded, fds=fds))
        for fd in (0, 1, 2):
            if fds.get(fd, fd) != threaded.fds.get(fd, fd):
                undos.append(threaded.point(fd, fds.get(fd, fd)))
        yield
    finally:
        flush_std()
        for undo in reversed(undos):
            undo()
        if token is not None:
            THREADED.reset(token)
        for n in opened:
            os.close(n)


def _open(redirect: Redirect) -> int:
    path = str(redirect.target)
    try:
        return os.open(path, _OPEN_FLAGS[redirect.mode], 0o666)
    except OSError as error:
        raise RedirectError(f"{path}: {error.strerror}") from None


def _apply(redirect: Redirect) -> None:
    """Make descriptor ``redirect.fd`` refer to what the redirection names."""
    if redirect.mode == "dup":
        os.dup2(int(redirect.target), redirect.fd)
        return
    if redirect.mode == "here":
        raise ValueError("a here-string must be in a file first")
    target = _open(redirect)
    try:
        os.dup2(target, redirect.fd)
    finally:
        os.close(target)
