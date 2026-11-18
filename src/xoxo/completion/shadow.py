"""The expression before a `.` as plain Python (ARCHITECTURE.md §13.9).

``shadow_of`` walks back from the `.` over one primary (an atom and its trailers) in the
tokens of the statement and rewrites each xoxo form in it as a placeholder with a fixed
type. In a stage of a value pipe, the stages before it are assignments (T8.6), as the
compiler runs them. It is a function of the text and runs nothing (criterion P1). It
never walks before the statement's first token: the tokens it is given are that
statement's.
"""

import keyword
import re

from xoxo.completion.contexts import Nothing, Shadow
from xoxo.syntax.tokens import PAREN_OPENERS, Mode, Tok, Token

NEEDS_INFERENCE = Nothing("needs inference")

# The forms that are values in Python text, with the type of the placeholder.
_FORM_TYPES = {Tok.SUBST_OPEN: "str", Tok.RESULT_OPEN: "Result", Tok.JOB_OPEN: "Job"}
_OPENERS = PAREN_OPENERS | {Tok.PY_OPEN}
_CLOSERS = frozenset({Tok.PY_CLOSE, Tok.CLOSE})
_PIPES = frozenset({Tok.VPIPE, Tok.LPIPE, Tok.UPIPE})
_CONSTANTS = frozenset({"None", "True", "False"})
# Tokens that end a primary, so that a `(`, `[` or `.` after them is a trailer.
_ATOM_TOKENS = frozenset({Tok.PY_STR, Tok.VAR, Tok.STATUS})
# What cannot be inside a primary that is shadowed.
_FOREIGN = _PIPES | {Tok.PSUBST_OPEN, Tok.GROUP_OPEN, Tok.ERROR}
# Where the first operand of a chain of value pipes starts, at the chain's depth: after
# one of these (S§3.1: value pipes sit above comparisons), or after an opening bracket.
_BOUNDARY_TOKENS = frozenset(
    {
        Tok.STMT_U, Tok.STMT_P, Tok.OPEN_U, Tok.OPEN_P, Tok.DECORATOR_AT, Tok.INDENT,
        Tok.HEADER_COLON, Tok.NEWLINE, Tok.SEMI, Tok.AMP,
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
    if "it" in render.free:
        pipe = _enclosing_pipe(tokens, text, start)
        if pipe is not None:
            return _stage_shadow(text, cursor, tokens, dot, start=start, pipe=pipe)
    return render.shadow([], expression)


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
        self.placeholders: list[tuple[str, str]] = []  # (name, declared type)
        self.env: list[tuple[str, str]] = []  # (placeholder, variable)
        self.free: list[str] = []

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
        i = start
        while i < end:
            token = tokens[i]
            kind = token.kind
            if kind in _FORM_TYPES:
                closer = _closer_of(tokens, i)
                if closer is None or closer >= end:
                    return None
                name = self._placeholder()
                self.placeholders.append((name, _FORM_TYPES[kind]))
                parts += [self.text[pos : token.start], name]
                pos = tokens[closer].end
                i = closer + 1
                continue
            if kind in (Tok.VAR, Tok.STATUS):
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
        self.free += [n for n in free if n not in bound]
        return "".join(parts)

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

    def shadow(self, lines: list[str], expression: str, *, drop: str = "") -> Shadow:
        """The shadow with ``lines`` (assignments) before the final ``expression``;
        ``drop`` is a name that is not free (`it`, bound by the pipe)."""
        header: list[str] = []
        imported = sorted({t for _, t in self.placeholders if t in ("Job", "Result")})
        if imported:
            header.append(f"from xoxo.runtime.types import {', '.join(imported)}")
        header += [f"{name}: {declared}" for name, declared in self.placeholders]
        source = "\n".join([*header, *lines, expression])
        line = source.count("\n") + 1
        column = len(source) - (source.rfind("\n") + 1)
        free = tuple(dict.fromkeys(n for n in self.free if n != drop))
        return Shadow(source, line, column, free, tuple(self.env))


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


def _enclosing_pipe(tokens: list[Token], text: str, start: int) -> int | None:
    """The `|>` that binds `it` at ``tokens[start]``: the nearest one to its left at its
    own level of brackets, leaving the brackets that hold it, and stopping at a boundary
    of the expression."""
    level = 0
    for j in range(start - 1, -1, -1):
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
    for j in range(pipe - 1, -1, -1):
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
    text: str, cursor: int, tokens: list[Token], dot: int, *, start: int, pipe: int
) -> Shadow | Nothing:
    """The shadow of a primary in the stage after ``tokens[pipe]`` (a `|>`): the chain
    of stages before it as assignments, `it` bound to the last value, then the primary
    (``start`` is its first token; a `.` that is the stage's own is read as `it.`).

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
    lines = _chain_lines(render, first, pipes)
    if lines is None:
        return NEEDS_INFERENCE
    prefix = text[tokens[dot].end : cursor]
    if start == dot:  # `|> .`: the dot that is typed
        expression = "it." + prefix
    else:
        body = render.range(start, dot)
        if body is None:
            return NEEDS_INFERENCE
        shorthand = start == pipe + 1 and render.walk.is_dot(start)
        expression = ("it" if shorthand else "") + body + "." + prefix
    return render.shadow(lines, expression, drop="it")


_SIMPLE = re.compile(r"[A-Za-z_][\w.]*")


def _chain_lines(render: _Render, first: int, pipes: list[int]) -> list[str] | None:
    """The assignments of the operand and of the stages before the last pipe, then the
    binding of `it` to the last value."""
    tokens = render.tokens
    lines: list[str] = []
    if tokens[pipes[0]].mode is Mode.U:  # a Unix pipeline on the left: its text (S§3.2)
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
        elif "it" in render.free[known:]:
            lines += [f"it = {value}", f"{new} = {stage}"]
        else:  # a function applied to the value
            function = stage if _SIMPLE.fullmatch(stage) else f"({stage})"
            lines.append(f"{new} = {function}({value})")
    lines.append(f"it = __xoxo_v{len(pipes) - 1}__")
    return lines
