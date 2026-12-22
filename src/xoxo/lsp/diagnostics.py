"""Diagnostics of an open document: the scanner's at each change,
the compile check later, off the loop, for the current version only.

Nothing here knows pygls: the server converts and publishes.
"""

import asyncio
import logging
import os
from collections.abc import Callable, Mapping
from concurrent.futures import Executor
from dataclasses import dataclass

from xoxo.compiler import analyse
from xoxo.compiler.file_shadow import FileShadow, file_shadow
from xoxo.lsp.documents import Document
from xoxo.lsp.sources import SESSION_BUILTINS, EditorSources
from xoxo.syntax import Diagnostic
from xoxo.syntax.source import Span
from xoxo.syntax.tokens import ScanResult

# Seconds between the last change and the compile check; tests lower it.
CHECK_DELAY = 0.25

# uri, version, errors, warnings
Publish = Callable[[str, int, list[Diagnostic], tuple[Diagnostic, ...]], None]


def scanner_diagnostics(result: ScanResult) -> list[Diagnostic]:
    """Every error the scanner found."""
    return list(result.diagnostics)


def merged(scanner: list[Diagnostic], compiled: Diagnostic | None) -> list[Diagnostic]:
    """The scanner's errors plus the compile error, unless one of them has its span and
    message (the parser raises the scanner's first)."""
    if compiled is None:
        return list(scanner)
    if any(d.span == compiled.span and d.message == compiled.message for d in scanner):
        return list(scanner)
    return [*scanner, compiled]


def kept(compiled: Diagnostic | None, old: str, new: str) -> Diagnostic | None:
    """The compile error last published for ``old``, when it still holds for ``new``:
    it ends before the first offset where the texts differ, so its offsets have not
    moved. Else None (the check will say)."""
    if compiled is None:
        return None
    first = len(os.path.commonprefix([old, new]))  # noqa: RUF071  (characters, not paths)
    return compiled if compiled.span.end < first else None


def kept_warnings(
    found: tuple[Diagnostic, ...], old: str, new: str
) -> tuple[Diagnostic, ...]:
    """The warnings last published for ``old`` that still hold for ``new``: each one
    that ends before the first offset where the texts differ."""
    first = len(os.path.commonprefix([old, new]))  # noqa: RUF071  (characters, not paths)
    return tuple(d for d in found if d.span.end < first)


@dataclass(frozen=True, slots=True)
class Analysis:
    """What the check of a text found: its compile error, its warnings, when it parsed
    its shadow and, when it could be lowered, the names read from the environment."""

    compiled: Diagnostic | None
    shadow: FileShadow | None
    warnings: tuple[Diagnostic, ...] = ()
    text: str = ""  # the text that was checked
    environment: tuple[Span, ...] | None = None


def analyse_document(document: Document) -> Analysis:
    """The compile error of the document's current text, or None, and its shadow when
    it parses (one parse for both)."""
    checked = analyse(document.src, warnings=True, provided=SESSION_BUILTINS)
    compiled = checked.error.diagnostic if checked.error is not None else None
    shadow = None
    if checked.module is not None:
        shadow = file_shadow(
            checked.module, document.text, EditorSources(None).env_is_sequence
        )
    return Analysis(
        compiled, shadow, checked.warnings, document.text, checked.environment
    )


def store(current: Document, analysis: Analysis, version: int) -> bool:
    """Keep what the check of ``version`` found on ``current``: its shadow (valid for
    its own text, whatever the document became since; a later one that is already
    there stays) and, when the document is still at ``version``, its compile error.
    Whether it was still there."""
    if analysis.shadow is not None and current.shadow_version <= version:
        current.shadow, current.shadow_version = analysis.shadow, version
    if current.version != version:
        return False
    current.compiled = analysis.compiled
    current.warnings = analysis.warnings
    current.analysed = version
    if analysis.environment is not None:  # else the last ones found stay
        current.environment = analysis.environment
        current.environment_of = analysis.text
    return True


@dataclass(frozen=True, slots=True)
class PullReport:
    """The answer to a pull: the version as ``result_id`` and the errors and warnings,
    or None for ``found`` when the client's ``previous`` result still holds."""

    result_id: str
    found: list[Diagnostic] | None
    warnings: tuple[Diagnostic, ...] = ()


def pull_report(document: Document, previous: str | None) -> PullReport:
    """The diagnostics of the document's current text, for a client that pulls. The
    check runs on a snapshot, here and now, and its analysis is stored as the
    scheduler's would be; the same version again is answered from that."""
    version, text = document.version, document.text  # as the scheduler's snapshot
    result_id = str(version)
    if previous == result_id and document.analysed == version:
        return PullReport(result_id, None)
    snapshot = Document(document.uri, document.name, text, version)
    analysis = analyse_document(snapshot)
    store(document, analysis, version)
    return PullReport(
        result_id,
        merged(scanner_diagnostics(snapshot.scan()), analysis.compiled),
        analysis.warnings,
    )


class CheckScheduler:
    """One debounced compile check per document. Every method runs on the loop; the
    check itself runs in ``executor`` (the default one when None). ``recolor`` is
    called when a check changes which names are read from the environment."""

    def __init__(
        self,
        documents: Mapping[str, Document],
        publish: Publish,
        executor: Executor | None = None,
        recolor: Callable[[], None] = lambda: None,
    ) -> None:
        self._documents = documents
        self._publish = publish
        self._executor = executor
        self._recolor = recolor
        self._timers: dict[str, asyncio.TimerHandle] = {}
        self._tasks: set[asyncio.Task[None]] = set()

    def start(self, uri: str, delay: float | None = None) -> None:
        """(Re)start the document's check in ``delay`` seconds (``CHECK_DELAY`` when
        None; 0 starts it now)."""
        self.cancel(uri)
        wait = CHECK_DELAY if delay is None else delay
        loop = asyncio.get_running_loop()
        if wait <= 0:
            self._launch(uri)
        else:
            self._timers[uri] = loop.call_later(wait, self._launch, uri)

    def cancel(self, uri: str) -> None:
        timer = self._timers.pop(uri, None)
        if timer is not None:
            timer.cancel()

    def _launch(self, uri: str) -> None:
        self._timers.pop(uri, None)
        task = asyncio.get_running_loop().create_task(self._run(uri))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _run(self, uri: str) -> None:
        document = self._documents.get(uri)
        if document is None:
            return
        version = document.version
        snapshot = Document(document.uri, document.name, document.text, version)
        analysis: Analysis
        try:
            analysis = await asyncio.get_running_loop().run_in_executor(
                self._executor, analyse_document, snapshot
            )
        except Exception as error:  # not BaseException: CancelledError must cancel
            logging.getLogger(__name__).warning(
                "compile check of %s failed: %s: %s", uri, type(error).__name__, error
            )
            analysis = Analysis(None, None)
        current = self._documents.get(uri)
        if current is None:
            return
        served = current.environment_spans()
        if not store(current, analysis, version):
            return  # a newer text has its own check
        if current.environment_spans() != served:
            self._recolor()
        self._publish(
            uri,
            version,
            merged(scanner_diagnostics(current.scan()), analysis.compiled),
            analysis.warnings,
        )
