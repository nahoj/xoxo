"""Positions of rewritten Python text, mapped back to the xoxo source (A§9.2, E5).

The compiler hands ``ast.parse`` a rewritten text: holes became names, `@ ` was dropped.
A ``PosMap`` is built while that text is emitted and says where each part of it came
from, so that the nodes of the parsed tree, and a ``SyntaxError``, can be moved back to
the source.
"""

import ast
import re
from bisect import bisect_right
from collections.abc import Mapping
from dataclasses import dataclass

from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.source import SourceFile, Span


@dataclass(frozen=True, slots=True)
class _Piece:
    """A stretch of the rewritten text and the source it stands for. A copied piece has
    the same length as its source; a replaced one stands for its source as a whole."""

    start: int  # in the rewritten text
    end: int
    src_start: int
    src_end: int
    copied: bool


class PosMap:
    """Built in the order the rewritten text is written: ``copy`` and ``replace`` add
    to its end. Text that is dropped is simply not added."""

    def __init__(self) -> None:
        self._pieces: list[_Piece] = []
        self._starts: list[int] = []
        self._length = 0

    @property
    def length(self) -> int:
        """The length of the rewritten text so far."""
        return self._length

    def copy(self, src_start: int, text: str) -> None:
        """``text`` is the source text from ``src_start``, unchanged."""
        self._add(src_start, src_start + len(text), len(text), copied=True)

    def replace(self, src: Span, new_text: str) -> None:
        """``new_text`` stands for the source span ``src`` (which may be empty: text
        that the source does not have, such as the parentheses of an expression)."""
        self._add(src.start, src.end, len(new_text), copied=False)

    def _add(self, src_start: int, src_end: int, length: int, *, copied: bool) -> None:
        if length:
            end = self._length + length
            piece = _Piece(self._length, end, src_start, src_end, copied)
            self._pieces.append(piece)
            self._starts.append(self._length)
            self._length = end

    def to_source(self, offset: int, *, end: bool = False) -> int:
        """The source offset of ``offset`` in the rewritten text. For the end of a node
        (``end``), a position at the border of two pieces belongs to the first. Inside
        a replaced piece, the start of its source (its end for an end position)."""
        pieces = self._pieces
        if not pieces:
            return 0
        if end:
            if offset <= 0:
                return pieces[0].src_start
            piece = pieces[bisect_right(self._starts, offset - 1) - 1]
            if piece.copied:
                return piece.src_start + min(offset, piece.end) - piece.start
            return piece.src_end
        if offset >= self._length:
            return pieces[-1].src_end
        piece = pieces[bisect_right(self._starts, offset) - 1]
        return piece.src_start + (offset - piece.start if piece.copied else 0)


_LOCATED = (
    ast.expr,
    ast.stmt,
    ast.arg,
    ast.keyword,
    ast.alias,
    ast.excepthandler,
    ast.pattern,
    ast.type_param,
)


def remap(
    tree: ast.AST, posmap: PosMap, rewritten: SourceFile, src: SourceFile
) -> None:
    """Move the position of every node of ``tree`` from ``rewritten`` to ``src``, in
    place. Both use lines from 1 and columns in UTF-8 bytes."""
    for node in ast.walk(tree):
        if not isinstance(node, _LOCATED):
            continue  # `arguments`, `comprehension`, contexts: no position
        start = _to_source(node.lineno, node.col_offset, posmap, rewritten, src, False)
        node.lineno, node.col_offset = start
        if node.end_lineno is not None and node.end_col_offset is not None:
            end = _to_source(
                node.end_lineno, node.end_col_offset, posmap, rewritten, src, True
            )
            node.end_lineno, node.end_col_offset = end


def _to_source(
    line: int,
    col: int,
    posmap: PosMap,
    rewritten: SourceFile,
    src: SourceFile,
    end: bool,
) -> tuple[int, int]:
    offset = posmap.to_source(rewritten.offset_of_utf8(line, col), end=end)
    return src.line_col(offset)[0], src.utf8_col(offset)


_ON_LINE = re.compile(r"(?<=\bon )line (\d+)\b")


def _source_line(
    line: int, posmap: PosMap, rewritten: SourceFile, src: SourceFile
) -> int:
    """The source line of the start of line ``line`` of the rewritten text (Python's
    messages say "on line N" in rewritten lines, which value pipes and nested lines
    change, A§9.2); a line the text does not have stays as it is."""
    if not 1 <= line <= rewritten.line_count:
        return line
    return src.line_col(posmap.to_source(rewritten.offset(line, 0)))[0]


def map_syntax_error(
    error: SyntaxError,
    posmap: PosMap,
    rewritten: SourceFile,
    src: SourceFile,
    names: Mapping[str, str],
) -> XoxoSyntaxError:
    """A ``SyntaxError`` of the rewritten text as an error at the source. ``names``
    gives the source text of each placeholder, which the message may mention."""
    message = _ON_LINE.sub(
        lambda m: f"line {_source_line(int(m[1]), posmap, rewritten, src)}",
        error.msg,
    )
    for name, text in names.items():  # `__xh1__` is not inside `__xh10__`
        message = message.replace(name, text)
    start, stop = _error_range(error, rewritten, utf8=False)
    if start is None or stop is None:
        return XoxoSyntaxError(Diagnostic(Span(0, 0), message), src)
    first = posmap.to_source(start)
    last = max(posmap.to_source(stop, end=True), first)
    if last == first < len(src.text) and src.text[first] != "\n":
        last = first + 1  # text added by the rewriting (a `)`) stands for the next one
    return XoxoSyntaxError(Diagnostic(Span(first, last), message), src)


def source_syntax_error(error: SyntaxError, src: SourceFile) -> XoxoSyntaxError:
    """A ``SyntaxError`` of ``compile`` as an error at the source: the tree it compiled
    had source positions already. When CPython could not read the line (``text`` is
    None) its columns are UTF-8 bytes, else characters."""
    start, stop = _error_range(error, src, utf8=error.text is None)
    span = Span(0, 0) if start is None or stop is None else Span(start, stop)
    return XoxoSyntaxError(Diagnostic(span, error.msg), src)


def _error_range(
    error: SyntaxError, text: SourceFile, *, utf8: bool
) -> tuple[int | None, int | None]:
    """The offsets in ``text`` that a ``SyntaxError`` covers (None: no position). An
    end that is missing, or 0 or less, means one character."""
    start = _error_offset(error.lineno, error.offset, text, utf8)
    if start is None:
        return None, None
    stop = _error_offset(error.end_lineno, error.end_offset, text, utf8)
    if stop is None or error.end_offset is None or error.end_offset <= 0:
        stop = min(start + 1, len(text.text))
    return start, stop


def _error_offset(
    line: int | None, column: int | None, text: SourceFile, utf8: bool
) -> int | None:
    """The offset in ``text`` of a ``SyntaxError`` position (a line from 1, a column
    from 1 in characters or, with ``utf8``, bytes), clamped to the text."""
    if line is None or column is None:
        return None
    if line > text.line_count:
        return len(text.text)
    column = max(column - 1, 0)
    if utf8:
        return text.offset_of_utf8(
            line, min(column, len(text.line_text(line).encode()))
        )
    return text.offset(line, min(column, len(text.line_text(line))))
