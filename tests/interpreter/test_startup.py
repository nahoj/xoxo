"""``start_session`` and the rc file, on a FakeBackend (nothing real is started)."""

import os
import signal
from collections.abc import Iterator
from dataclasses import replace
from datetime import date
from importlib.resources import files
from pathlib import Path

import pytest

from tests.fakes import FakeBackend
from xoxo.config import Config, config, rc_path
from xoxo.interpreter import startup
from xoxo.runtime import Session


@pytest.fixture(autouse=True)
def restore_signals() -> Iterator[None]:
    """``start_session`` installs SIGTERM and SIGHUP handlers: not for the test run."""
    saved = {n: signal.getsignal(n) for n in (signal.SIGTERM, signal.SIGHUP)}
    yield
    for number, handler in saved.items():
        signal.signal(number, handler)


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
    """A session as the REPL makes it: ``start_session``, then ``run_rc`` when ``rc``."""
    session = startup.start_session(interactive=interactive)
    if rc:
        startup.run_rc(session)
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
    write_rc(config_home, "x = 1\necho >(a)\n")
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


def test_exit_in_rc_leaves_run_rc(backend: FakeBackend, config_home: Path) -> None:
    write_rc(config_home, "exit 3\n")
    backend.exit_status = 3
    with pytest.raises(SystemExit) as info:
        start()
    assert info.value.code == 3


@pytest.mark.parametrize("interactive", [True, False])
def test_start_session_never_reads_the_rc(
    backend: FakeBackend, config_home: Path, interactive: bool
) -> None:
    write_rc(config_home, "ran = 1\n")
    session = startup.start_session(interactive=interactive)
    assert "ran" not in session.namespace
    session.close()


def test_rc_changes_the_settings(backend: FakeBackend, config_home: Path) -> None:
    write_rc(config_home, 'from xoxo.config import config\nconfig.prompt = "> "\n')
    start().close()
    assert config.prompt == "> "
    assert isinstance(config, Config)


def test_a_missing_rc_is_created_from_the_example(
    backend: FakeBackend, config_home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Its text and the notice. That it runs cleanly needs xonsh's alias table: a pty
    row (``test_the_default_rc_runs_cleanly``)."""
    start().close()
    example = (files("xoxo") / "data" / "rc.xo").read_text()
    first, rest = (config_home / "rc.xo").read_text().split("\n", 1)
    today = date.today().isoformat()
    assert (
        first
        == f"# xoxo interactive-shell configuration file, copied from the default on {today}."
    )
    assert rest == example[example.index("\n#\n") + 1 :]
    assert capsys.readouterr().err.startswith(
        f"xoxo: created {config_home / 'rc.xo'} from the default\n"
    )


def test_no_rc_creates_none(backend: FakeBackend, config_home: Path) -> None:
    start(rc=False).close()
    assert not (config_home / "rc.xo").exists()


def test_rc_is_not_read_from_the_real_home(isolated_home: Path) -> None:
    """The conftest points every XDG variable into a temp dir, for every test."""
    assert os.environ["HOME"] == str(isolated_home)
    assert rc_path().is_relative_to(isolated_home)


def test_sigterm_and_sighup_close_the_session_and_resignal(
    backend: FakeBackend, config_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = start(interactive=False, rc=False)
    kills: list[tuple[int, int]] = []
    monkeypatch.setattr(os, "kill", lambda pid, number: kills.append((pid, number)))
    temp = session.temp.temp_path().parent
    assert os.path.isdir(temp)
    handler = signal.getsignal(signal.SIGTERM)
    assert callable(handler)
    handler(signal.SIGTERM, None)
    assert not os.path.exists(temp)  # the temp dir is gone
    assert kills == [(os.getpid(), signal.SIGTERM)]
    assert signal.getsignal(signal.SIGTERM) is signal.SIG_DFL  # re-raised by default
    assert "hangup" not in backend.events


@pytest.mark.parametrize(("interactive", "hangs_up"), [(True, True), (False, False)])
def test_sighup_hangs_up_the_jobs_of_an_interactive_shell_first(
    backend: FakeBackend,
    config_home: Path,
    monkeypatch: pytest.MonkeyPatch,
    interactive: bool,
    hangs_up: bool,
) -> None:
    session = start(interactive=interactive, rc=False)
    monkeypatch.setattr(os, "kill", lambda pid, number: None)
    handler = signal.getsignal(signal.SIGHUP)
    assert callable(handler)
    handler(signal.SIGHUP, None)
    assert ("hangup" in backend.events) is hangs_up
    session.close()


def test_run_rc_closes_the_session_on_ctrl_c(
    backend: FakeBackend, config_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = start(rc=False)
    closed: list[bool] = []
    monkeypatch.setattr(session, "close", lambda: closed.append(True))

    def interrupted(_: Session) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(startup, "_run_rc", interrupted)
    with pytest.raises(KeyboardInterrupt):
        startup.run_rc(session)
    assert closed == [True]


def test_run_rc_runs_the_rc_of_a_session_started_without(
    backend: FakeBackend, config_home: Path
) -> None:
    write_rc(config_home, "ran = 1\n")
    session = start(rc=False)
    assert "ran" not in session.namespace
    startup.run_rc(session)
    assert session.namespace["ran"] == 1
    session.close()


def test_rc_has_its_path_as_file_while_it_runs(
    backend: FakeBackend, config_home: Path
) -> None:
    write_rc(config_home, "seen = __file__\n")
    session = start()
    assert session.namespace["seen"] == str(config_home / "rc.xo")
    assert "__file__" not in session.namespace
    session.close()
