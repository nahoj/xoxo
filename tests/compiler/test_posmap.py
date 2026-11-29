"""``PosMap``: positions of rewritten text back in the source (E5)."""

import ast
from collections.abc import Sequence

import pytest

from xoxo.compiler.posmap import PosMap, map_syntax_error, remap
from xoxo.syntax.source import SourceFile, Span

# A piece of the rewritten text: ("copy", source start, text) or
# ("replace", (source start, source end), new text).
Piece = tuple[str, int | tuple[int, int], str]


def build(pieces: Sequence[Piece]) -> tuple[PosMap, str]:
    posmap, text = PosMap(), ""
    for kind, where, new in pieces:
        if kind == "copy":
            assert isinstance(where, int)
            posmap.copy(where, new)
        else:
            assert isinstance(where, tuple)
            posmap.replace(Span(*where), new)
        text += new
    return posmap, text


def spans(tree: ast.AST) -> list[tuple[str, int, int, int | None, int | None]]:
    """(node, line, col, end line, end col) of every located node of ``tree``."""
    return [
        (type(n).__name__, n.lineno, n.col_offset, n.end_lineno, n.end_col_offset)
        for n in ast.walk(tree)
        if isinstance(n, ast.expr | ast.stmt)
    ]


def remapped(src_text: str, pieces: Sequence[Piece]) -> ast.Module:
    posmap, text = build(pieces)
    tree = ast.parse(text)
    remap(tree, posmap, SourceFile("<r>", text), SourceFile("<s>", src_text))
    return tree


def found(tree: ast.Module, node_type: type[ast.AST], src_text: str) -> str:
    """The source text that the first node of the type covers, as its positions say."""
    node = next(
        n
        for n in ast.walk(tree)
        if isinstance(n, node_type)
        and (not isinstance(n, ast.Name) or n.id.startswith("__xh"))
    )
    lines = src_text.encode().split(b"\n")
    assert isinstance(node, ast.expr | ast.stmt)
    assert node.end_lineno is not None and node.end_col_offset is not None
    if node.lineno == node.end_lineno:
        return lines[node.lineno - 1][node.col_offset : node.end_col_offset].decode()
    first = lines[node.lineno - 1][node.col_offset :]
    last = lines[node.end_lineno - 1][: node.end_col_offset]
    middle = lines[node.lineno : node.end_lineno - 1]
    return b"\n".join([first, *middle, last]).decode()


def test_a_copy_only_map_is_the_identity() -> None:
    text = "x = 1\nif x:\n    y = [x, 'é']\n"
    tree = remapped(text, [("copy", 0, text)])
    assert spans(tree) == spans(ast.parse(text))


# (source, pieces of the rewritten text, node type, text it must cover)
ROWS: list[tuple[str, list[Piece], type[ast.AST], str]] = [
    # a placeholder longer than its hole, then shorter
    ("x = $A + 1", [("copy", 0, "x = "), ("replace", (4, 6), "__xh0__"), ("copy", 6, " + 1")], ast.Name, "$A"),
    ("x = $LONG_NAME + 1", [("copy", 0, "x = "), ("replace", (4, 14), "h"), ("copy", 14, " + 1")], ast.BinOp, "$LONG_NAME + 1"),
    # a hole over two lines, replaced by a one-line name: the next line moves up
    ("x = ![ls\n -l]\ny = 2", [("copy", 0, "x = "), ("replace", (4, 13), "__xh0__"), ("copy", 13, "\ny = 2")], ast.Assign, "x = ![ls\n -l]"),
    ("x = ![ls\n -l]\ny = 2", [("copy", 0, "x = "), ("replace", (4, 13), "__xh0__"), ("copy", 13, "\ny = 2")], ast.Constant, "2"),
    # a dropped `@ ` at the start of a line
    ("@ x = 1\n@ y = 2", [("copy", 2, "x = 1\n"), ("copy", 10, "y = 2")], ast.Assign, "x = 1"),
    # multibyte text before and after a hole (columns are bytes)
    ("é = $X + é", [("copy", 0, "é = "), ("replace", (4, 6), "__xh0__"), ("copy", 6, " + é")], ast.Name, "$X"),
    ("é = $X + é", [("copy", 0, "é = "), ("replace", (4, 6), "__xh0__"), ("copy", 6, " + é")], ast.BinOp, "$X + é"),
    # the end of a node that ends where a replaced piece ends
    ("x = 1 + $X", [("copy", 0, "x = 1 + "), ("replace", (8, 10), "__xh0__")], ast.BinOp, "1 + $X"),
    # text that the source does not have: the parentheses of an expression
    ("x + 1", [("replace", (0, 0), "("), ("copy", 0, "x + 1"), ("replace", (5, 5), ")")], ast.BinOp, "x + 1"),
]  # fmt: skip


@pytest.mark.parametrize(
    ("src_text", "pieces", "node_type", "expected"),
    ROWS,
    ids=[f"{r[0]!r}-{r[2].__name__}-{i}" for i, r in enumerate(ROWS)],
)
def test_remap(
    src_text: str, pieces: list[Piece], node_type: type[ast.AST], expected: str
) -> None:
    assert found(remapped(src_text, pieces), node_type, src_text) == expected


def test_a_node_on_a_later_line_after_a_multiline_hole() -> None:
    src_text = "x = ![ls\n -l]\ny = 2"
    pieces: list[Piece] = [
        ("copy", 0, "x = "),
        ("replace", (4, 13), "__xh0__"),
        ("copy", 13, "\ny = 2"),
    ]
    tree = remapped(src_text, pieces)
    second = tree.body[1]
    assert (second.lineno, second.col_offset) == (3, 0)


def test_nodes_without_a_position_are_left_alone() -> None:
    text = "def f(a, *b): return [i for i in b]"
    tree = remapped(text, [("copy", 0, text)])
    assert spans(tree) == spans(ast.parse(text))


# to_source on its own: (pieces, offset, end, expected)
TO_SOURCE: list[tuple[list[Piece], int, bool, int]] = [
    ([("copy", 5, "abc")], 0, False, 5),
    ([("copy", 5, "abc")], 3, False, 8),  # the end of the text
    ([("copy", 5, "abc")], 3, True, 8),
    ([("copy", 5, "abc")], 0, True, 5),
    ([("copy", 0, "ab"), ("replace", (2, 9), "NAME"), ("copy", 9, "cd")], 2, False, 2),
    ([("copy", 0, "ab"), ("replace", (2, 9), "NAME"), ("copy", 9, "cd")], 4, False, 2),
    ([("copy", 0, "ab"), ("replace", (2, 9), "NAME"), ("copy", 9, "cd")], 4, True, 9),
    ([("copy", 0, "ab"), ("replace", (2, 9), "NAME"), ("copy", 9, "cd")], 6, False, 9),
    ([("copy", 0, "ab"), ("replace", (2, 9), "NAME"), ("copy", 9, "cd")], 6, True, 9),
    ([("copy", 0, "ab"), ("replace", (2, 9), "NAME"), ("copy", 9, "cd")], 8, True, 11),
    ([("copy", 0, "ab"), ("copy", 5, "cd")], 2, False, 5),  # text dropped between
    ([("copy", 0, "ab"), ("copy", 5, "cd")], 2, True, 2),
]  # fmt: skip


@pytest.mark.parametrize(("pieces", "offset", "end", "expected"), TO_SOURCE)
def test_to_source(pieces: list[Piece], offset: int, end: bool, expected: int) -> None:
    posmap, _ = build(pieces)
    assert posmap.to_source(offset, end=end) == expected


def test_an_empty_map_maps_to_zero() -> None:
    assert PosMap().to_source(0) == 0


# --- syntax errors -----------------------------------------------------------------


def syntax_error(
    src_text: str, pieces: list[Piece], names: dict[str, str] | None = None
) -> tuple[str, str]:
    """(message, source text under the span) of the error that the rewritten text gives."""
    posmap, text = build(pieces)
    with pytest.raises(SyntaxError) as raised:
        ast.parse(text)
    error = map_syntax_error(
        raised.value,
        posmap,
        SourceFile("<r>", text),
        SourceFile("<s>", src_text),
        names or {},
    )
    span = error.diagnostic.span
    return error.diagnostic.message, src_text[span.start : span.end]


def test_a_syntax_error_after_a_multibyte_hole() -> None:
    src_text = "é = $X é"
    pieces: list[Piece] = [
        ("copy", 0, "é = "),
        ("replace", (4, 6), "__xh0__"),
        ("copy", 6, " é"),
    ]
    assert syntax_error(src_text, pieces) == (
        "invalid syntax",
        "é",
    )


def test_a_syntax_error_in_a_hole_is_the_hole() -> None:
    src_text = "$X = 1"
    pieces: list[Piece] = [("replace", (0, 2), "f()"), ("copy", 2, " = 1")]
    message, covered = syntax_error(src_text, pieces)
    assert "cannot assign" in message
    assert covered == "$X"


def test_the_end_of_input_is_one_character() -> None:
    src_text = "x = (1 +"
    assert syntax_error(src_text, [("copy", 0, src_text)]) == (
        "'(' was never closed",
        "(",
    )


def test_a_placeholder_in_a_message_is_the_source_text() -> None:
    error = SyntaxError("cannot use __xh0__ or __xh1__ here", ("f", 1, 5, "", 1, 12))
    posmap, text = build([("copy", 0, "x = __xh0__")])
    mapped = map_syntax_error(
        error,
        posmap,
        SourceFile("<r>", text),
        SourceFile("<s>", "x = $HOME"),
        {"__xh0__": "$HOME"},
    )
    assert mapped.diagnostic.message == "cannot use $HOME or __xh1__ here"


def test_an_error_beyond_the_text_is_clamped() -> None:
    error = SyntaxError("unexpected EOF", ("f", 9, 40, "", None, None))
    posmap, text = build([("copy", 0, "x = (")])
    mapped = map_syntax_error(
        error, posmap, SourceFile("<r>", text), SourceFile("<s>", "x = ("), {}
    )
    assert mapped.diagnostic.span == Span(5, 5)


def test_an_error_without_a_position() -> None:
    posmap, text = build([("copy", 0, "x")])
    mapped = map_syntax_error(
        SyntaxError("boom"), posmap, SourceFile("<r>", text), SourceFile("<s>", "x"), {}
    )
    assert mapped.diagnostic == mapped.diagnostic.__class__(Span(0, 0), "boom")


def test_a_line_in_the_message_is_the_source_line_of_the_rewritten_line() -> None:
    # `x = [1] |>⏎  len` is one rewritten line: line 2 of the text is source line 3.
    src_text = "x = [1] |>\n  len\nif x:\nprint(1)\n"
    pieces: list[Piece] = [
        ("copy", 0, "x = [1] "),
        ("replace", (8, 11), "| __xoxo_vp__ |"),
        ("replace", (11, 14), " "),
        ("copy", 14, "len\nif x:\nprint(1)\n"),
    ]
    message, _ = syntax_error(src_text, pieces)
    assert message.endswith("'if' statement on line 3")


def test_only_a_line_after_on_is_replaced() -> None:
    error = SyntaxError("quoted 'line 2' and on line 9x", ("f", 1, 1, "", 1, 2))
    posmap, text = build([("copy", 0, "x\ny")])
    mapped = map_syntax_error(
        error, posmap, SourceFile("<r>", text), SourceFile("<s>", "x\ny"), {}
    )
    assert mapped.diagnostic.message == "quoted 'line 2' and on line 9x"


# from_source and copied_to_source: ([pieces], source offset, rewritten offset or None)
FROM_SOURCE: list[tuple[list[Piece], int, int | None]] = [
    ([("copy", 0, "x = "), ("replace", (4, 6), "__xh0__"), ("copy", 6, " + 1")], 0, 0),
    ([("copy", 0, "x = "), ("replace", (4, 6), "__xh0__"), ("copy", 6, " + 1")], 3, 3),
    ([("copy", 0, "x = "), ("replace", (4, 6), "__xh0__"), ("copy", 6, " + 1")], 4, None),
    ([("copy", 0, "x = "), ("replace", (4, 6), "__xh0__"), ("copy", 6, " + 1")], 5, None),
    ([("copy", 0, "x = "), ("replace", (4, 6), "__xh0__"), ("copy", 6, " + 1")], 6, 11),
    ([("copy", 0, "x = "), ("replace", (4, 6), "__xh0__"), ("copy", 6, " + 1")], 10, None),
    ([("copy", 2, "x = 1")], 2, 0),
    ([("copy", 2, "x = 1")], 1, None),
    ([("replace", (0, 0), "("), ("copy", 0, "x"), ("replace", (1, 1), ")")], 0, 1),
]  # fmt: skip


@pytest.mark.parametrize(("pieces", "offset", "expected"), FROM_SOURCE)
def test_from_source(pieces: list[Piece], offset: int, expected: int | None) -> None:
    posmap, _ = build(pieces)
    assert posmap.from_source(offset) == expected
    if expected is not None:
        assert posmap.copied_to_source(expected) == offset
