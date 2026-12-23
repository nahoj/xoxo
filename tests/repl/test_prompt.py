"""The prompt text: the default, a callable, and what a callable must not break."""

from collections.abc import Iterator
from dataclasses import replace

import pytest
from prompt_toolkit.formatted_text import StyleAndTextTuples, to_formatted_text

from tests.fakes import FakeBackend
from xoxo.config import config
from xoxo.interpreter.execute import run_source
from xoxo.repl import prompt
from xoxo.runtime import Session
from xoxo.syntax import SourceFile
from xoxo.syntax.tokens import Mode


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


def unix() -> tuple[Mode, Mode]:
    return Mode.U, Mode.U


def formatted(
    session: Session,
    state: prompt.PromptState | None = None,
    modes: prompt.Modes = unix,
) -> StyleAndTextTuples:
    return to_formatted_text(
        prompt.prompt_text(session, state or prompt.PromptState(), modes)
    )


def joined(parts: StyleAndTextTuples) -> str:
    return "".join(text for _, text, *_ in parts)


def shown(session: Session, state: prompt.PromptState | None = None) -> str:
    """The prompt text; ``state`` is kept across calls (a ``Repl`` owns one)."""
    return joined(formatted(session, state))


def test_default_prompt_shows_the_two_modes() -> None:
    assert shown(make()) == "xoxo$$ "
    assert joined(formatted(make(), modes=lambda: (Mode.U, Mode.P))) == "xoxo$@ "


def test_string_prompt() -> None:
    config.prompt = "> "
    assert shown(make()) == "> "


def test_callable_ansi_text_is_used() -> None:
    config.prompt = lambda: "\x1b[1mhi\x1b[0m> "
    parts = formatted(make())
    assert "".join(text for _, text, *_ in parts) == "hi> "
    assert any("bold" in style for style, *_ in parts)


def test_callable_runs_once_per_prompt() -> None:
    calls: list[int] = []
    config.prompt = lambda: calls.append(1) or "p "
    session = make()
    state = prompt.PromptState()
    prompt.prompt_text(session, state, unix)
    prompt.prompt_text(session, state, unix)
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
    assert shown(session, state) == "xoxo$$ "
    assert capfd.readouterr().err == "xoxo: prompt: ValueError: boom\n"
    assert shown(session, state) == "xoxo$$ "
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
    assert shown(make()) == "xoxo$$ "
    assert "xoxo: prompt: TypeError" in capfd.readouterr().err


def test_interrupt_in_the_callable_gives_the_default_prompt(
    capfd: pytest.CaptureFixture[str],
) -> None:
    def interrupted() -> str:
        raise KeyboardInterrupt

    config.prompt = interrupted
    assert shown(make()) == "xoxo$$ "
    assert capfd.readouterr().err == ""


def right_shown(session: Session, state: prompt.PromptState | None = None) -> str:
    parts = to_formatted_text(
        prompt.right_prompt_text(session, state or prompt.PromptState(), unix)
    )
    return "".join(text for _, text, *_ in parts)


def test_right_prompt_is_empty_by_default() -> None:
    assert right_shown(make()) == ""


def test_right_prompt_string() -> None:
    config.right_prompt = "R"
    assert right_shown(make()) == "R"


def test_right_prompt_callable_with_ansi() -> None:
    config.right_prompt = lambda: "\x1b[1mR\x1b[0m"
    parts = to_formatted_text(
        prompt.right_prompt_text(make(), prompt.PromptState(), unix)
    )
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


MARKED = [
    ("{statement_mode}{cursor_mode} ", "@$ "),
    ("{cursor_mode} {statement_mode} {cursor_mode}", "$ @ $"),
    ("{x} {} {{ }} {statement_mode", "{x} {} {{ }} {statement_mode"),  # not marks
    ("{x}{statement_mode}{0}", "{x}@{0}"),
]


def python_line() -> tuple[Mode, Mode]:
    return Mode.P, Mode.U


@pytest.mark.parametrize(("text", "expected"), MARKED)
@pytest.mark.parametrize("function", [False, True])
def test_marks(text: str, expected: str, function: bool) -> None:
    config.prompt = (lambda: text) if function else text
    assert joined(formatted(make(), modes=python_line)) == expected


def test_marks_in_the_right_prompt() -> None:
    config.right_prompt = "[{statement_mode}{cursor_mode}]"
    parts = to_formatted_text(
        prompt.right_prompt_text(make(), prompt.PromptState(), python_line)
    )
    assert joined(parts) == "[@$]"


def test_a_mark_keeps_the_style_around_it() -> None:
    config.prompt = "\x1b[1m{statement_mode}\x1b[0m{cursor_mode}"
    (bold, first), (plain, second) = [p[:2] for p in formatted(make())]
    assert (first, second) == ("$", "$")
    assert "bold" in bold
    assert "bold" not in plain


def test_the_callable_runs_once_while_the_modes_change() -> None:
    calls: list[int] = []
    config.prompt = lambda: calls.append(1) or "{cursor_mode}"
    current = [(Mode.U, Mode.U)]
    text = prompt.prompt_text(make(), prompt.PromptState(), lambda: current[0])
    assert joined(to_formatted_text(text)) == "$"
    current[0] = (Mode.U, Mode.P)
    assert joined(to_formatted_text(text)) == "@"
    assert len(calls) == 1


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
