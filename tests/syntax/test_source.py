import pytest

from xoxo.syntax.source import SourceFile

# (text, [(offset, line, col, utf8_col)])
POSITIONS = [
    ("", [(0, 1, 0, 0)]),
    ("ls", [(0, 1, 0, 0), (1, 1, 1, 1), (2, 1, 2, 2)]),
    ("a\nbc\n\nd", [(1, 1, 1, 1), (2, 2, 0, 0), (5, 3, 0, 0), (6, 4, 0, 0)]),
    ("é1\nx", [(1, 1, 1, 2), (2, 1, 2, 3), (3, 2, 0, 0), (4, 2, 1, 1)]),
    ("a😀b", [(1, 1, 1, 1), (2, 1, 2, 5), (3, 1, 3, 6)]),
    ("a\n", [(2, 2, 0, 0)]),
]  # fmt: skip


@pytest.mark.parametrize(("text", "rows"), POSITIONS)
def test_positions(text: str, rows: list[tuple[int, int, int, int]]) -> None:
    src = SourceFile("t", text)
    for offset, line, col, utf8_col in rows:
        assert src.line_col(offset) == (line, col)
        assert src.offset(line, col) == offset
        assert src.utf8_col(offset) == utf8_col


@pytest.mark.parametrize(
    ("text", "lines"),
    [
        ("", [""]),
        ("ls", ["ls"]),
        ("a\nbc\n\nd", ["a", "bc", "", "d"]),
        ("a\n", ["a", ""]),
        ("é😀\nx", ["é😀", "x"]),
    ],
)
def test_line_text(text: str, lines: list[str]) -> None:
    src = SourceFile("t", text)
    assert src.line_count == len(lines)
    assert [src.line_text(n) for n in range(1, len(lines) + 1)] == lines


@pytest.mark.parametrize("offset", [-1, 3])
def test_line_col_out_of_range(offset: int) -> None:
    with pytest.raises(ValueError, match="out of range"):
        SourceFile("t", "ab").line_col(offset)


@pytest.mark.parametrize(("line", "col"), [(0, 0), (2, 0), (1, 3), (1, -1)])
def test_offset_out_of_range(line: int, col: int) -> None:
    with pytest.raises(ValueError, match="out of range"):
        SourceFile("t", "ab").offset(line, col)
