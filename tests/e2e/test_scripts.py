"""`xoxo -c` and `xoxo FILE` as subprocesses with real commands."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.e2e


@pytest.fixture
def xoxo(tmp_path: Path):  # type: ignore[no-untyped-def]
    """Run ``python -m xoxo ARGS`` in a temp dir with a temp HOME."""
    env = {
        **os.environ,
        "HOME": str(tmp_path / "home"),
        "XONSH_CONFIG_DIR": str(tmp_path / "home" / "xonsh"),
        "XONSH_DATA_DIR": str(tmp_path / "home" / "data"),
        "XDG_CONFIG_HOME": str(tmp_path / "home" / "config"),
        "XDG_STATE_HOME": str(tmp_path / "home" / "state"),
    }

    def run(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "xoxo", *args],
            capture_output=True,
            text=True,
            env=env,
            cwd=tmp_path,
            timeout=60,
        )

    return run


# (code, expected stdout, expected exit status)
COMMANDS = [
    ("echo hi | tr a-z A-Z", "HI\n", 0),
    ("echo a; echo b | cat", "a\nb\n", 0),
    ("echo one\n\n# comment\necho two # trailing", "one\ntwo\n", 0),
    ("true", "", 0),
    ("false", "", 1),
    ("false; true", "", 0),
    ("true; false", "", 1),
    ("exit 3", "", 3),
    ("exit 3; echo not-reached", "", 3),
    ("echo before; exit 4", "before\n", 4),
    ("echo a | grep b", "", 1),
]


@pytest.mark.parametrize(("code", "stdout", "status"), COMMANDS)
def test_dash_c(xoxo, code: str, stdout: str, status: int) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", code)
    assert (done.stdout, done.returncode) == (stdout, status), done.stderr


def test_listing_pipeline(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    for name in ("a.py", "b.py", "c.txt"):
        (tmp_path / name).write_text("")
    done = xoxo("-c", "ls -la | grep py")
    assert done.returncode == 0
    lines = done.stdout.splitlines()
    assert [line.split()[-1] for line in lines] == ["a.py", "b.py"]


def test_command_not_found(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "xoxo-no-such-command")
    assert done.returncode == 127
    assert "xoxo-no-such-command" in done.stderr


def test_syntax_error_is_rendered(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "echo ok\necho 'x'")
    assert done.returncode == 1
    assert done.stdout == ""  # nothing runs when the source does not compile
    assert done.stderr.splitlines() == [
        '  File "<string>", line 2',
        "    echo 'x'",
        "         ^",
        "xoxo: single quotes: not implemented yet",
    ]


def test_script_file(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    script = tmp_path / "s.xo"
    script.write_text("echo one\necho two | tr a-z A-Z\nfalse\n")
    done = xoxo(str(script), "arg1", "--flag")
    assert (done.stdout, done.returncode) == ("one\nTWO\n", 1), done.stderr


def test_script_syntax_error_names_the_file(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    script = tmp_path / "bad.xo"
    script.write_text("echo ok\nx = 5\n")
    done = xoxo(str(script))
    assert done.returncode == 1
    assert f'File "{script}", line 2' in done.stderr


def test_missing_script(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("nope.xo")
    assert done.returncode == 2
    assert "nope.xo" in done.stderr


def test_no_rc_is_accepted(xoxo) -> None:  # type: ignore[no-untyped-def]
    assert xoxo("--no-rc", "-c", "echo hi").stdout == "hi\n"
