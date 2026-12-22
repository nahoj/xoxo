"""``SessionSources`` over a fake backend and over xonsh."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.fakes import FakeBackend
from xoxo.interpreter.sources import SessionSources
from xoxo.runtime import Session


def fake_session() -> tuple[FakeBackend, Session]:
    backend = FakeBackend()
    backend.commands.update({"ls": "executable", "ll": "alias"})
    backend.env.update({"HOME": "/home/me", "N": 3})
    backend.env_docs["HOME"] = "The home directory."
    return backend, Session(backend, {"x": 1})


def test_the_sources_are_those_of_the_backend_and_the_namespace() -> None:
    _, session = fake_session()
    sources = SessionSources(session)
    assert dict(sources.commands()) == {"ls": "executable", "ll": "alias"}
    assert sorted(sources.env_names()) == ["HOME", "LAST_RETURN_CODE", "N"]
    assert sources.env_str("HOME") == "/home/me"
    assert sources.env_str("N") == "3"  # the string a child process sees
    assert sources.env_str("NOPE") is None
    assert sources.env_doc("HOME") == "The home directory."
    assert sources.env_doc("N") is None
    assert set(sources.namespace()) == {"x", "__builtins__", "__xoxo_n__"}
    assert sources.namespace()["x"] == 1


def test_child_env_is_what_a_child_process_sees() -> None:
    _, session = fake_session()
    assert SessionSources(session).child_env() == {
        "HOME": "/home/me",
        "N": "3",
        "LAST_RETURN_CODE": "0",
    }


def test_the_namespace_is_the_live_dict() -> None:
    _, session = fake_session()
    sources = SessionSources(session)
    session.namespace["y"] = 2
    assert sources.namespace()["y"] == 2


def test_cwd_follows_the_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, session = fake_session()
    monkeypatch.chdir(tmp_path)
    assert SessionSources(session).cwd() == os.getcwd()


def test_cwd_of_a_removed_directory_falls_back_to_pwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    backend, session = fake_session()
    backend.env["PWD"] = "/was/here"
    gone = tmp_path / "gone"
    gone.mkdir()
    monkeypatch.chdir(gone)
    gone.rmdir()
    assert SessionSources(session).cwd() == "/was/here"


# --- env_is_sequence reads the type, not the value (T9.0a, P2) ------------------------


def test_an_env_value_with_a_recording_class_property_is_not_read() -> None:
    seen: list[str] = []

    class Recording:
        @property  # type: ignore[misc]
        def __class__(self) -> type:  # type: ignore[override]
            seen.append("__class__")
            return str

    backend, session = fake_session()
    backend.env["R"] = Recording()
    assert SessionSources(session).env_is_sequence("R") is False
    assert seen == []


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ([1], True),
        (("a",), True),
        ("abc", False),
        (b"abc", False),
        (3, False),
        (None, False),
    ],
)
def test_env_is_sequence_by_type(value: object, expected: bool) -> None:
    backend, session = fake_session()
    backend.env["V"] = value
    assert SessionSources(session).env_is_sequence("V") is expected


def test_path_of_the_real_backend_is_a_sequence(xonsh_session: object) -> None:
    from xoxo.runtime.xonsh_backend import XonshBackend

    assert isinstance(xonsh_session, XonshBackend)
    session = Session(xonsh_session, {})
    assert SessionSources(session).env_is_sequence("PATH") is True
    assert SessionSources(session).env_is_sequence("HOME") is False


def test_a_variable_without_a_text_is_nothing_to_complete_from(
    xonsh_session: object,
) -> None:
    from xoxo.completion import Engine
    from xoxo.runtime.xonsh_backend import XonshBackend

    assert isinstance(xonsh_session, XonshBackend)
    sources = SessionSources(Session(xonsh_session, {}))
    with xonsh_session.override_env({"XOXO_LIST": [1, 2]}):
        found = Engine(sources).complete("ls $XOXO_LIST/", 14)
    assert (found.items, found.markers) == ((), ("paths: $XOXO_LIST is not set",))


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_the_aliases_of_a_foreign_file_stay_in_the_subshell(
    shell: str, tmp_path: Path
) -> None:
    if shutil.which(shell) is None:
        pytest.skip(f"no {shell}")
    (tmp_path / "f.sh").write_text("alias from_file='echo hi'\n")
    text = f"( source-{shell} f.sh; from_file ); command -v from_file || echo no"
    done = subprocess.run(
        [sys.executable, "-m", "xoxo", "-c", text],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert (done.stdout, done.returncode) == ("hi\nno\n", 0), done.stderr
