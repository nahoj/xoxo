"""`[[ … ]]` as a command that runs in bash (decision 165): the operands and the
command."""

import pytest

from tests.runtime.test_expand import ENV, Env, bare, lit
from xoxo.runtime import conditional
from xoxo.runtime.expand import Part, expand_operand
from xoxo.runtime.types import Command, ExpansionError, Redirect

BASH = ("command", "bash", "--norc", "--noprofile", "-c")


def quoted(part: Part) -> Part:
    return ("quoted", part)


# (context, parts, operand): a quoted part is escaped where bash reads a pattern or a
# regular expression, and nowhere else
OPERANDS: list[tuple[str, list[Part], str]] = [
    ("plain", [bare("a*b")], "a*b"),
    ("plain", [lit("a*b")], "a*b"),
    ("plain", [("env", "X")], "a b  c"),
    ("plain", [bare("x"), ("env", "X"), lit("y")], "xa b  cy"),
    ("pattern", [bare("a*b")], "a*b"),
    ("pattern", [("env", "DIR")], "d[1]"),  # an unquoted value is a pattern
    ("pattern", [lit("a*b")], r"a\*b"),
    ("pattern", [lit("a b")], r"a\ b"),
    ("pattern", [quoted(("env", "DIR")), bare("/*.c")], r"d\[1\]/*.c"),
    ("pattern", [("scalar", "a?"), bare("*")], r"a\?*"),
    ("pattern", [("value", "a?")], "a?"),
    ("pattern", [("lit", "é.c")], r"é\.c"),
    ("regex", [bare("^a(b|c)+$")], "^a(b|c)+$"),
    ("regex", [bare("^"), lit("a.b"), bare("$")], r"^a\.b$"),
    ("regex", [lit("(x)[y]{z}|^$*+?\\")], r"\(x\)\[y\]\{z\}\|\^\$\*\+\?\\"),
    ("regex", [lit("a b-c<d>")], "a b-c<d>"),  # nothing else is special
    ("regex", [("value", "a.")], "a."),
]  # fmt: skip


@pytest.mark.parametrize(
    ("context", "parts", "expected"), OPERANDS, ids=[repr(o[1]) for o in OPERANDS]
)
def test_operands(context: str, parts: list[Part], expected: str) -> None:
    command = conditional.command(ENV, "[[ ${1} ]]", [(context, *parts)], (), ())
    assert command.argv[len(BASH) + 2] == expected


def test_a_tilde_is_expanded_and_its_home_is_literal() -> None:
    assert expand_operand([bare("~/*.c")], ENV, None) == "/home/me/*.c"
    env = Env(HOME="/h[1]")
    assert expand_operand([bare("~/*.c")], env, lambda t: f"<{t}>") == "</h[1]>/*.c"


@pytest.mark.parametrize(
    "parts",
    [
        [("value", [])],
        [("value", ["a", "b"])],
        [bare("a"), ("value", ["a", "b"])],
    ],
)
def test_an_operand_is_one_string(parts: list[Part]) -> None:
    with pytest.raises(ExpansionError, match=r"expands to \d+ words, expected one"):
        conditional.command(ENV, "[[ ${1} ]]", [("plain", *parts)], (), ())


def test_an_unset_variable_is_an_error() -> None:
    with pytest.raises(ExpansionError, match="NOPE is not set"):
        conditional.command(ENV, "[[ ${1} ]]", [("plain", ("env", "NOPE"))], (), ())


def test_the_command() -> None:
    redirects = [[Redirect(2, "w", "f")], [Redirect(1, "dup", 2)]]
    command = conditional.command(
        ENV,
        '[[ -f "${1}" && ${2} == ${3} ]]',
        [("plain", lit("a b")), ("plain", ("env", "HOME")), ("pattern", bare("x*"))],
        (),
        redirects,
    )
    assert command == Command(
        (*BASH, '[[ -f "${1}" && ${2} == ${3} ]]', "bash", "a b", "/home/me", "x*"),
        (Redirect(2, "w", "f"), Redirect(1, "dup", 2)),
        {"BASH_ENV": ""},
        "[[ -f 'a b' && /home/me == 'x*' ]]",
    )


@pytest.mark.parametrize("value", ["3", " 3", "-3 ", "+4", "007", "0"], ids=repr)
def test_an_integer_is_accepted(value: str) -> None:
    conditional.command(ENV, "[[ ${1} -eq 1 ]]", [("plain", lit(value))], [1], ())


@pytest.mark.parametrize(
    "value",
    ["", "a", "1+1", "1 2", "0x10", "1.5", "a[$(touch x)]", "$(x)", "3\n4", "٣"],
    ids=repr,
)
def test_what_is_not_an_integer_is_refused_before_bash(value: str) -> None:
    with pytest.raises(ExpansionError, match="is not an integer"):
        conditional.command(ENV, "[[ ${1} -eq 1 ]]", [("plain", lit(value))], [1], ())


def test_only_the_operands_named_by_ints_are_checked() -> None:
    operands = [("plain", lit("a")), ("plain", lit("1")), ("plain", lit("b"))]
    conditional.command(ENV, "[[ ${1} == ${2} -a ${3} ]]", operands, [2], ())
    with pytest.raises(ExpansionError):
        conditional.command(ENV, "[[ ${1} == ${2} -a ${3} ]]", operands, [2, 3], ())
