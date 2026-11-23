"""User settings, read by the shell and completion."""

import os
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_PROMPT = "xoxo$ "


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
    history_path: Path = field(default_factory=_default_history_path)
    completion_timeout: float = 2.0
    carapace: bool = True
    jedi: bool = True
    """Python inference through jedi for calls, subscripts and literals (A§13.9)."""
    highlight: bool = True
    style: dict[str, str] = field(default_factory=dict)
    """Class name (`u.command`, `p.keyword`, …) → prompt_toolkit style string, over the
    default style of ``repl.lexer`` (A§12.1)."""
    prompt_toolkit: dict[str, Any] = field(default_factory=dict)
    """Keyword arguments for prompt_toolkit's ``PromptSession``, over xoxo's own
    (``complete_style``, ``mouse_support``, …). ``key_bindings`` are added after
    xoxo's instead of replacing them."""
    before_command: list[Callable[[str], object]] = field(default_factory=list)
    """Called with the input's text before the REPL runs it (A§12.2)."""
    after_command: list[Callable[[str, int, float], object]] = field(
        default_factory=list
    )
    """Called with the text, status and seconds after the REPL ran it (A§12.2)."""
    failglob: bool = True
    """A glob with no match is an error; in a word with braces it is dropped, and an
    error only when none of its globs matches. False: passed as typed (language
    reference, Expansion)."""
    globfollow: bool = True
    """`**` descends into symbolic links to directories (bash >= 4.3 does not)."""
    dotglob: bool = False
    """Globs also match names that start with `.` (never `.` and `..`; bash's)."""
    nocaseglob: bool = False
    """Globs match without regard to case (bash's `nocaseglob`)."""


config = Config()
