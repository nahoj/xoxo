"""From a buffer and a cursor to completions.

``analyze`` says what is being typed, the routes say which provider answers, its
candidates are ranked and each is turned into the text that replaces the typed word.
Any failure ends in a marker, not in an error: completion never raises into the prompt.
"""

import contextlib
from functools import partial
from typing import TypeGuard

from xoxo.completion import aliases
from xoxo.completion.analyze import Analyzer
from xoxo.completion.contexts import CmdArg, CmdName, Context, Located, Nothing
from xoxo.completion.providers import carapace, jedi, python
from xoxo.completion.quoting import insertion
from xoxo.completion.rank import rank
from xoxo.completion.results import Candidate, Completion, Completions
from xoxo.completion.routes import route
from xoxo.completion.sources import Sources
from xoxo.syntax.keywords import SOFT_STATEMENT_STARTS, STATEMENT_KEYWORDS
from xoxo.syntax.scan_cache import ScanCache


class Engine:
    """Completion over a ``Sources``; keeps the scan of the last buffer."""

    def __init__(self, sources: Sources, cache: ScanCache | None = None) -> None:
        self._sources = sources
        self._analyzer = Analyzer(cache)

    def context(self, text: str, cursor: int) -> Context:
        """What is being completed at ``cursor``: a function of the text alone."""
        return self._analyzer.analyze(text, cursor)

    def empty_name_count(self, text: str, cursor: int) -> int | None:
        """How many names a command name with nothing typed would list (the commands
        and aliases, plus the statement keywords at a statement start), or None when
        the cursor is not at such a name. No ranking: the shell asks before listing."""
        ctx = self.context(text, cursor)
        if not _is_empty_name(ctx):
            return None
        count = len(self._sources.commands())
        keywords = len(STATEMENT_KEYWORDS) + len(SOFT_STATEMENT_STARTS)
        return count + keywords if ctx.stmt_start else count

    def complete(
        self, text: str, cursor: int, *, all_names: bool = True
    ) -> Completions:
        """The completions at ``cursor``, best first, and the markers to show. A failure
        anywhere is a marker, not an error. With ``all_names`` False a command name
        with nothing typed gets none (the shell lists them only after a "y")."""
        try:
            return self._complete(text, cursor, all_names)
        except Exception as error:
            marker = f"completion failed: {type(error).__name__}: {error}"
            return Completions(markers=(marker,))

    def _complete(self, text: str, cursor: int, all_names: bool) -> Completions:
        ctx = self.context(text, cursor)
        if isinstance(ctx, Nothing):
            return Completions(markers=(ctx.reason,))
        if not all_names and _is_empty_name(ctx):
            return Completions()
        if isinstance(ctx, CmdArg):
            alias_text = aliases.inner(ctx, text)
            if alias_text is not None:
                return self._inside_alias(ctx, *alias_text, all_names)
            ctx = aliases.expand(ctx, self._sources)
        provider = route(ctx, self._sources)
        if provider is None:
            return Completions()
        result = provider(ctx, self._sources)
        prefix = getattr(ctx, "prefix", "") if result.prefix is None else result.prefix
        ranked = rank(result.candidates, prefix, ordered=result.ordered)
        items = tuple(_completion(candidate, ctx) for candidate in ranked)
        return Completions(items, (result.marker,) if result.marker else ())

    def _inside_alias(
        self, ctx: CmdArg, typed: str, start: int, all_names: bool
    ) -> Completions:
        """The completions of the text of `alias NAME='TEXT`, as a command line of its
        own: each item escaped for the quote, with no trailing space."""
        inner = Engine(self._sources).complete(typed, len(typed), all_names=all_names)
        items = tuple(
            Completion(
                aliases.escape(item.text, ctx.quote).removesuffix(" "),
                item.start + start,
                item.end + start,
                item.display,
                item.meta,
            )
            for item in inner.items
        )
        return Completions(items, inner.markers)

    def warm_up(self) -> None:
        """Build the slow indexes in the calling thread: the commands, carapace's list,
        the module names, jedi's parse of the common shapes. The first Tab then
        finds them ready. A step that fails is skipped: the Tab that needs it does the
        work again."""
        for step in (
            self._sources.commands,
            partial(carapace.commands, self._sources),
            python.warm_up,
            jedi.warm_up,
        ):
            with contextlib.suppress(Exception):
                step()


def _is_empty_name(ctx: Context) -> TypeGuard[CmdName]:
    """A command name with nothing typed: not even a quote."""
    return isinstance(ctx, CmdName) and not ctx.word.raw


def _completion(candidate: Candidate, ctx: Located) -> Completion:
    text, start = insertion(candidate, ctx)
    return Completion(
        text, start, ctx.span.end, candidate.display or candidate.name, candidate.meta
    )
