"""``compiler.compile_alias``: the text of a string alias to its kind and code."""

import linecache
from typing import Any

import pytest

from tests.fakes import FakeBackend, namespace_for
from xoxo.compiler import abi, alias_kind, compile_alias, source_of
from xoxo.runtime import Session
from xoxo.runtime.types import Command, Redirect
from xoxo.syntax import SourceFile, XoxoSyntaxError


def src(text: str, name: str = "t") -> SourceFile:
    return SourceFile(f"<alias {name}>", text)


KINDS = [
    ("ls -la", "command"),
    ("A=1 ls > f", "command"),
    ("echo @(1 + 1) $HOME *.py", "command"),
    ("ps aux | grep", "pipeline"),
    ("a |& b", "pipeline"),
    ("a | b | c", "pipeline"),
    ("cd .. && ls", "list"),
    ("a || b", "list"),
    ("a; b", "list"),
    ("a\nb", "list"),
    ("(cd x)", "list"),
    ("{ a; b }", "list"),
    ("! grep x", "list"),
    ("ls |> .upper() |$ cat", "list"),
    ("ls # a comment", "command"),
    ("ls\n", "command"),
    # open: the user's words are the command after the operator
    ("ps aux |", "pipeline"),
    ("a |&", "pipeline"),
    ("cd .. &&", "list"),
    ("a ||", "list"),
    ("ls;", "list"),
    ("a | b && ", "list"),
    ("echo \\;", "command"),
    ("echo '|'", "command"),
]


@pytest.mark.parametrize(("text", "kind"), KINDS, ids=[t for t, _ in KINDS])
def test_the_kind_of_a_text(text: str, kind: str) -> None:
    assert alias_kind(src(text)) == kind


# (text, message, hint contains)
REFUSED = [
    ("x = 1", "an alias is commands, not Python", "function alias"),
    ("import os", "an alias is commands, not Python", "function alias"),
    ("ls &", "an alias cannot end in `&`", "`NAME &`"),
    ("@@", "`@@` is not an alias text", None),
    ("@@\nls", "`@@` is not an alias text", None),
    ("", "an alias needs a command", None),
    ("# c", "an alias needs a command", None),
    ("  \n  ", "an alias needs a command", None),
    ("ls |> len", "an alias must end in a command, not in Python", "function alias"),
    ("a && x |> f", "an alias must end in a command, not in Python", None),
    ("ls )", "unexpected `)`", None),
    ("echo ${", None, None),
    ("ls | # c", "missing command after `|`", None),
    ("echo @(", None, None),
    ('echo "|', None, None),
    ("cd .. && x |>", "an alias must end in a command, not in Python", None),
]


@pytest.mark.parametrize(
    ("text", "message", "hint"), REFUSED, ids=[r[0] for r in REFUSED]
)
def test_a_text_that_cannot_be_an_alias(
    text: str, message: str | None, hint: str | None
) -> None:
    with pytest.raises(XoxoSyntaxError) as raised:
        alias_kind(src(text))
    diagnostic = raised.value.diagnostic
    if message is not None:
        assert diagnostic.message == message
    if hint is not None:
        assert hint in (diagnostic.hint or "")


def test_the_error_names_the_alias_and_draws_carets() -> None:
    with pytest.raises(XoxoSyntaxError) as raised:
        compile_alias(src("ls )", "bad"))
    assert raised.value.render().splitlines()[:3] == [
        '  File "<alias bad>", line 1',
        "    ls )",
        "       ^",
    ]


def build(text: str, args: list[str], **namespace: Any) -> tuple[Any, ...]:
    """Run the module of ``text`` and call its function with ``args``."""
    session = Session(FakeBackend(), {})
    scope = namespace_for(session, **namespace)
    try:
        code = compile_alias(src(text))
        exec(code.code, scope)
        return tuple(scope[abi.ALIAS](args))  # type: ignore[no-any-return]
    finally:
        session.close()


def test_a_command_alias_builds_its_command_with_the_words_added() -> None:
    cmds, joins = build("ls -la", ["x", "y z"])
    assert cmds == [Command(("ls", "-la", "x", "y z"))]
    assert joins == ()


def test_the_words_of_a_command_are_not_expanded_again() -> None:
    cmds, _ = build("echo", ["$HOME", "*.py"])
    assert cmds == [Command(("echo", "$HOME", "*.py"))]


def test_the_words_of_the_alias_expand_when_it_runs() -> None:
    cmds, _ = build("echo @(n) a=b", [], n=3)
    assert cmds[0].argv[:2] == ("echo", "3")


def test_redirections_and_assignments_stay_with_the_command() -> None:
    cmds, _ = build("A=1 ls > f", ["x"])
    assert cmds == [Command(("ls", "x"), (Redirect(1, "w", "f"),), {"A": "1"})]


def test_a_pipeline_alias_adds_the_words_to_its_last_command() -> None:
    cmds, joins = build("ps aux | grep", ["ssh"])
    assert cmds == [Command(("ps", "aux")), Command(("grep", "ssh"))]
    assert joins == ("|",)


def test_an_open_pipeline_alias_makes_the_words_its_last_command() -> None:
    cmds, joins = build("ps aux |", ["grep", "ssh"])
    assert cmds == [Command(("ps", "aux")), Command(("grep", "ssh"))]
    assert joins == ("|",)
    assert compile_alias(src("ps aux |")).open


def test_a_pipeline_alias_keeps_its_joins() -> None:
    _, joins = build("a |& b | c", [])
    assert joins == ("|&", "|")


def test_the_source_is_registered_for_tracebacks() -> None:
    compile_alias(src("echo hi", "registered"))
    assert source_of("<alias registered>") is not None
    assert linecache.getline("<alias registered>", 1) == "echo hi\n"


def run_list(text: str, args: list[str]) -> list[Command]:
    """The commands that the module of the list alias ``text`` runs with ``args``."""
    seen: list[Command] = []

    class Recorder:
        def block(self, *thunks: Any) -> object:
            return [t() for t in thunks]

        def run(self, cmds: list[Command], **_: Any) -> bool:
            seen.extend(cmds)
            return True

        def text(self, value: Any) -> str:
            return "t"

        def feed(self, value: Any, cmds: list[Command], **_: Any) -> bool:
            return self.run(cmds)

        def cmd(self, argv: list[Any], **_: Any) -> Command:
            return Command(
                tuple(w for a in argv for w in ([a] if isinstance(a, str) else a))
            )

        def check(self, value: Any) -> Any:
            return value

        def word(self, *parts: tuple[str, Any], **_: Any) -> list[str]:
            # The open alias's placeholder: one `("value", words)` part.
            ((kind, value),) = parts
            assert kind == "value"
            return list(value)

    scope: dict[str, Any] = {abi.OPS: Recorder()}
    exec(compile_alias(src(text)).code, scope)
    scope[abi.ALIAS](args)
    return seen


LISTS = [
    ("cd .. && ls", ["x"], [("cd", ".."), ("ls", "x")]),
    ("a; b", ["x"], [("a",), ("b", "x")]),
    ("a\nb -1", ["x"], [("a",), ("b", "-1", "x")]),
    ("! grep q", ["x"], [("grep", "q", "x")]),
    ("ls |> .upper() |$ cat", ["x"], [("ls",), ("cat", "x")]),
    ("a && b | c", ["x"], [("a",), ("b",), ("c", "x")]),
    ("cd .. &&", ["ls", "x"], [("cd", ".."), ("ls", "x")]),
    ("a;", ["b", "x"], [("a",), ("b", "x")]),
    ("a && b |", ["c", "x"], [("a",), ("b",), ("c", "x")]),
]


@pytest.mark.parametrize(("text", "args", "ran"), LISTS, ids=[t for t, _, _ in LISTS])
def test_a_list_alias_runs_its_lists_with_the_words_on_the_last_command(
    text: str, args: list[str], ran: list[tuple[str, ...]]
) -> None:
    assert [c.argv for c in run_list(text, args)] == ran


TAKES_ARGS = [
    ("cd .. && ls", True),
    ("a; (b)", False),
    ("a && { b; c }", False),
    ("! grep x", True),
    ("(b) &&", True),
]


@pytest.mark.parametrize(("text", "takes"), TAKES_ARGS, ids=[t for t, _ in TAKES_ARGS])
def test_a_list_alias_that_ends_in_a_subshell_or_a_group_takes_no_words(
    text: str, takes: bool
) -> None:
    assert compile_alias(src(text)).takes_args is takes
