"""`@.`: xoxo's session object, in xonsh's spelling (language reference, Statements)."""

import pytest

from tests.syntax.helpers import show
from tests.syntax.test_highlight import render
from xoxo.syntax import SourceFile, parse
from xoxo.syntax.sexpr import sexpr
from xoxo.syntax.tokens import Mode

# Where a Python operand starts, `@.` is the object: its `@` is one SESSION token.
OBJECT = [
    ("@ x = @.env", "STMT_P OPEN_P[@] PY[x] PY[=] SESSION[@] PY[.] PY[env]"),
    ("x = @.env.get('H')", "STMT_P PY[x] PY[=] SESSION[@] PY[.] PY[env] PY[.] PY[get] PY_OPEN[(] PY_STR['H'] PY_CLOSE[)]"),
    ("f(@.lastcmd)", "STMT_P PY[f] PY_OPEN[(] SESSION[@] PY[.] PY[lastcmd] PY_CLOSE[)]"),
    ("f(a, @.env)", "STMT_P PY[f] PY_OPEN[(] PY[a] PY[,] SESSION[@] PY[.] PY[env] PY_CLOSE[)]"),
    ("@ a + @.x", "STMT_P OPEN_P[@] PY[a] PY[+] SESSION[@] PY[.] PY[x]"),
    ("@ a @ @.x", "STMT_P OPEN_P[@] PY[a] PY[@] SESSION[@] PY[.] PY[x]"),
    ("@ return @.x", "STMT_P OPEN_P[@] PY[return] SESSION[@] PY[.] PY[x]"),
    ("@ a and not @.x", "STMT_P OPEN_P[@] PY[a] PY[and] PY[not] SESSION[@] PY[.] PY[x]"),
    ("@ x |> @.imp.json.loads", "STMT_P OPEN_P[@] PY[x] VPIPE[|>] SESSION[@] PY[.] PY[imp] PY[.] PY[json] PY[.] PY[loads]"),
    ("@ f(a)[@.i]", "STMT_P OPEN_P[@] PY[f] PY_OPEN[(] PY[a] PY_CLOSE[)] PY_OPEN[[] SESSION[@] PY[.] PY[i] PY_CLOSE[]]"),
    ("echo @(@.env['X'])", "STMT_U W_TEXT[echo] PSUBST_OPEN[@(] SESSION[@] PY[.] PY[env] PY_OPEN[[] PY_STR['X'] PY_CLOSE[]] CLOSE[)]"),
    ("match @.env.get('X'):", "STMT_P PY[match] SESSION[@] PY[.] PY[env] PY[.] PY[get] PY_OPEN[(] PY_STR['X'] PY_CLOSE[)] HEADER_COLON[:]"),
    ("case @.env.X:", "STMT_P PY[case] SESSION[@] PY[.] PY[env] PY[.] PY[X] HEADER_COLON[:]"),
    ("@.", "STMT_P SESSION[@] PY[.]"),  # a name may follow: completion
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), OBJECT)
def test_the_object(text: str, expected: str) -> None:
    assert show(text) == expected


# After an operand `@` stays a matmul, as in Python (`a @.5` is `a @ 0.5`).
MATMUL = [
    "@ a @.5",
    "@ a@.5",
    "@ (a) @.b",
    "@ a[0] @.5",
    "@ 1 @.5",
    "@ 'a' @.5",
    "@ $X @.5",
    "@ _ @.5",  # `_` is a soft keyword too, but not an operator
    "@ a @.b",  # not an object: the operand `a` is before it
]


@pytest.mark.parametrize("text", MATMUL)
def test_after_an_operand_the_at_is_a_matmul(text: str) -> None:
    assert "SESSION" not in show(text)


# In a U word `@` is literal, except in `@(`; a U statement is not the object.
LITERAL = ["echo @.env", "echo user@.host", 'echo "@.env"', "echo a @.5", "ls x@."]


@pytest.mark.parametrize("text", LITERAL)
def test_in_u_words_the_at_is_literal(text: str) -> None:
    assert "SESSION" not in show(text)


# A statement that starts with `@.` is P (a row of the language reference, Statements table).
@pytest.mark.parametrize(
    ("text", "default"),
    [
        ("@.env['X'] = 'c-t'", Mode.U),
        ("@.env['X'] = 'c-t'", Mode.P),
        ("echo a; @.env['X'] = 'b'", Mode.U),
        ("if x:\n    @.env['X'] = 'b'", Mode.U),
        ("@.env.update(a=1)", Mode.U),
    ],
)
def test_a_statement_starting_with_the_object_is_p(text: str, default: Mode) -> None:
    assert "STMT_P SESSION[@]" in show(text, default)
    sexpr(parse(SourceFile("t", text), default=default))  # parses


def test_the_statement_is_p_where_u_is_the_default() -> None:
    assert show("@.env['X'] = 1").startswith("STMT_P SESSION[@]")


def test_a_decorator_may_start_with_the_object() -> None:
    assert show("@@.imp.functools.cache\ndef f(): pass").startswith(
        "STMT_P DECORATOR_AT[@] SESSION[@] PY[.] PY[imp] PY[.] PY[functools]"
    )


def test_double_at_alone_stays_the_file_default() -> None:
    assert show("@@\nx = 1").startswith("FILE_DEFAULT_P[@@]")
    assert show("@@\n").startswith("FILE_DEFAULT_P[@@]")


def test_the_dot_needs_a_name() -> None:
    assert "SESSION" not in show("@ x = @.5")
    assert "SESSION" not in show("@ x = @. y")


PARSED = [
    ("x = @.env['A']", '(module "x = " @ ".env[\'A\']")'),
    ("@.env['A'] = 1", "(module @ \".env['A'] = 1\")"),
    ("@@.imp.m.f(1)\ndef g(): pass", '(module "@" @ ".imp.m.f(1)\\ndef g(): pass")'),
    (
        "echo @(@.lastcmd)",
        '(module (ulist (pipe (cmd echo (word (py @ ".lastcmd"))))))',
    ),
]


@pytest.mark.parametrize(("text", "expected"), PARSED)
def test_parsed(text: str, expected: str) -> None:
    assert sexpr(parse(SourceFile("t", text))) == expected


HIGHLIGHT = [
    ("x = @.env", "p.name[x] p.operator[=] p.name[@] p.operator[.] p.name[env]"),
    ("@.env['X'] = 1", "p.name[@] p.operator[.] p.name[env] p.operator[[] p.string['X'] p.operator[]] p.operator[=] p.number[1]"),
    ("@@.imp.os", "sigil[@] p.name[@] p.operator[.] p.name[imp] p.operator[.] p.name[os]"),
    ("echo @.env", "u.command[echo] u.word[@.env]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), HIGHLIGHT)
def test_highlight(text: str, expected: str) -> None:
    assert render(text) == expected


def test_in_an_f_string_field() -> None:
    assert "SESSION" in show("print(f\"{@.env['X']}\")")
