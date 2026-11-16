"""Latency of ``analyze`` (A§13.8 F1). Run with `pytest -m perf`.

Budget: 1 ms at the 99th percentile for a 2 kB buffer; the threshold is three times
that (study §4.8).
"""

import pytest

from tests.cases import mixed_text
from tests.syntax.test_scanner_perf import p99_ms
from xoxo.completion.analyze import analyze

pytestmark = pytest.mark.perf

SIZES = [(100, 0.5), (2_000, 3.0)]


@pytest.mark.parametrize(("size", "limit"), SIZES)
def test_analyze_speed(size: int, limit: float) -> None:
    text = mixed_text(size)
    cursor = len(text)
    assert p99_ms(lambda: analyze(text, cursor)) <= limit
