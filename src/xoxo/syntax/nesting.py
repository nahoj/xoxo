"""The nesting plan of one-line nested blocks (ARCHITECTURE.md §8.1, decisions 91-93).

``plan`` reads the parser's tokens and says on which depth each logical line goes and
where a compound statement that follows a header colon starts a line of its own. It
never decides a mode and never reports what Python reports: only decision 93's error is
its own. A text with no nest point has an empty plan.
"""

import itertools
from collections.abc import Mapping
from dataclasses import dataclass, field

from xoxo.syntax.diagnostics import Diagnostic
from xoxo.syntax.keywords import CLAUSE_KEYWORDS
from xoxo.syntax.source import Span
from xoxo.syntax.tokens import Tok, Token

_LOOPS = frozenset({"for", "while"})
_STATEMENT_MARKERS = (Tok.STMT_U, Tok.STMT_P)


@dataclass(frozen=True, slots=True)
class NestPlan:
    """What the parser needs to nest a text. ``nests`` maps the index (in the token
    list given to ``plan``) of a header colon that is a nest point to (the depth of the
    statement after it, the indentation text of its line); ``shifts`` maps the index of
    the first token of a logical line to its depth, when that is more than 0."""

    nests: Mapping[int, tuple[int, str]] = field(default_factory=dict)
    shifts: Mapping[int, int] = field(default_factory=dict)
    diagnostics: tuple[Diagnostic, ...] = ()


@dataclass(slots=True)
class _Slot:
    """A header still open at a width: it may take a clause."""

    kind: str  # the compound keyword (`async`'s is the word after it)
    depth: int
    start: int  # source offset of its keyword (for the message's line number)
    last: str | None = None  # the last clause it took


@dataclass(slots=True)
class _Level:
    """The lines at one width, like an entry of Python's indentation stack."""

    width: int
    base: int  # the depth of an ordinary line here
    slots: list[_Slot] = field(default_factory=list)
    open_block: bool = False  # the last line here ended with a header colon
    inner: int = 0  # the depth of that line's innermost header


@dataclass(slots=True)
class _Statement:
    marker: int  # token index of its STMT_U / STMT_P
    kind: str  # the compound keyword when it is a header, else ""
    colon: int  # token index of its HEADER_COLON, or -1
    after_colon: bool  # it follows a header colon on its line
    depth: int = 0


def plan(text: str, tokens: list[Token]) -> NestPlan:
    """The nesting plan of ``text`` from its parser tokens (no ``CONT``)."""
    nests: dict[int, tuple[int, str]] = {}
    shifts: dict[int, int] = {}
    diagnostics: list[Diagnostic] = []
    levels = [_Level(0, 0)]
    first = 0
    for end, token in enumerate(tokens):
        if token.kind is Tok.NEWLINE:
            _line(text, tokens, first, end, levels, nests, shifts, diagnostics)
            first = end + 1
    _line(text, tokens, first, len(tokens), levels, nests, shifts, diagnostics)
    return NestPlan(nests, shifts, tuple(diagnostics))


def _line(
    text: str,
    tokens: list[Token],
    first: int,
    end: int,
    levels: list[_Level],
    nests: dict[int, tuple[int, str]],
    shifts: dict[int, int],
    diagnostics: list[Diagnostic],
) -> None:
    """The logical line ``tokens[first:end]``: its depth, its nest points."""
    statements = _statements(text, tokens, first, end)
    if not statements:
        return  # blank, comment only, or `@@`
    indent = tokens[first].kind is Tok.INDENT
    width = _width(text, tokens[first]) if indent else 0
    while levels[-1].width > width:
        levels.pop()
    top = levels[-1]
    if top.width < width:
        base = top.inner if top.open_block else top.base
        top = _Level(width, base)
        levels.append(top)
    indent_text = text[tokens[first].start : tokens[first].end] if indent else ""

    head = statements[0]
    if head.kind in CLAUSE_KEYWORDS and head.colon >= 0:
        head.depth = _bind_clause(text, tokens, top, head, diagnostics)
    else:
        head.depth = top.base
        top.slots = [_slot(text, tokens, head)] if head.kind else []
    if head.depth > 0:
        shifts[first] = head.depth
    for previous, statement in itertools.pairwise(statements):
        if statement.after_colon and statement.kind and previous.colon >= 0:
            statement.depth = previous.depth + 1
            nests[previous.colon] = (statement.depth, indent_text)
            top.slots.append(_slot(text, tokens, statement))
    top.open_block = _last_significant(tokens, first, end) is Tok.HEADER_COLON
    top.inner = _innermost_depth(statements) if top.open_block else 0


def _innermost_depth(statements: list[_Statement]) -> int:
    """The depth of the last header of the line: the block after it is its own."""
    for statement in reversed(statements):
        if statement.colon >= 0:
            return statement.depth
    return 0


def _bind_clause(
    text: str,
    tokens: list[Token],
    level: _Level,
    head: _Statement,
    diagnostics: list[Diagnostic],
) -> int:
    """The depth of a clause line: that of the innermost open header that takes the
    clause (the slots after it close). No header takes it: Python reports it."""
    slots = level.slots
    for index in range(len(slots) - 1, -1, -1):
        slot = slots[index]
        if not _accepts(slot, head.kind):
            continue
        if head.kind == "else" and slot.kind != "if":
            outer = next((s for s in slots[:index] if _accepts(s, "else")), None)
            if outer is not None:
                diagnostics.append(_ambiguous(text, tokens, head, slot, outer))
        del slots[index + 1 :]
        slot.last = head.kind
        return slot.depth
    level.slots = [_Slot(head.kind, level.base, tokens[head.marker].start, head.kind)]
    return level.base


def _accepts(slot: _Slot, clause: str) -> bool:
    """A§8.1's accept table: whether ``slot`` can take ``clause`` now."""
    kind, last = slot.kind, slot.last
    if kind == "if":
        return last in (None, "elif") and clause in ("elif", "else")
    if kind in _LOOPS:
        return last is None and clause == "else"
    if kind == "try":
        if last is None:
            return clause in ("except", "finally")
        if last == "except":
            return clause in ("except", "else", "finally")
        return last == "else" and clause == "finally"
    return False


def _ambiguous(
    text: str, tokens: list[Token], head: _Statement, slot: _Slot, outer: _Slot
) -> Diagnostic:
    """Decision 93 (interim): this `else` goes to a loop or a `try` while an outer
    header of its line takes it too."""
    token = _keyword_token(tokens, head.marker)
    line = text.count("\n", 0, slot.start) + 1
    what = "`try` statement" if slot.kind == "try" else f"`{slot.kind}` loop"
    message = (
        f"this `else` would belong to the {what} of line {line}, "
        f"not to the `{outer.kind}`"
    )
    inner = "`try`" if slot.kind == "try" else f"`{slot.kind}` loop"
    hint = (
        f"write the {inner} on its own line for its `else`, "
        f"or the body of the `{outer.kind}` on the next lines"
    )
    return Diagnostic(Span(token.start, token.end), message, hint)


def _statements(
    text: str, tokens: list[Token], first: int, end: int
) -> list[_Statement]:
    markers = [i for i in range(first, end) if tokens[i].kind in _STATEMENT_MARKERS]
    result: list[_Statement] = []
    for position, marker in enumerate(markers):
        stop = markers[position + 1] if position + 1 < len(markers) else end
        colon = next(
            (i for i in range(marker, stop) if tokens[i].kind is Tok.HEADER_COLON), -1
        )
        kind = _header_kind(text, tokens, marker, stop) if colon >= 0 else ""
        after = marker > first and tokens[marker - 1].kind is Tok.HEADER_COLON
        result.append(_Statement(marker, kind, colon, after))
    return result


def _keyword_token(tokens: list[Token], marker: int) -> Token:
    """The first word of the statement at ``marker`` (after an `@ ` sigil)."""
    i = marker + 1
    if tokens[i].kind is Tok.OPEN_P:
        i += 1
    return tokens[i]


def _header_kind(text: str, tokens: list[Token], marker: int, stop: int) -> str:
    """The keyword of a header; for `async`, the word after it."""
    i = marker + 1
    if tokens[i].kind is Tok.OPEN_P:
        i += 1
    word = text[tokens[i].start : tokens[i].end]
    if word == "async" and i + 1 < stop:
        return text[tokens[i + 1].start : tokens[i + 1].end]
    return word


def _slot(text: str, tokens: list[Token], statement: _Statement) -> _Slot:
    return _Slot(
        statement.kind, statement.depth, _keyword_token(tokens, statement.marker).start
    )


def _width(text: str, indent: Token) -> int:
    """The width of an indentation, tabs to the next multiple of 8 (Python's rule)."""
    width = 0
    for char in text[indent.start : indent.end]:
        width = (width // 8 + 1) * 8 if char == "\t" else width + 1
    return width


def _last_significant(tokens: list[Token], first: int, end: int) -> Tok | None:
    for i in range(end - 1, first - 1, -1):
        if tokens[i].kind is not Tok.COMMENT:
            return tokens[i].kind
    return None
