"""The completer of the REPL, built when the first completion needs it (F5).

Nothing related to completion is imported before the first prompt: the engine and its
providers are loaded in a background thread that starts as the prompt appears, or by
the first Tab, whichever comes first.
"""

import contextlib
import threading
from collections.abc import Callable, Iterable, Iterator
from typing import TYPE_CHECKING

from prompt_toolkit.completion import CompleteEvent, Completer, Completion
from prompt_toolkit.document import Document

from xoxo.interpreter.sources import SessionSources
from xoxo.runtime import Session
from xoxo.syntax.scan_cache import ScanCache

if TYPE_CHECKING:  # the engine is imported on first use (F5)
    from xoxo.completion.engine import Engine


def session_completer(
    session: Session,
    on_markers: Callable[[tuple[str, ...], Document], None] | None = None,
    cache: ScanCache | None = None,
) -> Completer:
    """The completer over a running session; ``on_markers`` is told what each
    completion has to say outside the menu; ``cache`` is the scan that the lexer of the
    prompt shares with the engine."""
    from xoxo.completion import Engine

    return XoxoCompleter(Engine(SessionSources(session), cache), on_markers)


class LazyCompleter(Completer):
    """A completer made by ``factory`` on first use, from any thread. ``on_warm`` is
    called at the end of the warm-up, in its thread."""

    def __init__(
        self,
        factory: Callable[[], Completer],
        on_warm: Callable[[], None] | None = None,
    ) -> None:
        self._factory = factory
        self._on_warm = on_warm
        self._completer: Completer | None = None
        self._lock = threading.Lock()
        self._started = False

    def start(self) -> None:
        """Make the completer, and have it build its indexes, in the background.
        Only the first call does anything."""
        if not self._started:
            self._started = True
            thread = threading.Thread(
                target=self._warm_up, name="xoxo-warm", daemon=True
            )
            thread.start()

    def _warm_up(self) -> None:
        completer = self._get()
        warm_up = getattr(completer, "warm_up", None)
        if warm_up is not None:
            warm_up()
        if self._on_warm is not None:
            with contextlib.suppress(Exception):  # as a failed warm-up step
                self._on_warm()

    def _get(self) -> Completer:
        with self._lock:
            if self._completer is None:
                self._completer = self._factory()
            return self._completer

    def empty_name_count(self, text: str, cursor: int) -> int | None:
        """What the engine says about a Tab on an empty command name; builds the
        engine now if it is not ready (never guesses from the text)."""
        count = getattr(self._get(), "empty_name_count", None)
        return None if count is None else count(text, cursor)

    def list_all_names_once(self) -> None:
        """Let the next completion list every command name."""
        once = getattr(self._get(), "list_all_names_once", None)
        if once is not None:
            once()

    def get_completions(
        self, document: Document, complete_event: CompleteEvent
    ) -> Iterable[Completion]:
        return self._get().get_completions(document, complete_event)


# ``XoxoCompleter.get_completions`` runs on prompt_toolkit's completion thread
# (``complete_in_thread=True``); prompt_toolkit drops what it returns when the document
# has changed meanwhile, which is all the "generation counter" the engine needs.
class XoxoCompleter(Completer):
    """The completions of an ``Engine`` for the text before the cursor."""

    def __init__(
        self,
        engine: "Engine",
        on_markers: Callable[[tuple[str, ...], Document], None] | None = None,
    ) -> None:
        self._engine = engine
        self._all_names = False
        # Where the markers go: the shell shows them outside the menu, since a menu
        # of only markers would be applied as a completion that inserts nothing.
        self._on_markers = on_markers

    def empty_name_count(self, text: str, cursor: int) -> int | None:
        """The size of the list a Tab on an empty command name would open, or None
        when the cursor is not at one. Never raises."""
        try:
            return self._engine.empty_name_count(text, cursor)
        except Exception:
            return None

    def list_all_names_once(self) -> None:
        """The next completion may list every command name: the user said "y"."""
        self._all_names = True

    def warm_up(self) -> None:
        """Build the engine's slow indexes; the caller picks the thread."""
        self._engine.warm_up()

    def get_completions(
        self, document: Document, complete_event: CompleteEvent
    ) -> Iterator[Completion]:
        cursor = document.cursor_position
        all_names, self._all_names = self._all_names, False
        completions = self._engine.complete(document.text, cursor, all_names=all_names)
        for item in completions.items:
            yield Completion(
                item.text,
                start_position=item.start - cursor,
                display=item.display,
                display_meta=item.meta,
            )
        if self._on_markers is not None:
            self._on_markers(completions.markers, document)
