"""The expression before a `.` as plain Python.

``shadow_of`` walks back from the `.` over one primary (an atom and its trailers) in the
tokens of the statement and rewrites each xoxo form in it as a placeholder with a fixed
type. In a stage of a value pipe, the stages before it are assignments (T8.6), as the
compiler runs them; an arrow lambda is a `lambda`, and the parameter of one that is a
stage is assigned the value. It is a function of the text and runs nothing (criterion
P1). It never walks before the statement's first token: the tokens it is given are that
statement's.

The shadow is a preamble plus ``text[start:dot] + "." + prefix``. Each xoxo form in it
is a placeholder ``__xoxo_s{n}__`` declared in the preamble with its fixed type:
``$(…)`` ``str``; ``![…]`` and ``$?`` ``Result``; ``!(…)`` ``Job``; ``$NAME`` ``str``,
or ``list[str]`` when the variable's value is a sequence (``$PATH``), which the provider
reads through ``Sources`` (analysis reads no runtime state). ``Shadow(source, line,
column, free_names, env)``: ``free_names`` are the plain names the expression reads,
which the provider declares; ``env`` maps each ``$NAME`` placeholder to its variable.
In a ``.`` stage (``|> .a.``, read as ``it.a.``), a stage with a free ``it`` or the body
of a stage lambda that reads its first parameter, the stages before it become
assignments ``__xoxo_v{k}__`` from the chain's start.

When the statement at the cursor follows header colons on its logical line, the shadow
starts with those headers as indented Python (each from its keyword to its colon; a
clause header gets a dummy opener: ``if True: pass`` before ``elif`` and ``else``,
``try: pass`` before ``except`` and ``finally``, ``match None:`` before ``case``) and
the stage lines go one level deeper per header, so a name a header binds
(``for p in ps: p.na``) is not a free name. A same-line clause before the cursor goes at
the level of the header it binds to. The headers of earlier lines that enclose the
cursor are not rendered yet (``project/backlog/agent-proposed.md``).
"""

import ast
import keyword
import re
from collections.abc import Iterator
from dataclasses import dataclass

from xoxo.completion.contexts import Nothing, Shadow
from xoxo.syntax.arrows import Arrow, arrows, parameter_names
from xoxo.syntax.keywords import CLAUSE_KEYWORDS
from xoxo.syntax.nesting import accepts
from xoxo.syntax.tokens import PAREN_OPENERS, Mode, Tok, Token

NEEDS_INFERENCE = Nothing("needs inference")

# The forms that are values in Python text, with the type of the placeholder.
_FORM_TYPES = {
    Tok.SUBST_OPEN: "str",
    Tok.PROC_OPEN: "str",
    Tok.CSUBST_OPEN: "str",
    Tok.RESULT_OPEN: "Result",
    Tok.UNCAPTURED_OPEN: "Result",
    Tok.JOB_OPEN: "Job",
    Tok.PATH_OPEN: "Path",  # a p-string, up to its zero-width `PATH_CLOSE`
    Tok.GLOB_OPEN: "list[str]",  # a g-string, up to its `GLOB_CLOSE` (`_form_type`)
}
_OPENERS = PAREN_OPENERS | {Tok.PY_OPEN, Tok.PATH_OPEN, Tok.GLOB_OPEN}
_CLOSERS = frozenset({Tok.PY_CLOSE, Tok.CLOSE, Tok.PATH_CLOSE, Tok.GLOB_CLOSE})
_PIPES = frozenset({Tok.VPIPE, Tok.LPIPE, Tok.UPIPE})
# Tokens before a statement's first word that are not part of it.
_STATEMENT_GAPS = frozenset(
    {Tok.INDENT, Tok.OPEN_P, Tok.EXPORT, Tok.NEWLINE, Tok.SEMI, Tok.COMMENT}
)
_CONSTANTS = frozenset({"None", "True", "False"})
# Tokens that end a primary, so that a `(`, `[` or `.` after them is a trailer.
_ATOM_TOKENS = frozenset({Tok.PY_STR, Tok.VAR, Tok.STATUS, Tok.SESSION})
# What cannot be inside a primary that is shadowed.
_FOREIGN = _PIPES | {Tok.PSUBST_OPEN, Tok.SUBSHELL_OPEN, Tok.BRACE_OPEN, Tok.ERROR}
# Where the first operand of a chain of value pipes starts, at the chain's depth: after
# one of these (language reference, Grammar: value pipes sit above comparisons), or
# after an opening bracket.
_BOUNDARY_TOKENS = frozenset(
    {
        Tok.STMT_U, Tok.STMT_P, Tok.OPEN_U, Tok.OPEN_P, Tok.DECORATOR_AT, Tok.INDENT,
        Tok.HEADER_COLON, Tok.NEWLINE, Tok.SEMI, Tok.AMP, Tok.EXPORT, Tok.ARROW,
    }
)  # fmt: skip
_BOUNDARY_WORDS = frozenset(
    {
        "=", "+=", "-=", "*=", "/=", "//=", "%=", "**=", "@=", "&=", "|=", "^=", ">>=",
        "<<=", ":=", ":", ",", "==", "!=", "<", "<=", ">", ">=", "not", "and", "or",
        "if", "else", "elif", "lambda", "return", "yield", "in", "is", "assert", "del",
        "while", "for",
    }
)  # fmt: skip


def shadow_of(
    text: str, cursor: int, tokens: list[Token], dot: int
) -> Shadow | Nothing:
    """The shadow of the primary that ends just before ``tokens[dot]`` (a `.`), with the
    name typed after it (up to ``cursor``); ``Nothing`` when there is no such primary
    (a keyword, an unbalanced bracket) or it holds what Python cannot read (a value pipe
    inside it, `@(…)`).

    In a stage of a value pipe that is a `.` stage (`x |> f |> .a.`) or has `it` in the
    primary (`… |> it[0].`), the stages before it are assignments (T8.6)."""
    walk = _Walk(text, tokens)
    if dot >= 1 and tokens[dot - 1].kind in _PIPES:  # `|> .`
        return _stage_shadow(text, cursor, tokens, dot, start=dot, pipe=dot - 1)
    start = walk.primary_start(dot - 1)
    if start is None:
        return NEEDS_INFERENCE
    if walk.shorthand:  # `|> .a.b().`: the primary is `it.a.b()`
        return _stage_shadow(text, cursor, tokens, dot, start=start, pipe=start - 1)
    render = _Render(text, tokens)
    expression = render.expression(start, dot, cursor)
    if expression is None:
        return NEEDS_INFERENCE
    stages = [
        (pipe, name)
        for name in render.free
        if (pipe := binding_stage(text, tokens, render.arrows, name, start)) is not None
    ]
    if stages:
        pipe, name = max(stages)  # the innermost
        return _stage_shadow(
            text, cursor, tokens, dot, start=start, pipe=pipe, parameter=name
        )
    if "it" in render.free:
        pipe = _enclosing_pipe(tokens, text, start)
        if pipe is not None:
            return _stage_shadow(text, cursor, tokens, dot, start=start, pipe=pipe)
    return render.shadow([], expression, headers=_headers(render, text, tokens, start))


def stage_pipe(text: str, tokens: list[Token], arrow: Arrow) -> int | None:
    """The index of the `|>` whose value ``arrow`` is applied to: the lambda is its
    stage, or alone in the parentheses that are."""
    if arrow.pipe is not None:
        return arrow.pipe if tokens[arrow.pipe].kind is Tok.VPIPE else None
    first = arrow.params.start if arrow.params else arrow.index
    if first < 2 or tokens[first - 2].kind is not Tok.VPIPE:
        return None
    opener = tokens[first - 1]
    if opener.kind is not Tok.PY_OPEN or text[opener.start] != "(":
        return None
    alone = arrow.end == len(tokens) or tokens[arrow.end].kind is Tok.PY_CLOSE
    return first - 2 if alone else None


def binding_stage(
    text: str, tokens: list[Token], found: list[Arrow], name: str, i: int
) -> int | None:
    """The `|>` whose value ``name`` is at ``tokens[i]``, as the first parameter of a
    stage lambda. The innermost lambda of ``found`` that binds the name decides."""
    for arrow in reversed(found):
        if arrow.index < i < arrow.end:
            names = parameter_names(text, tokens, arrow)
            if name in names:
                return stage_pipe(text, tokens, arrow) if name == names[0] else None
    return None


def header_names(text: str, tokens: list[Token]) -> frozenset[str]:
    """The names that the headers before the cursor's statement, on its logical line,
    bind (`for p in ps: p.na¦` binds `p`); empty without a header or when a header
    cannot be read."""
    if not any(t.kind is Tok.HEADER_COLON for t in tokens):
        return frozenset()
    headers = _headers(_Render(text, tokens), text, tokens, len(tokens))
    return headers.bound if headers else frozenset()


def _form_type(opener: Token) -> str:
    """The declared type of the placeholder of the form that ``opener`` opens."""
    if opener.kind is Tok.GLOB_OPEN and opener.value == "p":
        return "list[Path]"
    return _FORM_TYPES[opener.kind]


class _Walk:
    def __init__(self, text: str, tokens: list[Token]) -> None:
        self.text = text
        self.tokens = tokens
        self.shorthand = (
            False  # the primary started with the `.` of a value pipe's stage
        )

    def text_of(self, i: int) -> str:
        token = self.tokens[i]
        return self.text[token.start : token.end]

    def is_dot(self, i: int) -> bool:
        return self.tokens[i].kind is Tok.PY and self.text_of(i) == "."

    def is_name(self, i: int) -> bool:
        if self.tokens[i].kind is not Tok.PY:
            return False
        word = self.text_of(i)
        return word.isidentifier() and not (
            keyword.iskeyword(word) and word not in _CONSTANTS
        )

    def _ends_primary(self, i: int) -> bool:
        """Whether a `(`, `[` or `.` after ``tokens[i]`` continues the same primary."""
        token = self.tokens[i]
        if token.kind in _CLOSERS or token.kind in _ATOM_TOKENS:
            return True
        return token.kind is Tok.PY and (
            self.is_name(i) or self.text_of(i)[:1].isdigit()
        )

    def _opener_of(self, i: int) -> int | None:
        """The index of the opener that the closer at ``i`` closes."""
        depth = 0
        for j in range(i, -1, -1):
            kind = self.tokens[j].kind
            if kind in _CLOSERS:
                depth += 1
            elif kind in _OPENERS:
                depth -= 1
                if depth == 0:
                    return j
        return None

    def primary_start(self, i: int) -> int | None:
        """The index of the first token of the primary that ends at ``tokens[i]``. When
        it starts with the `.` of a value pipe's stage (`|> .a.b`), that dot's index,
        and ``shorthand`` is set."""
        while i >= 0:
            token = self.tokens[i]
            if token.kind in _CLOSERS:
                j = self._opener_of(i)
                if j is None:
                    return None
                opener = self.tokens[j]
                if opener.kind is Tok.PY_OPEN:
                    call = self.text_of(j) in "(["
                    if call and j >= 1 and self._ends_primary(j - 1):
                        i = j - 1
                        continue
                    return j
                return j if opener.kind in _FORM_TYPES else None
            if token.kind in _ATOM_TOKENS or (
                token.kind is Tok.PY and self.text_of(i)[:1].isdigit()
            ):
                return i
            if not self.is_name(i):
                return None
            if i >= 1 and self.is_dot(i - 1):
                if i >= 2 and self._ends_primary(i - 2):
                    i -= 2
                    continue
                if i >= 2 and self.tokens[i - 2].kind is Tok.VPIPE:
                    self.shorthand = True  # `|> .a`: the shorthand of a value pipe
                    return i - 1
                return None
            return i
        return None


class _Render:
    """Token ranges as Python source, with the placeholders they need and the free
    names they read. One instance per shadow: the placeholders are numbered in the
    order the ranges are rendered."""

    def __init__(self, text: str, tokens: list[Token]) -> None:
        self.text = text
        self.tokens = tokens
        self.walk = _Walk(text, tokens)
        self.arrows = arrows(text, tokens)
        self.placeholders: list[tuple[str, str]] = []  # (name, declared type)
        self.env: list[tuple[str, str]] = []  # (placeholder, variable)
        self.free: list[str] = []
        self.bound: frozenset[str] = frozenset()  # names that the line's headers bind

    def _placeholder(self) -> str:
        return f"__xoxo_s{len(self.placeholders) + len(self.env)}__"

    def expression(self, start: int, dot: int, cursor: int) -> str | None:
        """The primary ``tokens[start:dot]``, a `.` and the prefix typed after it."""
        body = self.range(start, dot)
        if body is None:
            return None
        prefix = self.text[self.tokens[dot].end : cursor]
        return body + self.text[self.tokens[dot].start : self.tokens[dot].end] + prefix

    def range(self, start: int, end: int) -> str | None:
        """The source of ``tokens[start:end]``; None if it holds what Python cannot
        read."""
        tokens = self.tokens
        if start >= end:
            return ""
        parts: list[str] = []
        pos = tokens[start].start
        bound: set[str] = set()  # names bound by `for … in` and `lambda …:` here
        binding: str | None = None  # "for" until `in`, "lambda" until `:`
        free: list[str] = []
        # the arrow lambdas that are in the range, by their first token and by the
        # last one of their parameters (`=>` when implicit)
        inside = [a for a in self.arrows if start <= a.index < end]
        heads = {a.params.start if a.params else a.index: a for a in inside}
        colons = {a.params.stop - 1 if a.params else a.index: a for a in inside}
        wrapped = {a.index for a in inside if self._wraps(a)}
        closes = {min(a.end, end) for a in inside if a.index in wrapped}
        i = start
        while i < end:
            token = tokens[i]
            kind = token.kind
            if i in closes:
                parts += [self.text[pos : tokens[i - 1].end], ")"]
                pos = tokens[i - 1].end
            if head := heads.get(i):
                wrap = "(" if head.index in wrapped else ""
                implicit = "" if head.params else " _=None"
                space = " " if head.params else ""
                parts += [
                    self.text[pos : token.start],
                    f"{wrap}lambda{implicit}{space}",
                ]
                pos = token.start
                bound.update(parameter_names(self.text, tokens, head))
                if len(head.params) > 1:  # without their parentheses
                    pos = token.end
            if arrow := colons.get(i):
                if arrow.params:
                    last = token.start if len(arrow.params) > 1 else token.end
                    parts.append(self.text[pos:last])
                parts.append(": ")
                i = arrow.index + 1
                pos = tokens[i].start if i < len(tokens) else len(self.text)
                continue
            if kind in _FORM_TYPES:
                closer = _closer_of(tokens, i)
                if closer is None or closer >= end:
                    return None
                name = self._placeholder()
                self.placeholders.append((name, _form_type(token)))
                parts += [self.text[pos : token.start], name]
                pos = tokens[closer].end
                i = closer + 1
                continue
            if kind is Tok.SESSION:
                name = self._placeholder()
                self.placeholders.append((name, "AtSession"))
                parts += [self.text[pos : token.start], name]
                pos = token.end
            elif kind in (Tok.VAR, Tok.STATUS):
                name = self._placeholder()
                if kind is Tok.STATUS:
                    self.placeholders.append((name, "Result"))
                else:
                    self.env.append((name, str(token.value)))
                parts += [self.text[pos : token.start], name]
                pos = token.end
            elif kind in _FOREIGN:
                return None
            elif kind is Tok.PY:
                word = self.walk.text_of(i)
                if word in ("for", "lambda"):
                    binding = word
                elif (binding == "for" and word == "in") or (
                    binding == "lambda" and word == ":"
                ):
                    binding = None
                elif self.walk.is_name(i):
                    if binding is not None:
                        bound.add(word)
                    elif not self._attribute_or_keyword(i, start):
                        free.append(word)
            i += 1
        parts.append(self.text[pos : tokens[end - 1].end])
        if end in closes:
            parts.append(")")
        self.free += [n for n in free if n not in bound]
        return "".join(parts)

    def _wraps(self, arrow: Arrow) -> bool:
        """Whether its `lambda` needs parentheses, as the compiler writes them: a stage,
        or parameters over several lines."""
        if arrow.pipe is not None:
            return True
        if not arrow.params:
            return False
        first, last = (self.tokens[arrow.params[0]], self.tokens[arrow.params[-1]])
        return "\n" in self.text[first.start : last.end]

    def _attribute_or_keyword(self, i: int, start: int) -> bool:
        if i > start and self.walk.is_dot(i - 1):
            return True
        tokens = self.tokens
        return (
            i + 1 < len(tokens)
            and tokens[i + 1].kind is Tok.PY
            and self.walk.text_of(i + 1) == "="
            and i > start
            and self.walk.text_of(i - 1) in ("(", ",")
        )

    def shadow(
        self,
        lines: list[str],
        expression: str,
        *,
        drop: str = "",
        headers: "_Headers | None" = None,
    ) -> Shadow:
        """The shadow with ``lines`` (assignments) before the final ``expression``;
        ``drop`` is a name that is not free (`it`, bound by the pipe). With
        ``headers``, they come first and the rest is one level deeper per header."""
        header: list[str] = []
        before: list[str] = []
        if headers is not None:
            indent = "    " * headers.depth
            before = headers.lines
            lines = [indent + line for line in lines]
            expression = indent + expression
            self.bound = headers.bound
        imported = sorted({t for _, t in self.placeholders if t in ("Job", "Result")})
        if imported:
            header.append(f"from xoxo.runtime.types import {', '.join(imported)}")
        if any("Path" in t for _, t in self.placeholders):
            header.append("from pathlib import Path")
        if any(t == "AtSession" for _, t in self.placeholders):
            header.append("from xoxo.runtime.at_session import AtSession")
        header += [f"{name}: {declared}" for name, declared in self.placeholders]
        source = "\n".join([*header, *before, *lines, expression])
        line = source.count("\n") + 1
        column = len(source) - (source.rfind("\n") + 1)
        free = tuple(
            dict.fromkeys(n for n in self.free if n != drop and n not in self.bound)
        )
        return Shadow(source, line, column, free, tuple(self.env))


# --- the headers of the line (M9) ---------------------------------------

# What a clause header needs before it to be Python, at its indentation.
_DUMMY_OPENERS = {
    "elif": "if True: pass",
    "else": "if True: pass",
    "except": "try: pass",
    "finally": "try: pass",
    "case": "match None:",
}


@dataclass(frozen=True, slots=True)
class _Headers:
    lines: list[str]  # the headers as indented Python (and the stages of their pipes)
    depth: int  # the indentation level of what follows them
    bound: frozenset[str]  # the names they bind


def _headers(
    render: _Render, text: str, tokens: list[Token], before: int
) -> _Headers | None:
    """The headers whose colon precedes ``tokens[before]`` on the logical line, as
    indented Python; None without one, or when one is not Python that can be read (a
    foreign form, a `$ ` list, a value pipe in a bracket)."""
    if not any(t.kind is Tok.HEADER_COLON for t in tokens[:before]):
        return None
    marks = (len(render.placeholders), len(render.env), len(render.free))
    headers = _render_headers(render, text, tokens, before)
    if headers is None:  # leave no trace of the headers in the placeholders
        del render.placeholders[marks[0] :], render.env[marks[1] :]
        del render.free[marks[2] :]
    return headers


@dataclass(slots=True)
class _Open:
    """A header of the line that is still open: its kind, the indentation level of its
    line, its last clause, and how many shadow lines end with its own."""

    kind: str
    level: int
    last: str | None
    mark: int


def _statements(
    text: str, tokens: list[Token], before: int
) -> list[tuple[int, int | None]]:
    """The statements of the line before ``tokens[before]``, each as the index of its
    first word and of its header colon (None: a statement that is not a header). A
    clause after a statement (`if a: x() else:`) starts a statement."""
    result: list[tuple[int, int | None]] = []
    j = 0
    while j < before:
        while j < before and tokens[j].kind in _STATEMENT_GAPS:
            j += 1
        if j >= before:
            break
        start, colon, k = j, None, j
        while k < before:
            kind = tokens[k].kind
            if kind is Tok.HEADER_COLON:
                colon = k
                k += 1
                break
            if kind in (Tok.NEWLINE, Tok.SEMI) or (
                k > start and _starts_clause(text, tokens, k)
            ):
                break
            k += 1
        result.append((start, colon))
        j = k
    return result


def _starts_clause(text: str, tokens: list[Token], i: int) -> bool:
    """Whether ``tokens[i]`` is a clause word that starts a statement: `else` only
    with its colon, so that `x if c else y` is unchanged."""
    word = text[tokens[i].start : tokens[i].end]
    if tokens[i].kind is not Tok.PY or word not in CLAUSE_KEYWORDS:
        return False
    return word != "else" or (
        i + 1 < len(tokens) and tokens[i + 1].kind is Tok.HEADER_COLON
    )


def _render_headers(
    render: _Render, text: str, tokens: list[Token], before: int
) -> _Headers | None:
    lines: list[str] = []
    level = 0
    opened: list[_Open] = []
    after_colon = False  # the previous statement was a header
    for number, (start, colon) in enumerate(_statements(text, tokens, before)):
        if colon is None:
            after_colon = False
            continue
        word = text[tokens[start].start : tokens[start].end]
        rendered = _render_header(render, text, tokens, start, colon)
        if rendered is None:
            return None
        stages, header = rendered
        if word in CLAUSE_KEYWORDS and number > 0 and not after_colon:
            # a clause after a statement: the innermost header that takes it, after a
            # `pass` body; the headers it closes are dropped
            found = next(
                (
                    i
                    for i in range(len(opened) - 1, -1, -1)
                    if accepts(opened[i].kind, opened[i].last, word)
                ),
                None,
            )
            if found is None:
                return None
            target = opened[found]
            del lines[target.mark :], opened[found + 1 :]
            lines.append("    " * (target.level + 1) + "pass")
            target.last = word
            level = target.level
            lines += ["    " * level + line for line in (*stages, header)]
            target.mark = len(lines)
            level += 1
            after_colon = True
            continue
        indent = "    " * level
        kind = word
        if word in _DUMMY_OPENERS:
            lines.append(indent + _DUMMY_OPENERS[word])
            kind = _DUMMY_OPENERS[word].split()[0]
            if word == "case":
                level += 1
                indent = "    " * level
        elif word == "async" and start + 1 < colon:
            kind = text[tokens[start + 1].start : tokens[start + 1].end]
        lines += [indent + line for line in (*stages, header)]
        opened.append(
            _Open(kind, level, word if word in CLAUSE_KEYWORDS else None, len(lines))
        )
        level += 1
        after_colon = True
    source = "\n".join([*lines, "    " * level + "pass"])
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return None
    return _Headers(lines, level, _bound_names(tree))


def _render_header(
    render: _Render, text: str, tokens: list[Token], start: int, colon: int
) -> tuple[list[str], str] | None:
    """One header ``tokens[start:colon + 1]`` as source, with the assignments of the
    stages of a value pipe in it (the pipe's chain is replaced by its last value)."""
    pipes = [j for j in range(start, colon) if tokens[j].kind in _PIPES]
    if not pipes:
        body = render.range(start, colon + 1)
        return None if body is None else ([], body)
    depth = 0
    for j in range(start, colon):
        if tokens[j].kind in _OPENERS:
            depth += 1
        elif tokens[j].kind in _CLOSERS:
            depth -= 1
        elif depth > 0 and tokens[j].kind in _PIPES:
            return None  # a pipe in brackets: not a chain of the header
    first, chain = _chain(tokens, text, pipes[-1])
    if first <= start:
        return None
    # the colon closes the last stage, as a pipe would
    stages = _chain_lines(render, first, [*chain, colon])
    keyword_part = render.range(start, first)
    if stages is None or keyword_part is None:
        return None
    return stages[:-1], f"{keyword_part} __xoxo_v{len(chain)}__:"


_SCOPES = (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


def _bound_names(tree: ast.AST) -> frozenset[str]:
    """The names that the statements of ``tree`` bind, as the headers do. A lambda's
    parameters and a comprehension's targets are local to it; a ``:=`` target inside a
    comprehension binds in the enclosing scope (PEP 572)."""
    names: set[str] = set()
    _collect(tree, names, comprehension=False)
    return frozenset(
        n for n in names if n and n != "it" and not n.startswith("__xoxo_")
    )


def _collect(node: ast.AST, names: set[str], *, comprehension: bool) -> None:
    if isinstance(node, ast.Lambda):
        return  # its parameters, and a `:=` in its body, are its own
    inside = comprehension or isinstance(node, _SCOPES)
    if inside:
        if isinstance(node, ast.NamedExpr) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
    elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
        names.add(node.id)
    elif isinstance(node, ast.arg):
        names.add(node.arg)
    elif isinstance(
        node,
        ast.ExceptHandler
        | ast.FunctionDef
        | ast.AsyncFunctionDef
        | ast.ClassDef
        | ast.MatchAs
        | ast.MatchStar,
    ):
        names.add(node.name or "")
    elif isinstance(node, ast.MatchMapping):
        names.add(node.rest or "")
    for child in ast.iter_child_nodes(node):
        _collect(child, names, comprehension=inside)


def _closer_of(tokens: list[Token], i: int) -> int | None:
    """The index of the closer of the form opened at ``tokens[i]``."""
    depth = 0
    for j in range(i, len(tokens)):
        kind = tokens[j].kind
        if kind in _OPENERS:
            depth += 1
        elif kind in _CLOSERS:
            depth -= 1
            if depth == 0:
                return j
    return None


# --- value pipes (T8.6) -------------------------------------------------------------


def _is_boundary(tokens: list[Token], text: str, i: int) -> bool:
    token = tokens[i]
    if token.kind in _BOUNDARY_TOKENS:
        return True
    return token.kind is Tok.PY and text[token.start : token.end] in _BOUNDARY_WORDS


def _leftward(tokens: list[Token], found: list[Arrow], origin: int) -> Iterator[int]:
    """The indices left of ``origin``, nearest first. A stage lambda that ends before
    ``origin`` is crossed whole, to its pipe: what its body holds bounds nothing."""
    pipes: dict[int, int] = {}  # of the outermost lambda over each index
    for arrow in found:
        if arrow.pipe is not None and arrow.end <= origin:
            for j in range(arrow.pipe + 1, arrow.end):
                pipes.setdefault(j, arrow.pipe)
    j = origin - 1
    while j >= 0:
        j = pipes.get(j, j)
        yield j
        j -= 1


def _enclosing_pipe(tokens: list[Token], text: str, start: int) -> int | None:
    """The `|>` that binds `it` at ``tokens[start]``: the nearest one to its left at its
    own level of brackets, leaving the brackets that hold it, and stopping at a boundary
    of the expression."""
    level = 0
    for j in _leftward(tokens, arrows(text, tokens), start):
        kind = tokens[j].kind
        if kind in _CLOSERS:
            level += 1
        elif kind in _OPENERS:
            level = max(0, level - 1)  # leaving the brackets that hold `it` is fine
        elif level == 0:
            if kind in _PIPES:
                return j if kind is Tok.VPIPE else None
            if _is_boundary(tokens, text, j):
                return None
    return None


def _chain(tokens: list[Token], text: str, pipe: int) -> tuple[int, list[int]]:
    """The start of the first operand and the indices of the pipes of the chain that
    ``tokens[pipe]`` ends, in order: the pipes to its left at its level, up to a
    boundary or an opening bracket."""
    pipes = [pipe]
    level = 0
    start = 0
    for j in _leftward(tokens, arrows(text, tokens), pipe):
        kind = tokens[j].kind
        if kind in _CLOSERS:
            level += 1
        elif kind in _OPENERS:
            if level == 0:
                start = j + 1
                break
            level -= 1
        elif level == 0:
            if kind in _PIPES:
                pipes.append(j)
            elif _is_boundary(tokens, text, j):
                start = j + 1
                break
    pipes.reverse()
    return start, pipes


def _stage_shadow(
    text: str,
    cursor: int,
    tokens: list[Token],
    dot: int,
    *,
    start: int,
    pipe: int,
    parameter: str | None = None,
) -> Shadow | Nothing:
    """The shadow of a primary in the stage after ``tokens[pipe]`` (a `|>`): the chain
    of stages before it as assignments, `it` bound to the last value, then the primary
    (``start`` is its first token; a `.` that is the stage's own is read as `it.`).
    With ``parameter``, the primary is in a stage lambda's body: that name is bound to
    the value instead.

        A |> f |> .m() |> it[0].¦   →   __xoxo_v0__ = A
                                        __xoxo_v1__ = f(__xoxo_v0__)
                                        __xoxo_v2__ = __xoxo_v1__.m()
                                        it = __xoxo_v2__
                                        it[0].
    """
    if tokens[pipe].kind is not Tok.VPIPE:
        return NEEDS_INFERENCE
    first, pipes = _chain(tokens, text, pipe)
    render = _Render(text, tokens)
    headers = _headers(render, text, tokens, start)
    lines = _chain_lines(render, first, pipes)
    if lines is None:
        return NEEDS_INFERENCE
    prefix = text[tokens[dot].end : cursor]
    if start == dot:  # `|> .`: the dot that is typed
        expression = "it." + prefix
    else:
        known = len(render.free)
        body = render.range(start, dot)
        if parameter is not None:
            lines[-1] = f"{parameter} = __xoxo_v{len(pipes) - 1}__"
            render.free[known:] = [n for n in render.free[known:] if n != parameter]
        if body is None:
            return NEEDS_INFERENCE
        shorthand = start == pipe + 1 and render.walk.is_dot(start)
        expression = ("it" if shorthand else "") + body + "." + prefix
    return render.shadow(lines, expression, drop="it", headers=headers)


_SIMPLE = re.compile(r"[A-Za-z_][\w.]*")


def _chain_lines(render: _Render, first: int, pipes: list[int]) -> list[str] | None:
    """The assignments of the operand and of the stages before the last pipe, then the
    binding of `it` to the last value."""
    tokens = render.tokens
    lines: list[str] = []
    if (
        tokens[pipes[0]].mode is Mode.U
    ):  # a Unix pipeline on the left: its text (language reference, Operators)
        lines.append("__xoxo_v0__: str")
    else:
        operand = render.range(first, pipes[0])
        if not operand:
            return None
        lines.append(f"__xoxo_v0__ = {operand}")
    for j, pipe in enumerate(pipes[:-1]):
        value, new = f"__xoxo_v{j}__", f"__xoxo_v{j + 1}__"
        kind = tokens[pipe].kind
        if kind is Tok.UPIPE or (kind is Tok.LPIPE and tokens[pipe].mode is Mode.U):
            lines.append(
                f"{new}: str"
            )  # a Unix pipeline's text, as the next `|>` sees it
            continue
        known = len(render.free)
        stage = render.range(pipe + 1, pipes[j + 1])
        if not stage:
            return None
        if kind is Tok.LPIPE:  # `f <| x`: f applied to x
            lines.append(f"{new} = {value}({stage})")
        elif render.walk.is_dot(pipe + 1):  # `.m()`: `it.m()`
            lines.append(f"{new} = {value}{stage}")
        elif any(a.pipe == pipe for a in render.arrows):  # a stage lambda, wrapped
            lines.append(f"{new} = {stage}({value})")
        elif "it" in render.free[known:]:
            lines += [f"it = {value}", f"{new} = {stage}"]
        else:  # a function applied to the value
            function = stage if _SIMPLE.fullmatch(stage) else f"({stage})"
            lines.append(f"{new} = {function}({value})")
    lines.append(f"it = __xoxo_v{len(pipes) - 1}__")
    return lines
