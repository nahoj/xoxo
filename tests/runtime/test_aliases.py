"""``runtime.aliases.resolve`` over a fake lookup (A§10.8, decision 135)."""

from collections.abc import Callable

import pytest

from xoxo.runtime.aliases import (
    AliasError,
    FunctionAlias,
    TextAlias,
    Unaliased,
    resolve,
    word_alias,
)
from xoxo.runtime.types import Command, Redirect


def command_alias(name: str, text: str) -> TextAlias:
    """The command alias that adds the user's words to ``text``'s words (a line of
    `NAME=v` words and `>file` are written as in the tests below)."""
    return word_alias(name, text.split(), text)


def pipeline_alias(name: str, *stages: str) -> TextAlias:
    text = " | ".join(stages)

    def build(args: list[str]) -> tuple[list[Command], tuple[str, ...]]:
        cmds = [Command(tuple(s.split())) for s in stages]
        last = cmds[-1]
        cmds[-1] = Command((*last.argv, *args), last.redirects, last.env)
        return cmds, ("|",) * (len(cmds) - 1)

    return TextAlias(name, text, "pipeline", build)  # type: ignore[arg-type]


def lookup_of(*aliases: TextAlias) -> Callable[[str], TextAlias | None]:
    table = {a.name: a for a in aliases}
    return table.get


def one(
    cmd: Command, *aliases: TextAlias, running: frozenset[str] = frozenset()
) -> tuple[list[Command], list[str]]:
    cmds, joins = resolve([cmd], [], lookup_of(*aliases), running=running)
    return cmds, list(joins)


def test_a_command_alias_replaces_the_command_and_keeps_the_users_words() -> None:
    cmds, joins = one(Command(("ll", "x", "y z")), command_alias("ll", "ls -la"))
    assert cmds == [Command(("ls", "-la", "x", "y z"))]
    assert joins == []


def test_a_name_without_an_alias_is_left_alone() -> None:
    cmd = Command(("ls", "x"), (Redirect(1, "w", "f"),), {"A": "1"})
    assert one(cmd, command_alias("ll", "ls -la")) == ([cmd], [])


def test_a_function_alias_is_left_to_the_backend() -> None:
    cmd = Command(("f", "x"))
    function = FunctionAlias("f", lambda args, stdin: 0)
    assert resolve([cmd], [], {"f": function}.get) == ([cmd], [])


def test_the_first_word_of_the_replacement_is_looked_up_again() -> None:
    cmds, _ = one(
        Command(("ll", "x")),
        command_alias("ll", "ls -la"),
        command_alias("ls", "ls --color"),
    )
    assert cmds == [Command(("ls", "--color", "-la", "x"))]


def test_a_name_expanded_on_the_way_runs_as_a_program() -> None:
    cmds, _ = one(Command(("ls", "x")), command_alias("ls", "ls --color"))
    assert cmds == [Command(("ls", "--color", "x"))]


def test_a_loop_stops_at_the_second_use_of_a_name() -> None:
    cmds, _ = one(Command(("a",)), command_alias("a", "b 1"), command_alias("b", "a 2"))
    assert cmds == [Command(("a", "2", "1"))]


def test_a_chain_of_more_than_a_hundred_expansions_is_an_error() -> None:
    aliases = [command_alias(f"a{i}", f"a{i + 1}") for i in range(150)]
    with pytest.raises(AliasError, match="too many"):
        one(Command(("a0",)), *aliases)


def test_a_chain_of_a_hundred_expansions_is_not() -> None:
    aliases = [command_alias(f"a{i}", f"a{i + 1}") for i in range(100)]
    cmds, _ = one(Command(("a0",)), *aliases)
    assert cmds == [Command(("a100",))]


def test_the_names_whose_body_runs_are_no_alias() -> None:
    cmd = Command(("ll",))
    assert one(cmd, command_alias("ll", "ls -la"), running=frozenset({"ll"})) == (
        [cmd],
        [],
    )


def test_redirections_and_assignments_go_after_the_aliass() -> None:
    def build(args: list[str]) -> tuple[list[Command], tuple[str, ...]]:
        return [
            Command(("ls", *args), (Redirect(2, "w", "e"),), {"A": "1", "B": "2"})
        ], ()

    alias = TextAlias("ll", "A=1 B=2 ls 2> e", "command", build)  # type: ignore[arg-type]
    user = Command(("ll", "x"), (Redirect(1, "w", "f"),), {"B": "3", "C": "4"})
    (cmd,), _ = one(user, alias)
    assert cmd.argv == ("ls", "x")
    assert cmd.redirects == (Redirect(2, "w", "e"), Redirect(1, "w", "f"))
    assert cmd.env == {"A": "1", "B": "3", "C": "4"}


def test_a_pipeline_alias_is_spliced_into_the_pipeline() -> None:
    cmds, joins = resolve(
        [Command(("psg", "ssh")), Command(("wc", "-l"))],
        ["|"],
        lookup_of(pipeline_alias("psg", "ps aux", "grep")),
    )
    assert cmds == [
        Command(("ps", "aux")),
        Command(("grep", "ssh")),
        Command(("wc", "-l")),
    ]
    assert list(joins) == ["|", "|"]


def test_the_join_after_the_command_follows_the_last_command_of_the_alias() -> None:
    cmds, joins = resolve(
        [Command(("x",)), Command(("psg", "q")), Command(("y",))],
        ["|&", "|&"],
        lookup_of(pipeline_alias("psg", "a", "b")),
    )
    assert [c.argv[0] for c in cmds] == ["x", "a", "b", "y"]
    assert list(joins) == ["|&", "|", "|&"]


def test_the_users_redirections_go_to_the_last_command_and_env_to_every_one() -> None:
    user = Command(("psg",), (Redirect(1, "w", "f"),), {"A": "1"})
    cmds, _ = one(user, pipeline_alias("psg", "a", "b"))
    assert [c.redirects for c in cmds] == [(), (Redirect(1, "w", "f"),)]
    assert [c.env for c in cmds] == [{"A": "1"}, {"A": "1"}]


def test_a_pipeline_alias_inside_a_pipeline_alias_is_expanded() -> None:
    cmds, joins = one(
        Command(("outer",)),
        pipeline_alias("outer", "inner", "wc"),
        pipeline_alias("inner", "ps", "grep x"),
    )
    assert [c.argv for c in cmds] == [("ps",), ("grep", "x"), ("wc",)]
    assert joins == ["|", "|"]


def test_a_list_alias_is_not_implemented_yet() -> None:
    alias = TextAlias("up", "cd .. && ls", "list", lambda args: ([], ()))
    with pytest.raises(AliasError, match="several commands: not implemented"):
        one(Command(("up",)), alias)


def test_a_list_aliass_words_are_literal() -> None:
    alias = word_alias("g", ["echo", "$HOME", "~"], "echo '$HOME' '~'")
    cmds, _ = one(Command(("g", "$X")), alias)
    assert cmds == [Command(("echo", "$HOME", "~", "$X"))]


def test_unaliased_is_a_str() -> None:
    name = Unaliased("ls")
    assert name == "ls"
    assert {"ls": 1}[name] == 1
    assert str(name) == "ls"
