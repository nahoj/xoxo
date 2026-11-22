"""``EditorSources``: commands from ``$PATH``, the environment, the cwd (A§21)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from xoxo.lsp.sources import SESSION_COMMANDS, EditorSources, PathIndex, root_for


def make(directory: Path, name: str, *, executable: bool) -> Path:
    path = directory / name
    path.write_text("#!/bin/sh\n")
    path.chmod(0o755 if executable else 0o644)
    return path


def test_executables_are_commands_and_other_files_are_not(tmp_path: Path) -> None:
    make(tmp_path, "tool-a", executable=True)
    make(tmp_path, "notes.txt", executable=False)
    sources = EditorSources(None, {"PATH": str(tmp_path)}, PathIndex())
    commands = sources.commands()
    assert commands["tool-a"] == "executable"
    assert "notes.txt" not in commands
    assert commands["cd"] == "alias"


def test_a_new_executable_shows_when_the_mtime_changes(tmp_path: Path) -> None:
    sources = EditorSources(None, {"PATH": str(tmp_path)}, PathIndex())
    assert "late" not in sources.commands()
    make(tmp_path, "late", executable=True)
    stamp = tmp_path.stat().st_mtime_ns
    os.utime(tmp_path, ns=(stamp + 10**9, stamp + 10**9))  # a coarse clock
    assert sources.commands()["late"] == "executable"


def test_the_index_is_kept_while_nothing_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    make(tmp_path, "x", executable=True)
    index = PathIndex()
    index.names(str(tmp_path))
    monkeypatch.setattr(os, "scandir", lambda _p: pytest.fail("rescanned"))
    assert "x" in index.names(str(tmp_path))


def test_session_commands_are_those_of_a_session_without_rc() -> None:
    code = (
        "from xoxo.interpreter.startup import start_session;"
        "s = start_session(interactive=False, rc=False);"
        "print(*sorted(n for n, k in s.backend.command_names().items() if k == 'alias'))"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60
    )
    actual = frozenset(done.stdout.split())
    assert actual == SESSION_COMMANDS, (
        "update SESSION_COMMANDS in xoxo/lsp/sources.py: "
        f"missing {sorted(actual - SESSION_COMMANDS)}, "
        f"extra {sorted(SESSION_COMMANDS - actual)}"
    )
    assert len(SESSION_COMMANDS) == 35


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("PATH", True),
        ("XDG_DATA_DIRS", True),
        ("MANPATH", True),
        ("HOME", False),
        ("JUPYTER_PLATFORM_DIRS", False),
    ],
)
def test_env_is_sequence(name: str, expected: bool) -> None:
    assert EditorSources(None, {}).env_is_sequence(name) is expected


def test_the_environment_and_the_rest() -> None:
    sources = EditorSources("/w", {"HOME": "/h", "A": "1"})
    assert sorted(sources.env_names()) == ["A", "HOME"]
    assert sources.env_str("HOME") == "/h"
    assert sources.env_str("NOPE") is None
    assert sources.env_doc("HOME") is None
    assert dict(sources.child_env()) == {"HOME": "/h", "A": "1"}
    assert dict(sources.namespace()) == {}
    assert sources.runtime_builtins() == frozenset()
    assert sources.cwd() == "/w"
    assert EditorSources(None, {}).cwd() == os.getcwd()


@pytest.mark.parametrize(
    ("uri", "folders", "expected"),
    [
        ("file:///w/p/a/x.xo", ["file:///w", "file:///w/p"], "/w/p"),
        ("file:///w/x.xo", ["file:///w/p"], "/w"),
        ("file:///w/my%20dir/x.xo", [], "/w/my dir"),
        ("untitled:Untitled-1", ["file:///w"], None),
    ],
    ids=[
        "deepest folder",
        "outside every folder",
        "no folder, escaped",
        "no file path",
    ],
)
def test_root_for(uri: str, folders: list[str], expected: str | None) -> None:
    assert root_for(uri, folders) == expected
