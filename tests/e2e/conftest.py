"""Fixtures of the end-to-end tests."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import STATE_VARS


@pytest.fixture
def xoxo(tmp_path: Path, tmp_path_factory: pytest.TempPathFactory):  # type: ignore[no-untyped-def]
    """Run ``python -m xoxo ARGS`` in a temp dir with a temp HOME and TMPDIR."""
    state = tmp_path / "home"
    env = {**os.environ, **{name: str(state / name.lower()) for name in STATE_VARS}}
    env["HOME"] = str(state)
    env["EDITOR"] = "inherited"  # `tests/cases/variables.xo`
    env["XDG_DATA_DIRS"] = "/usr/local/share:/usr/share"  # `tests/cases/variables.xo`
    env["TMPDIR"] = str(tmp_path_factory.mktemp("tmp"))  # the session's temp dir

    def run(
        *args: str, path: Path | None = None, stdin: str = ""
    ) -> subprocess.CompletedProcess[str]:
        """``path``: a directory of stand-in commands, first in PATH; ``stdin``: the
        text of a pipe (never a terminal)."""
        child = env if path is None else {**env, "PATH": f"{path}:{env['PATH']}"}
        return subprocess.run(
            [sys.executable, "-m", "xoxo", *args],
            input=stdin,
            capture_output=True,
            text=True,
            env=child,
            cwd=tmp_path,
            timeout=60,
        )

    return run
