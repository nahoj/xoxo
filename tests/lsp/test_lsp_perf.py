"""Latency budgets L1, L1b and L2 (ARCHITECTURE.md, Latency budgets; tokens, completion). Run with `pytest -m perf`.

Thresholds are three times the budgets (study §4.8)."""

# Budgets: L1 <= 20 ms p95, L1b <= 40 ms p95, L2 <= 30 ms p95. The asserted thresholds
# below are 3x those budgets (60, 120 and 90 ms), as in the other perf files (decision 133).

import statistics
from pathlib import Path

import pytest

from tests.completion.test_perf import timings_ms
from tests.programs import mixed_text
from xoxo.config import config
from xoxo.lsp.documents import Document
from xoxo.lsp.positions import Encoding
from xoxo.lsp.server import complete_document, semantic_data

pytestmark = pytest.mark.perf

RUNS = 100  # 40 runs make the p95 the second-worst sample: one stall fails the row
TEXT = mixed_text(10_000)


def test_l1_tokens_after_a_one_character_edit() -> None:
    document = Document("file:///t.xo", "/t.xo", TEXT, 1)
    semantic_data(document, Encoding.UTF16)  # the open: its scan is cached
    counter = 0

    def edit_and_tokens() -> None:
        nonlocal counter
        counter += 1
        document.text += "x" if counter % 2 else "y"
        document.version += 1
        semantic_data(document, Encoding.UTF16)

    times = timings_ms(edit_and_tokens, RUNS)
    p95 = times[int(RUNS * 0.95)]
    print(f"L1: median {statistics.median(times):.1f} ms, p95 {p95:.1f} ms")
    assert p95 <= 60.0  # 3x the 20 ms budget


def test_l1b_tokens_of_a_new_document() -> None:
    def new_document() -> None:
        semantic_data(Document("file:///t.xo", "/t.xo", TEXT, 1), Encoding.UTF16)

    times = timings_ms(new_document, RUNS)
    p95 = times[int(RUNS * 0.95)]
    print(f"L1b: median {statistics.median(times):.1f} ms, p95 {p95:.1f} ms")
    assert p95 <= 120.0  # 3x the 40 ms budget


def test_l2_completion_of_a_command_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The end of a 10 kB document, a command name with a prefix, 5k commands on PATH."""
    for number in range(5_000):
        path = tmp_path / f"cmd-{number:04}"
        path.write_text("")
        path.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr(config, "carapace", False)
    document = Document("file:///t.xo", "/t.xo", TEXT + "\ncmd-1", 1)
    counter = 0

    def edit_and_complete() -> None:
        nonlocal counter
        counter += 1
        document.text = TEXT + f"\ncmd-{1 + counter % 2}"
        document.version += 1
        answer = complete_document(
            document, document.text.count("\n"), 5, Encoding.UTF16, None
        )
        assert answer.items

    edit_and_complete()  # warm: the PATH index, the engine
    times = timings_ms(edit_and_complete, RUNS)
    p95 = times[int(RUNS * 0.95)]
    print(f"L2: median {statistics.median(times):.1f} ms, p95 {p95:.1f} ms")
    assert p95 <= 90.0  # 3x the 30 ms budget
