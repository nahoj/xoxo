"""The scanner's diagnostics, the merge, and the debounced compile check (A§21)."""

import asyncio
import threading
import time

import pytest

from xoxo.lsp import diagnostics
from xoxo.lsp.diagnostics import CheckScheduler, kept, merged, scanner_diagnostics
from xoxo.lsp.documents import Document
from xoxo.syntax import Diagnostic
from xoxo.syntax.source import Span

URI = "file:///t.xo"


def test_scanner_diagnostics() -> None:
    document = Document(URI, "/t.xo", "echo 'abc\n", 1)
    found = scanner_diagnostics(document.scan())
    assert found == list(document.scan().diagnostics)


def test_merged_drops_the_scanners_duplicate() -> None:
    first = Diagnostic(Span(3, 4), "`>` needs a target")
    other = Diagnostic(Span(0, 1), "other")
    assert merged([first], Diagnostic(Span(3, 4), "`>` needs a target", "h")) == [first]
    assert merged([first], other) == [first, other]
    assert merged([first], Diagnostic(Span(3, 4), "different")) == [
        first,
        Diagnostic(Span(3, 4), "different"),
    ]
    assert merged([first], None) == [first]


ERROR = Diagnostic(Span(0, 5), "invalid syntax")


@pytest.mark.parametrize(
    ("compiled", "old", "new", "expected"),
    [
        (ERROR, "x" * 30, "x" * 20 + "y" + "x" * 9, ERROR),  # edit at 20: kept
        (ERROR, "x" * 30, "x" * 5 + "y" + "x" * 24, None),  # at the error's end
        (ERROR, "x" * 30, "xx" + "y" + "x" * 27, None),  # inside it
        (Diagnostic(Span(5, 5), "e"), "abcde", "abcdef", None),  # empty, at the end
        (ERROR, "x" * 30, "x" * 30, ERROR),  # old == new
        (None, "abc", "abd", None),
    ],
    ids=["after", "at the end", "inside", "empty span at the end", "same text", "none"],
)
def test_kept(
    compiled: Diagnostic | None, old: str, new: str, expected: Diagnostic | None
) -> None:
    assert kept(compiled, old, new) == expected


class Probe:
    """A scheduler over one document whose publishing is a list."""

    def __init__(self, text: str = "ls >") -> None:
        self.documents = {URI: Document(URI, "/t.xo", text, 1)}
        self.published: list[tuple[int, list[Diagnostic]]] = []
        self.scheduler = CheckScheduler(
            self.documents,
            lambda uri, version, found: self.published.append((version, found)),
        )

    def edit(self, text: str, version: int) -> None:
        document = self.documents[URI]
        document.text, document.version = text, version


def test_two_changes_start_one_check(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []
    real = diagnostics.compile_check

    def counting(document: Document) -> Diagnostic | None:
        calls.append(document.version)
        return real(document)

    monkeypatch.setattr(diagnostics, "compile_check", counting)

    async def scenario() -> Probe:
        probe = Probe()
        probe.scheduler.start(URI, 0.2)
        await asyncio.sleep(0.1)
        probe.edit("ls > ", 2)
        probe.scheduler.start(URI, 0.2)
        await asyncio.sleep(0.6)
        return probe

    probe = asyncio.run(scenario())
    assert calls == [2]
    assert [v for v, _ in probe.published] == [2]
    assert [d.message for d in probe.published[0][1]] == ["`>` needs a target"]


def test_a_stale_check_publishes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    started, release = threading.Event(), threading.Event()
    real = diagnostics.compile_check

    def slow(document: Document) -> Diagnostic | None:
        started.set()
        release.wait(5)
        return real(document)

    monkeypatch.setattr(diagnostics, "compile_check", slow)

    async def scenario() -> Probe:
        probe = Probe()
        probe.documents[URI].version = 3
        probe.scheduler.start(URI, 0)
        for _ in range(100):
            if started.is_set():
                break
            await asyncio.sleep(0.01)
        probe.edit("ls", 4)
        release.set()
        await asyncio.sleep(0.3)
        return probe

    probe = asyncio.run(scenario())
    assert probe.published == []


def test_cancel_and_a_closed_document() -> None:
    async def scenario() -> Probe:
        probe = Probe()
        probe.scheduler.start(URI, 0.05)
        probe.scheduler.cancel(URI)
        await asyncio.sleep(0.2)
        probe.scheduler.start(URI, 0)
        del probe.documents[URI]
        await asyncio.sleep(0.2)
        return probe

    assert asyncio.run(scenario()).published == []


def test_a_valid_document_publishes_an_empty_list() -> None:
    async def scenario() -> Probe:
        probe = Probe("ls\n")
        probe.scheduler.start(URI, 0)
        await asyncio.sleep(0.5)
        return probe

    assert asyncio.run(scenario()).published == [(1, [])]


def test_the_delay_is_a_constant(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(diagnostics, "CHECK_DELAY", 0.01)

    async def scenario() -> float:
        probe = Probe("ls\n")
        begin = time.monotonic()
        probe.scheduler.start(URI)
        while not probe.published and time.monotonic() - begin < 5:
            await asyncio.sleep(0.01)
        return time.monotonic() - begin

    assert asyncio.run(scenario()) < 2


def test_a_check_that_raises_is_logged_and_counts_as_none(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def failing(document: Document) -> Diagnostic | None:
        raise RecursionError("too deep")

    monkeypatch.setattr(diagnostics, "compile_check", failing)

    async def scenario() -> Probe:
        probe = Probe()
        probe.scheduler.start(URI, 0)
        await asyncio.sleep(0.3)
        return probe

    with caplog.at_level("WARNING"):
        probe = asyncio.run(scenario())
    document = probe.documents[URI]
    assert probe.published == [(1, scanner_diagnostics(document.scan()))]
    warnings = [r for r in caplog.records if r.levelname == "WARNING"]
    assert len(warnings) == 1
    assert "RecursionError" in warnings[0].getMessage()


def test_the_real_check_of_200_nested_parentheses() -> None:
    errors: list[dict[str, object]] = []

    async def scenario() -> Probe:
        asyncio.get_running_loop().set_exception_handler(
            lambda loop, context: errors.append(context)
        )
        probe = Probe("(" * 200 + ")" * 200 + "\n")
        probe.scheduler.start(URI, 0)
        await asyncio.sleep(1)
        return probe

    probe = asyncio.run(scenario())
    assert len(probe.published) == 1
    assert errors == []
