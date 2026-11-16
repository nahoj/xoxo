"""From a buffer and a cursor to completions (ARCHITECTURE.md §13.7).

``analyze`` says what is being typed, the routes say which provider answers, its
candidates are ranked and each is turned into the text that replaces the typed word.
Any failure ends in a marker, not in an error: completion never raises into the prompt.
"""

import contextlib
from functools import partial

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
        """The completions at ``cursor``, best first, and the markers to show. A failure
        anywhere is a marker, not an error."""
        try:
            return self._complete(text, cursor)
        except Exception as error:
            marker = f"completion failed: {type(error).__name__}: {error}"
            return Completions(markers=(marker,))

    def _complete(self, text: str, cursor: int) -> Completions:
        ctx = self.context(text, cursor)
        if isinstance(ctx, Nothing):
            return Completions(markers=(ctx.reason,))
        provider = route(ctx, self._sources)
        if provider is None:
            return Completions()
        result = provider(ctx, self._sources)
        prefix = getattr(ctx, "prefix", "") if result.prefix is None else result.prefix
        ranked = rank(result.candidates, prefix, ordered=result.ordered)
        items = tuple(_completion(candidate, ctx) for candidate in ranked)
        return Completions(items, (result.marker,) if result.marker else ())

    def warm_up(self) -> None:
        """Build the slow indexes in the calling thread: the commands, carapace's list,
        the module names. The first Tab then finds them ready. A step that fails is
        skipped: the Tab that needs it does the work again."""
        for step in (
            self._sources.commands,
            partial(carapace.commands, self._sources),
            python.warm_up,
        ):
            with contextlib.suppress(Exception):
                step()


def _completion(candidate: Candidate, ctx: Located) -> Completion:
    text, start = insertion(candidate, ctx)
    return Completion(
        text, start, ctx.span.end, candidate.display or candidate.name, candidate.meta
    )
