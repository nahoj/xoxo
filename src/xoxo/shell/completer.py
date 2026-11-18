"""The completer of the REPL, built when the first completion needs it (F5).

Nothing related to completion is imported before the first prompt: the engine and its
providers are loaded in a background thread that starts as the prompt appears, or by
the first Tab, whichever comes first.
"""

import threading
from collections.abc import Callable, Iterable

from prompt_toolkit.completion import CompleteEvent, Completer, Completion
from prompt_toolkit.document import Document

from xoxo.runtime import Session
from xoxo.shell.sources import SessionSources
from xoxo.syntax.scan_cache import ScanCache


def session_completer(
    session: Session,
    on_markers: Callable[[tuple[str, ...], Document], None] | None = None,
    cache: ScanCache | None = None,
) -> Completer:
    """The completer over a running session; ``on_markers`` is told what each
    completion has to say outside the menu; ``cache`` is the scan that the lexer of the
    prompt shares with the engine."""
    from xoxo.completion import Engine
    from xoxo.completion.ptk import XoxoCompleter

    return XoxoCompleter(Engine(SessionSources(session), cache), on_markers)


class LazyCompleter(Completer):
    """A completer made by ``factory`` on first use, from any thread."""

    def __init__(self, factory: Callable[[], Completer]) -> None:
        self._factory = factory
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
