"""The REPL driven by prompt_toolkit's pipe input, with a real xonsh session."""

from collections.abc import Iterator
from typing import Any

import pytest
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from xoxo.runtime import Session
from xoxo.runtime.xonsh_backend import XonshBackend
from xoxo.shell.repl import Repl

pytestmark = pytest.mark.e2e

ENTER, CTRL_C, CTRL_D = "\r", "\x03", "\x04"


@pytest.fixture
def session(xonsh_session: XonshBackend) -> Session:
    namespace: dict[str, Any] = {"__name__": "__main__"}
    session = Session(xonsh_session, namespace)
    namespace["__xoxo__"] = session.ops
    return session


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
    pipe.send_text(f"echo 'x'{ENTER}echo ok{ENTER}{CTRL_D}")
    shell.run()
    captured = capfd.readouterr()
    assert captured.out == "ok\n"
    assert "not implemented yet" in captured.err
