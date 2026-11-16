"""Repl logic over a fake backend: what happens when a command is interrupted."""

from collections.abc import Sequence
from typing import Any

import pytest
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from tests.fakes import FakeBackend, FakeProc
from xoxo.runtime import Session
from xoxo.runtime.types import Command
from xoxo.shell.repl import Repl


class InterruptedOnce(FakeBackend):
    """Raises KeyboardInterrupt from the first pipeline it starts."""

    def start(self, commands: Sequence[Command], *, background: bool) -> FakeProc:
        if not self.started:
            self.started.append(tuple(commands))
            raise KeyboardInterrupt
        return super().start(commands, background=background)


def test_ctrl_c_during_a_command_sets_130_and_continues(
    capfd: pytest.CaptureFixture[str],
) -> None:
    backend = InterruptedOnce()
    session = Session(backend, {})
    session.namespace["__xoxo__"] = session.ops
    pipe: Any
    with create_pipe_input() as pipe:
        pipe.send_text("sleep 30\rtrue\r\x04")
        status = Repl(session, input=pipe, output=DummyOutput()).run()
    assert [c[0].argv for c in backend.started] == [("sleep", "30"), ("true",)]
    assert status == 0  # ^D returns the status of the last command, `true`
    assert capfd.readouterr().out == "^C\n"


def test_status_130_is_visible_until_the_next_command() -> None:
    backend = InterruptedOnce()
    session = Session(backend, {})
    session.namespace["__xoxo__"] = session.ops
    pipe: Any
    with create_pipe_input() as pipe:
        pipe.send_text("sleep 30\r\x04")
        status = Repl(session, input=pipe, output=DummyOutput()).run()
    assert status == 130
