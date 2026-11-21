"""The brace alternative at the cursor (ARCHITECTURE.md §13.10).

The unquoted text of the word being completed is read left to right with a stack of
open `{`. A `{` still open at the cursor makes a brace alternative: the path it names is
the word without, for each open level, the `{` and the alternatives before the current
one (`src/{main.py,ut` names `src/ut`). A `{…}` closed and left in that path is a brace
expansion with several paths: ``Closed``.

Only the `W_TEXT` tokens are read: quoted text, escapes, variables and nested forms
(`$(…)`, `@(…)`) are opaque pieces of the word. This module knows nothing of
``bracex``, which the runtime uses (the two agree on the shape of a group, not on its
details: completion only needs the alternative being typed).
"""

from dataclasses import dataclass, field, replace

from xoxo.syntax.tokens import PAREN_OPENERS, Tok, Token


@dataclass(slots=True)
class Piece:
    """A part of the word's text that the path keeps: the buffer range and its tokens
    (a `W_TEXT` token cut to the range, or the tokens of an opaque part)."""

    start: int
    end: int
    tokens: list[Token] = field(default_factory=list)

    @property
    def is_text(self) -> bool:
        return len(self.tokens) == 1 and self.tokens[0].kind is Tok.W_TEXT


@dataclass(frozen=True, slots=True)
class Alternative:
    """The cursor is in a brace alternative: ``pieces`` make up the path in order, and
    the current alternative starts at the buffer offset ``alt_start`` (the pieces that
    start before it are the head, typed outside the span)."""

    pieces: tuple[Piece, ...]
    alt_start: int


@dataclass(frozen=True, slots=True)
class _Closed:
    """A closed brace group is left in the path: several paths."""


Closed = _Closed()


@dataclass(slots=True)
class _Level:
    mark: int  # how many pieces were kept when it opened
    alt_start: int
    opener: Piece
    separated: bool = False  # a `,` or a `..` at its own level: a brace expansion


def alternative(
    text: str, tokens: list[Token], cursor: int
) -> Alternative | _Closed | None:
    """The brace alternative at ``cursor`` in the word made of ``tokens`` (None when the
    word has no open `{` and no closed group left in its path)."""
    if not any(t.kind is Tok.W_TEXT and "{" in text[t.start : t.end] for t in tokens):
        return None
    kept: list[Piece] = []
    levels: list[_Level] = []
    form: Piece | None = None  # the nested form being read
    depth = 0
    previous = ""  # the character before, in the same text token
    for token in tokens:
        if token.start >= cursor:
            break
        if form is not None or token.kind in PAREN_OPENERS:
            # `$(…)`, `@(…)`: one opaque piece, from its opener to its closer
            if form is None:
                form = Piece(token.start, token.end, [token])
                kept.append(form)
                depth = 0
            form.end = token.end
            depth += (token.kind in PAREN_OPENERS) - (token.kind is Tok.CLOSE)
            form = None if depth == 0 else form
            previous = ""
            continue
        if token.kind is not Tok.W_TEXT:
            kept.append(Piece(token.start, token.end, [token]))
            previous = ""
            continue
        for pos in range(token.start, min(token.end, cursor)):
            char = text[pos]
            if char == "{":
                levels.append(_Level(len(kept), pos + 1, _slice(token, pos, pos + 1)))
            elif char == "," and levels:
                del kept[levels[-1].mark :]
                levels[-1].alt_start = pos + 1
                levels[-1].separated = True
            elif char == "}" and levels:
                level = levels.pop()
                if level.separated:
                    kept.append(Piece(-1, -1))  # a mark that the group is in the path
                else:  # `{}` and `{x}` are plain text
                    kept.insert(level.mark, level.opener)
                    _append(kept, token, pos)
            else:
                if char == "." and previous == "." and levels:
                    levels[-1].separated = True
                _append(kept, token, pos)
            previous = char
    if any(piece.start < 0 for piece in kept):
        return Closed
    if not levels:
        return None
    return Alternative(tuple(kept), levels[-1].alt_start)


def _slice(token: Token, start: int, end: int) -> Piece:
    return Piece(start, end, [replace(token, start=start, end=end)])


def _append(kept: list[Piece], token: Token, pos: int) -> None:
    """One more character of text: it extends the last piece if that ends there."""
    if kept and kept[-1].end == pos and kept[-1].is_text:
        last = kept[-1]
        last.end = pos + 1
        last.tokens[0] = replace(last.tokens[0], end=pos + 1)
    else:
        kept.append(_slice(token, pos, pos + 1))
