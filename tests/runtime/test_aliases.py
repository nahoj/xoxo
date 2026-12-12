"""``runtime.aliases.resolve`` over a fake lookup (decision 135)."""

from collections.abc import Callable, Sequence

import pytest

from xoxo.runtime.aliases import (
    AliasError,
    FunctionAlias,
    Group,
    TextAlias,
    Unaliased,
    resolve,
    word_alias,
)
from xoxo.runtime.types import Command, Redirect, Result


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


def test_a_function_alias_in_a_pipeline_is_left_to_the_backend() -> None:
    cmd = Command(("f", "x"))
    function = FunctionAlias("f", lambda args, stdin: 0)
    assert resolve([cmd], [], {"f": function}.get) == ([cmd], [])
    both = [cmd, Command(("cat",))]
    assert resolve(both, ["|"], {"f": function}.get, whole=True) == (both, ["|"])


def test_a_function_alias_alone_is_a_group_that_calls_it() -> None:
    calls: list[tuple[list[str], bool]] = []

    def call(args: Sequence[str], stdin_redirected: bool) -> int:
        calls.append((list(args), stdin_redirected))
        return 3

    cmd = Command(("f", "x"), (Redirect(1, "w", "o"),), {"A": "1"})
    group = resolve([cmd], [], {"f": FunctionAlias("f", call)}.get, whole=True)
    assert isinstance(group, Group)
    assert (group.name, group.redirects, group.env) == ("f", cmd.redirects, {"A": "1"})
    result = group.run(True)
    assert isinstance(result, Result)
    assert (result.returncode, result.pipestatus) == (3, (3,))
    assert calls == [(["x"], True)]


def test_a_function_alias_reached_through_a_text_alias_is_a_group() -> None:
    seen: list[list[str]] = []
    function = FunctionAlias("f", lambda args, _: seen.append(list(args)) or 0)
    table = {"g": command_alias("g", "f z"), "f": function}
    group = resolve([Command(("g", "y"))], [], table.get, whole=True)  # type: ignore[arg-type]
    assert isinstance(group, Group)
    group.run(False)
    assert seen == [["z", "y"]]


def test_a_function_alias_in_running_is_marked_unaliased() -> None:
    cmd = Command(("f", "x"))
    function = FunctionAlias("f", lambda args, stdin: 0)
    cmds, _ = resolve(
        [cmd], [], {"f": function}.get, whole=True, running=frozenset({"f"})
    )
    assert cmds == [cmd]
    assert isinstance(cmds[0].argv[0], Unaliased)


def test_a_function_alias_in_a_pipeline_is_not_marked() -> None:
    function = FunctionAlias("f", lambda args, stdin: 0)
    cmds, _ = resolve([Command(("f",)), Command(("cat",))], ["|"], {"f": function}.get)
    assert not isinstance(cmds[0].argv[0], Unaliased)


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
    assert isinstance(cmds[0].argv[0], Unaliased)
    assert not isinstance(cmds[0].argv[1], Unaliased)


def test_a_loop_stops_at_the_second_use_of_a_name() -> None:
    cmds, _ = one(Command(("a",)), command_alias("a", "b 1"), command_alias("b", "a 2"))
    assert cmds == [Command(("a", "2", "1"))]


def open_alias(name: str, text: str) -> TextAlias:
    """`TEXT |`: the user's words are its last command."""

    def build(args: list[str]) -> tuple[list[Command], tuple[str, ...]]:
        return [Command(tuple(text.split())), Command(tuple(args))], ("|",)

    return TextAlias(name, f"{text} |", "pipeline", build, open=True)


def test_the_words_after_an_open_alias_are_a_command_looked_up_again() -> None:
    cmds, joins = one(
        Command(("p", "ll", "x")), open_alias("p", "ps"), command_alias("ll", "ls -la")
    )
    assert cmds == [Command(("ps",)), Command(("ls", "-la", "x"))]
    assert joins == ["|"]


def test_an_open_alias_without_words_is_an_error() -> None:
    with pytest.raises(AliasError, match="needs a command after it"):
        one(Command(("p",)), open_alias("p", "ps"))


def test_after_a_trailing_blank_the_next_word_is_an_alias_too() -> None:
    cmds, _ = one(
        Command(("sudo", "ll", "x")),
        command_alias("sudo", "sudo "),
        command_alias("ll", "ls -la"),
        command_alias("ls", "ls --color"),
    )
    assert cmds == [Command(("sudo", "ls", "--color", "-la", "x"))]


def test_without_a_trailing_blank_the_next_word_is_not() -> None:
    cmds, _ = one(
        Command(("s", "ll")), command_alias("s", "sudo"), command_alias("ll", "ls -la")
    )
    assert cmds == [Command(("sudo", "ll"))]


def test_after_a_trailing_blank_an_alias_with_a_redirection_is_not_expanded() -> None:
    redirected = TextAlias(
        "ll",
        "ls > f",
        "command",
        lambda args: ([Command(("ls", *args), (Redirect(1, "w", "f"),))], ()),
    )
    cmds, _ = one(Command(("sudo", "ll")), command_alias("sudo", "sudo "), redirected)
    assert cmds == [Command(("sudo", "ll"))]


def blank_alias(name: str, text: str) -> TextAlias:
    return word_alias(name, text.split(), text + " ")


# bash 5's answers, probed (T31.1): the walk goes word by word, not first word by first
CHAIN_ROWS = [
    pytest.param(
        ("e", "e", "ll"),
        [blank_alias("e", "echo"), command_alias("ll", "ls -l")],
        ("echo", "echo", "ls", "-l"),
        id="a name expanded earlier is expanded again",
    ),
    pytest.param(
        ("sudo", "sudo", "ll"),
        [blank_alias("sudo", "sudo"), command_alias("ll", "ls -l")],
        ("sudo", "sudo", "ls", "-l"),
        id="sudo sudo ll",
    ),
    pytest.param(
        ("e", "x", "ll"),
        [
            blank_alias("e", "echo"),
            blank_alias("x", "echo X"),
            command_alias("ll", "ls -l"),
        ],
        ("echo", "echo", "X", "ls", "-l"),
        id="the word after a replacement that chains",
    ),
    pytest.param(
        ("t", "ll"),
        [
            blank_alias("t", "s"),
            command_alias("s", "echo S"),
            command_alias("ll", "ls -l"),
        ],
        ("echo", "S", "ls", "-l"),
        id="a chain through an alias that does not chain",
    ),
    pytest.param(
        ("w", "ll"),
        [
            command_alias("w", "u f"),
            blank_alias("u", "echo"),
            command_alias("f", "foo"),
            command_alias("ll", "ls -l"),
        ],
        ("echo", "foo", "ll"),
        id="the word after u's argument is not reached",
    ),
    pytest.param(
        ("v", "ll"),
        [
            blank_alias("v", "u"),
            command_alias("u", "echo"),
            command_alias("ls", "ls --color"),
            command_alias("ll", "ls -l"),
        ],
        ("echo", "ls", "--color", "-l"),
        id="a word is expanded once",
    ),
    pytest.param(
        ("e", "w", "ll"),
        [
            blank_alias("e", "echo"),
            command_alias("w", "u f"),
            blank_alias("u", "echo"),
            command_alias("f", "foo"),
            command_alias("ll", "ls -l"),
        ],
        ("echo", "echo", "foo", "ll"),
        id="a replacement's words chain among themselves",
    ),
    pytest.param(
        ("e", "y", "ll"),
        [
            blank_alias("e", "echo"),
            command_alias("y", "x x"),
            blank_alias("x", "echo X"),
            command_alias("ll", "ls -l"),
        ],
        ("echo", "echo", "X", "echo", "X", "ls", "-l"),
        id="a replacement ending in a chain reaches the next word",
    ),
    pytest.param(
        ("e", "s", "ll"),
        [
            blank_alias("e", "echo"),
            command_alias("s", "echo S"),
            command_alias("ll", "ls -l"),
        ],
        ("echo", "echo", "S", "ll"),
        id="no blank, no chain",
    ),
]


@pytest.mark.parametrize(("argv", "aliases", "expected"), CHAIN_ROWS)
def test_a_trailing_blank_chains_as_in_bash(
    argv: tuple[str, ...], aliases: list[TextAlias], expected: tuple[str, ...]
) -> None:
    cmds, _ = one(Command(argv), *aliases)
    assert tuple(cmds[0].argv) == expected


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
    cmds, _ = one(cmd, command_alias("ll", "ls -la"), running=frozenset({"ll"}))
    assert cmds == [cmd]
    assert isinstance(cmds[0].argv[0], Unaliased)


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


def list_alias(name: str, takes_args: bool = True) -> TextAlias:
    return TextAlias(
        name, "cd .. && ls", "list", lambda args: ("ran", args), takes_args
    )


def test_a_list_alias_alone_is_a_group_with_the_commands_redirections_and_env() -> None:
    cmd = Command(("up", "x"), (Redirect(1, "w", "f"),), {"A": "1"})
    group = resolve([cmd], [], lookup_of(list_alias("up")), whole=True)
    assert isinstance(group, Group)
    assert (group.name, group.redirects, group.env) == ("up", cmd.redirects, {"A": "1"})
    assert group.run(False) == ("ran", ["x"])


def test_a_list_alias_reached_through_a_command_alias_is_a_group() -> None:
    group = resolve(
        [Command(("u2", "y"))],
        [],
        lookup_of(command_alias("u2", "up z"), list_alias("up")),
        whole=True,
    )
    assert isinstance(group, Group)
    assert group.run(False) == ("ran", ["z", "y"])


SEVERAL = [
    ([Command(("up",)), Command(("cat",))], ["|"], False),  # `&`, `!(…)`
    ([Command(("cat",)), Command(("up",))], ["|"], False),
    ([Command(("up",))], [], False),  # not the caller's whole
]


@pytest.mark.parametrize(("cmds", "joins", "whole"), SEVERAL)
def test_a_list_alias_anywhere_else_is_an_error_with_a_hint(
    cmds: list[Command], joins: list[str], whole: bool
) -> None:
    with pytest.raises(AliasError, match=r"up is an alias of several commands") as e:
        resolve(cmds, joins, lookup_of(list_alias("up")), whole=whole)  # type: ignore[arg-type]
    assert "hint: capture it: `$(up) |$ …`" in str(e.value)


@pytest.mark.parametrize("index", [0, 1])
def test_a_list_alias_in_a_pipeline_that_runs_is_a_group_stage(index: int) -> None:
    cmds = [Command(("cat",)), Command(("cat",))]
    cmds[index] = Command(("up", "x"), env={"A": "1"})
    resolved = resolve(cmds, ["|"], lookup_of(list_alias("up")), whole=True)  # type: ignore[arg-type]
    assert not isinstance(resolved, Group)
    stage = resolved[0][index]
    assert stage.stage is not None
    assert stage.stage() == ("ran", ["x"])
    assert (stage.argv, stage.env, resolved[1]) == (("up",), {"A": "1"}, ["|"])


def test_words_for_a_list_alias_that_ends_in_a_group_are_an_error() -> None:
    with pytest.raises(AliasError, match="takes no words: x"):
        resolve(
            [Command(("up", "x"))], [], lookup_of(list_alias("up", False)), whole=True
        )
    assert isinstance(
        resolve([Command(("up",))], [], lookup_of(list_alias("up", False)), whole=True),
        Group,
    )


def test_a_list_alias_in_running_is_no_alias() -> None:
    cmd = Command(("up",))
    cmds, _ = one(cmd, list_alias("up"), running=frozenset({"up"}))
    assert cmds == [cmd]
    assert isinstance(cmds[0].argv[0], Unaliased)


def test_a_list_aliass_words_are_literal() -> None:
    alias = word_alias("g", ["echo", "$HOME", "~"], "echo '$HOME' '~'")
    cmds, _ = one(Command(("g", "$X")), alias)
    assert cmds == [Command(("echo", "$HOME", "~", "$X"))]


def test_unaliased_is_a_str() -> None:
    name = Unaliased("ls")
    assert name == "ls"
    assert {"ls": 1}[name] == 1
    assert str(name) == "ls"


def test_a_text_alias_iterates_as_its_text_but_is_not_a_sequence() -> None:
    alias = command_alias("ll", "ls -la")
    assert list(alias) == ["ls -la"]
    assert not isinstance(alias, (Sequence, str))
