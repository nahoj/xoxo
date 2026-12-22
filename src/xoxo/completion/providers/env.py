"""Environment variable names, and what `export` takes."""

import re
import types
from collections.abc import Iterator, Mapping

from xoxo.completion.contexts import EnvVar, ExportName
from xoxo.completion.providers._static import type_name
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


# Globals that are code rather than variables.
_CODE = (
    types.ModuleType,
    types.FunctionType,
    types.BuiltinFunctionType,
    type,
)


def provide_exported(ctx: ExportName, sources: Sources) -> ProviderResult:
    """The session's variables and the environment's names."""
    environment = [n for n in sources.env_names() if _NAME.match(n)]
    found = [
        Candidate(name, "env", _first_line(sources.env_doc(name)))
        for name in environment
        if matches(name, ctx.prefix)
    ]
    found += [
        Candidate(name, "py", meta)
        for name, meta in _variables(sources.namespace())
        if matches(name, ctx.prefix) and name not in environment
    ]
    return ProviderResult(tuple(found))


def _variables(namespace: Mapping[str, object]) -> Iterator[tuple[str, str]]:
    """The globals that hold data, each with its type: not the private names, nor
    modules, functions and classes. Read from the types alone: nothing of the values
    runs."""
    for name, value in list(namespace.items()):
        if not name.startswith("_") and not issubclass(type(value), _CODE):
            yield name, type_name(value)


def _first_line(doc: str | None) -> str:
    return doc.strip().partition("\n")[0] if doc else ""
