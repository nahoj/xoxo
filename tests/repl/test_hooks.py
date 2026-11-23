"""``config.before_command`` and ``config.after_command`` (A§12.2)."""

from typing import Any

import pytest
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from tests.fakes import FakeBackend
from xoxo.config import config
from xoxo.repl.hooks import CommandHooks
from xoxo.repl.loop import Repl
from xoxo.runtime import Session
from xoxo.runtime.types import Result

ENTER, CTRL_C, CTRL_D = "\r", "\x03", "\x04"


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
        ("! (a)", (), 1),  # a syntax error: before ran, after has 1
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
    from xoxo.interpreter.execute import run_source
    from xoxo.syntax import SourceFile

    events: list[tuple[Any, ...]] = []
    record(events)
    session = make_session()
    run_source(session, SourceFile("f.xo", "echo hi"), interactive=False)
    assert events == []


# xonsh's events (A§12.2): fired through the backend, by the interactive REPL only.


def fired(backend: FakeBackend, name: str) -> list[dict[str, Any]]:
    return [kwargs for n, kwargs in backend.fired if n == name]


def test_xonsh_events_get_the_source_with_its_newline_and_the_status() -> None:
    backend = FakeBackend(((1,),))
    run_repl(make_session(backend), f"false{ENTER}{CTRL_D}")
    (pre,) = fired(backend, "on_precommand")
    (post,) = fired(backend, "on_postcommand")
    assert pre == {"cmd": "false\n"}
    assert (post["cmd"], post["rtn"], post["out"]) == ("false\n", 1, None)
    t0, t1 = post["ts"]
    assert 0 < t0 <= t1


def test_a_p_statement_gives_status_0_to_on_postcommand() -> None:
    """T21.11: `false` then `x = 1`: the second line reports success."""
    backend = FakeBackend(((1,),))
    run_repl(make_session(backend), f"false{ENTER}x = 1{ENTER}{CTRL_D}")
    assert [post["rtn"] for post in fired(backend, "on_postcommand")] == [1, 0]


def test_the_events_run_inside_the_config_hooks() -> None:
    backend = FakeBackend()
    seen: list[str] = []
    config.before_command.append(
        lambda text: seen.append(f"before {len(backend.fired)}")
    )
    config.after_command.append(
        lambda text, status, seconds: seen.append(f"after {len(backend.fired)}")
    )
    run_repl(make_session(backend), f"echo hi{ENTER}{CTRL_D}")
    # before_command, then on_precommand; on_postcommand, then after_command
    assert seen == ["before 1", "after 3"]  # 3: on_ptk_create, precommand, postcommand


def test_an_input_that_starts_with_a_blank_is_fired_as_typed() -> None:
    backend = FakeBackend()
    run_repl(make_session(backend), f"  echo hi{ENTER}{CTRL_D}")
    assert fired(backend, "on_precommand") == [{"cmd": "  echo hi\n"}]


def test_a_blank_input_fires_no_command_event() -> None:
    backend = FakeBackend()
    run_repl(make_session(backend), f"{ENTER}  {ENTER}{CTRL_D}")
    assert fired(backend, "on_precommand") == fired(backend, "on_postcommand") == []


def test_on_ptk_create_is_fired_once_with_xonshs_names() -> None:
    backend = FakeBackend()
    run_repl(make_session(backend), f"echo a{ENTER}echo b{ENTER}{CTRL_D}")
    (created,) = fired(backend, "on_ptk_create")
    assert sorted(created) == ["bindings", "completer", "history", "prompter"]


def test_scripts_and_the_rc_file_fire_no_event() -> None:
    from xoxo.interpreter.execute import run_source
    from xoxo.syntax import SourceFile

    backend = FakeBackend()
    run_source(make_session(backend), SourceFile("f.xo", "echo hi"), interactive=False)
    assert backend.fired == []


def test_ctrl_c_in_a_config_hook_stops_the_event_of_that_call() -> None:
    backend = FakeBackend()

    def interrupted(text: str) -> None:
        raise KeyboardInterrupt

    config.before_command.append(interrupted)
    CommandHooks(make_session(backend)).before("a")
    assert backend.fired == []


@pytest.mark.e2e
def test_a_binding_added_by_an_on_ptk_create_handler_works(
    xonsh_session: Any,
) -> None:
    """The handler adds to ``bindings`` after the REPL merged it: it still applies, and
    runs as a real xonsh handler would (the way atuin's script binds ^R)."""
    from prompt_toolkit.keys import Keys
    from xonsh.built_ins import XSH

    event = XSH.builtins.events.on_ptk_create
    pressed: list[str] = []

    def handler(bindings: Any, **kw: Any) -> None:
        @bindings.add(Keys.ControlX)
        def _(e: Any) -> None:
            pressed.append(e.current_buffer.text)

    event(handler)
    try:
        session = Session(xonsh_session, {"__name__": "__main__"})
        session.namespace["__xoxo__"] = session.ops
        run_repl(session, f"ab\x18{CTRL_C}{CTRL_D}")
    finally:
        event.discard(handler)
    assert pressed == ["ab"]


@pytest.mark.e2e
def test_a_handler_binding_comes_after_xoxos_own(xonsh_session: Any) -> None:
    """The handler binds Tab, which xoxo binds itself: the handler's wins (xoxo's Tab
    handler would have completed or asked), and the buffer is untouched."""
    from prompt_toolkit.keys import Keys
    from xonsh.built_ins import XSH

    event = XSH.builtins.events.on_ptk_create
    pressed: list[str] = []
    texts: list[str] = []

    def handler(bindings: Any, **kw: Any) -> None:
        @bindings.add(Keys.ControlI)
        def _(e: Any) -> None:
            pressed.append("event")

        @bindings.add(Keys.ControlX)
        def _x(e: Any) -> None:
            texts.append(e.current_buffer.text)

    event(handler)
    try:
        session = Session(xonsh_session, {"__name__": "__main__"})
        session.namespace["__xoxo__"] = session.ops
        run_repl(session, f"ab\t\x18{CTRL_C}{CTRL_D}")
    finally:
        event.discard(handler)
    assert pressed == ["event"]
    assert texts == ["ab"]


@pytest.mark.e2e
def test_the_users_key_bindings_come_after_a_handlers(
    xonsh_session: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.keys import Keys
    from xonsh.built_ins import XSH

    pressed: list[str] = []
    user = KeyBindings()

    @user.add(Keys.ControlX)
    def _(e: Any) -> None:
        pressed.append("user")

    monkeypatch.setattr(config, "prompt_toolkit", {"key_bindings": user})
    event = XSH.builtins.events.on_ptk_create

    def handler(bindings: Any, **kw: Any) -> None:
        @bindings.add(Keys.ControlX)
        def _(e: Any) -> None:
            pressed.append("event")

    event(handler)
    try:
        session = Session(xonsh_session, {"__name__": "__main__"})
        session.namespace["__xoxo__"] = session.ops
        run_repl(session, f"\x18{CTRL_C}{CTRL_D}")
    finally:
        event.discard(handler)
    assert pressed == ["user"]


@pytest.mark.e2e
def test_a_failing_handler_is_xonshs_warning_and_the_input_runs(
    xonsh_session: Any, capfd: pytest.CaptureFixture[str]
) -> None:
    from xonsh.built_ins import XSH

    event = XSH.builtins.events.on_precommand

    def handler(cmd: str, **kw: Any) -> None:
        raise ValueError("boom")

    event(handler)
    try:
        session = Session(xonsh_session, {"__name__": "__main__"})
        session.namespace["__xoxo__"] = session.ops
        run_repl(session, f"echo ran{ENTER}{CTRL_D}")
    finally:
        event.discard(handler)
    done = capfd.readouterr()
    assert done.out == "ran\n"
    assert "boom" in done.err


def test_the_prompt_syncs_pwd_after_a_bare_chdir(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`Repl.run` calls `sync_pwd` before each prompt (T21.10)."""
    monkeypatch.chdir(tmp_path)
    backend = FakeBackend()
    backend.env["PWD"] = str(tmp_path)
    sub = tmp_path / "sub"
    sub.mkdir()
    run_repl(make_session(backend), f"import os; os.chdir({str(sub)!r}){ENTER}{CTRL_D}")
    assert backend.env["PWD"] == str(sub)
