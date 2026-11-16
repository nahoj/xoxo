"""Temp files and file descriptors (ARCHITECTURE.md §10.3)."""

import itertools
import os
import shutil
import sys
import tempfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path

from xoxo.runtime.convert import decode
from xoxo.runtime.types import RedirectError


class TempDir:
    """The private directory of a session, where captures and stdin values live.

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

    def __init__(self, temp: TempDir) -> None:
        self._temp = temp
        self._paths: list[Path] = []

    def new(self, content: bytes | None = None) -> Path:
        """A fresh path, holding ``content`` when given."""
        path = self._temp.temp_path()
        self._paths.append(path)
        if content is not None:
            path.write_bytes(content)
        return path

    def text(self, path: Path) -> str:
        """What a command wrote there, decoded; nothing if it never ran."""
        return decode(path.read_bytes()) if path.exists() else ""

    def discard(self) -> None:
        """Remove the files that exist."""
        for path in self._paths:
            path.unlink(missing_ok=True)


def flush_std() -> None:
    """Flush Python's buffered stdout and stderr.

    Called before each pipeline starts, so that Python's own output and the children's
    do not interleave wrongly (E4).
    """
    sys.stdout.flush()
    sys.stderr.flush()


@contextmanager
def destination(targets: Mapping[int, str | Path]) -> Iterator[None]:
    """Send file descriptors 0, 1 and 2 to files for the extent of a ``with`` (E4).

    ``{1: path}`` opens ``path`` (truncated) as the new stdout, ``{0: path}`` reads it
    as stdin. Children started inside inherit the swapped descriptor and so do
    ``print``, callable aliases and ``os.system``. Python's buffers are flushed at both
    ends; the descriptors are restored, in reverse order, also when the body raises.
    A target that cannot be opened is a ``RedirectError``.
    """
    flush_std()
    saved: list[tuple[int, int]] = []
    try:
        for fd, path in targets.items():
            saved.append((fd, os.dup(fd)))  # not inheritable, unlike the dup2 target
            _swap(fd, path)
        yield
    finally:
        flush_std()
        for fd, copy in reversed(saved):
            os.dup2(copy, fd)
            os.close(copy)


def _swap(fd: int, path: str | Path) -> None:
    """Make descriptor ``fd`` refer to the file at ``path``."""
    flags = os.O_RDONLY if fd == 0 else os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    try:
        target = os.open(path, flags, 0o666)
    except OSError as error:
        raise RedirectError(f"{path}: {error.strerror}") from None
    try:
        os.dup2(target, fd)
    finally:
        os.close(target)
