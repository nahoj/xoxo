"""Token and frame types of the scanner (ARCHITECTURE.md §6.1)."""

from dataclasses import dataclass, field
from enum import Enum, auto

from xoxo.syntax.diagnostics import Diagnostic


class Mode(Enum):
    """The mode of the text a token belongs to: Unix (U) or Python (P)."""

    U = auto()
    P = auto()


class Tok(Enum):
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
    # U operators
    PIPE = auto()
    PIPE_AMP = auto()
    AND_AND = auto()
    OR_OR = auto()
    BANG = auto()
    REDIR = auto()
    ENV_ASSIGN = auto()  # `NAME=` at command position
    GROUP_OPEN = auto()  # `(` at command position
    CLOSE = auto()  # `)` closing any U frame
    # value pipes (both modes)
    VPIPE = auto()  # `|>`
    RPIPE = auto()  # `?>`
    LPIPE = auto()  # `<|`
    UPIPE = auto()  # `|$ `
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
    PSUBST_OPEN = auto()  # `@(`
    RESULT_OPEN = auto()  # `?(` (P only)
    # P
    PY = auto()  # an opaque chunk of Python source
    PY_STR = auto()  # a complete Python string literal
    PY_OPEN = auto()  # ( [ { inside P
    PY_CLOSE = auto()
    ERROR = auto()  # unexpected input; the token carries a Diagnostic


@dataclass(frozen=True, slots=True)
class Token:
    """One token. Its text is ``text[start:end]`` of the scanned source."""

    kind: Tok
    start: int
    end: int
    mode: Mode
    space_before: bool  # whitespace or line start precedes it
    value: str | int | None = None  # variable name, redirect op, indent width
    diagnostic: Diagnostic | None = None  # set on ERROR tokens


class FrameKind(Enum):
    """What an open frame of the scanner's stack is."""

    U_LIST = auto()  # statement, `$ `, `$(`, `?(`, group, or `|$ ` pipeline
    U_DQ = auto()  # inside "…" / """…"""
    U_SQ = auto()  # inside an unclosed '…'
    P_REGION = auto()  # P text
    P_BRACKET = auto()  # ( [ { opened in P
    P_STR = auto()  # unclosed Python string
    P_FFIELD = auto()  # `{…}` field of an f-string


@dataclass(slots=True)
class Frame:
    """An open construct. Mutable: the scanner updates it while scanning."""

    kind: FrameKind
    start: int  # offset of the opener
    opener: Tok | None = None
    list_ctx: bool = False  # `&&`/`||` legal here
    pipeline_only: bool = False  # U after `|$ `: a pipeline, not a list
    in_header: bool = False  # inside a compound-statement header
    cmd_pos: bool = True  # U: the next word is a command name
    redir_pending: bool = False  # U: the next word is a redirect target
    after: Tok | None = None  # P: previous significant token
    assign_seen: bool = False  # P: an assignment operator at depth 0
    stmt_default: Mode = Mode.P  # default mode for statements that start inside


@dataclass(slots=True)
class ScanResult:
    """Tokens, the frames still open at the end (or at ``stop``), and diagnostics."""

    tokens: list[Token] = field(default_factory=list)
    stack: list[Frame] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)
