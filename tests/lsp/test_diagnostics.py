"""The scanner's diagnostics, the merge, and the debounced compile check."""

import asyncio
import threading
import time
from importlib.resources import files

import pytest

from xoxo.lsp import diagnostics
from xoxo.lsp.diagnostics import (
    Analysis,
    CheckScheduler,
    analyse_document,
    kept,
    kept_warnings,
    merged,
    pull_report,
    scanner_diagnostics,
    store,
)
from xoxo.lsp.documents import Document, moved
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
            lambda uri, version, found, warned: self.published.append((version, found)),
        )

    def edit(self, text: str, version: int) -> None:
        document = self.documents[URI]
        document.text, document.version = text, version


def test_two_changes_start_one_check(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []
    real = diagnostics.analyse_document

    def counting(document: Document) -> Analysis:
        calls.append(document.version)
        return real(document)

    monkeypatch.setattr(diagnostics, "analyse_document", counting)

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
    real = diagnostics.analyse_document

    def slow(document: Document) -> Analysis:
        started.set()
        release.wait(5)
        return real(document)

    monkeypatch.setattr(diagnostics, "analyse_document", slow)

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
    def failing(document: Document) -> Analysis:
        raise RecursionError("too deep")

    monkeypatch.setattr(diagnostics, "analyse_document", failing)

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


async def _check(probe: Probe) -> None:
    probe.scheduler.start(URI, 0)
    await asyncio.sleep(0.5)


def test_a_valid_document_gets_its_shadow() -> None:
    async def scenario() -> Probe:
        probe = Probe("x = $(ls)\ny = x\n")
        await _check(probe)
        return probe

    document = asyncio.run(scenario()).documents[URI]
    assert document.shadow is not None
    assert document.shadow.source == "x = $(ls)\ny = x\n"
    assert document.shadow_version == 1
    assert document.current_shadow() is document.shadow


def test_a_file_that_stops_parsing_keeps_its_shadow() -> None:
    async def scenario() -> Probe:
        probe = Probe("a = 1\nb = a\n")
        await _check(probe)
        probe.edit("a = 1\nb = a\nls >\n", 2)
        await _check(probe)
        return probe

    document = asyncio.run(scenario()).documents[URI]
    assert document.compiled is not None
    assert document.shadow is not None
    assert document.shadow.source == "a = 1\nb = a\n"
    assert document.shadow_version == 1
    current = document.current_shadow()
    assert current is not None
    assert current.source == "a = 1\nb = a\nls >\n"
    assert current.body == "a = 1\nb = a\nls >\n"
    assert document.current_shadow() is current  # cached per text


def test_a_document_that_never_parsed_has_no_shadow() -> None:
    document = Document(URI, "/t.xo", "ls >", 1)
    assert document.current_shadow() is None
    analysis = analyse_document(document)
    assert analysis.shadow is None
    assert analysis.compiled is not None


def test_an_arrow_lambda_has_no_diagnostic() -> None:
    analysis = analyse_document(Document(URI, "/t.xo", "f = x => x\n", 1))
    assert analysis.compiled is None
    assert not analysis.warnings


def test_a_file_that_parses_but_does_not_compile_has_a_shadow() -> None:
    analysis = analyse_document(Document(URI, "/t.xo", "return 1\n", 1))
    assert analysis.compiled is not None
    assert analysis.shadow is not None


def test_a_check_that_ends_late_keeps_the_later_shadow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    release = threading.Event()
    real = diagnostics.analyse_document

    def slow_first(document: Document) -> Analysis:
        if document.version == 1:
            release.wait(5)
        return real(document)

    monkeypatch.setattr(diagnostics, "analyse_document", slow_first)

    async def scenario() -> Probe:
        probe = Probe("a = 1\n")
        probe.scheduler.start(URI, 0)
        await asyncio.sleep(0.1)  # the first check is waiting
        probe.edit("b = 2\n", 2)
        probe.scheduler.start(URI, 0)
        await asyncio.sleep(0.4)
        release.set()
        await asyncio.sleep(0.4)
        return probe

    probe = asyncio.run(scenario())
    document = probe.documents[URI]
    assert document.shadow is not None
    assert document.shadow.source == "b = 2\n"
    assert document.shadow_version == 2
    assert [v for v, _ in probe.published] == [2]


def test_a_check_for_an_old_text_still_stores_its_shadow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    release = threading.Event()
    real = diagnostics.analyse_document

    def slow(document: Document) -> Analysis:
        release.wait(5)
        return real(document)

    monkeypatch.setattr(diagnostics, "analyse_document", slow)

    async def scenario() -> Probe:
        probe = Probe("a = 1\n")
        probe.scheduler.start(URI, 0)
        await asyncio.sleep(0.1)
        probe.edit("a = 12\n", 2)
        release.set()
        await asyncio.sleep(0.4)
        return probe

    probe = asyncio.run(scenario())
    document = probe.documents[URI]
    assert probe.published == []
    assert document.shadow is not None
    assert document.shadow.source == "a = 1\n"
    current = document.current_shadow()
    assert current is not None
    assert current.body == "a = 12\n"


@pytest.mark.parametrize(
    ("uri", "path"),
    [
        ("file:///home/a%20b/t.xo", "/home/a b/t.xo"),
        ("untitled:Untitled-1", None),
    ],
    ids=["file", "other scheme"],
)
def test_document_path(uri: str, path: str | None) -> None:
    assert Document(uri, "n", "", 1).path == path


def test_a_pull_of_a_valid_document_is_full_and_empty() -> None:
    document = Document(URI, "/t.xo", "x = $(ls)\n", 1)
    report = pull_report(document, None)
    assert (report.result_id, report.found) == ("1", [])
    assert document.shadow is not None and document.analysed == 1


@pytest.mark.parametrize(
    ("text", "message"),
    [("ls >\n", "`>` needs a target"), ("for i in range(2): echo hi\n", "`$ `")],
    ids=["scanner", "compile"],
)
def test_a_pull_reports_the_errors(text: str, message: str) -> None:
    report = pull_report(Document(URI, "/t.xo", text, 1), None)
    assert report.found is not None
    assert [message in f"{d.message} {d.hint}" for d in report.found] == [True]


def test_the_same_result_id_twice_is_unchanged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    document = Document(URI, "/t.xo", "ls >\n", 1)
    first = pull_report(document, None)
    calls: list[int] = []
    real = diagnostics.analyse_document
    monkeypatch.setattr(
        diagnostics,
        "analyse_document",
        lambda d: (calls.append(d.version), real(d))[1],
    )
    again = pull_report(document, first.result_id)
    assert (again.result_id, again.found) == ("1", None)
    assert calls == []  # no check: the analysis is kept
    full = pull_report(document, None)  # no previous id: full
    assert full.found == first.found and calls == [1]


def test_a_newer_version_is_full() -> None:
    document = Document(URI, "/t.xo", "ls >\n", 1)
    first = pull_report(document, None)
    document.text, document.version = "ls\n", 2
    second = pull_report(document, first.result_id)
    assert (second.result_id, second.found) == ("2", [])


def test_a_pull_of_a_version_the_check_has_not_analysed_is_full() -> None:
    """The client's previous id matches, but no analysis is stored for this version."""
    document = Document(URI, "/t.xo", "ls >\n", 1)
    assert pull_report(document, "1").found is not None


WARNED = 'x = "\\d"\n'  # the line is `x = "\d"`


def test_a_warning_is_not_an_error() -> None:
    report = pull_report(Document(URI, "/t.xo", WARNED, 1), None)
    assert report.found == []
    assert ["invalid escape sequence" in w.message for w in report.warnings] == [True]
    assert report.warnings[0].span == Span(0, len(WARNED) - 1)


def test_an_edit_after_a_warning_keeps_it_and_one_before_drops_it() -> None:
    warned = pull_report(Document(URI, "/t.xo", WARNED, 1), None).warnings
    assert kept_warnings(warned, WARNED, WARNED + "y = 1\n") == warned
    assert kept_warnings(warned, WARNED, "# c\n" + WARNED) == ()
    assert kept_warnings(warned, WARNED, WARNED.replace("x", "xy", 1)) == ()


def warned(text: str) -> list[tuple[str, str]]:
    """Each warning of the check of ``text``: what it marks, and its message."""
    analysis = analyse_document(Document(URI, "/t.xo", text, 1))
    return [(text[d.span.start : d.span.end], d.message) for d in analysis.warnings]


def test_an_undefined_lowercase_name_is_a_warning() -> None:
    message = "`foo` is not defined here: it would be read from the environment"
    assert warned("@ print(foo, FOO, aliases, PATH)\n") == [("foo", message)]
    assert [name for name, _ in warned("@ print(Foo_1, _1)\n")] == ["Foo_1"]


def test_the_example_rc_file_gives_no_warning() -> None:
    assert warned((files("xoxo") / "data" / "rc.xo").read_text()) == []


def test_the_names_of_the_last_text_that_lowered_stay() -> None:
    document = Document(URI, "/t.xo", "@ print(foo)\n", 1)
    store(document, analyse_document(document), 1)
    assert document.environment_spans() == {(8, 11)}
    document.text, document.version = "@ print(foo)\n@ (\n", 2
    store(document, analyse_document(document), 2)
    assert document.environment_spans() == {(8, 11)}
    document.text, document.version = "@ foo = 1\n@ print(foo)\n", 3
    store(document, analyse_document(document), 3)
    assert document.environment_spans() == set()


# (edit, old, new, where the spans of the names `ab` and `cd` of `ab + cd` then are)
MOVED = [
    ("none", "ab + cd", "ab + cd", {(0, 2), (5, 7)}),
    ("between", "ab + cd", "ab - 1 + cd", {(0, 2), (9, 11)}),
    ("before", "ab + cd", "x + ab + cd", {(4, 6), (9, 11)}),
    ("after", "ab + cd", "ab + cd\n", {(0, 2), (5, 7)}),
    ("inside a name", "ab + cd", "axb + cd", {(6, 8)}),
    # (0, 2) is no name of the new text, so it colors nothing
    ("a name grows", "ab + cd", "abc + cd", {(0, 2), (6, 8)}),
    ("removed", "ab + cd", "", set()),
]


@pytest.mark.parametrize(
    ("old", "new", "expected"), [r[1:] for r in MOVED], ids=[r[0] for r in MOVED]
)
def test_moved(old: str, new: str, expected: set[tuple[int, int]]) -> None:
    assert moved((Span(0, 2), Span(5, 7)), old, new) == expected


def test_a_check_that_changes_the_names_asks_for_the_colors() -> None:
    recolored: list[None] = []

    async def scenario() -> None:
        documents = {URI: Document(URI, "/t.xo", "@ print(foo)", 1)}
        scheduler = CheckScheduler(
            documents,
            lambda *published: None,
            recolor=lambda: recolored.append(None),
        )
        for version, text in enumerate(["@ print(foo)", "@ print(foo)  "], 1):
            documents[URI].text, documents[URI].version = text, version
            scheduler.start(URI, 0)
            await asyncio.sleep(0.5)

    asyncio.run(scenario())
    assert len(recolored) == 1
