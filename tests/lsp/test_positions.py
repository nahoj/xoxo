"""``lsp.positions``: offsets and LSP positions in each encoding."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from xoxo.lsp.positions import Encoding, to_offset, to_position, units
from xoxo.syntax.source import SourceFile

U8, U16, U32 = Encoding.UTF8, Encoding.UTF16, Encoding.UTF32

# (text, offset, encoding, (line, character))
POSITIONS = [
    ("abc", 2, U16, (0, 2)),
    ("abc\ndef", 5, U16, (1, 1)),
    ("é!", 1, U16, (0, 1)),
    ("é!", 1, U8, (0, 2)),
    ("é!", 1, U32, (0, 1)),
    ("𝄞x", 1, U16, (0, 2)),
    ("𝄞x", 1, U8, (0, 4)),
    ("𝄞x", 1, U32, (0, 1)),
    ("a\r\nb", 2, U16, (0, 2)),  # the \r is a character of line 0
    ("a\r\nb", 3, U16, (1, 0)),
    ("a\x0cb", 2, U16, (0, 2)),  # a form feed does not end the line
    ("ab\n", 3, U16, (1, 0)),  # the end of the text, after a newline
    ("ab", 2, U16, (0, 2)),  # the end of the text
    ("", 0, U16, (0, 0)),  # an empty text
]


@pytest.mark.parametrize(("text", "offset", "enc", "position"), POSITIONS)
def test_to_position(
    text: str, offset: int, enc: Encoding, position: tuple[int, int]
) -> None:
    src = SourceFile("t", text)
    assert to_position(src, offset, enc) == position
    assert to_offset(src, *position, enc) == offset


# (text, (line, character), encoding, offset)
OFFSETS = [
    ("abc\ndef", (0, 99), U16, 3),  # past the line's end: clamped to it
    ("abc\ndef", (1, 99), U16, 7),
    ("abc\ndef", (5, 0), U16, 7),  # past the last line: the end of the text
    ("", (3, 4), U16, 0),
    ("𝄞x", (0, 1), U16, 0),  # inside a surrogate pair: that character
    ("𝄞x", (0, 2), U16, 1),
    ("𝄞x", (0, 3), U8, 0),  # inside a UTF-8 sequence
    ("𝄞x", (0, 4), U8, 1),
    ("é!", (0, 1), U8, 0),
    ("é!", (0, 2), U8, 1),
    ("a\nbé", (1, 3), U16, 4),
]


@pytest.mark.parametrize(("text", "position", "enc", "offset"), OFFSETS)
def test_to_offset(
    text: str, position: tuple[int, int], enc: Encoding, offset: int
) -> None:
    assert to_offset(SourceFile("t", text), *position, enc) == offset


@pytest.mark.parametrize(
    ("text", "enc", "count"),
    [
        ("abc", U8, 3),
        ("é", U8, 2),
        ("é", U16, 1),
        ("𝄞", U16, 2),
        ("𝄞", U8, 4),
        ("𝄞", U32, 1),
    ],
)
def test_units(text: str, enc: Encoding, count: int) -> None:
    assert units(text, enc) == count


@given(
    st.text(alphabet=st.sampled_from(["a", "é", "𝄞", "\n", "\r", "\x0c", " ", "日"])),
    st.sampled_from(list(Encoding)),
)
def test_round_trip(text: str, enc: Encoding) -> None:
    src = SourceFile("t", text)
    for offset in range(len(text) + 1):
        assert to_offset(src, *to_position(src, offset, enc), enc) == offset
