"""Source text and positions.

Offsets are character offsets into the text. Lines are 1-based and columns 0-based,
like Python's ``ast``; ``utf8_col`` gives the byte column that ``ast`` uses.
"""

from bisect import bisect_right
from dataclasses import dataclass
from functools import cached_property


@dataclass(frozen=True, slots=True)
class Span:
    """A half-open range ``[start, end)`` of character offsets."""

    start: int
    end: int


class SourceFile:
    """A named text with line/column conversions. Lines end with ``\\n`` only."""

    def __init__(self, name: str, text: str) -> None:
        self.name = name
        self.text = text

    @cached_property
    def _line_starts(self) -> list[int]:
        """Computed on first use: scanning a text does not need it."""
        starts = [0]
        starts.extend(i + 1 for i, c in enumerate(self.text) if c == "\n")
        return starts

    @property
    def line_count(self) -> int:
        """Number of lines (an empty text has one empty line)."""
        return len(self._line_starts)

    def line_col(self, offset: int) -> tuple[int, int]:
        """The (line, column) of ``offset``; ``len(text)`` is a valid offset."""
        if not 0 <= offset <= len(self.text):
            raise ValueError(f"offset {offset} out of range")
        index = bisect_right(self._line_starts, offset) - 1
        return index + 1, offset - self._line_starts[index]

    def offset(self, line: int, col: int) -> int:
        """The offset of a (line, column) pair; the inverse of ``line_col``."""
        if not 1 <= line <= self.line_count:
            raise ValueError(f"line {line} out of range")
        offset = self._line_starts[line - 1] + col
        if col < 0 or offset > self._line_end(line):
            raise ValueError(f"column {col} out of range on line {line}")
        return offset

    def utf8_col(self, offset: int) -> int:
        """The column of ``offset`` counted in UTF-8 bytes from the line start."""
        line, col = self.line_col(offset)
        return len(self.line_text(line)[:col].encode())

    def offset_of_utf8(self, line: int, col: int) -> int:
        """The offset of a (line, column in UTF-8 bytes) pair: the inverse of
        ``utf8_col``. A column inside a character gives that character."""
        text = self.line_text(line)
        if col < 0 or col > len(text.encode()):
            raise ValueError(f"column {col} out of range on line {line}")
        chars = (
            col if text.isascii() else len(text.encode()[:col].decode(errors="ignore"))
        )
        return self._line_starts[line - 1] + chars

    def line_text(self, line: int) -> str:
        """The text of a line, without its newline."""
        if not 1 <= line <= self.line_count:
            raise ValueError(f"line {line} out of range")
        return self.text[self._line_starts[line - 1] : self._line_end(line)]

    def _line_end(self, line: int) -> int:
        if line < self.line_count:
            return self._line_starts[line] - 1
        return len(self.text)
