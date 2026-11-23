"""The brace alternative at the cursor (A§13.10), read from the tokens of a word."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from xoxo.completion import braces
from xoxo.syntax.scan_cache import ScanCache
from xoxo.syntax.tokens import Tok, Token

# (typed text, kept path, buffer offset of the current alternative) or "closed" / None
ROWS: list[tuple[str, tuple[str, int] | str | None]] = [
    ("src/{co", ("src/co", 5)),
    ("src/{main.py,ut", ("src/ut", 13)),
    ("{co", ("co", 1)),
    ("{", ("", 1)),
    ("a{x,b{c,d", ("abd", 8)),
    ("{src/co", ("src/co", 1)),
    ("--include={src,te", ("--include=te", 15)),
    ("{a{1,2},b", ("b", 8)),  # the group left behind does not count
    ("{a,b}/fo", "closed"),
    ("x{1..3}y{a,", "closed"),
    ("{a,b}{c", "closed"),
    ("{x}/", None),  # `{x}` and `{}` are plain text
    ("{}", None),
    ("{a{x}", ("a{x}", 1)),  # a literal group inside the open one stays
    ("a,b}", None),
    ("src/co", None),
    ("\\{co", None),  # an escape is no brace
    ("'{a,b", None),
    ('"{a,b', None),
    ("$HOME/{Do", ("$HOME/Do", 7)),
    ("$(ls {a,b})/{c", ("$(ls {a,b})/c", 13)),  # braces inside `$(…)` do not count
    ("{a,'b c'}/x", "closed"),
    ("x{a,'b'", ("x'b'", 4)),
    (
        "{..}/s",
        None,
    ),  # `..` makes an expansion only in a sequence (language reference, Expansion)
    ("{src/..}/x", None),
    ("{a..}/y", None),
    ("{1..}/z", None),
    ("{..3}/z", None),
    ("{a..bc}/z", None),
    ("{1..3}/x", "closed"),
    ("{01..10}/x", "closed"),
    ("{a..e..2}/x", "closed"),
    ("{-2..2}/x", "closed"),
    ("{../sr", ("../sr", 1)),
]


def _word_tokens(text: str) -> list[Token]:
    result = ScanCache().scan("ls " + text, stop=3 + len(text))
    return [t for t in result.tokens if t.start >= 3 and t.kind is not Tok.ERROR]


@pytest.mark.parametrize(("text", "expected"), ROWS, ids=[r[0] for r in ROWS])
def test_alternative(text: str, expected: tuple[str, int] | str | None) -> None:
    source = "ls " + text
    found = braces.alternative(source, _word_tokens(text), len(source))
    if expected is None:
        assert found is None
    elif expected == "closed":
        assert found is braces.Closed
    else:
        assert isinstance(found, braces.Alternative)
        path = "".join(source[p.start : p.end] for p in found.pieces)
        assert (path, found.alt_start - 3) == expected


@given(st.text(alphabet="abc/.=~ -", min_size=0, max_size=12))
def test_a_word_without_a_brace_has_no_alternative(text: str) -> None:
    word = text.replace(" ", "")
    source = "ls " + word
    tokens = _word_tokens(word)
    assert braces.alternative(source, tokens, len(source)) is None


@given(st.text(alphabet="ab12.-", min_size=0, max_size=6))
def test_a_closed_group_is_closed_as_bracex_expands_it(text: str) -> None:
    import bracex

    word = "{" + text + "}/x"
    source = "ls " + word
    found = braces.alternative(source, _word_tokens(word), len(source))
    # An expansion is any change bracex makes: `{1..1}/x` is the one word `1/x` (bash too).
    assert (found is braces.Closed) == (bracex.expand(word) != [word])
