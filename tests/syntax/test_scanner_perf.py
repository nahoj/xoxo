"""Scan speed (A§13.8, A§7.1). Run with `pytest -m perf`.

The budget for the analysis of a 2 kB buffer is 1 ms at the 99th percentile; the
threshold here is three times that, to absorb slower CI machines (study §4.8).
"""

import statistics
import time
from collections.abc import Callable

import pytest

from tests.cases import mixed_text
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile

pytestmark = pytest.mark.perf


def timings_ms(work: Callable[[], object], runs: int) -> list[float]:
    times = []
    for _ in range(runs):
        start = time.perf_counter()
        work()
        times.append((time.perf_counter() - start) * 1000)
    return sorted(times)


def p99_ms(work: Callable[[], object], *, rounds: int = 4, runs: int = 150) -> float:
    """The 99th percentile of ``work`` in milliseconds: the best of a few rounds, so
    that a busy machine does not fail the test."""
    return min(timings_ms(work, runs)[int(runs * 0.99)] for _ in range(rounds))


def scan_of(size: int) -> Callable[[], object]:
    src = SourceFile("t", mixed_text(size))
    return lambda: scan(src)


# (size in characters, p99 threshold in ms)
SIZES = [(100, 0.5), (2_000, 3.0)]


@pytest.mark.parametrize(("size", "limit"), SIZES)
def test_scan_speed(size: int, limit: float) -> None:
    assert p99_ms(scan_of(size)) <= limit


def test_scan_time_grows_linearly() -> None:
    """10 kB takes about five times as long as 2 kB: no quadratic behaviour."""
    small = statistics.median(timings_ms(scan_of(2_000), 60))
    large = statistics.median(timings_ms(scan_of(10_000), 30))
    assert large <= 7 * small
