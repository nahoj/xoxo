"""A ``PRegion`` as Python text, for ``ast.parse`` (ARCHITECTURE.md §9.2).

Text pieces are copied; each hole is replaced by a placeholder name, `__xh{n}__`, with
`n` from a counter that one compilation shares between its regions. A name that starts
with `__xh` is therefore reserved. An `expr` region is wrapped in parentheses, so that
the newlines and blanks that are legal inside `@(…)` stay legal. The ``PosMap`` records
where every piece came from. Nothing is parsed here.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass

from xoxo.compiler import abi
from xoxo.compiler.posmap import PosMap
from xoxo.syntax.nodes import (
    Guard,
    Hole,
    Nest,
    Pipe,
    PRegion,
    Reindent,
    Session,
    Text,
)
from xoxo.syntax.source import Span

PLACEHOLDER = "__xh{}__"
PLACEHOLDER_RE = re.compile(r"__xh\d+__")  # the same names, to find them in text


@dataclass(frozen=True, slots=True)
class Rewritten:
    """The text to parse, the hole behind each placeholder, and the position map."""

    text: str
    holes: dict[str, Hole]
    posmap: PosMap


def rewrite(region: PRegion, names: Iterator[int]) -> Rewritten:
    """``region`` as Python text; ``names`` gives the number of each placeholder."""
    posmap = PosMap()
    holes: dict[str, Hole] = {}
    parts: list[str] = []
    wrapped = region.kind == "expr"
    if wrapped:
        _emit(posmap, parts, "(", Span(region.span.start, region.span.start))
    previous: Pipe | None = None  # the piece before, when it is a `|>`
    for piece in region.pieces:
        match piece:
            case Text():
                _text(posmap, parts, piece, after_pipe=previous is not None)
            case Pipe(op=op, span=span):
                sentinel = abi.PIPE_SENTINELS[op]
                tail = " " if op == "|$" else ""
                _emit(posmap, parts, f"| {sentinel} |{tail}", span)
            case Session(span=span):
                _emit(posmap, parts, abi.SESSION, span)
            case Guard(span=span):
                _emit(posmap, parts, f"{abi.PAREN}(", span)
            case Nest(span=span, indent=indent):
                _emit(posmap, parts, "\n" + indent, span)
            case Reindent(span=span, indent=indent):
                _emit(posmap, parts, indent, span)
            case Hole():
                name = PLACEHOLDER.format(next(names))
                holes[name] = piece
                _emit(posmap, parts, name, piece.span)
        previous = piece if isinstance(piece, Pipe) and piece.op == "|>" else None
    if wrapped:
        _emit(posmap, parts, ")", Span(region.span.end, region.span.end))
    return Rewritten("".join(parts), holes, posmap)


def _text(posmap: PosMap, parts: list[str], piece: Text, *, after_pipe: bool) -> None:
    """A text piece, copied. After a `|>`, a function side that starts with `.name`
    gets the value in front of the dot (`.5` is a float, not an attribute)."""
    text = piece.text
    blanks = len(text) - len(text.lstrip(" \t"))
    dotted = text[blanks : blanks + 2]
    if after_pipe and len(dotted) == 2 and dotted[0] == "." and _starts_name(dotted[1]):
        dot = piece.span.start + blanks
        posmap.copy(piece.span.start, text[:blanks])
        parts.append(text[:blanks])
        _emit(posmap, parts, abi.IT, Span(dot, dot))
        posmap.copy(dot, text[blanks:])
        parts.append(text[blanks:])
        return
    posmap.copy(piece.span.start, text)
    parts.append(text)


def _starts_name(char: str) -> bool:
    return char == "_" or char.isalpha()


def _emit(posmap: PosMap, parts: list[str], text: str, stands_for: Span) -> None:
    posmap.replace(stands_for, text)
    parts.append(text)
