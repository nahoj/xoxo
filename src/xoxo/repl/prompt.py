"""The prompt text, its mode marks, and the prefix of the lines after it."""

import sys
from collections.abc import Callable

from prompt_toolkit.formatted_text import (
    ANSI,
    AnyFormattedText,
    StyleAndTextTuples,
    to_formatted_text,
)

from xoxo.config import DEFAULT_PROMPT, config
from xoxo.runtime import Session
from xoxo.syntax.tokens import Mode

Modes = Callable[[], tuple[Mode, Mode]]
"""Gives the default mode of the cursor's line, then the mode at the cursor."""

# Each mark's text, and the noncharacter that stands for it while ANSI is parsed.
_MARKS = (("{statement_mode}", "\ufdd0"), ("{cursor_mode}", "\ufdd1"))
_SIGNS = {Mode.U: "$", Mode.P: "@"}


class MarkedPrompt:
    """A prompt text that holds mode marks, as prompt_toolkit calls it for its
    fragments, many times per render: the ANSI text is parsed once, and a call only
    swaps the marks' characters, which keep the style around them."""

    def __init__(self, text: str, modes: Modes) -> None:
        for mark, placeholder in _MARKS:
            text = text.replace(mark, placeholder)
        self._fragments = to_formatted_text(ANSI(text))
        self._places = [
            (index, which)
            for index, fragment in enumerate(self._fragments)
            for which, (_, placeholder) in enumerate(_MARKS)
            if fragment[1] == placeholder
        ]
        self._modes = modes

    def __call__(self) -> StyleAndTextTuples:
        modes = self._modes()
        fragments = list(self._fragments)
        for index, which in self._places:
            fragments[index] = (fragments[index][0], _SIGNS[modes[which]])
        return fragments


class PromptState:
    """What a prompt remembers between calls: whether the last call of its callable
    failed and was reported. One per ``Repl`` and prompt kind."""

    def __init__(self) -> None:
        self.reported = False


def prompt_text(session: Session, state: PromptState, modes: Modes) -> AnyFormattedText:
    """``config.prompt``: a string, or a callable returning one with ANSI escapes,
    whose marks show what ``modes`` gives.

    The callable runs once per prompt, with `$?` kept: what it runs does not change
    what the user sees. It must not break the shell: an exception is reported in one
    line, the first time only until it succeeds again, and the default prompt is used;
    ^C in it gives the default prompt for that prompt.
    """
    return _text(session, state, modes, config.prompt, DEFAULT_PROMPT, "prompt")


def right_prompt_text(
    session: Session, state: PromptState, modes: Modes
) -> AnyFormattedText:
    """``config.right_prompt``, under the rules of `prompt_text`; the fallback is
    nothing."""
    return _text(session, state, modes, config.right_prompt, "", "right prompt")


def _text(
    session: Session,
    state: PromptState,
    modes: Modes,
    source: str | Callable[[], str],
    fallback: str,
    name: str,
) -> AnyFormattedText:
    if not callable(source):
        return _formatted(source, modes)
    saved = session.last_result
    try:
        text = source()
        if not isinstance(text, str):
            raise TypeError(f"the {name} callable returned a {type(text).__name__}")
    except KeyboardInterrupt:
        return _formatted(fallback, modes)
    except Exception as error:
        if not state.reported:
            print(f"xoxo: {name}: {type(error).__name__}: {error}", file=sys.stderr)
            state.reported = True
        return _formatted(fallback, modes)
    finally:
        session.last_result = saved
    state.reported = False
    return _formatted(text, modes)


def _formatted(text: str, modes: Modes) -> AnyFormattedText:
    if any(mark in text for mark, _ in _MARKS):
        return MarkedPrompt(text, modes)
    return ANSI(text)


def continuation(width: int, line_number: int, wrap_count: int) -> str:
    """The prefix of a line of the input (prompt_toolkit's ``prompt_continuation``).

    A part wrapped at the right edge of the screen starts at column 0, as in xonsh. A
    line after a newline starts with blanks as wide as the prompt.
    """
    return "" if wrap_count > 0 else " " * width
