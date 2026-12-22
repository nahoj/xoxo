"""The commands, env and users providers over ``FakeSources``."""

import pwd

import pytest

from tests.fakes import FakeSources
from xoxo.completion.contexts import CmdName, EnvVar, ExportName, User, Word
from xoxo.completion.providers import commands, env, users
from xoxo.completion.results import Candidate
from xoxo.syntax.source import Span

SPAN = Span(0, 0)
COMMANDS = {"git": "executable", "gist": "executable", "gs": "alias", "ls": "alias"}


def names(candidates: tuple[Candidate, ...]) -> set[tuple[str, str]]:
    return {(c.name, c.kind) for c in candidates}


# (prefix, stmt_start, expected)
COMMAND_ROWS = [
    ("gi", False, {("git", "command"), ("gist", "command")}),
    ("g", False, {("git", "command"), ("gist", "command"), ("gs", "alias")}),
    ("ls", False, {("ls", "alias")}),
    ("x", False, set()),
    (
        "",
        False,
        {(n, "alias" if k == "alias" else "command") for n, k in COMMANDS.items()},
    ),
    ("i", True, {("if", "keyword"), ("import", "keyword")}),
    (
        "g",
        True,
        {
            ("git", "command"),
            ("gist", "command"),
            ("gs", "alias"),
            ("global", "keyword"),
        },
    ),
    ("ret", True, {("return", "keyword")}),
    ("ret", False, set()),  # a keyword needs a statement start
    ("exp", True, {("export", "keyword")}),
    ("loc", True, {("local -x", "keyword")}),
    ("exp", False, set()),
]


@pytest.mark.parametrize(("prefix", "start", "expected"), COMMAND_ROWS)
def test_commands(prefix: str, start: bool, expected: set[tuple[str, str]]) -> None:
    ctx = CmdName(Word(prefix, prefix), prefix, "", SPAN, start)
    result = commands.provide(ctx, FakeSources(commands=COMMANDS))
    assert (names(result.candidates), result.marker) == (expected, None)


ENV = {"HOME": "/h", "HOSTNAME": "x", "PATH": "/bin", "_X": "1", "a-b": "2", "9N": "3"}
DOCS = {"HOME": "The home directory.\nMore text.", "PATH": ""}


# (prefix, expected names)
ENV_ROWS = [
    ("HO", {"HOME", "HOSTNAME"}),
    ("", {"HOME", "HOSTNAME", "PATH", "_X"}),  # only names `$NAME` can read
    ("_", {"_X"}),
    ("a", set()),  # `a-b` cannot be written as `$a-b`
    ("no", set()),
]


@pytest.mark.parametrize(("prefix", "expected"), ENV_ROWS)
@pytest.mark.parametrize("braced", [False, True])
def test_env(prefix: str, expected: set[str], braced: bool) -> None:
    ctx = EnvVar(prefix, braced, False, SPAN)
    result = env.provide(ctx, FakeSources(env=ENV, env_docs=DOCS))
    assert {c.name for c in result.candidates} == expected
    assert all(c.kind == "env" for c in result.candidates)


def test_env_meta_is_the_first_line_of_the_doc() -> None:
    result = env.provide(
        EnvVar("HO", False, False, SPAN), FakeSources(env=ENV, env_docs=DOCS)
    )
    assert {c.name: c.meta for c in result.candidates} == {
        "HOME": "The home directory.",
        "HOSTNAME": "",
    }


def test_export_offers_the_session_s_variables_and_the_environment() -> None:
    namespace = {
        "count": 1,
        "conf": {},
        "HOME": "/h",  # also in the environment: once
        "_hidden": 1,
        "os": pwd,
        "helper": names,
        "size": len,
        "Cls": int,
    }
    sources = FakeSources(env=ENV, namespace=namespace)
    result = env.provide_exported(ExportName("", SPAN), sources)
    found = sorted((c.name, c.kind) for c in result.candidates)
    assert found == [
        ("HOME", "env"),
        ("HOSTNAME", "env"),
        ("PATH", "env"),
        ("_X", "env"),
        ("conf", "py"),
        ("count", "py"),
    ]


def test_users_are_those_of_the_system() -> None:
    expected = {entry.pw_name for entry in pwd.getpwall()}
    result = users.provide(User("", SPAN), FakeSources())
    assert {c.name for c in result.candidates} == expected
    assert all(c.kind == "user" for c in result.candidates)
    root = users.provide(User("roo", SPAN), FakeSources()).candidates
    assert [(c.name, c.meta) for c in root] == [("root", pwd.getpwnam("root").pw_dir)]


def test_users_are_read_once_per_process(monkeypatch: pytest.MonkeyPatch) -> None:
    users.provide(User("", SPAN), FakeSources())

    def fail() -> list[pwd.struct_passwd]:
        raise AssertionError("the user database was read again")

    monkeypatch.setattr(pwd, "getpwall", fail)
    assert users.provide(User("roo", SPAN), FakeSources()).candidates
