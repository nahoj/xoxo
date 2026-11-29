"""A ``PRegion`` as Python text, for ``ast.parse``.

Text pieces are copied; each hole is replaced by a placeholder name, `__xh{n}__`, with
`n` from a counter that one compilation shares between its regions. A name that starts
with `__xh` is therefore reserved. An `expr` region is wrapped in parentheses, so that
the newlines and blanks that are legal inside `@(…)` stay legal. The ``PosMap`` records
where every piece came from. Nothing is parsed here.

The rewriting, by piece:

- a ``Hole``: the placeholder name;
- ``|>`` as ``| __xoxo_vp__ |``, ``<|`` as ``| __xoxo_lp__ |``, ``|$ `` and its hole as
  ``| __xoxo_up__ | __xh{n}__``;
- a function side that starts with ``.name`` after a value pipe: ``__xoxo_it__.name``;
- a P bracket whose contents hold a value pipe at depth 0: ``__xoxo_paren__(``, so the
  AST keeps the grouping (unwrapped in lowering);
- a newline continued by a trailing value pipe: a space;
- ``Nest(span, indent)``: a newline and ``indent``; ``Reindent(span, indent)``:
  ``indent``;
- ``Session(span)``, the ``@`` of ``@.``: ``abi.SESSION``;
- ``PathOpen(span, prefix)``, the prefix of a p-string: ``__xoxo__.path(`` and the
  prefix without its `p`; ``PathClose(span)`` (zero width): ``)``;
- a blank after a ``Hole`` when the next text starts with a letter, a digit or ``_``
  (`$(echo a)if x else y`), zero-width in the ``PosMap``;
- ``@ `` at a statement start and a leading ``@@`` are dropped, not blanked (blanking
  would indent the statement).

Every piece records a segment in the ``PosMap``; ``ast.parse`` then runs in ``exec``
mode (``eval`` for an ``expr`` region), a ``SyntaxError`` is mapped back and has its
sentinel names stripped, and each node's position is mapped (UTF-8 byte columns) before
the holes are substituted. A placeholder is replaced where it is a ``Name``; an
``EnvRef`` takes the name's context (a load, store or ``del`` target), every other hole
is load-only (``$? = 1`` is an error at the hole); a placeholder left anywhere else (a
keyword argument, a parameter, an attribute or import name, a ``match`` capture) is "a
xoxo form cannot be used here". Because value pipes are written as ``|``, Python's own
precedence gives the grouping: ``x |> len > 3`` is a comparison of the chain with 3.
Python reads a nested line as written out, so its indentation errors are about columns
the user typed."""

import re
from collections.abc import Iterator
from dataclasses import dataclass

from xoxo.compiler import abi
from xoxo.compiler.posmap import PosMap
from xoxo.syntax.nodes import (
    Guard,
    Hole,
    Nest,
    PathClose,
    PathOpen,
    Pipe,
    PRegion,
    Reindent,
    Session,
    Text,
    regions_in,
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


def rewrite(
    region: PRegion, names: Iterator[int], *, nested: bool = False
) -> Rewritten:
    """``region`` as Python text; ``names`` gives the number of each placeholder.

    With ``nested``, a hole that holds regions (the code of `@(…)`, a list's operands)
    is written as a call of its placeholder with those regions, rewritten the same way,
    as its arguments: ``NAME(`` stands for the source up to the first region, `, ` for
    what lies between two, `)` for the rest. Every hole, the inner ones too, is in
    ``Rewritten.holes``. For a language server: the result is not what the lowering
    parses."""
    writer = _Writer(names, nested)
    writer.region(region)
    return Rewritten("".join(writer.parts), writer.holes, writer.posmap)


class _Writer:
    """The text, holes and position map of one rewriting, which nested regions share."""

    def __init__(self, names: Iterator[int], nested: bool) -> None:
        self.names = names
        self.nested = nested
        self.posmap = PosMap()
        self.holes: dict[str, Hole] = {}
        self.parts: list[str] = []

    def region(self, region: PRegion) -> None:
        posmap, parts = self.posmap, self.parts
        wrapped = region.kind == "expr"
        if wrapped:
            _emit(posmap, parts, "(", Span(region.span.start, region.span.start))
        previous: Pipe | None = None  # the piece before, when it is a `|>`
        hole_end: int | None = None  # where the piece before ends, when it is a hole
        for piece in region.pieces:
            match piece:
                case Text():
                    if hole_end is not None and _glued(piece.text):
                        _emit(posmap, parts, " ", Span(hole_end, hole_end))
                    _text(posmap, parts, piece, after_pipe=previous is not None)
                case Pipe(op=op, span=span):
                    sentinel = abi.PIPE_SENTINELS[op]
                    tail = " " if op == "|$" else ""
                    _emit(posmap, parts, f"| {sentinel} |{tail}", span)
                case Session(span=span):
                    _emit(posmap, parts, abi.SESSION, span)
                case PathOpen(span=span, prefix=prefix):
                    _emit(posmap, parts, f"{abi.OPS}.{abi.PATH}({prefix}", span)
                case PathClose(span=span):
                    _emit(posmap, parts, ")", span)
                case Guard(span=span):
                    _emit(posmap, parts, f"{abi.PAREN}(", span)
                case Nest(span=span, indent=indent):
                    _emit(posmap, parts, "\n" + indent, span)
                case Reindent(span=span, indent=indent):
                    _emit(posmap, parts, indent, span)
                case Hole():
                    self.hole(piece)
            previous = piece if isinstance(piece, Pipe) and piece.op == "|>" else None
            hole_end = piece.span.end if isinstance(piece, Hole) else None
        if wrapped:
            _emit(posmap, parts, ")", Span(region.span.end, region.span.end))

    def hole(self, hole: Hole) -> None:
        name = PLACEHOLDER.format(next(self.names))
        self.holes[name] = hole
        inner = regions_in(hole.node) if self.nested else []
        if not inner:
            _emit(self.posmap, self.parts, name, hole.span)
            return
        _emit(
            self.posmap,
            self.parts,
            f"{name}(",
            Span(hole.span.start, inner[0].span.start),
        )
        for before, region in zip([None, *inner], inner, strict=False):
            if before is not None:
                _emit(
                    self.posmap,
                    self.parts,
                    ", ",
                    Span(before.span.end, region.span.start),
                )
            self.region(region)
        _emit(self.posmap, self.parts, ")", Span(inner[-1].span.end, hole.span.end))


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


def _glued(text: str) -> bool:
    """Whether ``text``, right after a hole, would join the placeholder's name
    (`$(echo a)if x else y`): a keyword needs a blank in front."""
    return text[:1] == "_" or text[:1].isalnum()


def _starts_name(char: str) -> bool:
    return char == "_" or char.isalpha()


def _emit(posmap: PosMap, parts: list[str], text: str, stands_for: Span) -> None:
    posmap.replace(stands_for, text)
    parts.append(text)
