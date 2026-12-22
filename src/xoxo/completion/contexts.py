"""What is being completed.

``analyze`` turns the text before the cursor into one of these. Each context carries
what its providers need: the prefix typed so far (unquoted), the quote it is in, and
the span of the text that a candidate replaces.
"""

import re
from dataclasses import dataclass
from typing import Literal

from xoxo.syntax.source import Span

Quote = Literal["", "'", '"', "'''", '"""']  # the open quote, as written
# A word that stands for the path of a program (decision 200).
EQUALS_WORD = re.compile(r"=[A-Za-z_][A-Za-z0-9_.+-]*")


@dataclass(frozen=True, slots=True)
class Word:
    """A word of a command: its source text, and its value when it has no `$X`,
    `$(…)` or `@(…)` in it (None otherwise)."""

    raw: str
    value: str | None

    @property
    def tilde(self) -> bool:
        """Whether the word starts with a `~` that is neither quoted nor escaped: the
        home directory (`\\~/` and `'~'/` name a directory called `~`)."""
        return self.raw.startswith("~")


@dataclass(frozen=True, slots=True)
class CmdName:
    """The name of a command; ``word`` is what is typed of it, ``prefix`` its unquoted
    text. ``stmt_start``: it starts a statement (keywords apply)."""

    word: Word
    prefix: str
    quote: Quote
    span: Span
    stmt_start: bool

    @property
    def raw(self) -> bool:
        """Whether the prefix is source text (the word has a substitution)."""
        return self.word.value is None


@dataclass(frozen=True, slots=True)
class CmdArg:
    """An argument. ``argv`` ends with the word being completed (as typed so far);
    environment assignments and redirections are not in it."""

    argv: tuple[Word, ...]
    prefix: str
    quote: Quote
    span: Span
    # `--opt=value`, `a=b`: where the value starts in ``prefix`` (just after the first
    # unquoted `=` that is not the word's first character), else 0. Paths complete the
    # value only; ``value_tilde``: it starts with a `~` that is the home directory.
    value_start: int = 0
    value_tilde: bool = False
    # In a brace alternative (`cp src/{main.py,ut|`): ``prefix`` is the path the
    # alternative names (`src/ut`), ``span`` the alternative only, and the first
    # ``brace_head`` characters of ``prefix`` (`src/`) were typed outside the span.
    brace_head: int | None = None
    # In a g-string: its closer (`"` or `'`), which no quoting may use; else "".
    glob: str = ""

    @property
    def word(self) -> Word:
        """The word being completed."""
        return self.argv[-1]

    @property
    def home(self) -> bool:
        """Whether the path that is completed starts with a `~` that is the home
        directory: the word's own, or ``value_tilde`` for a value after `=` and for the
        path of a brace alternative (the word then starts with the brace)."""
        if self.value_start or self.brace_head is not None:
            return self.value_tilde
        return self.word.tilde

    @property
    def index(self) -> int:
        return len(self.argv) - 1

    @property
    def raw(self) -> bool:
        """Whether the prefix is source text (the word has a substitution)."""
        return self.word.value is None


@dataclass(frozen=True, slots=True)
class Redir:
    """The target of a redirection. ``raw``: the prefix is source text (the word has a
    substitution), not a decoded value."""

    word: Word
    prefix: str
    quote: Quote
    span: Span

    @property
    def raw(self) -> bool:
        return self.word.value is None


@dataclass(frozen=True, slots=True)
class EnvAssignVal:
    """The value of a `NAME=value` prefix of a command; ``word`` is the part after the
    `=`, ``raw`` as for ``Redir``."""

    name: str
    word: Word
    prefix: str
    quote: Quote
    span: Span

    @property
    def raw(self) -> bool:
        return self.word.value is None


@dataclass(frozen=True, slots=True)
class ExportName:
    """A name after `export` or `local -x`: a variable of the session or of the
    environment."""

    prefix: str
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
class Program:
    """A program name after `=` (`=NAME`); ``span`` is the name only."""

    prefix: str
    span: Span


@dataclass(frozen=True, slots=True)
class CaptureFlags:
    """The flag word that ends `$(`, `![` or `!(` (`$(ls |-e`): one more letter.
    ``span`` is empty, at the cursor. ``opener`` is the form's opener and ``typed``
    the letters already after the `-`: what a letter changes depends on both
    (language reference, Capture flags)."""

    prefix: str
    span: Span
    opener: str = "$("
    typed: str = ""


@dataclass(frozen=True, slots=True)
class GlobQualifiers:
    """The qualifiers of a glob being typed (`*(.`): one more letter. ``span`` is
    empty, at the cursor. ``typed`` is what follows the `(`."""

    prefix: str
    span: Span
    typed: str = ""


@dataclass(frozen=True, slots=True)
class Names:
    """Python names: the namespace, builtins, keywords; at a statement ``start`` also
    `export` and `local -x`."""

    start: bool = False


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


@dataclass(frozen=True, slots=True)
class Shadow:
    """The expression before a `.` as plain Python, for jedi.

    ``source`` is a preamble (the declarations of the placeholders of fixed type) and
    the expression with each xoxo form replaced by a placeholder, ending at the cursor
    (``line``, 1-based, and ``column``, 0-based, in ``source``). ``free_names`` are the
    plain names that the expression reads, which the provider declares in front of
    ``source``; ``env`` maps a placeholder (`__xoxo_s2__`) to the variable it stands
    for (`HOME`), which the provider types.
    """

    source: str
    line: int
    column: int
    free_names: tuple[str, ...] = ()
    env: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class Expr:
    """Attributes of an expression that only inference can type (a call, a subscript,
    a literal, a parenthesized expression, a mix of them)."""

    shadow: Shadow


PyBase = Names | Attr | Typed | Module | Expr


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
    path: bool = False  # a p-string: a `~` at its start is the home directory


@dataclass(frozen=True, slots=True)
class Nothing:
    """Nowhere to complete; ``reason`` is for the status line."""

    reason: str


# The contexts with something to complete: a typed prefix and the span it replaces.
Located = (
    CmdName
    | CmdArg
    | Redir
    | EnvAssignVal
    | ExportName
    | EnvVar
    | User
    | Program
    | CaptureFlags
    | GlobQualifiers
    | Py
    | PyStrPath
)
Context = Located | Nothing
