"""What a name can run, as data (decision 184): the backend's answer to `help NAME`.

Standard library only. ``Definition`` is one thing NAME runs, in `type -a`'s order: the
alias table's entry, then the files of `$PATH`.
"""

import os
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

__all__ = ["Definition", "files_on"]


@dataclass(frozen=True, slots=True)
class Definition:
    """One thing a name runs. ``detail``: an alias's text, a function's `FILE:LINE` (or
    ""), a file's path, a builtin's name. ``doc``: a function's docstring; a builtin's
    parser help, else its docstring."""

    kind: Literal["alias", "builtin", "function", "file"]
    detail: str
    doc: str | None = None


def files_on(name: str, dirs: Sequence[str]) -> list[str]:
    """The executable regular files called ``name`` in ``dirs``, in order, each once
    (`/bin/ls` and `/usr/bin/ls` on a merged `/usr`). A name with `/` gives none."""
    if "/" in name or not name:
        return []
    found: list[str] = []
    for directory in dirs:
        path = os.path.join(directory, name)
        if not (os.path.isfile(path) and os.access(path, os.X_OK)):
            continue
        try:
            if any(os.path.samefile(path, seen) for seen in found):
                continue
        except OSError:
            continue
        found.append(path)
    return found
