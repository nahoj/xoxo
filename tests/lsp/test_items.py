"""Completions as LSP items (A§21)."""

from xoxo.completion.results import Completion
from xoxo.lsp.items import to_items
from xoxo.lsp.positions import Encoding
from xoxo.syntax.source import SourceFile


def items(text: str, completions: list[Completion], cursor: int | None = None):  # type: ignore[no-untyped-def]
    cursor = len(text) if cursor is None else cursor
    return to_items(completions, SourceFile("t", text), cursor, Encoding.UTF16)


def test_a_plain_name() -> None:
    [item] = items(
        "xoxo-lsp-pr",
        [Completion("xoxo-lsp-probe", 0, 11, "xoxo-lsp-probe", "executable")],
    )
    assert item.label == "xoxo-lsp-probe"
    assert item.filter_text == "xoxo-lsp-probe"
    assert item.sort_text == "00000"
    assert item.detail == "executable"
    assert item.text_edit is not None
    edit = item.text_edit
    assert (edit.range.start.line, edit.range.start.character) == (0, 0)  # type: ignore[union-attr]
    assert edit.range.end.character == 11  # type: ignore[union-attr]
    assert edit.new_text == "xoxo-lsp-probe"


def test_the_rank_is_five_digits_and_kept() -> None:
    found = items("a", [Completion("ab", 0, 1, "ab"), Completion("ac", 0, 1, "ac")])
    assert [i.sort_text for i in found] == ["00000", "00001"]
    assert found[0].detail is None


def test_a_quoted_path_replaces_the_typed_word() -> None:
    text = "cd my"
    [item] = items(text, [Completion("'my dir/'", 3, 5, "my dir/")])
    assert item.text_edit is not None
    assert item.text_edit.new_text == "'my dir/'"
    assert (
        item.text_edit.range.start.character,
        item.text_edit.range.end.character,
    ) == (3, 5)
    assert item.label == "my dir/"


def test_a_brace_alternative_edits_only_the_alternative() -> None:
    text = "ls {a,b}/x"
    [item] = items(text, [Completion("bc", 6, 7, "bc")], cursor=7)
    assert item.text_edit is not None
    assert (
        item.text_edit.range.start.character,
        item.text_edit.range.end.character,
    ) == (6, 7)


def test_a_multi_line_range_is_dropped() -> None:
    text = "echo 'a\nb"
    assert items(text, [Completion("x", 5, 10, "x")]) == []


def test_a_range_without_the_cursor_is_dropped() -> None:
    assert items("ls abc", [Completion("x", 0, 2, "x")]) == []


def test_columns_are_in_the_negotiated_encoding() -> None:
    text = "é𝄞 x"
    completion = Completion("xy", 3, 4, "xy")
    utf16 = to_items([completion], SourceFile("t", text), 4, Encoding.UTF16)
    utf8 = to_items([completion], SourceFile("t", text), 4, Encoding.UTF8)
    assert utf16[0].text_edit.range.start.character == 4  # type: ignore[union-attr]
    assert utf8[0].text_edit.range.start.character == 7  # type: ignore[union-attr]
