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

from xoxo.compiler.posmap import PosMap
from xoxo.syntax.nodes import Hole, PRegion, Text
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
    for piece in region.pieces:
        if isinstance(piece, Text):
            posmap.copy(piece.span.start, piece.text)
            parts.append(piece.text)
        else:
            name = PLACEHOLDER.format(next(names))
            holes[name] = piece
            _emit(posmap, parts, name, piece.span)
    if wrapped:
        _emit(posmap, parts, ")", Span(region.span.end, region.span.end))
    return Rewritten("".join(parts), holes, posmap)


def _emit(posmap: PosMap, parts: list[str], text: str, stands_for: Span) -> None:
    posmap.replace(stands_for, text)
    parts.append(text)
