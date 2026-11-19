"""``config.before_command`` and ``config.after_command`` (A§12.2)."""

from typing import Any

import pytest
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from tests.fakes import FakeBackend
from xoxo.config import config
from xoxo.runtime import Session
from xoxo.runtime.types import Result
from xoxo.shell.hooks import CommandHooks
from xoxo.shell.repl import Repl

ENTER, CTRL_D = "\r", "\x04"


@pytest.fixture(autouse=True)
def no_hooks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "before_command", [])
    monkeypatch.setattr(config, "after_command", [])


def make_session(backend: FakeBackend | None = None) -> Session:
    session = Session(backend or FakeBackend(), {})
    session.namespace["__xoxo__"] = session.ops
    return session


def run_repl(session: Session, typed: str) -> int:
    pipe: Any
    with create_pipe_input() as pipe:
        pipe.send_text(typed)
        return Repl(session, input=pipe, output=DummyOutput()).run()


def record(events: list[tuple[Any, ...]]) -> None:
    config.before_command.append(lambda text: events.append(("before", text)))
    config.after_command.append(
        lambda text, status, seconds: events.append(("after", text, status, seconds))
    )


@pytest.mark.parametrize(
    ("text", "statuses", "expected"),
    [
        ("echo hi", (), 0),
        ("false", ((1,),), 1),
        ("echo {a,b}", (), 1),  # a syntax error: before ran, after has 1
    ],
)
def test_order_and_arguments(
    text: str, statuses: tuple[tuple[int, ...], ...], expected: int
) -> None:
    events: list[tuple[Any, ...]] = []
    record(events)
    run_repl(make_session(FakeBackend(statuses)), f"{text}{ENTER}{CTRL_D}")
    assert [e[:2] for e in events] == [("before", text), ("after", text)]
    assert events[1][2] == expected
    assert events[1][3] >= 0


def test_the_seconds_cover_the_input(monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[tuple[Any, ...]] = []
    record(events)
    session = make_session()
    run_repl(session, f"import time; time.sleep(0.2){ENTER}{CTRL_D}")
    assert events[1][3] >= 0.2


def test_a_blank_input_calls_nothing() -> None:
    events: list[tuple[Any, ...]] = []
    record(events)
    run_repl(make_session(), f"{ENTER}  {ENTER}{CTRL_D}")
    assert events == []


def test_status_is_kept_across_hooks() -> None:
    session = make_session()
    seen: list[int] = []

    def hook(text: str) -> None:
        session.last_result = Result(7, (7,))

    config.before_command.append(hook)
    config.after_command.append(
        lambda t, s, d: setattr(session, "last_result", Result(9))
    )
    config.after_command.append(
        lambda t, s, d: seen.append(session.last_result.returncode)
    )
    run_repl(session, f"false{ENTER}{CTRL_D}")
    assert (
        session.last_result.returncode == 0
    )  # the fake's `false` ran: no scripted status
    assert seen == [0]


def test_a_failing_hook_is_one_line_until_it_succeeds(
    capfd: pytest.CaptureFixture[str],
) -> None:
    session = make_session()
    hooks = CommandHooks(session)
    fail = [True]

    def hook(text: str) -> None:
        if fail[0]:
            raise ValueError("boom")

    config.before_command.append(hook)
    hooks.before("a")
    hooks.before("b")
    assert capfd.readouterr().err == "xoxo: before_command: ValueError: boom\n"
    fail[0] = False
    hooks.before("c")
    fail[0] = True
    hooks.before("d")
    assert capfd.readouterr().err == "xoxo: before_command: ValueError: boom\n"


def test_the_next_hook_runs_after_one_that_raises(
    capfd: pytest.CaptureFixture[str],
) -> None:
    ran: list[str] = []

    def bad(text: str) -> None:
        raise RuntimeError("x")

    config.before_command[:] = [bad, ran.append]
    CommandHooks(make_session()).before("a")
    assert ran == ["a"]
    assert "RuntimeError: x" in capfd.readouterr().err


def test_ctrl_c_in_a_hook_stops_the_others_silently(
    capfd: pytest.CaptureFixture[str],
) -> None:
    ran: list[str] = []

    def interrupted(text: str) -> None:
        raise KeyboardInterrupt

    config.before_command[:] = [interrupted, ran.append]
    CommandHooks(make_session()).before("a")
    assert ran == []
    assert capfd.readouterr().err == ""


def test_a_hook_added_at_the_prompt_counts_from_the_next_input() -> None:
    session = make_session()
    events: list[tuple[Any, ...]] = []
    record(events)
    config.before_command.insert(
        0,
        lambda text: config.before_command.append(lambda t: events.append(("late", t))),
    )
    run_repl(session, f"echo a{ENTER}echo b{ENTER}{CTRL_D}")
    assert [e for e in events if e[0] == "late"] == [("late", "echo b")]


def test_scripts_and_the_rc_file_call_no_hook(tmp_path: Any) -> None:
    from xoxo.shell.execute import run_source
    from xoxo.syntax import SourceFile

    events: list[tuple[Any, ...]] = []
    record(events)
    session = make_session()
    run_source(session, SourceFile("f.xo", "echo hi"), interactive=False)
    assert events == []
