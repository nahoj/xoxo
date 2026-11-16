"""Which provider answers which context (ARCHITECTURE.md §13.3).

One provider set per kind of context, so the order of providers never matters. An
argument is answered by the first of: the directories of a builtin (`cd`, `pushd`), the
commands carapace has a completer for (carapace answers files too), the paths. A
command name is never rewritten to choose the route: an alias is routed as itself.
"""

from collections.abc import Callable
from functools import partial
from typing import Any

from xoxo.completion.contexts import (
    CmdArg,
    CmdName,
    Context,
    EnvAssignVal,
    EnvVar,
    Nothing,
    Py,
    PyStrPath,
    Redir,
    User,
)
from xoxo.completion.providers import carapace, commands, env, paths, python, users
from xoxo.completion.results import ProviderResult
from xoxo.completion.sources import Sources

# A provider takes the context it was routed for: the table cannot say so in a type.
Provider = Callable[[Any, Sources], ProviderResult]

COMMANDS: Provider = commands.provide
ENV: Provider = env.provide
USERS: Provider = users.provide
PYTHON: Provider = python.provide
PATHS: Provider = paths.provide
DIRECTORIES: Provider = partial(paths.provide, dirs_only=True)
CARAPACE: Provider = carapace.provide

# What a builtin takes as arguments, by the name that the user types.
BUILTIN_SPECS: dict[str, Provider] = {"cd": DIRECTORIES, "pushd": DIRECTORIES}

ROUTES: dict[type[Context], tuple[Provider, ...]] = {
    CmdName: (COMMANDS,),
    Redir: (PATHS,),
    EnvAssignVal: (PATHS,),
    PyStrPath: (PATHS,),
    EnvVar: (ENV,),
    User: (USERS,),
    Py: (PYTHON,),
    Nothing: (),
}


def route(ctx: Context) -> tuple[Provider, ...]:
    """The providers that answer ``ctx``; none runs for a context without one."""
    if isinstance(ctx, CmdArg):
        return (arg_route(ctx.argv[0].value),)
    return ROUTES[type(ctx)]


def arg_route(command: str | None) -> Provider:
    """The provider of the arguments of ``command``; None when its name has a
    substitution (`$EDITOR file`), which is then like any other command."""
    if command in BUILTIN_SPECS:
        return BUILTIN_SPECS[command]
    if command in carapace.commands():
        return CARAPACE
    return PATHS
