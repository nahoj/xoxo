"""From a buffer and a cursor to completions (ARCHITECTURE.md §13.7).

``analyze`` says what is being typed, the routes say which providers answer, their
candidates are ranked and each is turned into the text that replaces the typed word.
A provider that fails ends in a marker, not in an error: completion never raises into
the prompt.
"""

import threading

from xoxo.completion.analyze import Analyzer
from xoxo.completion.contexts import Context, Located, Nothing
from xoxo.completion.providers import carapace, python
from xoxo.completion.quoting import insertion
from xoxo.completion.rank import rank
from xoxo.completion.results import Candidate, Completion, Completions
from xoxo.completion.routes import route
from xoxo.completion.sources import Sources


class Engine:
    """Completion over a ``Sources``; keeps the scan of the last buffer."""

    def __init__(self, sources: Sources) -> None:
        self._sources = sources
        self._analyzer = Analyzer()

    def context(self, text: str, cursor: int) -> Context:
        """What is being completed at ``cursor``: a function of the text alone."""
        return self._analyzer.analyze(text, cursor)

    def complete(self, text: str, cursor: int) -> Completions:
        """The completions at ``cursor``, best first, and the markers to show."""
        ctx = self.context(text, cursor)
        if isinstance(ctx, Nothing):
            return Completions(markers=(ctx.reason,))
        items: list[Completion] = []
        markers: list[str] = []
        for provider in route(ctx):
            try:
                result = provider(ctx, self._sources)
            except Exception as error:  # a provider's bug is a marker, not a crash
                markers.append(f"completion failed: {type(error).__name__}: {error}")
                continue
            if result.marker and result.marker not in markers:
                markers.append(result.marker)
            prefix = (
                getattr(ctx, "prefix", "") if result.prefix is None else result.prefix
            )
            ranked = rank(result.candidates, prefix, ordered=result.ordered)
            items.extend(_completion(candidate, ctx) for candidate in ranked)
        return Completions(tuple(items), tuple(markers))

    def warm_up(self) -> threading.Thread:
        """Build the slow indexes in a daemon thread: the commands, carapace's list,
        the module names. The first Tab then finds them ready."""
        thread = threading.Thread(
            target=self._warm_up, name="xoxo-warm-up", daemon=True
        )
        thread.start()
        return thread

    def _warm_up(self) -> None:
        self._sources.commands()
        carapace.commands()
        python.warm_up()


def _completion(candidate: Candidate, ctx: Located) -> Completion:
    text, start = insertion(candidate, ctx)
    return Completion(
        text, start, ctx.span.end, candidate.display or candidate.name, candidate.meta
    )
