"""Real third-party binaries (carapace, atuin) found before a test swaps HOME.

On some hosts they are mise shims: under a temp HOME mise tries to install them
and they answer nothing. `real_binary` resolves a shim to the binary itself.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


def real_binary(name: str) -> str | None:
    """The path of `name`, a mise shim resolved with `mise which`; None if absent."""
    given = os.environ.get(f"XOXO_REAL_{name.upper()}")  # set by tools/test.py
    if given and Path(given).exists():
        return given
    found = shutil.which(name)
    if found is None or Path(found).resolve().name != "mise":
        return found
    mise = shutil.which("mise")
    if mise is None:
        return None
    try:
        out = subprocess.run(
            [mise, "which", name],
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    path = out.stdout.strip()
    return path if out.returncode == 0 and path and Path(path).exists() else None
