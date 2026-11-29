"""Latency budgets L1, L1b, L1c, L2 and L3 (ARCHITECTURE.md, Latency budgets; tokens, completion, hover). Run with `pytest -m perf`.

Thresholds are three times the budgets (study §4.8)."""

# Budgets: L1 <= 20 ms p95, L1b <= 40 ms p95, L1c <= 20 ms p95, L2 <= 30 ms p95, L3 <= 150 ms p95. The
# asserted thresholds below are 3x those budgets (60, 120, 60, 90 and 450 ms), as in the
# other perf files (decision 133).

import statistics
from pathlib import Path

import pytest

from tests.completion.test_perf import timings_ms
from tests.programs import file_text, mixed_text
from xoxo.compiler.file_shadow import file_shadow
from xoxo.completion.providers import jedi as jedi_provider
from xoxo.config import config
from xoxo.lsp.documents import Document
from xoxo.lsp.positions import Encoding
from xoxo.lsp.python import hover
from xoxo.lsp.server import complete_document, semantic_data, semantic_range_data
from xoxo.syntax import SourceFile, parse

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


def test_l1c_tokens_of_a_range_after_a_one_character_edit() -> None:
    """Lines 400-460 of a 50 kB document, after an edit at its end."""
    text = mixed_text(50_000)
    lines = text.split("\n")
    start = sum(len(line) + 1 for line in lines[:400])
    end = sum(len(line) + 1 for line in lines[:460])
    document = Document("file:///t.xo", "/t.xo", text, 1)
    semantic_range_data(document, start, end, Encoding.UTF16)  # the open
    counter = 0

    def edit_and_tokens() -> None:
        nonlocal counter
        counter += 1
        document.text += "x" if counter % 2 else "y"
        document.version += 1
        assert semantic_range_data(document, start, end, Encoding.UTF16)

    times = timings_ms(edit_and_tokens, RUNS)
    p95 = times[int(RUNS * 0.95)]
    print(f"L1c: median {statistics.median(times):.1f} ms, p95 {p95:.1f} ms")
    assert p95 <= 60.0  # 3x the 20 ms budget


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


def test_l3_hover_in_a_file() -> None:
    """A name in the middle of a 10 kB file, warm (its first call parses the file's
    imports, the preamble's runtime modules included)."""
    text = file_text(10_000)
    shadow = file_shadow(parse(SourceFile("t", text)), text)
    offset = text.index("out_20 = ") + 2
    old_timeout = config.completion_timeout
    config.completion_timeout = 30.0
    try:
        first = hover(shadow, offset, "/t.xo")
        assert first is not None and "out_20: str" in first
        times = timings_ms(lambda: hover(shadow, offset, "/t.xo"), RUNS)
    finally:
        config.completion_timeout = old_timeout
        jedi_provider.drain(30.0)
    p95 = times[int(RUNS * 0.95)]
    print(f"L3: median {statistics.median(times):.1f} ms, p95 {p95:.1f} ms")
    assert p95 <= 450.0  # 3x the 150 ms budget
