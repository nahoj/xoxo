"""Latency of highlighting (architecture.md, Latency budgets F8). Run with `pytest -m perf`.

Budgets at the 99th percentile: after a one-character edit at the end of a 10 kB
buffer, the lexer (scan through the shared cache) and the fragments of the 40 lines
that are on screen take 2 ms; the same in one 10 kB bracketed literal, 20 ms; a 300-character statement from an empty cache takes
1 ms. The thresholds are three times the budgets, for slower CI machines.
"""

import pytest
from prompt_toolkit.document import Document

from tests.programs import mixed_text
from tests.syntax.test_scanner_perf import p99_ms
from xoxo.repl.lexer import XoxoLexer
from xoxo.repl.prompt import MarkedPrompt
from xoxo.syntax.marks import modes_at
from xoxo.syntax.scan_cache import ScanCache

pytestmark = pytest.mark.perf

VISIBLE = 40


def keystroke_and_render(lexer: XoxoLexer, text: str) -> object:
    document = Document(text)
    get_line = lexer.lex_document(document)
    last = text.count("\n")
    return [get_line(n) for n in range(max(0, last - VISIBLE + 1), last + 1)]


def test_f8_a_keystroke_at_the_end_of_a_big_buffer() -> None:
    base = mixed_text(10_000)
    lexer = XoxoLexer(ScanCache())
    texts = [base, base + "x"]
    keystroke_and_render(lexer, base)
    count = iter(range(10**6))

    def keystroke() -> object:
        return keystroke_and_render(lexer, texts[next(count) % 2])

    assert p99_ms(keystroke) <= 6.0  # 3 x 2 ms


def test_f8_a_keystroke_with_a_snapshot_of_command_names() -> None:
    """The check of each command is a set lookup."""
    base = mixed_text(10_000)
    names = frozenset(f"cmd{i}" for i in range(5_000))
    lexer = XoxoLexer(ScanCache(), lambda: names)
    texts = [base, base + "x"]
    keystroke_and_render(lexer, base)
    count = iter(range(10**6))

    def keystroke() -> object:
        return keystroke_and_render(lexer, texts[next(count) % 2])

    assert p99_ms(keystroke) <= 6.0  # 3 x 2 ms


def test_f8_a_keystroke_with_names_that_nothing_defines() -> None:
    """Each name is looked up, and the buffer's bindings are read once."""
    base = mixed_text(10_000)
    lexer = XoxoLexer(ScanCache(), variables=lambda name: False)
    texts = [base, base + "x"]
    keystroke_and_render(lexer, base)
    count = iter(range(10**6))

    def keystroke() -> object:
        return keystroke_and_render(lexer, texts[next(count) % 2])

    assert p99_ms(keystroke) <= 6.0  # 3 x 2 ms


def test_f8_a_keystroke_with_the_prompt_marks() -> None:
    """The marks scan up to the cursor on their own cache."""
    base = mixed_text(10_000)
    lexer = XoxoLexer(ScanCache())
    cache = ScanCache()
    texts = [base, base + "x"]
    current = [base]
    marked = MarkedPrompt(
        "xoxo{statement_mode}{cursor_mode} ",
        lambda: modes_at(current[0], len(current[0]), cache),
    )
    keystroke_and_render(lexer, base)
    marked()
    count = iter(range(10**6))

    def keystroke() -> object:
        current[0] = texts[next(count) % 2]
        return marked(), keystroke_and_render(lexer, current[0])

    assert p99_ms(keystroke) <= 6.0  # 3 x 2 ms


def test_f8_a_keystroke_in_one_long_literal() -> None:
    """One statement of 300 lines with no checkpoint inside (T9.0b): the 40 visible
    lines read its tokens once, not once per line (171 ms before)."""
    body = "".join(f"    'key{i}': [{i}, {i + 1}, 'value{i}'],\n" for i in range(300))
    base = "d = {\n" + body + "    'last': 1"
    lexer = XoxoLexer(ScanCache())
    texts = [base, base + "x"]
    keystroke_and_render(lexer, base)
    count = iter(range(10**6))

    def keystroke() -> object:
        return keystroke_and_render(lexer, texts[next(count) % 2])

    assert p99_ms(keystroke, rounds=2, runs=100) <= 60.0  # 3 x 20 ms


def test_f8_a_statement_from_an_empty_cache() -> None:
    text = mixed_text(300)

    def cold() -> object:
        return keystroke_and_render(XoxoLexer(ScanCache()), text)

    assert p99_ms(cold) <= 3.0  # 3 x 1 ms
