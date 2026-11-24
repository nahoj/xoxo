"""The rules of `command` (decision 114), with the lookups passed in: no xonsh."""

import pytest

from xoxo.runtime import command_builtin as cb
from xoxo.runtime.aliases import Unaliased

BUILTINS = {"cd", "exit"}
FILES = {"ls": "/bin/ls", "git": "/usr/bin/git"}


def locate(name: str) -> str | None:
    return FILES.get(name)


# (argv, expected argv, expected missing name)
THROUGH = [
    (("ls", "-l"), ("ls", "-l"), None),  # not `command`: untouched
    (("command", "ls", "-l"), ("/bin/ls", "-l"), None),
    (("command", "--", "ls"), ("/bin/ls",), None),
    (("command", "cd", "/tmp"), ("cd", "/tmp"), None),  # a builtin keeps its name
    (("command", "nosuch"), ("command", "nosuch"), "nosuch"),
    (("command", "nosuch", "a"), ("command", "nosuch", "a"), "nosuch"),
    (("command", ""), ("command", ""), ""),
    (("command",), ("command",), None),  # the alias answers
    (("command", "--"), ("command", "--"), None),
    (("command", "-v", "ls"), ("command", "-v", "ls"), None),
    (("command", "-V", "ls"), ("command", "-V", "ls"), None),
    (("command", "-p", "ls"), ("command", "-p", "ls"), None),
    (("command", "--", "-v"), ("command", "--", "-v"), "-v"),
]


@pytest.mark.parametrize(("argv", "expected", "missing"), THROUGH)
def test_through(
    argv: tuple[str, ...], expected: tuple[str, ...], missing: str | None
) -> None:
    assert cb.through(argv, BUILTINS, locate) == (expected, missing)


def test_through_marks_a_builtin_so_that_no_alias_of_its_name_runs() -> None:
    argv, _ = cb.through(("command", "cd", "/tmp"), BUILTINS, locate)
    assert isinstance(argv[0], Unaliased)
    assert not isinstance(argv[1], Unaliased)


ALIASES = {
    "ll": "ls -l",
    "q": "echo 'q'",
    "grep": ["grep", "--color=auto"],
    "mine": lambda a: None,
}


def kind(name: str) -> cb.Kind | None:
    return cb.kind_of(name, BUILTINS, ALIASES, locate)


KINDS = [
    ("cd", ("builtin", "cd")),
    ("ll", ("alias", "ls -l")),
    ("grep", ("alias", "grep --color=auto")),
    ("mine", ("builtin", "mine")),  # a function the user defined
    ("git", ("file", "/usr/bin/git")),
    ("nosuch", None),
]


@pytest.mark.parametrize(("name", "expected"), KINDS)
def test_kind_of(name: str, expected: cb.Kind | None) -> None:
    assert kind(name) == expected


# (args, stdout, stderr, status): bash's words
ANSWERS = [
    ((), None, None, 0),
    (("-v",), None, None, 0),
    (("-v", "cd"), "cd\n", None, 0),
    (("-v", "ll"), "alias ll='ls -l'\n", None, 0),
    (("-v", "q"), "alias q='echo '\\''q'\\'''\n", None, 0),  # bash's quoting
    (("-v", "git"), "/usr/bin/git\n", None, 0),
    (("-v", "nosuch"), None, None, 1),
    (("-v", "cd", "nosuch"), "cd\n", None, 0),  # success when any name was found
    (("-V", "cd"), "cd is a shell builtin\n", None, 0),
    (("-V", "ll"), "ll is aliased to `ls -l'\n", None, 0),
    (("-V", "git"), "git is /usr/bin/git\n", None, 0),
    (("-V", "nosuch"), None, "command: nosuch: not found\n", 1),
    (("-p", "ls"), None, "command: -p: option not supported\n", 2),
    (("ls",), None, "command: cannot run a command from inside an alias\n", 2),
    (("--", "ls"), None, "command: cannot run a command from inside an alias\n", 2),
]


@pytest.mark.parametrize(("args", "out", "err", "status"), ANSWERS)
def test_answer(
    args: tuple[str, ...], out: str | None, err: str | None, status: int
) -> None:
    assert cb.answer(args, kind) == (out, err, status)


def test_kind_of_reads_the_text_of_a_text_alias() -> None:
    from xoxo.runtime.aliases import word_alias

    aliases = {"ll": word_alias("ll", ["ls", "-la"], "ls -la")}
    assert cb.kind_of("ll", set(), aliases, lambda n: None) == (
        "alias",
        "ls -la",
    )
