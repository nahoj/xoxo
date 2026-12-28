"""`source` and `source-xoxo`, and the language of a file.

The extension decides; `.sh`, a file with another extension or none is decided by its
`#!` line; `.sh` with no usable `#!` is sh, any other file xoxo. Each language but
xoxo is one of xonsh's `source*` commands.
"""

import os
import re
import sys
from collections.abc import Sequence
from typing import Literal

from xoxo.interpreter.execute import open_script, run_source
from xoxo.runtime import Session
from xoxo.runtime.aliases import FunctionAlias
from xoxo.runtime.types import Command

__all__ = ["source_file", "source_xoxo"]


Language = Literal["xoxo", "xonsh", "bash", "zsh", "sh"]

# Extensions and dot-file names that decide alone.
_BY_SUFFIX: dict[str, Language] = {
    ".xo": "xoxo",
    ".xsh": "xonsh",
    ".py": "xonsh",
    ".bash": "bash",
    ".zsh": "zsh",
}
_BY_NAME: dict[str, Language] = {
    ".xonshrc": "xonsh",
    ".bashrc": "bash",
    ".bash_profile": "bash",
    ".bash_login": "bash",
    ".bash_logout": "bash",
    ".bash_aliases": "bash",
    ".zshrc": "zsh",
    ".zshenv": "zsh",
    ".zprofile": "zsh",
    ".zlogin": "zsh",
    ".zlogout": "zsh",
}
# Files whose `#!` decides, sh when it does not: `.sh` and `.profile`.
_SHELL_FILES = frozenset({".sh"})
_SHELL_NAMES = frozenset({".profile"})

# Interpreter names of a `#!` line, without a trailing version (`python3`, `bash5`).
_BY_INTERPRETER: dict[str, Language] = {
    "xoxo": "xoxo",
    "xonsh": "xonsh",
    "python": "xonsh",
    "bash": "bash",
    "osh": "bash",  # Oils' bash-compatible shell
    "zsh": "zsh",
    "sh": "sh",
    "dash": "sh",
    "ash": "sh",
}
_VERSION = re.compile(r"[\d.]+$")


def language_of(path: str, head: bytes) -> tuple[Language, bool]:
    """The language of the file ``path`` whose first bytes are ``head``, and whether
    it was chosen for lack of any clue (xoxo then: a syntax error may mean another
    language)."""
    name = os.path.basename(path)
    suffix = os.path.splitext(name)[1]
    if name in _BY_NAME:
        return _BY_NAME[name], False
    if suffix in _BY_SUFFIX:
        return _BY_SUFFIX[suffix], False
    by_shebang = _interpreter(head)
    if suffix in _SHELL_FILES or name in _SHELL_NAMES:
        return by_shebang or "sh", False
    if by_shebang is not None:
        return by_shebang, False
    return "xoxo", True


def _interpreter(head: bytes) -> Language | None:
    """The language the `#!` line of ``head`` names, or None (no `#!`, or a program
    that is not listed). `#!/usr/bin/env [-S] [VAR=value…] NAME` names NAME."""
    if not head.startswith(b"#!"):
        return None
    line = head[2:].split(b"\n", 1)[0].decode("utf-8", "replace")
    words = line.split()
    if words and os.path.basename(words[0]) == "env":
        words = [w for w in words[1:] if not w.startswith("-") and "=" not in w]
    if not words:
        return None
    program = _VERSION.sub("", os.path.basename(words[0]))
    return _BY_INTERPRETER.get(program)


def source_file(session: Session, args: Sequence[str]) -> int:
    """`source FILE…`: run the files in the language ``language_of`` gives them, which
    must be the same for all (status 2 otherwise, nothing run).

    xoxo: as ``source_xoxo``, with a hint toward the other commands after a syntax
    error in a file that nothing said was xoxo. Another language: `source-xonsh -e`
    (xonsh's `source`; `-e` because the language is decided: alone it refuses an
    extension it does not know), `source-bash`, `source-zsh` or `source-sh` with
    `--show-output` (xonsh drops what the file prints otherwise), with every
    file. Status 2 without a file, 1 when one cannot be read (nothing run).
    """
    if not args:
        print("source: filename argument required", file=sys.stderr)
        return 2
    languages: dict[str, tuple[Language, bool]] = {}
    for path in args:
        try:
            with open(path, "rb") as file:
                head = file.read(256)
        except OSError as error:
            print(f"xoxo: {path}: {error.strerror}", file=sys.stderr)
            return 1
        languages[path] = language_of(path, head)
    kinds = {language for language, _ in languages.values()}
    if len(kinds) > 1:
        listed = ", ".join(f"{path} ({lang})" for path, (lang, _) in languages.items())
        print(f"source: files in different languages: {listed}", file=sys.stderr)
        return 2
    (language,) = kinds
    if language == "xoxo":
        hints = {
            path: (
                f"hint: `source-bash {path}` runs a bash file, "
                f"`source-xonsh {path}` a xonsh one"
            )
            for path, (_, guessed) in languages.items()
            if guessed
        }
        return _run_xoxo_files(session, args, hints)
    if language == "xonsh":
        argv: tuple[str, ...] = ("source-xonsh", "-e")
    else:  # what the file prints is shown, as when bash sources it
        argv = (f"source-{language}", "--show-output")
    # A bare name: the shells look it up in `$PATH`, and xonsh's commands read one that
    # starts with `-` as an option.
    paths = [f"./{p}" if p.startswith("-") or "/" not in p else p for p in args]
    # Called here, not started by the backend: in a subshell, what the file sets and
    # the aliases it defines must reach the subshell's own, as with `source-bash`.
    alias = session.backend.alias(argv[0])
    if isinstance(alias, FunctionAlias):
        return alias.call([*argv[1:], *paths], False)
    statuses = session.backend.start(
        [Command((*argv, *paths))], background=False
    ).wait()
    return statuses[-1] if statuses else 0


def source_xoxo(session: Session, args: Sequence[str]) -> int:
    """`source-xoxo FILE…`: run xoxo files in the session, in order.

    Status 2 without a file (bash's words), 1 when one cannot be read (nothing run),
    else the status of the last file run: a file that fails stops the others. The paths
    are relative to the working directory (no ``$PATH`` search).
    """
    if not args:
        print("source-xoxo: filename argument required", file=sys.stderr)
        return 2
    return _run_xoxo_files(session, args, {})


def _run_xoxo_files(
    session: Session, paths: Sequence[str], hints: dict[str, str]
) -> int:
    """Read every file first (1 if one cannot be read), then run them until one fails;
    ``hints[path]`` is printed after a syntax error in ``path``."""
    sources = [open_script(path) for path in paths]
    if None in sources:
        return 1
    status = 0
    for path, src in zip(paths, sources, strict=True):
        assert src is not None
        status = run_source(
            session, src, interactive=False, hint=hints.get(path), path=path
        )
        if status != 0:
            break
    return status
