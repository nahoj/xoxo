"""``lsp.tokens``: the class map and the delta encoding of semantic tokens."""

from tests.programs import mixed_text
from xoxo.lsp.positions import Encoding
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
