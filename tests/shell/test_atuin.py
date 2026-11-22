"""``config.atuin``: history of each input and ^R (A§12.2), with a fake ``atuin``."""

import re
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any

import pytest
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from tests.fakes import FakeBackend
from xoxo.config import config
from xoxo.runtime import Session
from xoxo.shell.atuin import uuid7_hex
from xoxo.shell.repl import Repl

ENTER, CTRL_D, CTRL_R = "\r", "\x04", "\x12"

FAKE = f"""#!{sys.executable}
import os, sys, time
log = os.environ["FAKE_LOG"]
args = sys.argv[1:]
if args[:2] == ["history", "end"]:
    time.sleep(float(os.environ.get("FAKE_END_SLEEP", "0")))
with open(log, "a") as f:
    f.write(" ".join(args) + f" | {{os.environ.get('ATUIN_SESSION')}} "
            f"{{os.environ.get('ATUIN_SHELL')}} {{os.environ.get('ATUIN_QUERY')}}\\n")
if args[:2] == ["history", "start"]:
    if os.path.exists(log + ".fail"):
        sys.exit(1)
    n = sum(1 for line in open(log) if line.startswith("history start"))
    print(f"ID{{n}}")
elif args[0] == "search":
    try:
        sys.stderr.write(open(log + ".search").read())
    except OSError:
        pass
"""


@pytest.fixture(autouse=True)
def reset_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "before_command", [])
    monkeypatch.setattr(config, "after_command", [])
    monkeypatch.setattr(config, "atuin", True)


@pytest.fixture
def log(tmp_path: Path) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "atuin"
    fake.write_text(FAKE)
    fake.chmod(0o755)
    return tmp_path / "log"


def make_session(log: Path, **env: str) -> Session:
    backend = FakeBackend()
    backend.env["PATH"] = str(log.parent / "bin")
    backend.env["FAKE_LOG"] = str(log)
    backend.env.update(env)
    session = Session(backend, {})
    session.namespace["__xoxo__"] = session.ops
    return session


def run_repl(session: Session, typed: str) -> int:
    pipe: Any
    with create_pipe_input() as pipe:
        pipe.send_text(typed)
        return Repl(session, input=pipe, output=DummyOutput()).run()


def lines(log: Path, count: int) -> list[str]:
    """The log once it has ``count`` lines (``history end`` runs in the background)."""
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if log.exists() and len(log.read_text().splitlines()) >= count:
            break
        time.sleep(0.02)
    return log.read_text().splitlines() if log.exists() else []


@pytest.mark.parametrize("end_sleep", ["0", "0.2"], ids=["prompt", "slow-end"])
def test_each_input_is_started_and_ended_with_its_status(
    log: Path, end_sleep: str
) -> None:
    # `history end` runs in the background (A§12.2), so its line may come after the
    # next input's `history start`: the starts are in order, each end is found by its id.
    session = make_session(log, FAKE_END_SLEEP=end_sleep)
    session.backend.statuses = [(0,), (1,)]  # type: ignore[attr-defined]
    run_repl(session, f"echo hi{ENTER}false{ENTER}{CTRL_D}")
    got = [re.sub(r" \| .*", "", line) for line in lines(log, 4)]
    got = [re.sub(r"--duration (\d+)", "--duration N", line) for line in got]
    assert [line for line in got if line.startswith("history start")] == [
        "history start --hook -- echo hi",
        "history start --hook -- false",
    ]
    assert sorted(line for line in got if line.startswith("history end")) == [
        "history end --hook --exit 0 --duration N -- ID1",
        "history end --hook --exit 1 --duration N -- ID2",
    ]
    assert len(got) == 4
    ended = [line for line in lines(log, 4) if line.startswith("history end")]
    assert all(
        int(re.search(r"--duration (\d+)", line).group(1)) >= 0 for line in ended
    )  # type: ignore[union-attr]


def test_a_multiline_input_is_one_argument(log: Path) -> None:
    session = make_session(log)
    run_repl(session, f"if True:{ENTER}    pass{ENTER}{ENTER}{CTRL_D}")
    lines(log, 3)  # the lines of the one argument, then `history end`
    assert "history start --hook -- if True:\n" in log.read_text()
    assert "pass\n" in log.read_text().split(" | ")[0]


def test_an_input_after_a_space_is_not_sent(log: Path) -> None:
    run_repl(make_session(log), f" echo secret{ENTER}echo kept{ENTER}{CTRL_D}")
    assert lines(log, 2)[0].startswith("history start --hook -- echo kept |")
    assert "secret" not in log.read_text()


def test_a_failing_start_gives_no_end_and_no_message(
    log: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    Path(f"{log}.fail").write_text("")
    run_repl(make_session(log), f"echo hi{ENTER}{CTRL_D}")
    time.sleep(0.3)
    assert [line.split(" ")[:2] for line in lines(log, 1)] == [["history", "start"]]
    assert "atuin" not in capfd.readouterr().err


def test_the_session_id_is_set_and_ATUIN_SESSION_is_in_the_hooks_env(
    log: Path,
) -> None:
    session = make_session(log, SHLVL="1")
    run_repl(session, f"echo hi{ENTER}{CTRL_D}")
    session_id = session.backend.env["ATUIN_SESSION"]
    assert re.fullmatch(r"[0-9a-f]{32}", str(session_id))
    assert session.backend.env["ATUIN_SHLVL"] == "1"
    assert lines(log, 1)[0].endswith(f"| {session_id} xonsh None")


def test_an_inherited_session_is_kept_with_a_matching_shlvl(log: Path) -> None:
    kept = make_session(log, SHLVL="2", ATUIN_SESSION="abc", ATUIN_SHLVL="2")
    run_repl(kept, f"{CTRL_D}")
    assert kept.backend.env["ATUIN_SESSION"] == "abc"
    replaced = make_session(log, SHLVL="3", ATUIN_SESSION="abc", ATUIN_SHLVL="2")
    run_repl(replaced, f"{CTRL_D}")
    assert replaced.backend.env["ATUIN_SESSION"] != "abc"
    assert replaced.backend.env["ATUIN_SHLVL"] == "3"


def test_installing_twice_adds_the_hooks_once(log: Path) -> None:
    from xoxo.shell import atuin

    session = make_session(log)
    atuin.install(session)
    atuin.install(session)
    assert len(config.before_command) == len(config.after_command) == 1


def test_atuin_off_calls_nothing_and_imports_nothing(log: Path) -> None:
    config.atuin = False
    session = make_session(log)
    run_repl(session, f"echo hi{ENTER}{CTRL_D}")
    assert not log.exists()
    code = (
        "import sys; from xoxo.config import config; from xoxo.shell import repl; "
        "assert 'xoxo.shell.atuin' not in sys.modules"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


def test_atuin_missing_says_so_once(
    capfd: pytest.CaptureFixture[str], log: Path
) -> None:
    session = make_session(log)
    session.backend.env["PATH"] = str(log.parent)  # no atuin in it
    run_repl(session, f"echo hi{ENTER}{CTRL_D}")
    assert capfd.readouterr().err == "xoxo: atuin: not found on $PATH\n"
    assert config.before_command == []


def search_repl(log: Path, choice: str, typed: str) -> tuple[Repl, str]:
    Path(f"{log}.search").write_text(choice)
    session = make_session(log)
    ran: list[str] = []
    pipe: Any
    with create_pipe_input() as pipe:
        shell = Repl(session, input=pipe, output=DummyOutput())

        def feed() -> None:
            for part in typed.split("|"):
                time.sleep(0.6)
                pipe.send_text(part)

        threading.Thread(target=feed, daemon=True).start()
        shell.run()
    return shell, "".join(ran)


def ran_inputs(log: Path) -> list[str]:
    return [
        line.split(" -- ", 1)[1].split(" | ")[0]
        for line in log.read_text().splitlines()
        if line.startswith("history start")
    ]


def test_ctrl_r_plain_choice_fills_the_buffer(log: Path) -> None:
    search_repl(log, "echo chosen\n", f"ab|{CTRL_R}|{ENTER}|{CTRL_D}")
    assert ran_inputs(log) == ["echo chosen"]
    assert "search --interactive | " in log.read_text()
    assert log.read_text().count(" ab\n") == 1  # the query is the typed text


def test_ctrl_r_accept_runs_the_choice(log: Path) -> None:
    search_repl(log, "__atuin_accept__:echo run\n", f"{CTRL_R}|{CTRL_D}")
    assert ran_inputs(log) == ["echo run"]


def test_ctrl_r_empty_leaves_the_typed_text(log: Path) -> None:
    search_repl(log, "", f"echo typed|{CTRL_R}|{ENTER}|{CTRL_D}")
    assert ran_inputs(log) == ["echo typed"]


@pytest.mark.parametrize(
    "version",
    [
        (3, 13),
        pytest.param(
            (3, 14),
            marks=pytest.mark.skipif(
                sys.version_info < (3, 14), reason="no uuid.uuid7"
            ),
        ),
    ],
)
def test_session_ids_are_uuid7(
    version: tuple[int, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    """3.13 has no ``uuid.uuid7``: the fallback gives the same layout."""
    monkeypatch.setattr(sys, "version_info", version)
    before = time.time_ns() // 1_000_000
    value = uuid.UUID(uuid7_hex())
    assert (value.version, value.variant) == (7, uuid.RFC_4122)
    assert before <= value.int >> 80 <= time.time_ns() // 1_000_000
