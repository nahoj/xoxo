"""``EditorSources``: commands from ``$PATH``, the environment, the cwd."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from xoxo.lsp.sources import (
    SESSION_BUILTINS,
    EditorSources,
    PathIndex,
    root_for,
    session_commands,
)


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
        "s = start_session(interactive=False);"
        "print(*sorted(n for n, k in s.backend.command_names().items() if k == 'alias'))"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60
    )
    actual = frozenset(done.stdout.split())
    expected = session_commands()
    assert actual == expected, (
        "update SESSION_COMMANDS or session_commands in xoxo/lsp/sources.py: "
        f"missing {sorted(actual - expected)}, extra {sorted(expected - actual)}"
    )


def test_session_builtins_are_those_a_session_adds() -> None:
    code = (
        "import builtins; python = set(dir(builtins));"
        "from xoxo.interpreter.startup import start_session;"
        "s = start_session(interactive=False);"
        "print(*sorted(set(s.namespace['__builtins__']) - python))"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60
    )
    assert frozenset(done.stdout.split()) == SESSION_BUILTINS, done.stderr


@pytest.mark.parametrize(
    ("platform", "present", "absent"),
    [
        ("linux", {"ls", "grep", "egrep", "fgrep"}, {"cls"}),
        ("darwin", {"ls"}, {"grep", "egrep", "fgrep"}),
        ("freebsd14", {"ls", "grep", "fgrep"}, set()),
        ("netbsd10", {"grep", "fgrep"}, {"ls"}),
        ("openbsd7", set(), {"ls", "grep", "fgrep"}),
        ("win32", {"cls", "dir", "call", "source-bat", "cd"}, {"ls", "grep"}),
    ],
)
def test_session_commands_by_platform(
    platform: str, present: set[str], absent: set[str]
) -> None:
    names = session_commands(platform)
    assert present <= names
    assert not absent & names


def test_session_commands_on_windows_follow_the_path(tmp_path: Path) -> None:
    conda = tmp_path / "conda"
    conda.write_text("")
    conda.chmod(0o755)
    with_conda = session_commands("win32", str(tmp_path))
    assert {"activate", "deactivate", "sudo"} <= with_conda
    assert not {"activate", "deactivate"} & session_commands("win32", "")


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
