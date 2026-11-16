"""The prompt_toolkit side of completion (ARCHITECTURE.md §13.7).

``XoxoCompleter.get_completions`` runs on prompt_toolkit's completion thread
(``complete_in_thread=True``); prompt_toolkit drops what it returns when the document
has changed meanwhile, which is all the "generation counter" the engine needs.
"""

from collections.abc import Iterator

from prompt_toolkit.completion import CompleteEvent, Completer, Completion
from prompt_toolkit.document import Document
from prompt_toolkit.formatted_text import FormattedText

from xoxo.completion.engine import Engine


class XoxoCompleter(Completer):
    """The completions of an ``Engine`` for the text before the cursor."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def warm_up(self) -> None:
        """Build the engine's slow indexes; the caller picks the thread."""
        self._engine.warm_up()

    def get_completions(
        self, document: Document, complete_event: CompleteEvent
    ) -> Iterator[Completion]:
        cursor = document.cursor_position
        completions = self._engine.complete(document.text, cursor)
        for item in completions.items:
            yield Completion(
                item.text,
                start_position=item.start - cursor,
                display=item.display,
                display_meta=item.meta,
            )
        for marker in completions.markers:
            # A marker is shown in the menu and inserts nothing.
            yield Completion("", display=FormattedText([("italic", marker)]))
