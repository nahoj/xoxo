"""Offsets and LSP positions (A§21 "Positions", decision 128).

Inside the server a position is an offset: a Python string index, as in
``SourceFile``. LSP's is a (line, character) pair, 0-based, whose character counts
the units of the encoding that the client and the server agreed on. Lines end at
``\\n`` only (``SourceFile``'s rule, not ``str.splitlines``'s), so a ``\\r`` is a
character of its line.
"""

from enum import Enum

from xoxo.syntax.source import SourceFile


class Encoding(Enum):
    """LSP's ``PositionEncodingKind``."""

    UTF8 = "utf-8"
    UTF16 = "utf-16"
    UTF32 = "utf-32"


def units(text: str, enc: Encoding) -> int:
    """The length of ``text`` in the units of ``enc``."""
    if enc is Encoding.UTF32 or text.isascii():
        return len(text)
    if enc is Encoding.UTF8:
        return len(text.encode())
    return len(text.encode("utf-16-le")) // 2


def to_position(src: SourceFile, offset: int, enc: Encoding) -> tuple[int, int]:
    """The LSP (line, character) of ``offset``; the line is 0-based."""
    line, col = src.line_col(offset)
    return line - 1, units(src.text[offset - col : offset], enc)


def to_offset(src: SourceFile, line: int, character: int, enc: Encoding) -> int:
    """The offset of an LSP (line, character). A character past the end of its line
    gives the line's end, a line past the last one the text's end; a character inside
    a surrogate pair or a UTF-8 sequence gives that character's offset."""
    if line >= src.line_count:
        return len(src.text)
    line = max(line, 0)
    start = src.offset(line + 1, 0)
    text = src.line_text(line + 1)
    character = max(character, 0)
    if enc is Encoding.UTF32 or text.isascii():
        return start + min(character, len(text))
    seen = 0
    for index, char in enumerate(text):
        seen += units(char, enc)
        if seen > character:
            return start + index
    return start + len(text)
