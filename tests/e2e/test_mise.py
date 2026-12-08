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
fail) exit 3 ;;
*) echo "plain $*" ;;
esac
"""

LOAD = (  # as docs/interactive.md writes it
    "import importlib.resources, shutil\n"
    'if shutil.which("mise"):\n'
    '    $ source @(importlib.resources.files("xoxo") / "data" / "mise.xo")\n'
)


def test_mise_activate_shell_and_deactivate(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "mise").write_text(FAKE_MISE)
    (fake / "mise").chmod(0o755)
    script = LOAD + (
        "echo $FROM_MISE $MISE_SHELL\n"
        "mise ls | tr a-z A-Z\n"
        "print(![mise fail].returncode)\n"
        "mise shell node@20\n"
        "echo $MISE_NODE_VERSION\n"
        "mise deactivate\n"
        "echo $FROM_MISE\n"
    )
    done = xoxo("-c", script, path=fake)
    assert done.stdout == "hook xonsh\nPLAIN LS\n3\nnode@20\noff\n", done.stderr
