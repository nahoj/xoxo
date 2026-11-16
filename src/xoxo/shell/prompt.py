"""The prompt text (ARCHITECTURE.md §12)."""

from prompt_toolkit.formatted_text import ANSI, AnyFormattedText

from xoxo.config import config


def prompt_text() -> AnyFormattedText:
    """``config.prompt``: a string, or a callable returning one with ANSI escapes."""
    text = config.prompt() if callable(config.prompt) else config.prompt
    return ANSI(text)
