"""The names that a buffer may bind, read from the tokens of its scan.

For the prompt, which marks the names that nothing binds: a text being typed rarely
parses, so this is no scope analysis. It reads every binding of the buffer as one of the
whole buffer, and errs toward bound. ``BoundNames`` reads again only what changed (F8).
Standard library only.
"""

import keyword
from collections.abc import Iterator

from xoxo.syntax.arrows import Arrow, arrows
from xoxo.syntax.tokens import Mode, ScanResult, Tok, Token

__all__ = ["BoundNames", "bound_names"]

_ASSIGNS = frozenset(
    {"=", ":=", "+=", "-=", "*=", "/=", "//=", "%=", "**=", "@=", "&=", "|=", "^="}
    | {">>=", "<<="}
)
# A statement with one of these words: every name of it counts (the parameters of a
# `def`, the parts of `from a import b`, etc.).
_ALL_NAMES = frozenset({"def", "class", "import", "global", "nonlocal"})
_PYTHON = frozenset({Tok.PY, Tok.PY_OPEN, Tok.PY_CLOSE})


def bound_names(text: str, result: ScanResult) -> frozenset[str]:
    """The names that ``text``, whose scan is ``result``, may bind."""
    found: set[str] = set()
    for statement in _statements(result.tokens):
        found.update(_assigned(text, statement))
        words = [text[t.start : t.end] for t in statement if t.kind in _PYTHON]
        colon = any(t.kind is Tok.HEADER_COLON for t in statement)
        found.update(_bound(words, colon))
    for arrow in arrows(text, result.tokens):
        found.update(_parameters(text, result.tokens, arrow))
    return frozenset(found)


class BoundNames:
    """``bound_names``, with the names of each part of the last text kept for the next.

    A part lies between two checkpoints: no statement crosses one, and its tokens
    depend only on the scanner's state at its start and on its text.
    """

    def __init__(self) -> None:
        self._parts: dict[tuple[Mode, bool, str], frozenset[str]] = {}

    def names(self, text: str, result: ScanResult) -> frozenset[str]:
        """``bound_names(text, result)``; ``result`` is a scan of the whole ``text``."""
        parts: dict[tuple[Mode, bool, str], frozenset[str]] = {}
        # The state at the start of the part: `stmt_default`, `statement_seen`.
        offset, tokens, mode, seen = 0, 0, Mode.U, False
        for end in (*result.checkpoints, None):
            stop = len(text) if end is None else end.offset
            count = len(result.tokens) if end is None else end.tokens
            key = (mode, seen, text[offset:stop])
            found = self._parts.get(key)
            if found is None:
                found = bound_names(text, ScanResult(result.tokens[tokens:count]))
            parts[key] = found
            if end is not None:
                offset, tokens = stop, count
                mode, seen = end.stmt_default, end.statement_seen
        self._parts = parts
        return frozenset().union(*parts.values())


def _statements(tokens: list[Token]) -> Iterator[list[Token]]:
    """The tokens of each statement, cut where the next one starts."""
    statement: list[Token] = []
    for token in tokens:
        if token.kind in (Tok.STMT_P, Tok.STMT_U):
            yield statement
            statement = []
        else:
            statement.append(token)
    yield statement


def _assigned(text: str, statement: list[Token]) -> Iterator[str]:
    """What the shell's own forms bind: `NAME=word`, `$NAME = …`, `export NAME …`."""
    exporting = False
    for i, token in enumerate(statement):
        if token.kind is Tok.EXPORT:
            exporting = True
        elif token.kind is Tok.ENV_ASSIGN:
            yield text[token.start : token.end - 1]
        elif token.kind is Tok.W_TEXT and exporting:
            yield text[token.start : token.end]
        elif token.kind is Tok.VAR and i + 1 < len(statement):
            after = statement[i + 1]
            if text[after.start : after.end] in _ASSIGNS:
                yield str(token.value)


def _names(words: list[str]) -> Iterator[str]:
    return (w for w in words if w.isidentifier() and not keyword.iskeyword(w))


def _parameters(text: str, tokens: list[Token], arrow: Arrow) -> Iterator[str]:
    """What an arrow lambda binds: every name of its parameters, or `_`."""
    if not arrow.params:
        return iter(("_",))
    params = (tokens[i] for i in arrow.params)
    return _names([text[t.start : t.end] for t in params if t.kind is Tok.PY])


def _bound(words: list[str], colon: bool) -> Iterator[str]:
    """The names that the Python ``words`` of one statement bind; ``colon``: it is a
    header."""
    if not words:
        return
    if _ALL_NAMES.intersection(words) or (words[0] == "case" and colon):
        yield from _names(words)
        return
    if words[0] == "type":
        yield from _names(words[1:2])
    if words[1:2] == [":"]:  # an annotation
        yield from _names(words[:1])
    depth = 0
    for i, word in enumerate(words):
        if word in ("(", "[", "{"):
            depth += 1
        elif word in (")", "]", "}"):
            depth -= 1
        elif word == "for":
            yield from _names(_until(words, i + 1, "in"))
        elif word == "lambda":
            yield from _names(_until(words, i + 1, ":"))
        elif word == "as":  # `as x`, `as (x, y)`
            rest = words[i + 1 :]
            yield from _names(_until(rest, 1, ")") if rest[:1] == ["("] else rest[:1])
        elif word in _ASSIGNS:  # at the top, the whole left side: `(a, b) = c`
            yield from _names(words[:i] if depth == 0 else words[i - 1 : i])
        elif word == "," and depth == 0:  # `a, b`, whose `=` is not typed yet
            yield from _names(words[i - 1 : i] if i else [])


def _until(words: list[str], start: int, end: str) -> list[str]:
    """``words`` from ``start`` to the next ``end``, or to their end."""
    stop = next((i for i in range(start, len(words)) if words[i] == end), len(words))
    return words[start:stop]
