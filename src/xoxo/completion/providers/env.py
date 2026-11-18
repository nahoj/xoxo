"""Environment variable names (ARCHITECTURE.md §13.3)."""

import re

from xoxo.completion.contexts import EnvVar
from xoxo.completion.rank import matches
from xoxo.completion.results import Candidate, ProviderResult
from xoxo.completion.sources import Sources

# What `$NAME` can read back: a name with other characters cannot be written.
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")


def provide(ctx: EnvVar, sources: Sources) -> ProviderResult:
    """The variables that start with the prefix, with the first line of their doc."""
    names = (
        name
        for name in sources.env_names()
        if matches(name, ctx.prefix) and _NAME.match(name)
    )
    return ProviderResult(
        tuple(
            Candidate(name, "env", _first_line(sources.env_doc(name))) for name in names
        )
    )


def _first_line(doc: str | None) -> str:
    return doc.strip().partition("\n")[0] if doc else ""
