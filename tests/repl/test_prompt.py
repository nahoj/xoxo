"""The prompt text: the default, a callable, and what a callable must not break."""

from collections.abc import Iterator
from dataclasses import replace

import pytest
from prompt_toolkit.formatted_text import to_formatted_text

from tests.fakes import FakeBackend
from xoxo.config import config
from xoxo.interpreter.execute import run_source
from xoxo.repl import prompt
from xoxo.runtime import Session
from xoxo.syntax import SourceFile


@pytest.fixture(autouse=True)
def restore_config() -> Iterator[None]:
    """``config`` is shared state."""
    saved = replace(config)
    yield
    for name, value in vars(saved).items():
        setattr(config, name, value)


def make(backend: FakeBackend | None = None) -> Session:
    session = Session(backend or FakeBackend(), {})
    session.namespace["__xoxo__"] = session.ops
    return session


def run(session: Session, text: str) -> None:
    run_source(session, SourceFile("<test>", text), interactive=True)


def shown(session: Session, state: prompt.PromptState | None = None) -> str:
    """The prompt text; ``state`` is kept across calls (a ``Repl`` owns one)."""
    parts = to_formatted_text(
        prompt.prompt_text(session, state or prompt.PromptState())
    )
    return "".join(text for _, text, *_ in parts)


def test_default_prompt_is_xoxo_dollar() -> None:
    assert shown(make()) == "xoxo$ "


def test_string_prompt() -> None:
    config.prompt = "> "
    assert shown(make()) == "> "


def test_callable_ansi_text_is_used() -> None:
    config.prompt = lambda: "\x1b[1mhi\x1b[0m> "
    parts = to_formatted_text(prompt.prompt_text(make(), prompt.PromptState()))
    assert "".join(text for _, text, *_ in parts) == "hi> "
    assert any("bold" in style for style, *_ in parts)


def test_callable_runs_once_per_prompt() -> None:
    calls: list[int] = []
    config.prompt = lambda: calls.append(1) or "p "
    session = make()
    state = prompt.PromptState()
    prompt.prompt_text(session, state)
    prompt.prompt_text(session, state)
    assert len(calls) == 2


def test_callable_commands_do_not_change_status() -> None:
    session = make(FakeBackend([(1,), (0,)], stdout=[b"", b"> "]))
    run(session, "from xoxo.config import config\nconfig.prompt = lambda: $(true)")
    run(session, "false")
    assert shown(session) == "> "  # the callable ran `true`
    assert session.backend.started[-1][0].argv == ("true",)
    assert repr(session.last_result) == "<returncode=1>"
    assert session.backend.env["LAST_RETURN_CODE"] == 1


def raising() -> str:
    raise ValueError("boom")


def test_raising_callable_gives_the_default_prompt_and_one_line(
    capfd: pytest.CaptureFixture[str],
) -> None:
    config.prompt = raising
    session, state = make(), prompt.PromptState()
    assert shown(session, state) == "xoxo$ "
    assert capfd.readouterr().err == "xoxo: prompt: ValueError: boom\n"
    assert shown(session, state) == "xoxo$ "
    assert capfd.readouterr().err == ""  # not repeated


def test_the_line_comes_back_after_a_success(capfd: pytest.CaptureFixture[str]) -> None:
    config.prompt = raising
    session, state = make(), prompt.PromptState()
    shown(session, state)
    config.prompt = lambda: "ok "
    assert shown(session, state) == "ok "
    config.prompt = raising
    shown(session, state)
    assert capfd.readouterr().err.count("xoxo: prompt:") == 2


def test_non_text_result_is_an_error(capfd: pytest.CaptureFixture[str]) -> None:
    config.prompt = lambda: 3  # type: ignore[assignment,return-value]
    assert shown(make()) == "xoxo$ "
    assert "xoxo: prompt: TypeError" in capfd.readouterr().err


def test_interrupt_in_the_callable_gives_the_default_prompt(
    capfd: pytest.CaptureFixture[str],
) -> None:
    def interrupted() -> str:
        raise KeyboardInterrupt

    config.prompt = interrupted
    assert shown(make()) == "xoxo$ "
    assert capfd.readouterr().err == ""


def right_shown(session: Session, state: prompt.PromptState | None = None) -> str:
    parts = to_formatted_text(
        prompt.right_prompt_text(session, state or prompt.PromptState())
    )
    return "".join(text for _, text, *_ in parts)


def test_right_prompt_is_empty_by_default() -> None:
    assert right_shown(make()) == ""


def test_right_prompt_string() -> None:
    config.right_prompt = "R"
    assert right_shown(make()) == "R"


def test_right_prompt_callable_with_ansi() -> None:
    config.right_prompt = lambda: "\x1b[1mR\x1b[0m"
    parts = to_formatted_text(prompt.right_prompt_text(make(), prompt.PromptState()))
    assert "".join(text for _, text, *_ in parts) == "R"
    assert any("bold" in style for style, *_ in parts)


def test_right_prompt_commands_do_not_change_status() -> None:
    session = make(FakeBackend([(1,), (0,)], stdout=[b"", b"R"]))
    run(
        session, "from xoxo.config import config\nconfig.right_prompt = lambda: $(true)"
    )
    run(session, "false")
    assert right_shown(session) == "R"
    assert session.backend.started[-1][0].argv == ("true",)
    assert repr(session.last_result) == "<returncode=1>"


def test_raising_right_prompt_is_reported_once_and_shown_as_nothing(
    capfd: pytest.CaptureFixture[str],
) -> None:
    config.right_prompt = raising
    session, state = make(), prompt.PromptState()
    assert right_shown(session, state) == ""
    assert capfd.readouterr().err == "xoxo: right prompt: ValueError: boom\n"
    assert right_shown(session, state) == ""
    assert capfd.readouterr().err == ""


def test_right_prompt_interrupt_gives_nothing(
    capfd: pytest.CaptureFixture[str],
) -> None:
    def interrupted() -> str:
        raise KeyboardInterrupt

    config.right_prompt = interrupted
    assert right_shown(make()) == ""
    assert capfd.readouterr().err == ""


CONTINUATIONS = [
    (6, 0, 1, ""),  # the first line's wrap
    (6, 0, 3, ""),
    (6, 1, 0, " " * 6),  # a continuation line
    (6, 2, 1, ""),  # its wrap
    (30, 1, 0, " " * 30),
    (0, 1, 0, ""),
]


@pytest.mark.parametrize(
    ("width", "line_number", "wrap_count", "expected"), CONTINUATIONS
)
def test_continuation(
    width: int, line_number: int, wrap_count: int, expected: str
) -> None:
    assert prompt.continuation(width, line_number, wrap_count) == expected
