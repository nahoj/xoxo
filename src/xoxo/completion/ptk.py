"""The prompt_toolkit side of completion (ARCHITECTURE.md §13.7).

``XoxoCompleter.get_completions`` runs on prompt_toolkit's completion thread
(``complete_in_thread=True``); prompt_toolkit drops what it returns when the document
has changed meanwhile, which is all the "generation counter" the engine needs.
"""

from collections.abc import Callable, Iterator

from prompt_toolkit.completion import CompleteEvent, Completer, Completion
from prompt_toolkit.document import Document

from xoxo.completion.engine import Engine


class XoxoCompleter(Completer):
    """The completions of an ``Engine`` for the text before the cursor."""

    def __init__(
        self,
        engine: Engine,
        on_markers: Callable[[tuple[str, ...], Document], None] | None = None,
    ) -> None:
        self._engine = engine
        self._all_names = False
        # Where the markers go: the shell shows them outside the menu, since a menu
        # of only markers would be applied as a completion that inserts nothing.
        self._on_markers = on_markers

    def empty_name_count(self, text: str, cursor: int) -> int | None:
        """The size of the list a Tab on an empty command name would open, or None
        when the cursor is not at one (§12, decision 48). Never raises."""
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
