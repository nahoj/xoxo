"""The xoxo AST.

U syntax is structured; P syntax stays text with holes for the xoxo forms inside it.
Every node has a ``span`` into the source.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, fields, is_dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from xoxo.syntax.source import Span
    from xoxo.syntax.tokens import Mode

# --- P side ------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Text:
    """A stretch of Python source, unchanged: ``text`` is the source at ``span``. Text
    that the region drops (`@ `, `@@`) lies between two pieces."""

    span: Span
    text: str


@dataclass(frozen=True, slots=True)
class PRegion:
    """Python source with holes for xoxo forms."""

    span: Span
    pieces: tuple[Piece, ...]
    kind: Literal["module", "expr"]
    # A list operand: whether the value is a command's (a plain pipeline, `x |$ p`,
    # `p <| x`) and not Python's (`ls |> len`); only the parser knows.
    ends_in_u: bool = True


@dataclass(frozen=True, slots=True)
class Hole:
    """A xoxo form inside Python text, replaced by a placeholder when lowering."""

    span: Span
    node: (
        UList
        | UPipeline
        | Capture
        | ResultForm
        | JobForm
        | EnvRef
        | StatusRef
        | UPipeRHS
        | GlobString
        | EnvAssign  # the value of an `Assigns` item, in a shadow (`prewrite`)
        | Exports
    )


@dataclass(frozen=True, slots=True)
class Session:
    """The `@` of `@.name`: lowered to the name of xoxo's session object. The `.name`
    after it is ordinary Python text."""

    span: Span


@dataclass(frozen=True, slots=True)
class PathOpen:
    """The prefix of a p-string (`p`, `pf`, `Rp`, …): lowered to the call that makes a
    path, and the prefix without its `p`, so that the literal after it is Python's."""

    span: Span
    prefix: str  # as written, without the `p`


@dataclass(frozen=True, slots=True)
class PathClose:
    """Where a p-string ends (zero width): the end of the call."""

    span: Span


@dataclass(frozen=True, slots=True)
class Pipe:
    """A value pipe operator. A `|$` is followed by a ``Hole`` holding a ``UPipeRHS``;
    one that ends a line spans the newline and the next line's indentation."""

    span: Span
    op: Literal["|>", "<|", "|$"]


@dataclass(frozen=True, slots=True)
class Guard:
    """A P `(` whose bracket holds a ``Pipe`` at its own depth (`(x |> f) | y`): the
    rewritten text keeps the grouping in the AST."""

    span: Span


@dataclass(frozen=True, slots=True)
class LambdaHead:
    """The start of an arrow lambda's parameters, lowered to `lambda `: the `(` of a
    list, or nothing before a single name."""

    span: Span


@dataclass(frozen=True, slots=True)
class LambdaColon:
    """The `=>` of an arrow lambda, with the `)` of its parameters if they are a
    list: lowered to `: `. ``implicit``: it has none, and this is its whole head."""

    span: Span
    implicit: bool = False


@dataclass(frozen=True, slots=True)
class WrapOpen:
    """Zero width, before an arrow lambda that needs parentheses: lowered to `(`."""

    span: Span


@dataclass(frozen=True, slots=True)
class WrapClose:
    """Zero width, after the body of a lambda that ``WrapOpen`` starts: `)`."""

    span: Span


@dataclass(frozen=True, slots=True)
class Nest:
    """The blanks (and a backslash-newline) between a header colon and the compound
    statement after it on its line, or before a clause that follows a statement on its
    line: lowered to a newline and ``indent``. A ``module`` region only."""

    span: Span
    indent: str


@dataclass(frozen=True, slots=True)
class Reindent:
    """The indentation of a clause line that lines up with a header written after `@ `
    (an empty span when there is none): lowered to ``indent``, the header's.
    A ``module`` region only."""

    span: Span
    indent: str


@dataclass(frozen=True, slots=True)
class Module:
    """A whole input (file or REPL entry); U statements are holes of ``body``."""

    span: Span
    body: PRegion  # kind="module"
    default: Mode  # U, or P after a leading `@@`


# --- U side ------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class UList:
    """Pipelines joined by `&&` and `||`, possibly in the background."""

    span: Span
    operands: tuple[PRegion, ...]  # each kind="expr", starting with a U pipeline
    ops: tuple[Literal["&&", "||"], ...]
    tail: PRegion | None  # `@ X` as last operand
    background: bool  # trailing `&`
    context: Literal[
        "stmt", "open", "capture", "result", "uncaptured", "job", "compound"
    ]


@dataclass(frozen=True, slots=True)
class UPipeline:
    """Commands joined by `|` and `|&`."""

    span: Span
    bang: bool
    elements: tuple[UCommand | Compound | UTest | Assigns | Exports, ...]
    joins: tuple[Literal["|", "|&"], ...]


@dataclass(frozen=True, slots=True)
class UCommand:
    """A command: env assignments, words (the first is the command), redirections."""

    span: Span
    assigns: tuple[EnvAssign, ...]
    words: tuple[Word, ...]
    redirects: tuple[Redir, ...]


@dataclass(frozen=True, slots=True)
class UTest:
    """`[[ … ]]` (decision 165): the operators and operands of bash's conditional
    expression, as written, and the redirections after `]]`. Which words are operators
    (`-f`, `==`) is the lowering's to say."""

    span: Span
    items: tuple[CondOp | Word, ...]
    redirects: tuple[Redir, ...] = ()


@dataclass(frozen=True, slots=True)
class CondOp:
    """An operator of `[[ … ]]` that is not a word: `&&`, `||`, `!`, `(`, `)`, `<`,
    `>`."""

    span: Span
    op: Literal["&&", "||", "!", "(", ")", "<", ">"]


@dataclass(frozen=True, slots=True)
class EnvAssign:
    span: Span
    name: str
    value: Word


@dataclass(frozen=True, slots=True)
class Assigns:
    """`NAME=value` items with no command, which assign the names (decision 209): the
    only element of its pipeline."""

    span: Span
    items: tuple[EnvAssign, ...]


@dataclass(frozen=True, slots=True)
class Body:
    """The statements of a subshell, a group or a form. When every one is a Unix
    list, ``lists`` holds them and ``region`` is None; else ``lists`` is empty and
    ``region`` is the Python text of the statements (kind="module"), the lists among
    them its holes."""

    span: Span  # between the opener and the closer or the capture flags
    lists: tuple[UList, ...]
    region: PRegion | None = None


@dataclass(frozen=True, slots=True)
class Compound:
    """`( L ; L … )` with its redirections, a subshell; `{ L ; L … }`, a group, when
    not ``subshell``: the statements run in the current context."""

    span: Span
    body: Body
    redirects: tuple[Redir, ...]
    subshell: bool = True


RedirOp = Literal["<", "<<<", ">", ">>", "&>", "&>>", "dup"]


@dataclass(frozen=True, slots=True)
class Redir:
    """A redirection; ``target`` is an fd number for `dup` (`2>&1`: fd=2, target=1)."""

    span: Span
    fd: int  # 0, 1, 2
    op: RedirOp
    target: Word | int


@dataclass(frozen=True, slots=True)
class Word:
    span: Span
    parts: tuple[WordPart, ...]


# The POSIX classes that bash and wcmatch read inside a glob class (`[[:alpha:]]`).
POSIX_CLASS = (
    r"\[:(?:alnum|alpha|ascii|blank|cntrl|digit|graph|lower|print|punct|space|upper"
    r"|word|xdigit):\]"
)

# The glob characters of an unquoted text; `[]` and an unclosed `[` are literal. A
# class is as bash reads it (`[^a]`, `[]a]`, `[[:alpha:]]`, no `/`). The runtime
# expands with the same pattern.
GLOB = re.compile(rf"[*?]|\[[!^]?+\]?+(?:{POSIX_CLASS}|[^\]/])*+\]")


@dataclass(frozen=True, slots=True)
class Lit:
    """Literal text; ``quoted=False`` leaves glob and tilde active."""

    span: Span
    text: str
    quoted: bool
    in_dq: bool

    @property
    def has_glob(self) -> bool:
        """Whether the text is unquoted and holds a glob pattern."""
        return not self.quoted and GLOB.search(self.text) is not None


@dataclass(frozen=True, slots=True)
class Var:
    """`$NAME`, `${NAME}`, `${NAME:-x}`."""

    span: Span
    name: str
    default: str | None
    in_dq: bool


@dataclass(frozen=True, slots=True)
class Status:
    """`$?` in a word."""

    span: Span
    in_dq: bool


# The streams a form captures, resolved from its flags (language reference, Capture
# flags).
Streams = frozenset[Literal["out", "err"]]
STDOUT: Streams = frozenset({"out"})
BOTH_STREAMS: Streams = frozenset({"out", "err"})
NO_STREAMS: Streams = frozenset()


@dataclass(frozen=True, slots=True)
class Capture:
    """`$(L)` or `$(L |-e)`, in a word (``in_dq`` says whether inside double quotes) or
    in P. Without flags it captures stdout. `${ L }` when not ``subshell``: the
    statements run in the current context."""

    span: Span
    body: Body
    in_dq: bool = False
    streams: Streams = STDOUT
    subshell: bool = True


@dataclass(frozen=True, slots=True)
class ProcSub:
    """`<(L)` in a word: the path of a temp file that holds what the body writes
    (decision 197)."""

    span: Span
    body: Body


@dataclass(frozen=True, slots=True)
class PySubst:
    """`@(X)` in a word."""

    span: Span
    region: PRegion
    in_dq: bool


@dataclass(frozen=True, slots=True)
class Brace:
    """A word's brace expansion (language reference, Expansion): one word per
    alternative, left to right. It stands for the whole word, each alternative being
    the parts of one word that bracex gave."""

    span: Span
    alternatives: tuple[tuple[WordPart, ...], ...]


@dataclass(frozen=True, slots=True)
class GlobQual:
    """`(N.)` at the end of a word: its glob qualifiers, as in zsh. ``text`` is what
    stands between the parentheses, the letters the scanner accepted."""

    span: Span
    text: str


WordPart = Lit | Var | Status | Capture | ProcSub | PySubst | Brace | GlobQual


@dataclass(frozen=True, slots=True)
class ResultForm:
    """`![L]`, `![A; B]` or `![L |-oe]`: lists run in turn, the value is the last
    one's; it captures nothing without flags. `$[L]` is the same node with
    ``uncaptured`` set (a flag, not a sibling: everything else reads both alike): it
    runs on the session's own streams, and has no flags."""

    span: Span
    body: Body
    streams: Streams = NO_STREAMS
    uncaptured: bool = False


@dataclass(frozen=True, slots=True)
class JobForm:
    """`!(p)` or `!(p |-O)`: one pipeline of commands, started and not waited for. It
    captures stdout and stderr unless a flag removes one."""

    span: Span
    pipeline: UPipeline
    streams: Streams = BOTH_STREAMS


@dataclass(frozen=True, slots=True)
class GlobString:
    """`g"…"` in P: the paths that its content, one word, matches; a
    list of ``Path`` for `gp"…"` (``paths``)."""

    span: Span
    word: Word
    paths: bool


@dataclass(frozen=True, slots=True)
class EnvRef:
    """`$NAME` in P; with ``how``, the `export NAME` or `local -x NAME` before the `=`
    of the Python form, which is then the target."""

    span: Span
    name: str
    how: Literal["env", "export", "local"] = "env"


@dataclass(frozen=True, slots=True)
class ExportItem:
    """`NAME` or `NAME=word` after `export` or `local -x`."""

    span: Span
    name: str
    value: Word | None


@dataclass(frozen=True, slots=True)
class Exports:
    """`export …` or `local -x …` in Unix text: a whole statement, or, for `export`,
    the only element of a pipeline that is an operand of `&&` or `||`."""

    span: Span
    how: Literal["export", "local"]
    items: tuple[ExportItem, ...]


@dataclass(frozen=True, slots=True)
class StatusRef:
    """`$?` in P."""

    span: Span


@dataclass(frozen=True, slots=True)
class UPipeRHS:
    """The U side after `|$ `."""

    span: Span
    pipeline: UPipeline


Piece = (
    Text | Hole | Pipe | Guard | Nest | Reindent | Session | PathOpen | PathClose
    | LambdaHead | LambdaColon | WrapOpen | WrapClose
)  # fmt: skip


def lone_assigns(ulist: UList) -> Assigns | None:
    """The `Assigns` that ``ulist`` is nothing but: a whole statement."""
    match ulist:
        case UList(
            operands=(
                PRegion(pieces=(Hole(node=UPipeline(elements=(Assigns() as found,))),)),
            ),
            tail=None,
        ):
            return found
    return None


def regions_in(node: object) -> list[PRegion]:
    """The ``PRegion`` s directly under ``node`` (the code inside `@(…)`, a list's
    operands, `@ X`), in source order. A region is not entered: its own holes are its
    own."""
    found: list[PRegion] = []
    _collect(node, found)
    found.sort(key=lambda region: region.span.start)
    return found


def _collect(value: object, found: list[PRegion]) -> None:
    if isinstance(value, PRegion):
        found.append(value)
    elif isinstance(value, tuple):
        for item in value:
            _collect(item, found)
    elif is_dataclass(value) and not isinstance(value, type):
        for field in fields(value):
            if field.name != "span":
                _collect(getattr(value, field.name), found)
