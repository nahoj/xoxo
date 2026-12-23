"""Repl logic over a fake backend: what happens when a command is interrupted."""

from collections.abc import Iterator, Sequence
from dataclasses import replace
from typing import Any

import pytest
from prompt_toolkit.formatted_text import to_formatted_text
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from tests.fakes import FakeBackend, FakeProc
from xoxo.config import config
from xoxo.repl.loop import Repl
from xoxo.repl.prompt import continuation
from xoxo.runtime import Session
from xoxo.runtime.types import Command


class InterruptedOnce(FakeBackend):
    """Raises KeyboardInterrupt from the first pipeline it starts."""

    def start(
        self, commands: Sequence[Command], *, background: bool, line: str = ""
    ) -> FakeProc:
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


def test_ctrl_d_with_stopped_jobs_warns_once_and_the_second_leaves(
    capfd: pytest.CaptureFixture[str],
) -> None:
    backend = FakeBackend()
    backend.stopped = 1
    session = Session(backend, {})
    session.namespace["__xoxo__"] = session.ops
    pipe: Any
    with create_pipe_input() as pipe:
        pipe.send_text("\x04")
        pipe.send_text("\x04")
        status = Repl(session, input=pipe, output=DummyOutput()).run()
    assert status == 0
    assert capfd.readouterr().err == "There are stopped jobs.\n"


def test_a_command_between_two_ctrl_d_rearms_the_warning(
    capfd: pytest.CaptureFixture[str],
) -> None:
    backend = FakeBackend()
    backend.stopped = 1
    session = Session(backend, {})
    session.namespace["__xoxo__"] = session.ops
    pipe: Any
    with create_pipe_input() as pipe:
        pipe.send_text("\x04true\r\x04\x04")
        Repl(session, input=pipe, output=DummyOutput()).run()
    assert capfd.readouterr().err == "There are stopped jobs.\n" * 2


def test_job_notices_are_printed_before_the_next_prompt(
    capfd: pytest.CaptureFixture[str],
) -> None:
    backend = FakeBackend([(0,), (0,)])
    session = Session(backend, {})
    session.namespace["__xoxo__"] = session.ops
    session.interactive = True
    pipe: Any
    with create_pipe_input() as pipe:
        pipe.send_text("sleep 1 &\rtrue\r\x04")
        Repl(session, input=pipe, output=DummyOutput()).run()
    assert capfd.readouterr().err == (
        "[1] 1000\n[1]+  Done                    sleep 1\n"
    )


@pytest.fixture
def restore_config() -> Iterator[None]:
    """``config`` is shared state."""
    saved = replace(config)
    yield
    for name, value in vars(saved).items():
        setattr(config, name, value)


def test_prompt_continuation_is_xoxos_and_config_replaces_it(
    restore_config: None,
) -> None:
    session = Session(FakeBackend(), {})
    session.namespace["__xoxo__"] = session.ops
    pipe: Any
    with create_pipe_input() as pipe:
        repl = Repl(session, input=pipe, output=DummyOutput())
        assert repl.prompt.prompt_continuation is continuation
        config.prompt_toolkit = {"prompt_continuation": "> "}
        repl = Repl(session, input=pipe, output=DummyOutput())
        assert repl.prompt.prompt_continuation == "> "


def rprompt_during_a_prompt() -> object:
    """What the session's ``rprompt`` is once a prompt is up (``pre_run``)."""
    session = Session(FakeBackend(), {})
    session.namespace["__xoxo__"] = session.ops
    pipe: Any
    with create_pipe_input() as pipe:
        pipe.send_text("\x04")
        repl = Repl(session, input=pipe, output=DummyOutput())
        seen: list[object] = []
        repl._warm_up = lambda: seen.append(repl.prompt.rprompt)  # type: ignore[method-assign]
        repl.run()
    return seen[0]


def test_right_prompt_is_the_sessions_rprompt(restore_config: None) -> None:
    config.right_prompt = "R"
    rprompt = rprompt_during_a_prompt()
    assert "".join(t for _, t, *_ in to_formatted_text(rprompt)) == "R"


def test_without_right_prompt_the_ptk_option_stands(restore_config: None) -> None:
    config.right_prompt = ""
    config.prompt_toolkit = {"rprompt": "U"}
    assert rprompt_during_a_prompt() == "U"


def test_the_prompt_marks_follow_the_buffer(capfd: pytest.CaptureFixture[str]) -> None:
    """The hook runs while the buffer still holds the input just accepted."""
    session = Session(FakeBackend(), {})
    session.namespace["__xoxo__"] = session.ops
    seen: list[str] = []
    pipe: Any
    with create_pipe_input() as pipe:
        pipe.send_text("@ x = 1\r\x04")
        repl = Repl(session, input=pipe, output=DummyOutput())

        def look(text: str) -> None:
            parts = to_formatted_text(repl.prompt.message)
            seen.append("".join(part[1] for part in parts))

        config.before_command.append(look)
        try:
            repl.run()
        finally:
            config.before_command.remove(look)
    assert seen == ["xoxo@@ "]
