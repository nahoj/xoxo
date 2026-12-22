"""``Sources`` for completion with no session behind it.

The server never builds a session, never reads an rc file and never runs user code: what
completion reads is the server's environment (the IDE's), its ``$PATH`` and a constant
list of the aliases every session has.
"""

import functools
import os
import re
import shutil
import sys
import threading
from collections.abc import Iterable, Mapping
from pathlib import Path
from urllib.parse import unquote, urlparse

# The Python names that a session adds to the builtins (xonsh's, `aliases` among them):
# defined, though no code of a file binds them. A test compares them with a real one.
SESSION_BUILTINS = frozenset(
    {
        "XonshCalledProcessError", "XonshError", "__xonsh__", "aliases",
        "default_aliases", "events", "print_color", "printx",
    }
)  # fmt: skip

# The `alias` names every platform has in a session without rc (`start_session(
# interactive=False).backend.command_names()`): xoxo's builtins and xonsh's
# default aliases. `session_commands` adds the platform's own. A test compares the
# result with a real session; when it fails, update from its message.
_COMMON_COMMANDS = frozenset(
    {
        "EOF", "alias", "bg", "cd", "command", "dirs", "disown", "exec", "exit", "fg",
        "help", "jobs", "popd", "pushd", "quit", "set", "shopt", "showcmd", "source",
        "source-bash", "source-foreign", "source-sh", "source-xonsh", "source-xoxo",
        "source-zsh", "trace", "unalias", "which", "xcontext", "xexec", "xontrib",
        "xpip", "xpython",
    }
)  # fmt: skip

# Windows: the `cmd.exe` builtins xonsh borrows (`WINDOWS_CMD_ALIASES`) and a few more.
_WINDOWS_COMMANDS = frozenset(
    {
        "call", "clear", "cls", "copy", "del", "dir", "echo", "erase", "md", "mkdir",
        "mklink", "move", "rd", "ren", "rename", "rmdir", "source-bat", "time", "type",
        "vol",
    }
)  # fmt: skip


@functools.lru_cache(maxsize=4)
def session_commands(platform: str = sys.platform, path: str = "") -> frozenset[str]:
    """
    ``_COMMON_COMMANDS`` plus the aliases xonsh's ``make_default_aliases`` adds on
    ``platform`` (a ``sys.platform``); on Windows ``path`` (the ``$PATH``) decides
    ``activate``/``deactivate`` (conda found) and ``sudo`` (none found).

    Spur-of-the-moment Windows support for exhaustiveness. Can be dropped for any
    reason.
    """
    if platform.startswith("win"):
        extra = set(_WINDOWS_COMMANDS)
        if shutil.which("conda", path=path):
            extra |= {"activate", "deactivate"}
        if not shutil.which("sudo", path=path):
            extra.add("sudo")
        return _COMMON_COMMANDS | extra
    extra = set()
    if not platform.startswith(("netbsd", "openbsd")):
        extra.add("ls")  # `-G` or `--color=auto -v`
    if not platform.startswith(("darwin", "openbsd")):
        extra |= {"grep", "egrep", "fgrep"}  # `--color=auto`
    return _COMMON_COMMANDS | extra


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
        path = self._environ.get("PATH", "")
        found = dict.fromkeys(self._index.names(path), "executable")
        found.update(dict.fromkeys(session_commands(path=path), "alias"))
        return found

    def programs(self) -> Iterable[str]:
        return self._index.names(self._environ.get("PATH", ""))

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

    def alias_text(self, name: str) -> str | None:
        return None  # the editor has no rc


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
