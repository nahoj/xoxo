"""``ScanCache`` gives the results of ``scan``."""

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from tests.programs import ALL
from tests.syntax.test_rule1 import FRAGMENTS
from xoxo.syntax.scan_cache import ScanCache
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import ScanResult


def full(text: str, stop: int | None = None) -> ScanResult:
    return scan(SourceFile("t", text), stop=stop)


def assert_same(cached: ScanResult, expected: ScanResult) -> None:
    assert cached.tokens == expected.tokens
    assert [f.kind for f in cached.stack] == [f.kind for f in expected.stack]
    assert cached.stack == expected.stack
    assert cached.diagnostics == expected.diagnostics
    assert cached.next_default == expected.next_default
    assert cached.line_mode == expected.line_mode
    assert cached.end_mode == expected.end_mode
    assert cached.checkpoints == expected.checkpoints


def offsets(result: ScanResult) -> list[int]:
    return [c.offset for c in result.checkpoints]


# --- where the checkpoints are --------------------------------------------------------

# (text, checkpoint offsets). A line start after a NEWLINE token with only MODULE open.
CHECKPOINTS = [
    ("", []),
    ("ls", []),
    ("ls\n", [3]),
    ("ls\npwd\n", [3, 7]),
    ("ls\n\n  # c\n", [3, 4, 10]),
    ("if x:\n  y\nz", [6, 10]),  # block lines are checkpoints too
    ("(\n  a\n  x = 1\n)\n", [16]),  # not inside a body: it is scanned whole
    ("@@\nx = 1\n", [3, 9]),
    # Not checkpoints: the line start follows something that is still open.
    ("ls \\\npwd\n", [9]),  # after `\⏎` (the end of the continued line is one)
    ("x = (1,\n2)\n", [11]),  # inside `(`
    ("x = '''a\nb'''\n", [14]),  # inside `'''`
    ("ls |\ngrep\n", [10]),  # after a trailing `|`
    ("echo 'a\nb'\n", [11]),  # inside a quote
]


@pytest.mark.parametrize(("text", "expected"), CHECKPOINTS)
def test_checkpoints(text: str, expected: list[int]) -> None:
    assert offsets(full(text)) == expected


def test_a_checkpoint_holds_the_module_state() -> None:
    result = full("\nls\n")
    first, second = result.checkpoints
    assert (first.statement_seen, second.statement_seen) == (False, True)
    assert first.tokens == len([t for t in result.tokens if t.start < first.offset])
    assert all(
        c.stmt_default is result.checkpoints[0].stmt_default for c in result.checkpoints
    )


def test_a_prefix_scan_has_the_checkpoints_of_the_whole_lines_before_it() -> None:
    text = "a\nb\nc d"
    whole = full(text)
    assert offsets(full(text, stop=5)) == offsets(whole)[:2]
    assert offsets(full(text, stop=6)) == [2, 4]


# --- the cache -------------------------------------------------------------------------


def test_first_call_is_a_full_scan() -> None:
    assert_same(ScanCache().scan("ls | wc\nx"), full("ls | wc\nx"))


EDITS = [  # (before, after)
    ("ls\npwd", "ls\npwd2"),
    ("ls\npwd", "ls\npw"),
    ("ls\npwd", "lsx\npwd"),
    ("ls\npwd", "ls\npwd\n"),
    ("ls\npwd\n", "ls\npwd"),
    ("ls\npwd", "pwd"),
    ("a 'b\nc", "a 'b\nc'"),  # a quote closes
    ("a 'b\nc'", "a 'b\nc"),
    ("echo (\nx", "echo (\nx)"),
    ("ls |\ngrep", "ls\ngrep"),  # the pipe goes: the line start becomes a checkpoint
    ("ls\ngrep", "ls |\ngrep"),
    ("@@\nx = 1", "x = 1"),  # the first statement stops being `@@`
    ("x = 1\ny", "@@\nx = 1\ny"),
    ("ls \\\nx\ny", "ls\\\nx\ny"),
    ("", "ls"),
    ("ls", ""),
]


@pytest.mark.parametrize(("before", "after"), EDITS)
def test_an_edit_equals_a_full_scan(before: str, after: str) -> None:
    cache = ScanCache()
    cache.scan(before)
    assert_same(cache.scan(after), full(after))


def test_the_same_text_twice() -> None:
    cache = ScanCache()
    first = cache.scan("ls\npwd\nx")
    assert_same(cache.scan("ls\npwd\nx"), first)


def test_a_prefix_scan_then_the_text_continued() -> None:
    cache = ScanCache()
    text = "ls\ngrep py | wc\nsort"
    for cursor in range(len(text) + 1):
        assert_same(cache.scan(text, stop=cursor), full(text, cursor))
    for cursor in range(len(text), -1, -1):
        assert_same(cache.scan(text, stop=cursor), full(text, cursor))


def test_the_result_does_not_share_its_lists_with_the_cache() -> None:
    cache = ScanCache()
    cache.scan("ls\npwd\n")
    result = cache.scan("ls\npwd\nx")
    result.tokens.clear()
    result.checkpoints.clear()
    assert_same(cache.scan("ls\npwd\nxy"), full("ls\npwd\nxy"))


# --- random programs and edits ---------------------------------------------------------

PIECES = [*FRAGMENTS, *ALL, "@@\n", "\n", "\n", "\n  ", "x = 1\n", "'''", '"""']
programs = st.lists(st.sampled_from(PIECES), min_size=1, max_size=14).map("".join)
edit_pieces = st.one_of(
    st.sampled_from(PIECES), st.text(alphabet="ab '\"\\\n()|", max_size=3)
)


@st.composite
def edits(draw: st.DrawFn) -> list[tuple[int, int, str]]:
    """(start, end, replacement) as fractions of the text, in 0..1000."""
    count = draw(st.integers(1, 6))
    return [
        (
            draw(st.integers(0, 1000)),
            draw(st.integers(0, 1000)),
            draw(edit_pieces),
        )
        for _ in range(count)
    ]


def apply_edit(text: str, edit: tuple[int, int, str]) -> str:
    start, end, replacement = edit
    a, b = sorted((len(text) * start // 1000, len(text) * end // 1000))
    return text[:a] + replacement + text[b:]


@example(  # found by hypothesis; before the fix a look-ahead crossed a newline
    text="$(ls( L )\n  @deco\ndef f(): pass\n |-e)x = $?",
    steps=[(0, 0, "ls")],
    cursors=[341, 0, 0, 0, 0, 0],
)
@settings(max_examples=300, deadline=None)
@given(text=programs, steps=edits(), cursors=st.lists(st.integers(0, 1000), min_size=6))
def test_random_edit_sequences(
    text: str, steps: list[tuple[int, int, str]], cursors: list[int]
) -> None:
    cache = ScanCache()
    assert_same(cache.scan(text), full(text))
    for edit, cursor in zip(steps, cursors, strict=False):
        text = apply_edit(text, edit)
        assert_same(cache.scan(text), full(text))
        stop = len(text) * cursor // 1000
        assert_same(cache.scan(text, stop=stop), full(text, stop))
