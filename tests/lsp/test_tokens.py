"""``lsp.tokens``: the class map and the delta encoding of semantic tokens."""

import pytest

from tests.programs import mixed_text
from xoxo.lsp.diagnostics import analyse_document, store
from xoxo.lsp.documents import Document
from xoxo.lsp.positions import Encoding
from xoxo.lsp.server import semantic_data, semantic_range_data
from xoxo.lsp.tokens import CLASSES, TOKEN_MODIFIERS, TOKEN_TYPES, UNMAPPED, encode
from xoxo.syntax.highlight import spans
from xoxo.syntax.scan_cache import ScanCache
from xoxo.syntax.source import SourceFile


def tokens(text: str, enc: Encoding = Encoding.UTF16) -> list[list[int]]:
    """Each token as [line, start, length, type, modifiers], absolute positions."""
    data = encode(SourceFile("t", text), spans(text, ScanCache().scan(text)), enc)
    out: list[list[int]] = []
    line = start = 0
    for i in range(0, len(data), 5):
        delta_line, delta_start, length, kind, bits = data[i : i + 5]
        line += delta_line
        start = delta_start if delta_line else start + delta_start
        out.append([line, start, length, kind, bits])
    return out


def named(text: str) -> list[tuple[int, int, int, str]]:
    return [(line, col, n, TOKEN_TYPES[k]) for line, col, n, k, _ in tokens(text)]


def test_every_class_of_the_highlighter_is_mapped() -> None:
    text = mixed_text(20_000)
    seen = {s.cls for s in spans(text, ScanCache().scan(text))}
    assert seen <= CLASSES.keys() | UNMAPPED
    assert {"u.word", "p.name", "error"} == UNMAPPED
    assert not CLASSES.keys() & UNMAPPED
    assert {t for t, _ in CLASSES.values()} <= set(TOKEN_TYPES)
    assert {m for _, ms in CLASSES.values() for m in ms} <= set(TOKEN_MODIFIERS)


def test_a_command_line() -> None:
    assert named("ls -la | grep py # c") == [
        (0, 0, 2, "function"),
        (0, 7, 1, "operator"),
        (0, 9, 4, "function"),
        (0, 17, 3, "comment"),
    ]


def test_a_multiline_string_is_one_token_per_line() -> None:
    text = "x = '''a\nbc\nd'''"
    strings = [t for t in tokens("@@\n" + text) if TOKEN_TYPES[t[3]] == "string"]
    assert [(line, n) for line, _, n, _, _ in strings] == [(1, 4), (2, 2), (3, 4)]


def test_columns_count_in_the_encoding() -> None:
    text = "é𝄞 'hi'"  # the command é𝄞 is 3 UTF-16 units, 6 UTF-8 bytes, 2 characters

    def strings(enc: Encoding) -> list[list[int]]:
        return [t[:3] for t in tokens(text, enc) if TOKEN_TYPES[t[3]] == "string"]

    assert strings(Encoding.UTF16) == [[0, 4, 4]]
    assert strings(Encoding.UTF8) == [[0, 7, 4]]
    assert strings(Encoding.UTF32) == [[0, 3, 4]]


def test_the_data_is_delta_encoded() -> None:
    text = "ls\nls a"
    data = encode(
        SourceFile("t", text), spans(text, ScanCache().scan(text)), Encoding.UTF16
    )
    assert data == [0, 0, 2, TOKEN_TYPES.index("function"), 0] * 1 + [
        1,
        0,
        2,
        TOKEN_TYPES.index("function"),
        0,
    ]


def test_a_builtin_has_the_default_library_modifier() -> None:
    [(_, _, _, kind, bits)] = [t for t in tokens("@@\nlen") if t[2] == 3]
    assert TOKEN_TYPES[kind] == "function" and bits == 1


def absolute(data: list[int]) -> list[tuple[int, int, int, int, int]]:
    """``data`` as (line, start, length, type, modifiers) with absolute positions."""
    out = []
    line = start = 0
    for i in range(0, len(data), 5):
        delta_line, delta_start, length, kind, bits = data[i : i + 5]
        line += delta_line
        start = delta_start if delta_line else start + delta_start
        out.append((line, start, length, kind, bits))
    return out


MULTILINE = "x = (1 +\n     2 +\n     3)\nls\n"


@pytest.mark.parametrize(
    ("text", "first", "last"),
    [
        (mixed_text(2000), 10, 20),
        (mixed_text(2000), 0, 10_000),
        (mixed_text(2000), 12, 12),
        (MULTILINE, 1, 2),
        (MULTILINE, 2, 3),
    ],
    ids=["lines 10-20", "whole text", "empty range", "inside a statement", "its end"],
)
def test_a_range_is_the_full_tokens_that_touch_it(
    text: str, first: int, last: int
) -> None:
    lines = text.split("\n")
    start = sum(len(line) + 1 for line in lines[:first])
    end = min(len(text), sum(len(line) + 1 for line in lines[:last]))
    src = SourceFile("t", text)
    scan = ScanCache().scan(text)
    ranged = absolute(
        semantic_range_data(
            Document("file:///t.xo", "t", text, 1), start, end, Encoding.UTF16
        )
    )
    full = absolute(encode(src, spans(text, scan), Encoding.UTF16))

    def offset(token: tuple[int, int, int, int, int]) -> tuple[int, int]:
        line, col, length, _, _ = token
        begin = sum(len(x) + 1 for x in lines[:line]) + col
        return begin, begin + length

    touching = [t for t in full if offset(t)[0] < end and offset(t)[1] > start]
    assert ranged == touching


def test_a_name_read_from_the_environment_is_a_property() -> None:
    text = "@ a = 1\n@ print(a, HOME_DIR, a.b)\n"
    document = Document("file:///t.xo", "/t.xo", text, 1)
    property_ = TOKEN_TYPES.index("property")

    def properties() -> int:
        data = semantic_data(document, Encoding.UTF16)
        ranged = semantic_range_data(document, 0, len(document.text), Encoding.UTF16)
        assert ranged == data
        return data[3::5].count(property_)

    assert properties() == 0  # not checked yet
    store(document, analyse_document(document), 1)
    assert properties() == 1  # `HOME_DIR`
    document.text = "@ z = 2\n" + text  # until the next check, it moves with the text
    assert properties() == 1
