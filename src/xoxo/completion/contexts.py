"""What is being completed (ARCHITECTURE.md §13.1).

``analyze`` turns the text before the cursor into one of these. Each context carries
what its providers need: the prefix typed so far (unquoted), the quote it is in, and
the span of the text that a candidate replaces.
"""

from dataclasses import dataclass
from typing import Literal

from xoxo.syntax.source import Span

Quote = Literal["", "'", '"']


@dataclass(frozen=True, slots=True)
class Word:
    """A word of a command: its source text, and its value when it has no `$X`,
    `$(…)` or `@(…)` in it (None otherwise)."""

    raw: str
    value: str | None


@dataclass(frozen=True, slots=True)
class CmdName:
    """The name of a command. ``stmt_start``: it starts a statement (keywords apply)."""

    prefix: str
    quote: Quote
    span: Span
    stmt_start: bool


@dataclass(frozen=True, slots=True)
class CmdArg:
    """An argument. ``argv`` ends with the word being completed (as typed so far);
    environment assignments and redirections are not in it."""

    argv: tuple[Word, ...]
    prefix: str
    quote: Quote
    span: Span

    @property
    def index(self) -> int:
        return len(self.argv) - 1


@dataclass(frozen=True, slots=True)
class Redir:
    """The target of a redirection."""

    prefix: str
    quote: Quote
    span: Span


@dataclass(frozen=True, slots=True)
class EnvAssignVal:
    """The value of a `NAME=value` prefix of a command."""

    name: str
    prefix: str
    quote: Quote
    span: Span


@dataclass(frozen=True, slots=True)
class EnvVar:
    """A variable name after `$` or `${`; ``span`` is the name only."""

    prefix: str
    braced: bool
    in_dq: bool
    span: Span


@dataclass(frozen=True, slots=True)
class User:
    """A user name after `~`; ``span`` is the name only."""

    prefix: str
    span: Span


@dataclass(frozen=True, slots=True)
class Nothing:
    """Nowhere to complete; ``reason`` is for the status line."""

    reason: str


Context = CmdName | CmdArg | Redir | EnvAssignVal | EnvVar | User | Nothing
