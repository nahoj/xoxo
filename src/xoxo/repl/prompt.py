"""The prompt text and the prefix of the lines after it."""

import sys
from collections.abc import Callable

from prompt_toolkit.formatted_text import ANSI, AnyFormattedText

from xoxo.config import DEFAULT_PROMPT, config
from xoxo.runtime import Session


class PromptState:
    """What a prompt remembers between calls: whether the last call of its callable
    failed and was reported. One per ``Repl`` and prompt kind."""

    def __init__(self) -> None:
        self.reported = False


def prompt_text(session: Session, state: PromptState) -> AnyFormattedText:
    """``config.prompt``: a string, or a callable returning one with ANSI escapes.

    The callable runs once per prompt, with `$?` kept: what it runs does not change
    what the user sees. It must not break the shell: an exception is reported in one
    line, the first time only until it succeeds again, and the default prompt is used;
    ^C in it gives the default prompt for that prompt.
    """
    return _text(session, state, config.prompt, DEFAULT_PROMPT, "prompt")


def right_prompt_text(session: Session, state: PromptState) -> AnyFormattedText:
    """``config.right_prompt``, under the rules of `prompt_text`; the fallback is
    nothing (decision 161)."""
    return _text(session, state, config.right_prompt, "", "right prompt")


def _text(
    session: Session,
    state: PromptState,
    source: str | Callable[[], str],
    fallback: str,
    name: str,
) -> AnyFormattedText:
    if not callable(source):
        return ANSI(source)
    saved = session.last_result
    try:
        text = source()
        if not isinstance(text, str):
            raise TypeError(f"the {name} callable returned a {type(text).__name__}")
    except KeyboardInterrupt:
        return ANSI(fallback)
    except Exception as error:
        if not state.reported:
            print(f"xoxo: {name}: {type(error).__name__}: {error}", file=sys.stderr)
            state.reported = True
        return ANSI(fallback)
    finally:
        session.last_result = saved
    state.reported = False
    return ANSI(text)


def continuation(width: int, line_number: int, wrap_count: int) -> str:
    """The prefix of a line of the input (prompt_toolkit's ``prompt_continuation``).

    A part wrapped at the right edge of the screen starts at column 0, as in xonsh
    (decision 156). A line after a newline starts with blanks as wide as the prompt.
    """
    return "" if wrap_count > 0 else " " * width
