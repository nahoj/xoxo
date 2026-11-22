"""``Sources`` for completion with no session behind it (A§21 "EditorSources").

The server never builds a session, never reads an rc file and never runs user code: what
completion reads is the server's environment (the IDE's), its ``$PATH`` and a constant
list of the aliases every session has.
"""

import os
import re
import threading
from collections.abc import Iterable, Mapping
from pathlib import Path
from urllib.parse import unquote, urlparse

# The `alias` names of a session without rc (`start_session(interactive=False,
# rc=False).backend.command_names()`): xoxo's builtins and xonsh's default aliases. A
# test compares them with a real session; when it fails, update this from its message.
SESSION_COMMANDS = frozenset(
    {
        "EOF", "alias", "bg", "cd", "command", "dirs", "disown", "egrep", "exec",
        "exit", "fg", "fgrep", "grep", "jobs", "ls", "popd", "pushd", "quit", "shopt",
        "showcmd", "source", "source-bash", "source-foreign", "source-sh",
        "source-xonsh", "source-xoxo", "source-zsh", "trace", "unalias", "which",
        "xcontext", "xexec", "xontrib", "xpip", "xpython",
    }
)  # fmt: skip

# xonsh 0.25's `EnvPath` patterns: the variables whose value is a list of paths.
_SEQUENCE = re.compile(r"\w*PATH|\w*DIRS")
_NOT_SEQUENCE = frozenset({"JUPYTER_PLATFORM_DIRS"})


class PathIndex:
    """The executables of a ``$PATH``, kept with the ``$PATH`` string and each
    directory's mtime, and rebuilt when one of them changes."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._key: tuple[str, tuple[int, ...]] | None = None
        self._names: frozenset[str] = frozenset()

    def names(self, path: str) -> frozenset[str]:
        directories = [d for d in path.split(os.pathsep) if d]
        key = (path, tuple(_mtime(d) for d in directories))
        with self._lock:
            if key != self._key:
                self._names = frozenset(
                    name for d in directories for name in _executables(d)
                )
                self._key = key
            return self._names


def _mtime(directory: str) -> int:
    try:
        return os.stat(directory).st_mtime_ns
    except OSError:
        return -1


def _executables(directory: str) -> Iterable[str]:
    try:
        with os.scandir(directory) as entries:
            for entry in entries:
                try:
                    if entry.is_file() and os.access(entry.path, os.X_OK):
                        yield entry.name
                except OSError:
                    continue
    except OSError:
        return


_INDEX = PathIndex()


class EditorSources:
    """The ``Sources`` of a language server: ``root`` is the directory relative paths
    are completed in (None: the server's own), ``environ`` the environment."""

    def __init__(
        self,
        root: str | None,
        environ: Mapping[str, str] = os.environ,
        index: PathIndex | None = None,
    ) -> None:
        self._root = root
        self._environ = environ
        self._index = _INDEX if index is None else index

    def commands(self) -> Mapping[str, str]:
        found = dict.fromkeys(
            self._index.names(self._environ.get("PATH", "")), "executable"
        )
        found.update(dict.fromkeys(SESSION_COMMANDS, "alias"))
        return found

    def env_names(self) -> Iterable[str]:
        return list(self._environ)

    def env_str(self, name: str) -> str | None:
        return self._environ.get(name)

    def env_is_sequence(self, name: str) -> bool:
        return name not in _NOT_SEQUENCE and _SEQUENCE.fullmatch(name) is not None

    def env_doc(self, name: str) -> str | None:
        return None

    def namespace(self) -> Mapping[str, object]:
        return {}

    def runtime_builtins(self) -> frozenset[str]:
        return frozenset()

    def cwd(self) -> str:
        return self._root if self._root is not None else os.getcwd()

    def child_env(self) -> Mapping[str, str]:
        return dict(self._environ)


def root_for(uri: str, folders: Iterable[str]) -> str | None:
    """The directory to complete in for the document ``uri``: the workspace folder that
    holds it (the deepest one), else its own directory, else None (not a file)."""
    parsed = urlparse(uri)
    if parsed.scheme != "file":
        return None
    path = Path(unquote(parsed.path))
    best: Path | None = None
    for folder in folders:
        parsed_folder = urlparse(folder)
        if parsed_folder.scheme != "file":
            continue
        candidate = Path(unquote(parsed_folder.path))
        if path.is_relative_to(candidate) and (
            best is None or len(candidate.parts) > len(best.parts)
        ):
            best = candidate
    return str(best if best is not None else path.parent)
