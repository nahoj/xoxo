"""``SessionSources`` over a fake backend and over xonsh."""

import os
from pathlib import Path

import pytest

from tests.fakes import FakeBackend
from xoxo.runtime import Session
from xoxo.shell.sources import SessionSources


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
    assert sources.namespace() == {"x": 1}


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
