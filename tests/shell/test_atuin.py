"""atuin's own ``atuin init xonsh`` script in the REPL (A§12.2), with a fake ``atuin``.

The script (``tests/data/atuin_init_xonsh.xsh``, atuin 18.24.8) is run as the rc lines
of ``docs/interactive.md`` do: ``XSH.builtins.execx``. It needs the REPL to fire
xonsh's ``on_precommand``, ``on_postcommand`` and ``on_ptk_create``."""

import re
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput
from xonsh.built_ins import XSH

from xoxo.runtime import Session
from xoxo.runtime.xonsh_backend import XonshBackend
from xoxo.shell.repl import Repl

pytestmark = [
    pytest.mark.e2e,
    # the script's `Popen`s are not waited for, as atuin's script is written
    pytest.mark.filterwarnings("ignore::ResourceWarning"),
]

ENTER, CTRL_D, CTRL_R, UP = "\r", "\x04", "\x12", "\x1b[A"
SCRIPT = Path(__file__).parent.parent / "data" / "atuin_init_xonsh.xsh"
ENV_NAMES = (
    "SHLVL",
    "ATUIN_SESSION",
    "ATUIN_SHLVL",
    "ATUIN_HISTORY_ID",
    "FAKE_LOG",
    "PATH",
)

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
elif args[0] == "uuid":
    print("0123456789abcdef0123456789abcdef")
elif args[0] == "search":
    try:
        sys.stderr.write(open(log + ".search").read())
    except OSError:
        pass
"""


@pytest.fixture
def log(tmp_path: Path, xonsh_session: XonshBackend) -> Iterator[Path]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "atuin"
    fake.write_text(FAKE)
    fake.chmod(0o755)
    env = XSH.env
    saved = {name: env.get(name) for name in ENV_NAMES}
    registered = {
        name: set(getattr(XSH.builtins.events, name))
        for name in ("on_precommand", "on_postcommand", "on_ptk_create")
    }
    env["PATH"] = [str(bin_dir), *saved["PATH"]]
    env["FAKE_LOG"] = str(tmp_path / "log")
    env.pop("ATUIN_SESSION", None)
    env.pop("ATUIN_SHLVL", None)
    yield tmp_path / "log"
    for name, before in registered.items():
        event = getattr(XSH.builtins.events, name)
        for handler in set(event) - before:
            event.discard(handler)
    for name, value in saved.items():
        if value is None:
            env.pop(name, None)
        else:
            env[name] = value


def load_atuin() -> None:
    XSH.builtins.execx(SCRIPT.read_text())


def make_session(xonsh_session: XonshBackend) -> Session:
    session = Session(xonsh_session, {"__name__": "__main__"})
    session.namespace["__xoxo__"] = session.ops
    return session


def run_repl(session: Session, typed: str) -> int:
    load_atuin()
    pipe: Any
    with create_pipe_input() as pipe:
        pipe.send_text(typed)
        return Repl(session, input=pipe, output=DummyOutput()).run()


def history_lines(log: Path, count: int) -> list[str]:
    """The ``history`` calls in the log once there are ``count`` (``history end`` runs
    in the background); the script's ``uuid`` and ``__internal`` calls are left out."""
    deadline = time.monotonic() + 5
    while True:
        got = (
            [x for x in log.read_text().splitlines() if x.startswith("history")]
            if log.exists()
            else []
        )
        if len(got) >= count or time.monotonic() > deadline:
            return got
        time.sleep(0.02)


@pytest.mark.parametrize("end_sleep", ["0", "0.2"], ids=["prompt", "slow-end"])
def test_each_input_is_started_and_ended_with_its_status(
    log: Path, xonsh_session: XonshBackend, end_sleep: str
) -> None:
    # `history end` runs in the background, so its line may come after the next
    # input's `history start`: the starts are in order, each end is found by its id.
    XSH.env["FAKE_END_SLEEP"] = end_sleep
    run_repl(make_session(xonsh_session), f"echo hi{ENTER}false{ENTER}{CTRL_D}")
    got = [re.sub(r" \| .*", "", line) for line in history_lines(log, 4)]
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


def test_a_multiline_input_is_one_argument(
    log: Path, xonsh_session: XonshBackend
) -> None:
    run_repl(
        make_session(xonsh_session), f"if True:{ENTER}    pass{ENTER}{ENTER}{CTRL_D}"
    )
    history_lines(log, 2)
    entry = log.read_text().split("history start --hook -- ")[1].split(" | ")[0]
    assert entry.startswith("if True:\n") and "pass" in entry  # one argument


def test_an_input_after_a_space_is_fired_as_typed(
    log: Path, xonsh_session: XonshBackend
) -> None:
    # xonsh fires `on_precommand` for it too: atuin's own `history start` skips it.
    run_repl(make_session(xonsh_session), f" echo secret{ENTER}{CTRL_D}")
    assert history_lines(log, 1)[0].startswith("history start --hook --  echo secret |")


def test_a_failing_start_says_nothing(
    log: Path, xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    Path(f"{log}.fail").write_text("")
    run_repl(make_session(xonsh_session), f"echo hi{ENTER}{CTRL_D}")
    time.sleep(0.3)
    assert "atuin" not in capfd.readouterr().err


def test_the_session_id_is_set_and_seen_by_atuin(
    log: Path, xonsh_session: XonshBackend
) -> None:
    XSH.env["SHLVL"] = "1"
    run_repl(make_session(xonsh_session), f"echo hi{ENTER}{CTRL_D}")
    assert XSH.env["ATUIN_SESSION"] == "0123456789abcdef0123456789abcdef"
    assert str(XSH.env["ATUIN_SHLVL"]) == "1"
    assert history_lines(log, 2)[0].endswith(
        "| 0123456789abcdef0123456789abcdef xonsh None"
    )


def test_a_session_is_kept_while_shlvl_is_the_one_it_was_made_for(
    log: Path, xonsh_session: XonshBackend
) -> None:
    # atuin's rule compares `$ATUIN_SHLVL` with `$SHLVL`: in xonsh, a typed `$SHLVL` (an
    # int) equals the `$ATUIN_SHLVL` the script itself set, not one inherited as text.
    XSH.env["SHLVL"] = 2
    load_atuin()
    XSH.env["ATUIN_SESSION"] = "abc"
    load_atuin()
    assert XSH.env["ATUIN_SESSION"] == "abc"
    XSH.env["SHLVL"] = 3
    load_atuin()
    assert XSH.env["ATUIN_SESSION"] != "abc"
    assert str(XSH.env["ATUIN_SHLVL"]) == "3"


def search_repl(
    log: Path, xonsh_session: XonshBackend, choice: str, typed: str
) -> None:
    Path(f"{log}.search").write_text(choice)
    load_atuin()
    pipe: Any
    with create_pipe_input() as pipe:
        shell = Repl(make_session(xonsh_session), input=pipe, output=DummyOutput())

        def feed() -> None:
            for part in typed.split("|"):
                time.sleep(0.6)
                pipe.send_text(part)

        threading.Thread(target=feed, daemon=True).start()
        shell.run()


def ran_inputs(log: Path) -> list[str]:
    return [
        line.split(" -- ", 1)[1].split(" | ")[0]
        for line in log.read_text().splitlines()
        if line.startswith("history start")
    ]


def test_ctrl_r_plain_choice_fills_the_buffer(
    log: Path, xonsh_session: XonshBackend
) -> None:
    search_repl(log, xonsh_session, "echo chosen\n", f"ab|{CTRL_R}|{ENTER}|{CTRL_D}")
    assert ran_inputs(log) == ["echo chosen"]
    assert "search --interactive | " in log.read_text()
    assert log.read_text().count(" ab\n") == 1  # the query is the typed text


def test_ctrl_r_accept_runs_the_choice(log: Path, xonsh_session: XonshBackend) -> None:
    search_repl(log, xonsh_session, "__atuin_accept__:echo run\n", f"{CTRL_R}|{CTRL_D}")
    assert ran_inputs(log) == ["echo run"]


def test_ctrl_r_empty_leaves_the_typed_text(
    log: Path, xonsh_session: XonshBackend
) -> None:
    search_repl(log, xonsh_session, "", f"echo typed|{CTRL_R}|{ENTER}|{CTRL_D}")
    assert ran_inputs(log) == ["echo typed"]


def test_an_accepted_incomplete_choice_is_run_and_its_error_shows(
    log: Path, xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    # `validate_and_handle`, not `handle_enter`: the input runs instead of continuing.
    search_repl(log, xonsh_session, "__atuin_accept__:if x:\n", f"{CTRL_R}|{CTRL_D}")
    assert ran_inputs(log) == ["if x:"]
    err = capfd.readouterr().err
    assert "expected an indented block after 'if' statement" in err
    assert "Exception raised in event handler" not in err


def test_up_is_not_atuins(log: Path, xonsh_session: XonshBackend) -> None:
    search_repl(
        log, xonsh_session, "echo no\n", f"echo a|{ENTER}|{UP}|{ENTER}|{CTRL_D}"
    )
    assert "search --interactive" not in log.read_text()
