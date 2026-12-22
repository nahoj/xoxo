"""Aliases as xoxo sees them (language reference "Aliases", decisions 135-137).

Standard library and ``runtime.types`` only: the rules are tested over a fake lookup.
``resolve`` replaces a command that names a text alias by the alias's commands, the
way bash reads an alias, before the backend sees the pipeline.
"""

import shlex
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Literal

from xoxo.runtime.types import Command, ExpansionError, Redirect, Result

__all__ = [
    "RUNNING",
    "THREADED",
    "AliasError",
    "FunctionAlias",
    "Group",
    "TextAlias",
    "Threaded",
    "Unaliased",
    "builtin_alias",
    "quoted",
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


@dataclass(frozen=True, slots=True)
class Threaded:
    """A function alias that runs in xonsh's thread: its ``name``, and ``fds``, the
    descriptors that stand for 0, 1 and 2 in this thread (an fd absent is the
    process's own). ``point(fd, n)`` makes this thread's ``sys.stdin`` (fd 0),
    ``sys.stdout`` (fd 1) or ``sys.stderr`` (fd 2) use descriptor ``n``, and returns
    the undo."""

    name: str
    fds: Mapping[int, int]
    point: Callable[[int, int], Callable[[], None]] = field(compare=False, repr=False)


# Set while a function alias runs in xonsh's thread (a stage of a pipeline, `!(…)`,
# `&`: decision 137), None elsewhere. Descriptors 0-2 are process-wide, so no swap
# may happen there: a capture or a redirected subshell or group changes ``fds`` instead,
# and the commands it starts are given them as `/dev/fd/N` redirections (decision 176).
THREADED: ContextVar[Threaded | None] = ContextVar("xoxo_threaded_alias", default=None)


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
    (several commands: ``build(args)`` runs them and returns the last ``Result``).
    ``takes_args`` is False when the last command of a list is a subshell or a group.
    ``open``: the text ends in an operator (`cd .. &&`), and ``args`` are the command
    after it.
    """

    name: str
    text: str
    kind: Literal["command", "pipeline", "list"]
    build: Callable[[list[str]], Any] = field(compare=False, repr=False)
    takes_args: bool = True
    open: bool = False

    @property
    def chains(self) -> bool:
        """bash's trailing blank (`alias sudo='sudo '`): the word after the alias's
        name is looked up as an alias too."""
        return not self.open and self.text[-1:] in (" ", "\t")

    def __str__(self) -> str:
        return self.text

    def __iter__(self) -> Iterator[str]:
        # xonsh's `which` joins the items of an entry that is not callable
        # (`print_alias`: `" ".join(alias)`): it then prints the text. Not a
        # Sequence or a str: xonsh would expand the entry as a list alias.
        yield self.text


@dataclass(frozen=True, slots=True)
class Group:
    """A list alias or a function alias that is a whole pipeline: ``Ops`` runs ``run``
    as the group `{ L }` it stands for, with the command's redirections, and its
    `NAME=value` set for the duration. ``run(stdin_redirected)`` is told whether the
    group's stdin is redirected (a function alias then reads ``sys.stdin``)."""

    name: str
    run: Callable[[bool], object] = field(compare=False, repr=False)
    redirects: tuple[Redirect, ...] = ()
    env: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class FunctionAlias:
    """A user's Python function alias (T21.6), or one of xoxo's builtins
    (``builtin_alias``). ``call(args, stdin_redirected)`` runs it in the calling thread
    and gives its status; alone in a pipeline xoxo runs it so (a ``Group``), in a
    pipeline it stays in xonsh's thread."""

    name: str
    call: Callable[[Sequence[str], bool], int] = field(compare=False, repr=False)


def builtin_alias(
    name: str, run: Callable[[Sequence[str]], tuple[str | None, str | None, int]]
) -> FunctionAlias:
    """A builtin of ``define_builtin`` as a ``FunctionAlias``: alone, it runs without
    the backend's pipeline (a thread and its readers per command: 2 ms, the cost of
    each line of a file of `alias` lines). Its output goes to ``sys.stdout`` and
    ``sys.stderr``, which ``Ops`` points at the group's redirections."""

    def call(args: Sequence[str], stdin_redirected: bool) -> int:
        out, err, status = run(list(args))
        if out:
            sys.stdout.write(out)
        if err:
            sys.stderr.write(err)
        return status

    return FunctionAlias(name, call)


def quoted(text: str) -> str:
    """``text`` in single quotes, a `'` written `'\\''` (bash's quoting, as `alias` and
    `command -v` print a definition)."""
    return "'" + text.replace("'", "'\\''") + "'"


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
    whole: bool = False,
) -> tuple[list[Command], list[Join]] | Group:
    """The commands and joins of a pipeline with its text aliases expanded.

    A command's first word that names an alias (``lookup``) is replaced: a command
    alias by its command, a pipeline alias by its commands, spliced in. The command's
    words go after the alias's last command, its redirections after that command's own,
    its `NAME=value` over its; for a pipeline alias the `NAME=value` goes to every
    command. The first word of each command that comes out is looked up again, except
    the names already expanded on the way (so `alias ls='ls --color'` runs the program
    `ls`) and the names in ``running``.

    An alias of several commands is a ``Group`` when ``whole`` (the pipeline is the
    caller's whole, run to completion) and it is the pipeline's one command; a stage
    of a longer pipeline that runs to completion is a `{ … }` stage (``Command.stage``,
    decision 203); anywhere else (`&`, `!(…)`) it is an ``AliasError``. A function
    alias is a ``Group`` in the first case and is left to the backend anywhere else.
    """
    blocked = RUNNING.get() if running is None else running
    out_cmds: list[Command] = []
    out_joins: list[Join] = []
    alone = whole and len(cmds) == 1
    for index, cmd in enumerate(cmds):
        if index:
            out_joins.append(joins[index - 1])
        steps = [0]
        expanded = _expand(
            cmd, lookup, blocked, frozenset(), steps, whole=alone, stages=whole
        )
        if isinstance(expanded, Group):
            return expanded
        out_cmds.extend(expanded[0])
        out_joins.extend(expanded[1])
    return out_cmds, out_joins


def _list_alias(
    alias: TextAlias, cmd: Command, args: list[str], *, whole: bool, stages: bool
) -> Group | Command:
    name = alias.name
    if not whole and not stages:
        raise AliasError(
            f"{name} is an alias of several commands ({alias.text}): "
            "it is a whole pipeline, like a group\n"
            f"hint: capture it: `$({name}) |$ …`"
        )
    if args and not alias.takes_args:
        raise AliasError(
            f"{name} ({alias.text}) ends in a subshell or a group, which takes no "
            f"words: {shlex.join(args)}"
        )
    if not whole:  # a stage: its body runs in xonsh's thread, as a function alias

        def stage() -> object:
            token = RUNNING.set(RUNNING.get() | {name})
            try:
                return alias.build(args)
            finally:
                RUNNING.reset(token)

        return Command((name,), cmd.redirects, cmd.env, shown=alias.text, stage=stage)
    return Group(name, lambda _: alias.build(args), cmd.redirects, dict(cmd.env))


def _function_alias(alias: FunctionAlias, cmd: Command) -> Group:
    args = list(cmd.argv[1:])

    def run(stdin_redirected: bool) -> Result:
        status = alias.call(args, stdin_redirected)
        return Result(status, (status,), cmd=shlex.join(cmd.argv))

    return Group(alias.name, run, cmd.redirects, dict(cmd.env))


def _expand(
    cmd: Command,
    lookup: Callable[[str], TextAlias | FunctionAlias | None],
    blocked: frozenset[str],
    expanded: frozenset[str],
    steps: list[int],
    *,
    whole: bool,
    stages: bool,
    done: int = 0,
) -> tuple[list[Command], list[Join]] | Group:
    """``done``: how many words at the end of ``cmd`` went through a chain already."""
    name = cmd.argv[0]
    alias = lookup(name)
    if name in expanded or name in blocked:
        if alias is None:
            return [cmd], []
        # An alias xoxo will not expand again: the name is no alias for the backend.
        return [Command((Unaliased(name), *cmd.argv[1:]), cmd.redirects, cmd.env)], []
    if isinstance(alias, FunctionAlias):
        return _function_alias(alias, cmd) if whole else ([cmd], [])
    if not isinstance(alias, TextAlias):
        return [cmd], []
    _count(name, steps)
    seen = expanded | {name}
    args = list(cmd.argv[1:])
    if alias.open and not args:
        raise AliasError(
            f"{name} ({alias.text}) needs a command after it: `{name} CMD …`"
        )
    if alias.chains:
        args = _chain(args, lookup, blocked, steps, done)
        done = len(args)
    if alias.kind == "list":
        listed = _list_alias(alias, cmd, args, whole=whole, stages=stages)
        return listed if isinstance(listed, Group) else ([listed], [])
    built, built_joins = alias.build(args)
    last = len(built) - 1
    out_cmds: list[Command] = []
    out_joins: list[Join] = []
    for index, part in enumerate(built):
        env = {**part.env, **cmd.env}
        redirects = part.redirects + (cmd.redirects if index == last else ())
        merged = Command(part.argv, redirects, env)
        if index:
            out_joins.append(built_joins[index - 1])
        sub = _expand(
            merged,
            lookup,
            blocked,
            seen,
            steps,
            whole=whole and last == 0,
            stages=stages,
            done=done if index == last else 0,
        )
        if isinstance(sub, Group):
            return sub
        out_cmds.extend(sub[0])
        out_joins.extend(sub[1])
    return out_cmds, out_joins


def _count(name: str, steps: list[int]) -> None:
    steps[0] += 1
    if steps[0] > MAX_EXPANSIONS:
        raise AliasError(
            f"{name}: too many alias expansions (more than {MAX_EXPANSIONS})"
        )


def _chain(
    args: list[str],
    lookup: Callable[[str], TextAlias | FunctionAlias | None],
    blocked: frozenset[str],
    steps: list[int],
    done: int,
) -> list[str]:
    """``args`` with the words that bash's trailing blank reaches expanded: the first
    one, then the one after each replacement whose alias chains again. The last
    ``done`` words went through a chain already and are left alone."""
    limit = len(args) - done
    out, _ = _stream(args[:limit], lookup, blocked, steps)
    return out + args[limit:]


def _stream(
    words: list[str],
    lookup: Callable[[str], TextAlias | FunctionAlias | None],
    blocked: frozenset[str],
    steps: list[int],
) -> tuple[list[str], bool]:
    """Bash's token stream over ``words``, the first one looked up: a word is looked
    up when the one before it was replaced by a text that ends in a blank (or whose
    last word's replacement does). ``blocked``: the names whose text is being read.
    Returns the words and whether the word after them is looked up too."""
    out: list[str] = []
    for index, word in enumerate(words):
        found = _replacement(word, lookup, blocked, steps)
        if found is None:
            out.extend(words[index:])
            return out, False
        replaced, chains = found
        out.extend(replaced)
        if not chains:
            out.extend(words[index + 1 :])
            return out, False
    return out, True


def _replacement(
    word: str,
    lookup: Callable[[str], TextAlias | FunctionAlias | None],
    blocked: frozenset[str],
    steps: list[int],
) -> tuple[list[str], bool] | None:
    """The words that replace ``word`` as an argument, and whether the next word is
    looked up too, or None when it is not expanded. Only an alias of words is: one
    command with no redirections and no `NAME=value` (the words stand as arguments);
    its words are read as a stream, with ``word`` blocked. The replacement chains
    when the alias's text ends in a blank, or its last word's replacement does."""
    if word in blocked:
        return None
    alias = lookup(word)
    if not isinstance(alias, TextAlias) or alias.kind != "command" or alias.open:
        return None
    _count(word, steps)
    built, _ = alias.build([])
    (part,) = built
    if part.redirects or part.env:
        return None
    words, inner = _stream(list(part.argv), lookup, blocked | {word}, steps)
    return words, alias.chains or inner
