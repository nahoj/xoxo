"""`xoxo/data/mise.xo` (T35.1) with a fake `mise` that prints fixed xonsh scripts."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.e2e

FAKE_MISE = """#!/bin/sh
case "$1" in
hook-env) echo "from xonsh.built_ins import XSH"
          echo "XSH.env['FROM_MISE'] = 'hook'" ;;
deactivate) echo "from xonsh.built_ins import XSH"
            echo "XSH.env['FROM_MISE'] = 'off'" ;;
shell) echo "from xonsh.built_ins import XSH"
       echo "XSH.env['MISE_NODE_VERSION'] = '$2'" ;;
*) echo "plain $*" ;;
esac
"""

LOAD = (
    "import importlib.resources\n"
    'source @(importlib.resources.files("xoxo") / "data" / "mise.xo")\n'
)


def test_mise_activate_shell_and_deactivate(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "mise").write_text(FAKE_MISE)
    (fake / "mise").chmod(0o755)
    script = LOAD + (
        "echo $FROM_MISE $MISE_SHELL\n"
        "mise ls\n"
        "mise shell node@20\n"
        "echo $MISE_NODE_VERSION\n"
        "mise deactivate\n"
        "echo $FROM_MISE\n"
    )
    done = xoxo("-c", script, path=fake)
    assert done.stdout == "hook xonsh\nplain ls\nnode@20\noff\n", done.stderr
