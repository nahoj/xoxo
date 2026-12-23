"""User settings, read by the shell and completion."""

import os
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_PROMPT = "xoxo{statement_mode}{cursor_mode} "


def _default_history_path() -> Path:
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "xoxo" / "history"


def rc_path() -> Path:
    """The rc file: ``$XDG_CONFIG_HOME/xoxo/rc.xo``, else ``~/.config/xoxo/rc.xo``.

    Read from the environment when called, not at import."""
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "xoxo" / "rc.xo"


@dataclass
class Config:
    """Settings that users may change from ``rc.xo``."""

    prompt: str | Callable[[], str] = DEFAULT_PROMPT
    """A string, or a callable returning one, with ANSI escapes. `{statement_mode}` and
    `{cursor_mode}` in the text are shown as `$` or `@`: the mode of the
    statement at the cursor, and the mode at the cursor, at each keystroke."""
    right_prompt: str | Callable[[], str] = ""
    """Shown on the right of the prompt's first line, hidden when the input reaches it.
    As ``prompt``; empty: none (``prompt_toolkit["rprompt"]`` still works)."""
    history_path: Path = field(default_factory=_default_history_path)
    completion_timeout: float = 2.0
    carapace: bool = True
    jedi: bool = True
    """Python inference through jedi for calls, subscripts and literals."""
    highlight: bool = True
    autopair: bool = True
    """Typing `(`, `[`, `{` or a quote also inserts its closer after the cursor;
    typing the closer then moves over it, Backspace in the empty pair deletes both."""
    style: dict[str, str] = field(default_factory=dict)
    """Class name (`u.command`, `p.keyword`, …) → prompt_toolkit style string, over the
    default style of ``repl.lexer``."""
    prompt_toolkit: dict[str, Any] = field(default_factory=dict)
    """Keyword arguments for prompt_toolkit's ``PromptSession``, over xoxo's own
    (``complete_style``, ``mouse_support``, …). ``key_bindings`` are added after
    xoxo's instead of replacing them."""
    before_command: list[Callable[[str], object]] = field(default_factory=list)
    """Called with the input's text before the REPL runs it."""
    after_command: list[Callable[[str, int, float], object]] = field(
        default_factory=list
    )
    """Called with the text, status and seconds after the REPL ran it."""
    failglob: bool = True
    """A glob with no match is an error; in a word with braces it is dropped, and an
    error only when none of its globs matches. False: passed as typed (language
    reference, Expansion)."""
    dotglob: bool = False
    """Globs also match names that start with `.` (never `.` and `..`; bash's)."""
    nocaseglob: bool = False
    """Globs match without regard to case (bash's `nocaseglob`)."""
    pipefail: bool = False
    """A pipeline's `returncode` is that of its last command that failed, 0 when none
    did (bash's `pipefail`; `pipestatus` is unchanged)."""
    pretty: bool = True
    """The prompt shows a value laid out to the terminal's width, a list of rows as a
    table (decision 201). False: Python's `repr`."""


config = Config()
