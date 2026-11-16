"""Temp files and file descriptors (ARCHITECTURE.md §10.3). No fd swaps yet."""

import itertools
import shutil
import sys
import tempfile
from pathlib import Path

from xoxo.runtime.convert import decode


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

    def owns(self, path: str) -> bool:
        """Whether ``path`` is a file of this directory."""
        return self._path is not None and Path(path).parent == self._path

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

    def adopt(self, path: str) -> None:
        """Take over a temp file that another operation made (a here-string)."""
        self._paths.append(Path(path))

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
