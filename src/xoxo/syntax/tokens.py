"""Token and frame types of the scanner."""

from dataclasses import dataclass, field
from enum import Enum, auto

from xoxo.syntax.diagnostics import Diagnostic
from xoxo.syntax.pylex import Field, StringScan


def u_escapes(char: str) -> bool:
    """Whether a backslash before ``char`` escapes it in a word: any ASCII character
    but a letter or a digit. Before those and before non-ASCII the backslash stands for
    itself (`rg \\bfoo\\b`). A newline is a line continuation."""
    return char != "" and char.isascii() and not char.isalnum()


class _Enum(Enum):
    """An enum hashed by identity: the scanner puts members in sets and dicts."""

    __hash__ = object.__hash__


class Mode(_Enum):
    """The mode of the text a token belongs to: Unix (U) or Python (P)."""

    U = auto()
    P = auto()


class Tok(_Enum):
    """Token kinds."""

    # statement structure
    STMT_U = auto()  # zero-width markers at each statement start
    STMT_P = auto()
    NEWLINE = auto()
    SEMI = auto()
    AMP = auto()
    COMMENT = auto()
    CONT = auto()  # backslash-newline or continuation newline
    HEADER_COLON = auto()  # `:` ending a compound header
    INDENT = auto()  # leading whitespace of a logical line (width in .value)
    # open forms and sigils
    OPEN_U = auto()  # `$ `
    OPEN_P = auto()  # `@ `
    DECORATOR_AT = auto()  # `@` directly followed by a name at statement start
    FILE_DEFAULT_P = auto()  # `@@` as first statement of a file
    SESSION = auto()  # the `@` of `@.name` where a Python operand starts
    EXPORT = (
        auto()
    )  # `export` or `local -x` starting a statement; .value the first word
    # U operators
    PIPE = auto()
    PIPE_AMP = auto()
    AND_AND = auto()
    OR_OR = auto()
    BANG = auto()
    REDIR = auto()  # a redirection; the target is the next word
    ENV_ASSIGN = auto()  # `NAME=` at command position
    SUBSHELL_OPEN = auto()  # `(` at command position
    BRACE_OPEN = auto()  # `{` alone at command position, closed by a word `}`
    TEST_OPEN = auto()  # `[[` at command position, closed by the word `]]`
    TEST_CLOSE = auto()  # the word `]]` that closes it
    TEST_OP = auto()  # `&&`, `||`, `!`, `(`, `)`, `<`, `>` inside `[[ … ]]` (in .value)
    CLOSE = auto()  # `)`, `]` or `}` closing any U frame
    # value pipes (both modes)
    VPIPE = auto()  # `|>`
    LPIPE = auto()  # `<|`
    UPIPE = auto()  # `|$ `
    ARROW = auto()  # `=>` of an arrow lambda, in P text
    # U word parts
    W_TEXT = auto()  # unquoted literal text (glob/tilde/brace active)
    W_ESC = auto()  # `\c`
    W_SQ = auto()  # '…'
    W_TSQ = auto()  # '''…'''
    DQ_OPEN = auto()
    DQ_TEXT = auto()
    DQ_ESC = auto()
    DQ_CLOSE = auto()
    VAR = auto()  # $NAME
    VAR_BRACED = auto()  # ${NAME}
    VAR_DEFAULT = auto()  # ${NAME:-x}
    STATUS = auto()  # $?
    SUBST_OPEN = auto()  # `$(`
    CSUBST_OPEN = auto()  # `${` before whitespace, closed by a word `}`
    PSUBST_OPEN = auto()  # `@(`
    PROC_OPEN = auto()  # `<(`
    GLOB_QUAL = auto()  # `(N.)` ending a word: glob qualifiers, the content in .value
    RESULT_OPEN = auto()  # `![` (P only), closed by `]`
    UNCAPTURED_OPEN = auto()  # `$[` (P only), closed by `]`
    JOB_OPEN = auto()  # `!(` (P only)
    CAPTURE_FLAGS = auto()  # `|-oe` ending `$(`, `![`, `!(`; letters in .value
    # P
    PY = auto()  # an opaque chunk of Python source
    PY_STR = auto()  # a complete Python string literal
    PY_OPEN = auto()  # ( [ { inside P
    PY_CLOSE = auto()
    PATH_OPEN = auto()  # the prefix of a p-string (`p`, `pf`, …); the rest is in .value
    PATH_CLOSE = auto()  # zero width: where a p-string ends
    GLOB_OPEN = auto()  # a g-string's prefix and quote; .value is "p" for `gp`/`pg`
    GLOB_CLOSE = auto()  # the closing quote of a g-string
    ERROR = auto()  # unexpected input; the token carries a Diagnostic


@dataclass(slots=True)
class Token:
    """One token. Its text is ``text[start:end]`` of the scanned source.

    Tokens are never changed once scanned. They are not declared frozen only because
    building a frozen dataclass costs four times as much, and a scan builds hundreds.
    """

    kind: Tok
    start: int
    end: int
    mode: Mode
    space_before: bool  # whitespace or line start precedes it
    value: str | int | None = None  # variable name, redirect op, indent width
    diagnostic: Diagnostic | None = None  # set on ERROR tokens


class FrameKind(_Enum):
    """What an open frame of the scanner's stack is."""

    MODULE = auto()  # the root: always stack[0], holds the file's default mode
    BODY = auto()  # between the statements of a body
    U_LIST = auto()  # statement, `$ `, `!(`, or `|$ ` pipeline
    U_DQ = auto()  # inside "…" / """…"""
    U_SQ = auto()  # inside an unclosed '…'
    U_GLOB = auto()  # inside g"…" / g'…': one U word, no blank
    U_TEST = auto()  # inside `[[ … ]]` (decision 165)
    P_REGION = auto()  # P text
    P_BRACKET = auto()  # ( [ { opened in P
    P_STR = auto()  # unclosed Python string
    P_FFIELD = auto()  # `{…}` field of an f-string


# The U lists closed by a word `}` (`{ L }`, `${ L }`, 2026-11-22).
BRACE_OPENERS = frozenset({Tok.BRACE_OPEN, Tok.CSUBST_OPEN})
# The openers of the bodies (subshells, groups and forms), each with its
# closer. `!(` holds one pipeline: a U list, not a body.
BODY_CLOSERS = {
    Tok.SUBSHELL_OPEN: ")",
    Tok.SUBST_OPEN: ")",
    Tok.PROC_OPEN: ")",
    Tok.RESULT_OPEN: "]",
    Tok.UNCAPTURED_OPEN: "]",
    Tok.BRACE_OPEN: "}",
    Tok.CSUBST_OPEN: "}",
}
BODY_OPENERS = frozenset(BODY_CLOSERS)
# Openers of what ends only at its closer, and that a ``Tok.CLOSE`` closes.
DELIMITED_OPENERS = BODY_OPENERS | {Tok.JOB_OPEN}
PAREN_OPENERS = DELIMITED_OPENERS | {Tok.PSUBST_OPEN}
# The openers whose list ends at a `]`.
SQUARE_OPENERS = frozenset({Tok.RESULT_OPEN, Tok.UNCAPTURED_OPEN})
_NOT_PAREN_CLOSED = BRACE_OPENERS | SQUARE_OPENERS
# The forms that take capture flags at their end.
FLAG_OPENERS = frozenset({Tok.SUBST_OPEN, Tok.RESULT_OPEN, Tok.JOB_OPEN})
FLAG_OPENER_TEXT = {Tok.SUBST_OPEN: "$(", Tok.RESULT_OPEN: "![", Tok.JOB_OPEN: "!("}
FLAG_CLOSER_TEXT = {Tok.SUBST_OPEN: ")", Tok.RESULT_OPEN: "]", Tok.JOB_OPEN: ")"}


@dataclass(slots=True)
class Frame:
    """An open construct. Mutable: the scanner updates it while scanning.

    One subclass per shape of state; ``kind`` says which (``QuoteFrame`` serves two).
    The subclasses' own fields are keyword-only: only ``start`` and ``opener`` are
    positional.
    """

    kind: FrameKind
    start: int  # offset of the opener
    opener: Tok | None = None  # the token that pushed it (STMT_U, SUBST_OPEN, …)


@dataclass(slots=True, kw_only=True)
class ModuleFrame(Frame):
    """The root of the stack."""

    kind: FrameKind = field(default=FrameKind.MODULE, init=False)
    stmt_default: Mode  # the mode of a statement outside indentation and headers


@dataclass(frozen=True, slots=True)
class LineState:
    """What the scanner knows of the statement and the line around a body, restored
    when the body closes (the fields of ``ScanState`` of the same names)."""

    line_default: Mode
    statement_mode: Mode
    after_stmt: tuple[Tok, str] | None
    follows: tuple[Tok, str] | None
    line_colon: bool


@dataclass(slots=True, kw_only=True)
class BodyFrame(Frame):
    """Between the statements of a body: of a subshell, a group,
    `$(`, `${ `, `<(`, `![` or `$[`.
    Like the module frame, it marks each statement start and pushes its frame."""

    kind: FrameKind = field(default=FrameKind.BODY, init=False)
    outer: LineState
    # The column of the lines that hold the body's own statements (language reference,
    # Statements in a body), and of its first statement.
    base: int | None = None
    column: int | None = None
    at_base: bool = True  # the line is the opener's or at the base, not in a block
    # For a subshell: where the one that opened right after its `(` ended, to see
    # whether the `)` that closes this one follows it at once: `((…))`.
    inner_end: int = -1


@dataclass(slots=True, kw_only=True)
class UListFrame(Frame):
    """A U list: a statement, `$ `, `!(`, or a pipeline after `|$ `."""

    kind: FrameKind = field(default=FrameKind.U_LIST, init=False)
    in_header: bool = False  # inside a compound-statement header
    cmd_pos: bool = True  # the next word is a command name
    redir_pending: bool = False  # the next word is a redirect target
    assigns: bool = False  # `NAME=v` seen, no command word yet
    assign_start: int = 0  # offset of the first of them
    comparison: int = -1  # offset of the first of them written `NAME==…`
    # The operand has a `!`, a pipe or a redirection: `NAME=v` alone has no effect.
    effectless: bool = False
    # The `[` and `{` of the current command not closed yet, with their offsets and
    # whether the `{` started a command word (2026-11-22: brackets match in U).
    brackets: list[tuple[str, int, bool]] = field(default_factory=list)
    after: Tok | None = None  # previous significant token
    after_python: bool = False  # the list follows Python code on its line (T17.1)
    exporting: bool = False  # the words of `export` or `local -x`: `NAME=` in each

    @property
    def list_ctx(self) -> bool:
        """`&&` and `||` are legal here: every list but the pipeline after `|$ `."""
        return self.opener is not Tok.UPIPE

    @property
    def pipeline_only(self) -> bool:
        """The frame holds a pipeline (after `|$ `), not a list."""
        return self.opener is Tok.UPIPE

    @property
    def delimited(self) -> bool:
        """It ends only at its closer: `!(`."""
        return self.opener in DELIMITED_OPENERS

    @property
    def paren_closed(self) -> bool:
        """It ends at a `)`."""
        return self.delimited and self.opener not in _NOT_PAREN_CLOSED


@dataclass(slots=True, kw_only=True)
class GlobFrame(UListFrame):
    """Inside a g-string: the parts of one word, in a frame of its own
    that no closer of a frame below reaches. It is no command: ``cmd_pos`` is False."""

    kind: FrameKind = field(default=FrameKind.U_GLOB, init=False)
    closer: str  # the quote that closes it


@dataclass(slots=True, kw_only=True)
class CondFrame(UListFrame):
    """Inside `[[ … ]]` (decision 165): words and the operators of bash's conditional
    expression, in a frame of its own that ends at the word `]]`. It is no command:
    ``cmd_pos`` is False, and ``brackets`` stays empty (a bracket of a word is text)."""

    kind: FrameKind = field(default=FrameKind.U_TEST, init=False)
    parens: int = 0  # the `(` of the expression not closed yet
    regex: bool = False  # the word being read is the right side of `=~`
    regex_depth: int = 0  # the `(` of that regex not closed yet
    regex_parts: int = 0  # the parts of it read so far


@dataclass(slots=True, kw_only=True)
class QuoteFrame(Frame):
    """Inside `"…"`, `\"\"\"…\"\"\"` (U_DQ) or an unclosed `'…'` (U_SQ)."""

    closer: str  # the quote that closes it


@dataclass(slots=True, kw_only=True)
class PFrame(Frame):
    """A frame that holds P text."""

    after: Tok | None = None  # previous significant token, and its text when it is
    after_text: str = ""  # a keyword or operator (for the legality of `$ `)


@dataclass(slots=True, kw_only=True)
class PRegionFrame(PFrame):
    """P text: a statement, `@ ` rest, `@(`, or the stage after a value pipe."""

    kind: FrameKind = field(default=FrameKind.P_REGION, init=False)
    in_header: bool = False  # a compound header
    header: str = ""  # the compound keyword that starts the statement
    assign_seen: bool = False  # an assignment operator at depth 0
    lambdas: int = 0  # `lambda`s waiting for their colon
    arrow: bool = False  # a `=>` since the last value pipe
    implicit: bool = False  # the region of `@name` or `@name(…)`: no `(` of its own


@dataclass(slots=True, kw_only=True)
class PBracketFrame(PFrame):
    """`(`, `[` or `{` opened in P text."""

    kind: FrameKind = field(default=FrameKind.P_BRACKET, init=False)
    closer: str  # the bracket that closes it


@dataclass(slots=True, kw_only=True)
class PFieldFrame(PFrame):
    """The `{…}` field of an f-string."""

    kind: FrameKind = field(default=FrameKind.P_FFIELD, init=False)
    replacement: Field  # the replacement field being scanned


@dataclass(slots=True, kw_only=True)
class PStringFrame(Frame):
    """An unclosed Python string, or an f-string that holds xoxo forms."""

    kind: FrameKind = field(default=FrameKind.P_STR, init=False)
    string: StringScan  # the literal being scanned
    next_field: int = 0  # index in ``string.fields`` of the next field


@dataclass(frozen=True, slots=True)
class Checkpoint:
    """The whole scanner state at a line start between statements.

    Only the ``MODULE`` frame is open there, so this is all a scan needs to continue.
    """

    offset: int  # the line start
    stmt_default: Mode  # of the MODULE frame
    statement_seen: bool  # for the `@@` rule
    tokens: int  # how many tokens precede the offset
    diagnostics: int  # how many diagnostics precede the offset


@dataclass(slots=True)
class ScanResult:
    """Tokens, the frames still open at the end (or at ``stop``), and diagnostics."""

    tokens: list[Token] = field(default_factory=list)
    stack: list[Frame] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)
    next_default: Mode = Mode.U  # the mode of a statement starting at the end
    end_mode: Mode = Mode.U  # the mode of the text at the end
    checkpoints: list[Checkpoint] = field(default_factory=list)  # by offset
