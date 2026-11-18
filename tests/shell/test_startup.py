"""``start_session`` and the rc file, on a FakeBackend (nothing real is started)."""

import os
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest

from tests.fakes import FakeBackend
from xoxo.config import Config, config, rc_path
from xoxo.runtime import Session
from xoxo.shell import startup


@pytest.fixture
def backend(monkeypatch: pytest.MonkeyPatch) -> FakeBackend:
    """``start_session`` builds this backend instead of xonsh's."""
    fake = FakeBackend()
    monkeypatch.setattr(startup, "XonshBackend", lambda namespace: fake)
    return fake


@pytest.fixture
def config_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A temp ``$XDG_CONFIG_HOME``; the shared ``config`` object is restored."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    saved = replace(config)
    yield tmp_path / "xoxo"
    for name, value in vars(saved).items():
        setattr(config, name, value)


def write_rc(home: Path, text: str) -> None:
    home.mkdir(parents=True, exist_ok=True)
    (home / "rc.xo").write_text(text)


def start(*, interactive: bool = True, rc: bool = True) -> Session:
    session = startup.start_session(interactive=interactive, rc=rc)
    return session


def test_rc_path_follows_xdg_config_home(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert rc_path() == tmp_path / "xoxo" / "rc.xo"
    monkeypatch.setenv("XDG_CONFIG_HOME", "")
    monkeypatch.setenv("HOME", str(tmp_path))
    assert rc_path() == tmp_path / ".config" / "xoxo" / "rc.xo"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "other"))
    assert rc_path() == tmp_path / "other" / "xoxo" / "rc.xo"  # read when called


def test_rc_defines_names_for_the_prompt(
    backend: FakeBackend, config_home: Path
) -> None:
    write_rc(config_home, "x = 41\ndef f():\n    return x + 1\n")
    session = start()
    assert backend.interactive
    exec("result = f()", session.namespace)
    assert session.namespace["result"] == 42
    assert session.last_result.returncode == 0
    session.close()


def test_missing_rc_is_silent(
    backend: FakeBackend, config_home: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    start().close()
    captured = capfd.readouterr()
    assert (captured.out, captured.err) == ("", "")


def test_failing_rc_reports_and_the_session_starts(
    config_home: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    fake = FakeBackend(statuses=[(1,)])
    monkeypatch.setattr(startup, "XonshBackend", lambda namespace: fake)
    write_rc(config_home, "false\nrc_reached = 1\n")
    session = start()
    assert "rc_reached" not in session.namespace  # stopped at line 1
    err = capfd.readouterr().err
    assert ('rc.xo", line 1' in err) and "exit status 1" in err
    assert session.last_result.returncode == 0
    session.close()


def test_rc_syntax_error_is_reported(
    backend: FakeBackend, config_home: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    write_rc(config_home, "x = 1\nls {a,b}\n")
    session = start()
    assert 'rc.xo", line 2' in capfd.readouterr().err
    session.close()


def test_unreadable_rc_gives_one_line(
    backend: FakeBackend, config_home: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    config_home.mkdir(parents=True)
    (config_home / "rc.xo").mkdir()  # reading a directory fails
    session = start()
    err = capfd.readouterr().err
    assert err.count("\n") == 1 and "rc.xo" in err
    session.close()


def test_exit_in_rc_leaves_start_session(
    backend: FakeBackend, config_home: Path
) -> None:
    write_rc(config_home, "exit 3\n")
    backend.exit_status = 3
    with pytest.raises(SystemExit) as info:
        start()
    assert info.value.code == 3


@pytest.mark.parametrize(("interactive", "rc"), [(True, False), (False, True)])
def test_rc_is_read_only_by_an_interactive_shell_without_no_rc(
    backend: FakeBackend, config_home: Path, interactive: bool, rc: bool
) -> None:
    write_rc(config_home, "ran = 1\n")
    session = start(interactive=interactive, rc=rc)
    assert "ran" not in session.namespace
    session.close()


def test_rc_changes_the_settings(backend: FakeBackend, config_home: Path) -> None:
    write_rc(config_home, 'from xoxo.config import config\nconfig.prompt = "> "\n')
    start().close()
    assert config.prompt == "> "
    assert isinstance(config, Config)


def test_rc_is_not_read_from_the_real_home() -> None:
    """The conftest points every XDG variable into a temp dir."""
    assert str(rc_path()).startswith(os.environ["HOME"])
