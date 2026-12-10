"""Latency of ``analyze`` (architecture.md, Latency budgets F1). Run with `pytest -m perf`.

Budgets, at the 99th percentile: a cold analysis of a 300-character statement takes
1 ms; through ``Analyzer``, after a one-character edit on the last line of a 10 kB
buffer, 1 ms too, whatever the size of the buffer. The thresholds are
three times the budgets (study §4.8). A cold analysis of a full 2 kB buffer is only a
guard.
"""

import pytest

from tests.programs import mixed_text
from tests.syntax.test_scanner_perf import p99_ms
from xoxo.completion.analyze import Analyzer, analyze

pytestmark = pytest.mark.perf


@pytest.mark.parametrize(("size", "limit"), [(100, 1.5), (300, 3.0), (2_000, 9.0)])
def test_cold_analysis(size: int, limit: float) -> None:
    text = mixed_text(size)
    assert p99_ms(lambda: analyze(text, len(text))) <= limit


@pytest.mark.parametrize("last_line", ["ls -la | grep py", "x = os.pa", "echo $HO"])
def test_cached_analysis_after_an_edit_on_the_last_line(last_line: str) -> None:
    """Whatever the context, the cost is that of the line being edited."""
    base = mixed_text(10_000).rsplit("\n", 1)[0] + "\n" + last_line
    analyzer = Analyzer()
    texts = [base, base + "x"]
    analyzer.analyze(base, len(base))
    count = iter(range(10**6))

    def keystroke() -> object:
        text = texts[next(count) % 2]
        return analyzer.analyze(text, len(text))

    assert p99_ms(keystroke) <= 3.0


def test_cold_analysis_of_a_statement_ending_in_a_brace_word() -> None:
    """T15.9: the brace reader walks the last word only, once per Tab."""
    text = "ls " + "abc " * 70 + "src/{main.py,ut"
    assert len(text) >= 295
    assert p99_ms(lambda: analyze(text, len(text))) <= 3.0
