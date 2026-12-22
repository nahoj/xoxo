"""Which provider answers which context.

One provider per context, chosen from the text alone, so there is no order to get
wrong. An argument goes to the first that applies: the directories of a builtin (`cd`,
`pushd`; `cd` first tries the ancestor paths, decision 183), the paths for a word
carapace cannot read as typed, carapace for the commands it has a completer for (it
answers files too), the paths. A command name is never rewritten to choose the route.
An alias's arguments are routed by what it expands to (``completion.aliases``, before
``route``).
"""

from collections.abc import Callable
from functools import partial
from typing import Any

from xoxo.completion.contexts import (
    CaptureFlags,
    CmdArg,
    CmdName,
    Context,
    EnvAssignVal,
    EnvVar,
    ExportName,
    Expr,
    GlobQualifiers,
    Nothing,
    Program,
    Py,
    PyStrPath,
    Redir,
    User,
)
from xoxo.completion.providers import (
    ancestors,
    carapace,
    commands,
    env,
    flags,
    jedi,
    paths,
    python,
    qualifiers,
    users,
)
from xoxo.completion.results import ProviderResult
from xoxo.completion.sources import Sources

# A provider takes the context it was routed for: the table cannot say so in a type.
Provider = Callable[[Any, Sources], ProviderResult]

COMMANDS: Provider = commands.provide
PROGRAMS: Provider = commands.provide_programs
ENV: Provider = env.provide
EXPORTED: Provider = env.provide_exported
USERS: Provider = users.provide
FLAGS: Provider = flags.provide
QUALIFIERS: Provider = qualifiers.provide
PYTHON: Provider = python.provide
JEDI: Provider = jedi.provide
PATHS: Provider = paths.provide
DIRECTORIES: Provider = partial(paths.provide, dirs_only=True)
EXECUTABLES: Provider = partial(paths.provide, executables=True)
CARAPACE: Provider = carapace.provide

ANCESTORS_OR_DIRECTORIES: Provider = partial(ancestors.provide, otherwise=DIRECTORIES)

# What a builtin takes as arguments, by the name that the user types. `cd`: the hook of
# the ancestor paths (decision 183).
BUILTIN_SPECS: dict[str, Provider] = {
    "cd": ANCESTORS_OR_DIRECTORIES,
    "pushd": DIRECTORIES,
}

ROUTES: dict[type[Context], Provider | None] = {
    CmdName: COMMANDS,
    Redir: PATHS,
    EnvAssignVal: PATHS,
    PyStrPath: PATHS,
    EnvVar: ENV,
    ExportName: EXPORTED,
    User: USERS,
    Program: PROGRAMS,
    CaptureFlags: FLAGS,
    GlobQualifiers: QUALIFIERS,
    Py: PYTHON,
    Nothing: None,
}


def route(ctx: Context, sources: Sources) -> Provider | None:
    """The provider that answers ``ctx``; None for a context without candidates."""
    if isinstance(ctx, CmdName) and "/" in ctx.prefix:
        return EXECUTABLES  # a path to a program, not a name in the index
    if isinstance(ctx, CmdArg):
        return arg_route(ctx, sources)
    if isinstance(ctx, Py) and isinstance(ctx.base, Expr):
        return JEDI  # chosen by the shape of the text, never by time
    return ROUTES[type(ctx)]


def arg_route(ctx: CmdArg, sources: Sources) -> Provider:
    """The provider of an argument, by the command as typed (None when its name has a
    substitution, `$EDITOR file`, which is then like any other command)."""
    command = ctx.argv[0].value
    if command in BUILTIN_SPECS:
        return BUILTIN_SPECS[command]
    # carapace reads a `~` as home, and cannot read a substitution or a brace
    # alternative
    if (
        ctx.raw
        or ctx.brace_head is not None
        or (ctx.prefix.startswith("~") and not ctx.word.tilde)
    ):
        return PATHS
    if command in carapace.commands(sources):
        return CARAPACE
    return PATHS
