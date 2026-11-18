"""The expression before a `.` as plain Python (ARCHITECTURE.md §13.9).

``shadow_of`` walks back from the `.` over one primary (an atom and its trailers) in the
tokens of the statement and rewrites each xoxo form in it as a placeholder with a fixed
type. It is a function of the text and runs nothing (criterion P1). It never walks
before the statement's first token: the tokens it is given are that statement's.
"""

import keyword

from xoxo.completion.contexts import Nothing, Shadow
from xoxo.syntax.tokens import PAREN_OPENERS, Tok, Token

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


def shadow_of(
    text: str, cursor: int, tokens: list[Token], dot: int
) -> Shadow | Nothing:
    """The shadow of the primary that ends just before ``tokens[dot]`` (a `.`), with the
    name typed after it (up to ``cursor``); ``Nothing`` when there is no such primary
    (`|> .a`, a keyword, an unbalanced bracket) or it holds what Python cannot read (a
    value pipe, `@(…)`)."""
    start = _Walk(text, tokens).primary_start(dot - 1)
    if start is None:
        return NEEDS_INFERENCE
    return _build(text, cursor, tokens, start, dot)


class _Walk:
    def __init__(self, text: str, tokens: list[Token]) -> None:
        self.text = text
        self.tokens = tokens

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
        """The index of the first token of the primary that ends at ``tokens[i]``."""
        while i >= 0:
            token = self.tokens[i]
            if token.kind in _CLOSERS:
                j = self._opener_of(i)
                if j is None:
                    return None
                opener = self.tokens[j]
                if opener.kind is Tok.PY_OPEN:
                    trailer = (
                        self.text_of(j) in "([" and j >= 1 and self._ends_primary(j - 1)
                    )
                    if trailer:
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
                return None  # `|> .a`: the shorthand of a value pipe, not a primary
            return i
        return None


def _build(
    text: str, cursor: int, tokens: list[Token], start: int, dot: int
) -> Shadow | Nothing:
    """The source of the primary ``tokens[start:dot]``, its placeholders and names."""
    placeholders: list[tuple[str, str]] = []  # (name, declared type)
    env: list[tuple[str, str]] = []
    free: list[str] = []
    bound: set[str] = set()  # names bound by `for … in` and `lambda …:` in it
    parts: list[str] = []
    pos = tokens[start].start
    walk = _Walk(text, tokens)

    def placeholder() -> str:
        return f"__xoxo_s{len(placeholders) + len(env)}__"

    i = start
    binding: str | None = None  # "for" until `in`, "lambda" until `:`
    while i < dot:
        token = tokens[i]
        kind = token.kind
        if kind in _FORM_TYPES:
            closer = _closer_of(tokens, i)
            if closer is None or closer >= dot:
                return NEEDS_INFERENCE
            name = placeholder()
            placeholders.append((name, _FORM_TYPES[kind]))
            parts += [text[pos : token.start], name]
            pos = tokens[closer].end
            i = closer + 1
            continue
        if kind in (Tok.VAR, Tok.STATUS):
            name = placeholder()
            if kind is Tok.STATUS:
                placeholders.append((name, "Result"))
            else:
                env.append((name, str(token.value)))
            parts += [text[pos : token.start], name]
            pos = token.end
        elif kind in _FOREIGN:
            return NEEDS_INFERENCE
        elif kind is Tok.PY:
            word = text[token.start : token.end]
            if word in ("for", "lambda"):
                binding = word
            elif (binding == "for" and word == "in") or (
                binding == "lambda" and word == ":"
            ):
                binding = None
            elif walk.is_name(i):
                if binding is not None:
                    bound.add(word)
                elif not _is_attribute_or_keyword_argument(walk, i, start):
                    free.append(word)
        i += 1
    parts.append(text[pos : tokens[dot].start])
    prefix = text[tokens[dot].end : cursor]
    expression = "".join(parts) + "." + prefix
    return _shadow(
        placeholders,
        expression,
        tuple(dict.fromkeys(n for n in free if n not in bound)),
        tuple(env),
    )


def _is_attribute_or_keyword_argument(walk: _Walk, i: int, start: int) -> bool:
    if i > start and walk.is_dot(i - 1):
        return True
    tokens = walk.tokens
    return (
        i + 1 < len(tokens)
        and tokens[i + 1].kind is Tok.PY
        and walk.text_of(i + 1) == "="
        and i > start
        and walk.text_of(i - 1) in "(,"
    )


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


def _shadow(
    placeholders: list[tuple[str, str]],
    expression: str,
    free: tuple[str, ...],
    env: tuple[tuple[str, str], ...],
) -> Shadow:
    lines: list[str] = []
    imported = sorted({t for _, t in placeholders if t in ("Job", "Result")})
    if imported:
        lines.append(f"from xoxo.runtime.types import {', '.join(imported)}")
    lines += [f"{name}: {declared}" for name, declared in placeholders]
    source = "\n".join([*lines, expression])
    line = source.count("\n") + 1
    column = len(source) - (source.rfind("\n") + 1)
    return Shadow(source, line, column, free, env)
