"""Aliases as xoxo sees them (ARCHITECTURE.md §10.8, SPEC §13.1, decisions 135-137).

Standard library and ``runtime.types`` only: the rules are tested over a fake lookup.
``resolve`` replaces a command that names a text alias by the alias's commands, the
way bash reads an alias, before the backend sees the pipeline.
"""

from collections.abc import Callable, Sequence
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Literal

from xoxo.runtime.types import Command, ExpansionError

__all__ = [
    "RUNNING",
    "AliasError",
    "FunctionAlias",
    "TextAlias",
    "Unaliased",
    "resolve",
    "word_alias",
]

Join = Literal["|", "|&"]

# The longest chain of expansions for one command (bash has no limit but the names).
MAX_EXPANSIONS = 100

# The names whose body is running: inside it, a name is no alias (xonsh's alias stack).
RUNNING: ContextVar[frozenset[str]] = ContextVar(
    "xoxo_running_aliases", default=frozenset()
)


class AliasError(ExpansionError):
    """An alias cannot be used here."""


class Unaliased(str):
    """A command name that the runtime must not look up in its alias table: xoxo
    expanded it already (`alias ls='ls --color'` runs the program `ls`). A ``str``, so
    that everything else reads the text; the table's ``get`` tests the type."""

    __slots__ = ()


@dataclass(frozen=True, slots=True)
class TextAlias:
    """A string alias, or a list alias, in the form that ``resolve`` reads.

    ``build(args)`` gives the commands and joins that replace the command that names the
    alias, ``args`` (the command's words after its name, already expanded) added to the
    last command. ``kind`` is `command` (one command), `pipeline` (several) or `list`
    (T21.4).
    """

    name: str
    text: str
    kind: Literal["command", "pipeline", "list"]
    build: Callable[[list[str]], tuple[list[Command], tuple[Join, ...]]] = field(
        compare=False, repr=False
    )

    def __str__(self) -> str:
        return self.text


@dataclass(frozen=True, slots=True)
class FunctionAlias:
    """A Python function alias that xoxo runs itself (T21.6)."""

    name: str
    call: Callable[[Sequence[str], bool], int] = field(compare=False, repr=False)


def word_alias(name: str, words: Sequence[str], text: str) -> TextAlias:
    """A list alias (`aliases["ll"] = ["ls", "-la"]`): a command alias whose words are
    literal, never expanded again."""
    fixed = tuple(words)

    def build(args: list[str]) -> tuple[list[Command], tuple[Join, ...]]:
        return [Command((*fixed, *args))], ()

    return TextAlias(name, text, "command", build)


def resolve(
    cmds: Sequence[Command],
    joins: Sequence[Join],
    lookup: Callable[[str], TextAlias | FunctionAlias | None],
    *,
    running: frozenset[str] | None = None,
) -> tuple[list[Command], list[Join]]:
    """The commands and joins of a pipeline with its text aliases expanded.

    A command's first word that names an alias (``lookup``) is replaced: a command
    alias by its command, a pipeline alias by its commands, spliced in. The command's
    words go after the alias's last command, its redirections after that command's own,
    its `NAME=value` over its; for a pipeline alias the `NAME=value` goes to every
    command. The first word of each command that comes out is looked up again, except
    the names already expanded on the way (so `alias ls='ls --color'` runs the program
    `ls`) and the names in ``running``.
    """
    blocked = RUNNING.get() if running is None else running
    out_cmds: list[Command] = []
    out_joins: list[Join] = []
    for index, cmd in enumerate(cmds):
        if index:
            out_joins.append(joins[index - 1])
        steps = [0]
        new_cmds, new_joins = _expand(cmd, lookup, blocked, frozenset(), steps)
        out_cmds.extend(new_cmds)
        out_joins.extend(new_joins)
    return out_cmds, out_joins


def _expand(
    cmd: Command,
    lookup: Callable[[str], TextAlias | FunctionAlias | None],
    blocked: frozenset[str],
    expanded: frozenset[str],
    steps: list[int],
) -> tuple[list[Command], list[Join]]:
    name = cmd.argv[0]
    if name in expanded or name in blocked:
        return [cmd], []
    alias = lookup(name)
    if not isinstance(alias, TextAlias):
        return [cmd], []
    if alias.kind == "list":
        raise AliasError(f"{name}: an alias of several commands: not implemented yet")
    steps[0] += 1
    if steps[0] > MAX_EXPANSIONS:
        raise AliasError(
            f"{name}: too many alias expansions (more than {MAX_EXPANSIONS})"
        )
    built, built_joins = alias.build(list(cmd.argv[1:]))
    last = len(built) - 1
    seen = expanded | {name}
    out_cmds: list[Command] = []
    out_joins: list[Join] = []
    for index, part in enumerate(built):
        env = {**part.env, **cmd.env}
        redirects = part.redirects + (cmd.redirects if index == last else ())
        merged = Command(part.argv, redirects, env)
        if index:
            out_joins.append(built_joins[index - 1])
        sub_cmds, sub_joins = _expand(merged, lookup, blocked, seen, steps)
        out_cmds.extend(sub_cmds)
        out_joins.extend(sub_joins)
    return out_cmds, out_joins
