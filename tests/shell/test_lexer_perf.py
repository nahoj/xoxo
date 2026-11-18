"""Latency of highlighting (A§13.8 F8). Run with `pytest -m perf`.

Budgets at the 99th percentile: after a one-character edit at the end of a 10 kB
buffer, the lexer (scan through the shared cache) and the fragments of the 40 lines
that are on screen take 2 ms; a 300-character statement from an empty cache takes
1 ms. The thresholds are three times the budgets, for slower CI machines.
"""

import pytest
from prompt_toolkit.document import Document

from tests.cases import mixed_text
from tests.syntax.test_scanner_perf import p99_ms
from xoxo.shell.lexer import XoxoLexer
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


def test_f8_a_statement_from_an_empty_cache() -> None:
    text = mixed_text(300)

    def cold() -> object:
        return keystroke_and_render(XoxoLexer(ScanCache()), text)

    assert p99_ms(cold) <= 3.0  # 3 x 1 ms
