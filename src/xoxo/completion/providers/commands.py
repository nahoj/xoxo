"""Command names, and program names after `=`."""

from xoxo.completion.contexts import EQUALS_WORD, CmdName, Program
from xoxo.completion.rank import matches
from xoxo.completion.results import Candidate, ProviderResult
from xoxo.completion.sources import Sources
from xoxo.syntax.keywords import SOFT_STATEMENT_STARTS, STATEMENT_KEYWORDS


def provide(ctx: CmdName, sources: Sources) -> ProviderResult:
    """The commands and aliases that start with the prefix; at the start of a
    statement also the keywords that start a Python statement."""
    prefix = ctx.prefix
    found = [
        Candidate(name, "alias" if kind == "alias" else "command")
        for name, kind in sources.commands().items()
        if matches(name, prefix)
    ]
    if ctx.stmt_start:
        found += [
            Candidate(word, "keyword")
            for word in (*STATEMENT_KEYWORDS, *SOFT_STATEMENT_STARTS)
            if matches(word, prefix)
        ]
    return ProviderResult(tuple(found))


def provide_programs(ctx: Program, sources: Sources) -> ProviderResult:
    """The programs that start with the prefix and that `=NAME` can name."""
    return ProviderResult(
        tuple(
            Candidate(name, "command")
            for name in sources.programs()
            if matches(name, ctx.prefix) and EQUALS_WORD.fullmatch(f"={name}")
        )
    )
