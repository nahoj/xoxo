import pytest

from tests.completion.contexts import CURSOR, P8_PAIRS, U_TABLE, Expected
from xoxo.completion.analyze import analyze


def run(marked: str) -> tuple[str, int]:
    cursor = marked.index(CURSOR)
    return marked.replace(CURSOR, ""), cursor


@pytest.mark.parametrize(
    ("row", "marked", "expected"),
    U_TABLE,
    ids=[f"{row}:{marked}" for row, marked, _ in U_TABLE],
)
def test_context(row: str, marked: str, expected: Expected) -> None:
    text, cursor = run(marked)
    assert analyze(text, cursor) == expected(cursor)


@pytest.mark.parametrize(("with_closers", "bare"), P8_PAIRS)
def test_closers_after_the_cursor_change_nothing(with_closers: str, bare: str) -> None:
    text, cursor = run(with_closers)
    bare_text, bare_cursor = run(bare)
    assert cursor == bare_cursor
    assert analyze(text, cursor) == analyze(bare_text, bare_cursor)


def test_the_cursor_may_be_anywhere() -> None:
    for cursor in (-5, 0, 3, 99):
        analyze("ls -la", cursor)
