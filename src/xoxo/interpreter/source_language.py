"""Which language `source FILE` runs a file as (decision 118).

The extension decides; `.sh`, a file with another extension or none is decided by its
`#!` line; `.sh` with no usable `#!` is bash, any other file xoxo. Each language but
xoxo is one of xonsh's `source*` commands.
"""

import os
import re
from typing import Literal

__all__ = ["Language", "language_of"]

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
# Files whose `#!` decides, bash when it does not: `.sh` and `.profile` (POSIX sh,
# which bash reads at login).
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
        return by_shebang or "bash", False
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
