"""What is being completed (ARCHITECTURE.md §13.1).

``analyze`` turns the text before the cursor into one of these. Each context carries
what its providers need: the prefix typed so far (unquoted), the quote it is in, and
the span of the text that a candidate replaces.
"""

from dataclasses import dataclass
from typing import Literal

from xoxo.syntax.source import Span

Quote = Literal["", "'", '"', "'''", '"""']  # the open quote, as written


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

    @property
    def raw(self) -> bool:
        """Whether the prefix is source text (the word has a substitution)."""
        return self.argv[-1].value is None


@dataclass(frozen=True, slots=True)
class Redir:
    """The target of a redirection. ``raw``: the prefix is source text (the word has a
    substitution), not a decoded value."""

    prefix: str
    quote: Quote
    span: Span
    raw: bool = False


@dataclass(frozen=True, slots=True)
class EnvAssignVal:
    """The value of a `NAME=value` prefix of a command; ``raw`` as for ``Redir``."""

    name: str
    prefix: str
    quote: Quote
    span: Span
    raw: bool = False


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
class Names:
    """Python names: the namespace, builtins, keywords."""


@dataclass(frozen=True, slots=True)
class Attr:
    """Attributes of the value that a chain of plain names stands for (`os.path`)."""

    chain: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Typed:
    """Attributes of a value whose class is known without running anything."""

    cls: type


@dataclass(frozen=True, slots=True)
class Module:
    """Module names under ``dotted`` (`import os.pa`); with ``members``, also what the
    module holds (`from os import pa`)."""

    dotted: str
    members: bool = False


PyBase = Names | Attr | Typed | Module


@dataclass(frozen=True, slots=True)
class Py:
    """A Python name or attribute; ``span`` is the name being typed."""

    base: PyBase
    prefix: str
    span: Span


@dataclass(frozen=True, slots=True)
class PyStrPath:
    """Inside a Python string literal, where a path is expected."""

    prefix: str
    quote: Literal["'", '"']
    span: Span


@dataclass(frozen=True, slots=True)
class Nothing:
    """Nowhere to complete; ``reason`` is for the status line."""

    reason: str


# The contexts with something to complete: a typed prefix and the span it replaces.
Located = CmdName | CmdArg | Redir | EnvAssignVal | EnvVar | User | Py | PyStrPath
Context = Located | Nothing
