"""Scan speed (architecture.md, Latency budgets). Run with `pytest -m perf`.

Budgets (architecture.md, Latency budgets): a full scan of 2 kB is a guard at 3 ms p99; after a one-character
edit on the last line of 10 kB, a cached scan costs at most 1 ms p99. The thresholds
here are three times the budgets, to absorb slower CI machines (study §4.8).
"""

import statistics
import time
from collections.abc import Callable

import pytest

from tests.programs import mixed_text
from xoxo.syntax.scan_cache import ScanCache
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


def best_median_ms(work: Callable[[], object], *, runs: int, rounds: int = 5) -> float:
    """The median of ``work``, best of a few rounds: one median alone varied by 2x locally."""
    return min(statistics.median(timings_ms(work, runs)) for _ in range(rounds))


def scan_of(size: int) -> Callable[[], object]:
    src = SourceFile("t", mixed_text(size))
    return lambda: scan(src)


# (size in characters, p99 threshold in ms)
SIZES = [(100, 0.5), (2_000, 9.0)]


@pytest.mark.parametrize(("size", "limit"), SIZES)
def test_scan_speed(size: int, limit: float) -> None:
    assert p99_ms(scan_of(size)) <= limit


def test_scan_time_grows_linearly() -> None:
    """10 kB takes about five times as long as 2 kB: no quadratic behaviour."""
    small = best_median_ms(scan_of(2_000), runs=20)
    large = best_median_ms(scan_of(10_000), runs=10)
    assert large <= 7 * small


def test_cached_scan_after_an_edit_on_the_last_line() -> None:
    """The cost is that of the edited line, not of the 10 kB before it."""
    text = mixed_text(10_000).rsplit("\n", 1)[0] + "\nls -la | grep py"
    cache = ScanCache()
    cache.scan(text)
    edited = [text + "x", text]  # alternate: every call is a one-character edit
    calls = iter(range(10**6))
    assert p99_ms(lambda: cache.scan(edited[next(calls) % 2])) <= 3.0
