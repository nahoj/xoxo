"""The nesting plan of one-line nested blocks.

``plan`` reads the parser's tokens and says where the Python text needs a new line of
its own: after a header colon that is followed by a compound statement (a *nest point*),
before a compound statement that follows a `;`,
before a clause that follows a statement on the same line, and at the start of a clause
line that lines up with a header written after `@ `. It keeps one stack like Python's
indentation stack over the rewritten text, so a clause on a later line binds to the
header at its column, as it would in the text written out. It never decides a mode and
reports only what Python cannot see (errors E1-E4): about headers that are nested or
written after `@ `, or that took a same-line clause. A text with none of these has an
empty plan.

Accept table, by the statement so far and its last clause: ``if`` and ``if … elif``
take ``elif`` and ``else``; ``for``, ``async for`` and ``while`` take ``else``; ``try``
takes ``except``, ``except*`` and ``finally``; ``try … except`` takes those and
``else``; ``try … else`` takes ``finally``; ``with``, ``def``, ``class``, ``match``,
``case`` and a statement after its ``else`` or ``finally`` take nothing.

Per line the plan looks at the head statement. After a line that ended with a header
colon it opens that header's block, whose width must be past the header's column (E3).
A clause (``elif``, ``else``, ``except``, ``finally``) binds to the entry, from the top
of the stack, whose column is the clause keyword's (none: E1; one that does not accept
it: E2), and a clause bound to an ``@ `` header is reindented to that header's
indentation. Any other line pops the entries wider than it. Each later statement of the
line is a nest point after a header colon (a ``Nest`` at the colon, indentation = the
line's plus spaces up to the header's column), a compound statement after a `;` (a
``Nest`` at the marker, indentation = the block's; a simple statement written after
the block's header colon moves to its own line first) or a same-line clause (the
innermost entry of this line that accepts it, none: E4). The errors are about the
clause keyword or the block line's first token:

- E1 "this `else` lines up with no header", hinting at the nearest header that accepts
  it;
- E2 "the `with` of line N takes no `else`" or "has its `else` already";
- E3 "the block of `for` (line N) must be indented past its column C";
- E4 "no header of this line takes `else`".

The output is ``NestPlan(nests, reindents, diagnostics)``: ``nests`` maps the token
index of a nest point's header colon (or a same-line clause's statement marker) to the
indentation of the new line, ``reindents`` the index of a clause line's first token to
its new indentation. A text with none of these has an empty plan. The parser raises
whichever of its own first error and the plan's first diagnostic starts first; the
scanner's come before both. A nested header on a continuation line of a bracketed header
takes its column on its own physical line.

The statements of a body (of a subshell, `$(`, etc.) are a text of their own: they are
planned apart from those around them, with the same stack. Columns are still counted in
the source; the indentations written out start from the body's base, the column of its
own statements (language reference, Statements in a body), so that the region of a body
parses on its own.

    if a: for f in fs: g(f)        if a:
    else: y()                      ······for f in fs: g(f)
                                   else: y()

(``·`` is a space the rewriting adds.)
"""

import itertools
from collections.abc import Mapping
from dataclasses import dataclass, field

from xoxo.syntax.diagnostics import Diagnostic
from xoxo.syntax.keywords import CLAUSE_KEYWORDS
from xoxo.syntax.source import Span
from xoxo.syntax.tokens import BODY_OPENERS, PAREN_OPENERS, Tok, Token

_LOOPS = frozenset({"for", "while"})
_STATEMENT_MARKERS = (Tok.STMT_U, Tok.STMT_P)

# The clauses a compound statement can ever take (for the wording of E2).
_TAKES = {
    "if": frozenset({"elif", "else"}),
    "for": frozenset({"else"}),
    "while": frozenset({"else"}),
    "try": frozenset({"except", "else", "finally"}),
}


@dataclass(frozen=True, slots=True)
class NestPlan:
    """What the parser needs to nest a text. ``nests`` maps the index (in the token
    list given to ``plan``) of a header colon that is a nest point, or of the statement
    marker of a same-line clause, to the indentation text of the new line;
    ``reindents`` maps the index of the first token of a clause line (its `INDENT`,
    else its marker) to its new indentation text."""

    nests: Mapping[int, str] = field(default_factory=dict)
    reindents: Mapping[int, str] = field(default_factory=dict)
    diagnostics: tuple[Diagnostic, ...] = ()


@dataclass(slots=True)
class _Entry:
    """An entry of the stack: the statement that last started at a width, like an
    entry of Python's indentation stack over the rewritten text."""

    width: int  # in the rewritten text
    column: int  # of the statement's keyword in the source (after an `@ `)
    indent: str  # the rewritten indentation text
    kind: str  # the compound keyword (`async`'s is the word after it); "" if simple
    line: int  # of the keyword, for messages
    last: str | None = None  # the last clause it took
    special: bool = False  # nested, after `@ `, or its line has a nest or a clause


@dataclass(slots=True)
class _Statement:
    marker: int  # token index of its STMT_U / STMT_P
    keyword: int  # token index of its first word (after an `@ `)
    sigil: bool  # written after `@ `
    kind: str  # the compound keyword when it is a header, else ""
    colon: int  # token index of its HEADER_COLON, or -1
    after_colon: bool  # it follows a header colon
    same_line: bool  # it follows a statement's last token: a clause
    after_semi: bool = False  # it follows a `;`


class _Plan:
    """The plan of one level: of the module's statements or of a body's."""

    def __init__(self, text: str, tokens: list[Token], base: int = 0) -> None:
        self.text = text
        self.tokens = tokens
        # A body's base: the width of its first line, and what the indentations
        # written out start from. Widths and columns are those of the source.
        self.base = base
        self.stack: list[_Entry] = []
        self.pending: _Entry | None = None  # the last line ended with its header colon
        self.nests: dict[int, str] = {}
        self.reindents: dict[int, str] = {}
        self.diagnostics: list[Diagnostic] = []

    def run(self) -> NestPlan:
        first = 0
        for end, token in enumerate(self.tokens):
            if token.kind is Tok.NEWLINE:
                self.line(first, end)
                first = end + 1
        self.line(first, len(self.tokens))
        return NestPlan(self.nests, self.reindents, tuple(self.diagnostics))

    # --- one logical line ----------------------------------------------------------

    def line(self, first: int, end: int) -> None:
        """The logical line ``tokens[first:end]``: its place on the stack, its nest
        points and same-line clauses."""
        tokens = self.tokens
        statements = self.statements(first, end)
        if not statements:
            return  # blank, comment only, or `@@`
        indented = tokens[first].kind is Tok.INDENT
        indent = self.text[tokens[first].start : tokens[first].end] if indented else ""
        width = indent_width(indent) if indented else self.base
        if self.base:
            indent = " " * max(width - self.base, 0)
        head = statements[0]
        entry: _Entry | None = None
        if head.kind in CLAUSE_KEYWORDS and head.colon >= 0:
            entry = self.bind_clause_line(head, first, width)
        else:
            self.check_block(head, width)
        if entry is None:
            entry = self.place(head, width, indent)
        if self.base and indented:
            self.reindents[first] = entry.indent
        base = next(i for i, e in enumerate(self.stack) if e is entry)
        current = entry.indent  # the rewritten indentation of the line being written
        header = entry if head.colon >= 0 else None
        suite = (
            None  # the first statement of the header's block written after its colon
        )
        for previous, statement in itertools.pairwise(statements):
            if statement.after_colon and statement.kind and previous.colon >= 0:
                current = self.nest_point(statement, current, base)
                header = self.stack[-1]
                suite = None
            elif statement.after_colon and previous.colon >= 0:
                suite = statement
            elif statement.after_semi and statement.kind not in CLAUSE_KEYWORDS:
                if statement.kind:
                    if suite is not None:  # the block moves to a line of its own
                        current = self.nest_point(suite, current, base, compound=False)
                        suite = None
                    current = self.after_semi(statement, current, base)
                    header = self.stack[-1]
            elif statement.same_line and statement.kind in CLAUSE_KEYWORDS:
                bound = self.same_line_clause(statement, base)
                if bound is not None:
                    current = bound.indent
                    header = bound
        ends_with_colon = _last_significant(tokens, first, end) is Tok.HEADER_COLON
        self.pending = header if ends_with_colon and header is not None else None

    def place(self, head: _Statement, width: int, indent: str) -> _Entry:
        """The line's first statement on the stack, as Python's indentation stack
        takes a line: entries wider than it go, one of its width is replaced."""
        stack = self.stack
        while stack and stack[-1].width > width:
            stack.pop()
        entry = self.new_entry(head, width, indent)
        if stack and stack[-1].width == width:
            stack[-1] = entry
        else:
            stack.append(entry)
        return entry

    def new_entry(self, head: _Statement, width: int, indent: str) -> _Entry:
        keyword = self.tokens[head.keyword]
        return _Entry(
            width,
            _column(self.text, keyword.start),
            indent,
            head.kind if head.kind not in CLAUSE_KEYWORDS else "",
            self.line_of(keyword),
            special=head.sigil and bool(head.kind),
        )

    def check_block(self, head: _Statement, width: int) -> None:
        """E3: the block of a nested or `@ ` header is indented past its column."""
        header = self.pending
        if header is None or not header.special or width > header.column:
            return
        column = header.column
        message = (
            f"the block of `{header.kind}` (line {header.line}) "
            f"must be indented past its column {column}"
        )
        hint = f"indent it to column {column + 4}"
        # The marker can be the last token (a line of only a continuation backslash).
        self.report(
            self.tokens[min(head.marker + 1, len(self.tokens) - 1)], message, hint
        )

    # --- clause lines --------------------------------------------------------------

    def bind_clause_line(
        self, head: _Statement, first: int, width: int
    ) -> _Entry | None:
        """A clause on a line of its own: the entry whose keyword is at its column.
        Returns the entry, or None when none takes it (E1, E2: reported when the
        plan can see more than Python does)."""
        keyword = self.tokens[head.keyword]
        column = _column(self.text, keyword.start)
        clause = head.kind
        stack = self.stack
        found = next(
            (
                i
                for i in range(len(stack) - 1, -1, -1)
                if _is_header_at(stack[i], column)
            ),
            None,
        )
        seen = head.sigil or any(entry.special for entry in stack)
        if found is None:
            if seen:
                self.report_no_header(keyword, clause, column)
            return None
        entry = stack[found]
        if not _accepts(entry, clause):
            if entry.special or head.sigil:
                self.report(keyword, _refusal(entry, clause))
            return None
        del stack[found + 1 :]
        entry.last = clause
        if width != entry.width:
            self.reindents[first] = entry.indent
        return entry

    def report_no_header(self, keyword: Token, clause: str, column: int) -> None:
        taker = next(
            (e for e in reversed(self.stack) if e.kind and _accepts(e, clause)), None
        )
        if taker is not None:
            hint = (
                f"the `{taker.kind}` of line {taker.line} "
                f"starts at column {taker.column}"
            )
        else:
            hint = "write it at the column of its header"
        self.report(keyword, f"this `{clause}` lines up with no header", hint)

    # --- later statements of the line ----------------------------------------------

    def nest_point(
        self, statement: _Statement, current: str, base: int, *, compound: bool = True
    ) -> str:
        """The statement after a header colon on a line of its own, at its column. A
        simple statement (``compound`` false) is the first of a block that a compound
        statement after a `;` joins: its entry is replaced by that one's."""
        keyword = self.tokens[statement.keyword]
        column = _column(self.text, keyword.start)
        indent = current + " " * max(column - self.base - indent_width(current), 1)
        self.mark_special(base)
        self.nests[statement.marker - 1] = indent
        self.stack.append(
            _Entry(
                indent_width(indent) + self.base,
                column,
                indent,
                statement.kind if compound else "",
                self.line_of(keyword),
                special=True,
            )
        )
        return indent

    def after_semi(self, statement: _Statement, current: str, base: int) -> str:
        """A compound statement after a `;`: a line of its own in the block of the
        statement before the `;` (indentation ``current``), its column its keyword's."""
        keyword = self.tokens[statement.keyword]
        stack = self.stack
        width = indent_width(current) + self.base
        while len(stack) > base + 1 and stack[-1].width > width:
            stack.pop()
        entry = _Entry(
            width,
            _column(self.text, keyword.start),
            current,
            statement.kind,
            self.line_of(keyword),
            special=True,
        )
        if stack[-1].width == width:
            stack[-1] = entry
        else:
            stack.append(entry)
        self.mark_special(base)
        self.nests[statement.marker] = current
        return current

    def same_line_clause(self, statement: _Statement, base: int) -> _Entry | None:
        """A clause after a statement of its line: the innermost header of the line
        that takes it; none: E4."""
        stack = self.stack
        keyword = self.tokens[statement.keyword]
        clause = statement.kind
        found = next(
            (
                i
                for i in range(len(stack) - 1, base - 1, -1)
                if stack[i].kind and _accepts(stack[i], clause)
            ),
            None,
        )
        if found is None:
            self.report(keyword, f"no header of this line takes `{clause}`")
            return None
        self.mark_special(base)
        del stack[found + 1 :]
        entry = stack[found]
        entry.last = clause
        self.nests[statement.marker] = entry.indent
        return entry

    def mark_special(self, base: int) -> None:
        for entry in self.stack[base:]:
            entry.special = True

    # --- helpers -------------------------------------------------------------------

    def report(self, token: Token, message: str, hint: str | None = None) -> None:
        self.diagnostics.append(Diagnostic(Span(token.start, token.end), message, hint))

    def line_of(self, token: Token) -> int:
        return self.text.count("\n", 0, token.start) + 1

    def statements(self, first: int, end: int) -> list[_Statement]:
        tokens = self.tokens
        markers = [i for i in range(first, end) if tokens[i].kind in _STATEMENT_MARKERS]
        result: list[_Statement] = []
        for position, marker in enumerate(markers):
            stop = markers[position + 1] if position + 1 < len(markers) else end
            colon = next(
                (i for i in range(marker, stop) if tokens[i].kind is Tok.HEADER_COLON),
                -1,
            )
            sigil = marker + 1 < stop and tokens[marker + 1].kind is Tok.OPEN_P
            keyword = min(marker + (2 if sigil else 1), len(tokens) - 1)
            kind = self.header_kind(keyword, stop) if colon >= 0 else ""
            before = tokens[marker - 1].kind if position else None
            after = before is Tok.HEADER_COLON
            same_line = position > 0 and before not in (Tok.HEADER_COLON, Tok.SEMI)
            result.append(
                _Statement(
                    marker, keyword, sigil, kind, colon, after, same_line,
                    before is Tok.SEMI,
                )
            )  # fmt: skip
        return result

    def header_kind(self, keyword: int, stop: int) -> str:
        """The keyword of a header; for `async`, the word after it."""
        tokens = self.tokens
        word = self.text[tokens[keyword].start : tokens[keyword].end]
        if word == "async" and keyword + 1 < stop:
            return self.text[tokens[keyword + 1].start : tokens[keyword + 1].end]
        return word


def plan(text: str, tokens: list[Token]) -> NestPlan:
    """The nesting plan of ``text`` from its parser tokens (no ``CONT``): that of the
    module's statements and that of each body's."""
    nests: dict[int, str] = {}
    reindents: dict[int, str] = {}
    diagnostics: list[Diagnostic] = []
    for level in levels(tokens):
        own = [tokens[i] for i in level.indices]
        if level.body and not any(t.kind in (Tok.STMT_P, Tok.EXPORT) for t in own):
            continue  # Unix lists only: no Python text to lay out
        base = level.base
        if base is None:  # every statement is on the opener's line
            base = next(
                (_column(text, t.start) for t in own if t.kind in _STATEMENT_MARKERS),
                0,
            )
        part = _Plan(text, own, base if level.body else 0).run()
        nests.update((level.indices[i], v) for i, v in part.nests.items())
        reindents.update((level.indices[i], v) for i, v in part.reindents.items())
        diagnostics += part.diagnostics
    diagnostics.sort(key=lambda d: d.span.start)
    return NestPlan(nests, reindents, tuple(diagnostics))


def open_header_column(text: str, tokens: list[Token], base: int = 0) -> int | None:
    """The column of the header whose colon ends the last logical line of ``text`` (its
    keyword, after an `@ `; for a same-line clause, the header it binds to, as the plan
    binds it), None when that line does not end with a header colon. ``tokens`` are
    the scanner's, without ``CONT``; the text may be incomplete: the line is that of
    the innermost body left open, whose base is ``base``."""
    innermost = [t for t in levels(tokens) if t.open][-1]
    state = _Plan(text, [tokens[i] for i in innermost.indices], base)
    state.run()
    return state.pending.column if state.pending is not None else None


@dataclass(slots=True)
class Level:
    """The tokens of the module, or of one body: the bodies inside it are left out,
    but for their opener and closer."""

    body: bool
    indices: list[int] = field(default_factory=list)
    base: int | None = None  # as the body's `CLOSE` says
    open: bool = True  # not closed by the end of the tokens


def levels(tokens: list[Token]) -> list[Level]:
    """The levels of ``tokens``: the module's first, then each body's, in the order
    they open."""
    found = [Level(body=False)]
    current = found[0]
    # What each `CLOSE` to come goes back to: the level around a body; the current
    # one for `@(` and `!(`.
    around: list[Level] = []
    for i, token in enumerate(tokens):
        if token.kind is Tok.CLOSE and around:
            outer = around.pop()
            if outer is not current:
                current.base = None if token.value is None else int(token.value)
                current.open = False
                current = outer
        current.indices.append(i)
        if token.kind in PAREN_OPENERS:
            around.append(current)
            if token.kind in BODY_OPENERS:
                current = Level(body=True)
                found.append(current)
    return found


def _is_header_at(entry: _Entry, column: int) -> bool:
    return bool(entry.kind) and entry.column == column


def _accepts(entry: _Entry, clause: str) -> bool:
    return accepts(entry.kind, entry.last, clause)


def accepts(kind: str, last: str | None, clause: str) -> bool:
    """The accept table (module docstring): whether a compound statement of ``kind``
    whose last clause is ``last`` (None: it has none yet) can take ``clause``."""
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


def _refusal(entry: _Entry, clause: str) -> str:
    """E2: why the header at the clause's column does not take it."""
    where = f"the `{entry.kind}` of line {entry.line}"
    if clause in _TAKES.get(entry.kind, frozenset()) and entry.last is not None:
        return f"{where} has its `{entry.last}` already"
    return f"{where} takes no `{clause}`"


def indent_width(indent: str) -> int:
    """The width of an indentation, tabs to the next multiple of 8 (Python's rule)."""
    width = 0
    for char in indent:
        width = (width // 8 + 1) * 8 if char == "\t" else width + 1
    return width


def _column(text: str, offset: int) -> int:
    """The column of ``offset`` on its physical line, tabs to the next multiple of 8."""
    return indent_width(text[text.rfind("\n", 0, offset) + 1 : offset])


def _last_significant(tokens: list[Token], first: int, end: int) -> Tok | None:
    for i in range(end - 1, first - 1, -1):
        if tokens[i].kind is not Tok.COMMENT:
            return tokens[i].kind
    return None
