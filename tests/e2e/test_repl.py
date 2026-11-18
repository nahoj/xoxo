"""The REPL driven by prompt_toolkit's pipe input, with a real xonsh session."""

import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from xoxo.runtime import Session
from xoxo.runtime.xonsh_backend import XonshBackend
from xoxo.shell import repl as repl_module
from xoxo.shell.repl import Repl
from xoxo.syntax import SourceFile

pytestmark = pytest.mark.e2e

ENTER, CTRL_C, CTRL_D = "\r", "\x03", "\x04"


@pytest.fixture
def session(xonsh_session: XonshBackend) -> Iterator[Session]:
    namespace: dict[str, Any] = {"__name__": "__main__"}
    session = Session(xonsh_session, namespace)
    namespace["__xoxo__"] = session.ops
    yield session
    session.close()


@pytest.fixture
def repl(session: Session) -> Iterator[tuple[Repl, Any]]:
    with create_pipe_input() as pipe:
        yield Repl(session, input=pipe, output=DummyOutput()), pipe


def test_two_inputs_run_in_order(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo one{ENTER}echo two | tr a-z A-Z{ENTER}{CTRL_D}")
    assert shell.run() == 0
    assert capfd.readouterr().out == "one\nTWO\n"


def test_sources_are_named_by_input_number(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"true{ENTER}{ENTER}  {ENTER}true{ENTER}{CTRL_D}")
    shell.run()
    assert shell.count == 2  # blank lines are not inputs


def test_status_after_eof_is_the_last_status(repl: tuple[Repl, Any]) -> None:
    shell, pipe = repl
    pipe.send_text(f"false{ENTER}{CTRL_D}")
    assert shell.run() == 1


def test_exit_ends_the_loop_with_its_status(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo before{ENTER}exit 3{ENTER}echo after{ENTER}")
    assert shell.run() == 3
    assert capfd.readouterr().out == "before\n"


def test_ctrl_c_at_the_prompt_clears_the_line(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo discarded{CTRL_C}echo kept{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "kept\n"


def test_syntax_error_does_not_end_the_loop(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo {{a,b}}{ENTER}echo ok{ENTER}{CTRL_D}")
    shell.run()
    captured = capfd.readouterr()
    assert captured.out == "ok\n"
    assert "not implemented yet" in captured.err


# --- multiline input (T2.9) ---------------------------------------------------------


@pytest.fixture
def ran(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The texts the REPL ran, in order."""
    texts: list[str] = []
    real = repl_module.run_source

    def record(session: Session, src: SourceFile, *, interactive: bool) -> int:
        texts.append(src.text)
        return real(session, src, interactive=interactive)

    monkeypatch.setattr(repl_module, "run_source", record)
    return texts


def test_a_trailing_pipe_continues_the_input(
    repl: tuple[Repl, Any], ran: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo hello |{ENTER}tr a-z A-Z{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "HELLO\n"
    assert ran == ["echo hello |\ntr a-z A-Z"]


def test_a_trailing_backslash_continues_the_input(
    repl: tuple[Repl, Any], ran: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo a \\{ENTER}b{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "a b\n"
    assert ran == ["echo a \\\nb"]


def test_an_open_substitution_continues_the_input(
    repl: tuple[Repl, Any], ran: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo $(echo a{ENTER}echo b){ENTER}{CTRL_D}")
    shell.run()
    assert ran == ["echo $(echo a\necho b)"]
    assert capfd.readouterr().out == "a\nb\n"


def test_a_block_waits_for_the_empty_line(
    repl: tuple[Repl, Any], ran: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"if x:{ENTER}y(){ENTER}{ENTER}echo after{ENTER}{CTRL_D}")
    shell.run()
    captured = capfd.readouterr()
    assert ran == ["if x:\n    y()\n    ", "echo after"]  # indented by the shell
    assert captured.out == "after\n"
    assert "NameError: name 'x' is not defined" in captured.err


def test_a_one_line_compound_statement_runs_at_once(
    repl: tuple[Repl, Any], ran: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"if x: y(){ENTER}echo next{ENTER}{CTRL_D}")
    shell.run()
    assert ran == ["if x: y()", "echo next"]
    assert capfd.readouterr().out == "next\n"


def test_alt_enter_inserts_a_newline_in_a_whole_input(
    repl: tuple[Repl, Any], ran: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo a\x1b\recho b{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "a\nb\n"
    assert ran == ["echo a\necho b"]


def test_enter_in_the_middle_of_the_text_inserts_a_newline(
    repl: tuple[Repl, Any], ran: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    left, ctrl_e = "\x1b[D", "\x05"
    pipe.send_text(f"echo ab{left}{ENTER}{ctrl_e}{ENTER}{CTRL_D}")
    shell.run()
    assert ran == ["echo a\nb"]  # the first Enter did not run `echo ab`
    assert capfd.readouterr().out == "a\n"


# --- display (T5.9) ----------------------------------------------------------------


def test_a_python_expression_is_displayed(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"@ 1 + 1{ENTER}@ None{ENTER}@ True and $ true{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "2\n<returncode=0>\n"


def test_an_expression_in_a_block_must_have_an_effect(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"if True:{ENTER}make{ENTER}{ENTER}echo next{ENTER}{CTRL_D}")
    shell.run()
    captured = capfd.readouterr()
    assert captured.out == "next\n"
    assert "an expression statement must be a call" in captured.err
    assert "hint: prefix with `$ ` to run it as a command" in captured.err


def test_tab_completes_a_name_assigned_in_an_earlier_input(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    """M4's Python provider over the live namespace. Completion runs in a thread, so
    the keys after Tab wait for it."""
    shell, pipe = repl

    def type_keys() -> None:
        pipe.send_text(f"@ answer = 42{ENTER}")
        time.sleep(0.5)
        pipe.send_text("@ ans")
        time.sleep(0.1)
        pipe.send_text("\t")
        time.sleep(1.0)
        pipe.send_text(f"{ENTER}")
        time.sleep(0.5)
        pipe.send_text(CTRL_D)

    typist = threading.Thread(target=type_keys, daemon=True)
    typist.start()
    shell.run()
    typist.join(5)
    assert capfd.readouterr().out == "42\n"


# --- M6 (T6.11) ---------------------------------------------------------------------


def test_a_value_pipe_at_the_prompt_shows_its_value(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo hello |> len{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "5\n"


def test_a_failed_command_shows_nothing_and_sets_the_status(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"false{ENTER}@ $?{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "<returncode=1>\n"


def test_a_group_and_a_job_at_the_prompt(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(
        f"(echo a; sh -c 'echo b >&2') &> /dev/null{ENTER}"
        f"j = !(-o echo job){ENTER}@ j.wait().out{ENTER}{CTRL_D}"
    )
    shell.run()
    assert capfd.readouterr().out == "'job\\n'\n"


def test_rc_names_are_usable_at_the_prompt(
    session: Session,
    repl: tuple[Repl, Any],
    capfd: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from xoxo.shell.startup import _run_rc

    (tmp_path / "xoxo").mkdir()
    (tmp_path / "xoxo" / "rc.xo").write_text(
        "greeting = 'hello'\ndef shout(s):\n    return s.upper()\n"
    )
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    _run_rc(session)
    shell, pipe = repl
    pipe.send_text(f"@ print(shout(greeting)){ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "HELLO\n"


def test_a_prompt_that_runs_commands_keeps_the_status(
    session: Session, repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    from dataclasses import replace

    from xoxo.config import config
    from xoxo.shell.execute import run_source

    saved = replace(config)
    shell, pipe = repl
    run_source(
        session,
        SourceFile(
            "<rc>",
            "from xoxo.config import config\nconfig.prompt = lambda: $(echo p) + '> '",
        ),
        interactive=False,
    )
    try:
        pipe.send_text(f"false{ENTER}@ $?{ENTER}{CTRL_D}")
        shell.run()
    finally:
        config.prompt = saved.prompt
    assert capfd.readouterr().out == "<returncode=1>\n"
