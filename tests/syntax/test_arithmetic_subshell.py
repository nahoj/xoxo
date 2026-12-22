"""`((…))` at the start of a command is an error; other `((` are nested
subshells."""

import pytest

from tests.syntax.helpers import show
from xoxo.syntax import SourceFile, XoxoSyntaxError, parse
from xoxo.syntax.sexpr import sexpr

MESSAGE = "`((…))` is bash's arithmetic"
HINT = (
    "write arithmetic as `@(n + 1)`; a subshell in a subshell needs a space: `( (…) )`"
)

# (text, span of the error: from the first `(` to the last `)`)
ERRORS = [
    ("((i++))", (0, 7)),
    ("(( 1 + 2 ))", (0, 11)),
    ("((cd d && ls))", (0, 14)),
    ("(( n > 3 ))", (0, 11)),
    ("((i<3))", (0, 7)),
    ("(( (a) ))", (0, 9)),
    ("(((a)))", (0, 7)),  # the middle `((a))` too
    ("((echo \")\"))", (0, 12)),  # a `)` in quotes is no paren
    ("echo hi; ((i++))", (9, 16)),
    ("a && ((b))", (5, 10)),
    ("a | b || ((c))", (9, 14)),
    ("$( ((a)) )", (3, 8)),
    ("if $ ((a)): $ b", (5, 10)),
    ("((a))\n", (0, 5)),
]  # fmt: skip


@pytest.mark.parametrize(("text", "span"), ERRORS, ids=[e[0] for e in ERRORS])
def test_arithmetic_is_an_error(text: str, span: tuple[int, int]) -> None:
    with pytest.raises(XoxoSyntaxError) as info:
        parse(SourceFile("t", text))
    diagnostic = info.value.diagnostic
    assert (diagnostic.message, diagnostic.hint) == (MESSAGE, HINT)
    assert (diagnostic.span.start, diagnostic.span.end) == span


# Nested subshells: not adjacent at the start, or not adjacent at the end
NESTED = [
    "( (a) )",
    "( (a))",
    "((a) )",
    "((a || b) && c)",
    "((a); (b))",
    "(((a) ) )",
    "( (a); b )",
    '(echo "((x))")',
    "echo '((x))' \"((y))\" \\(\\(z\\)\\)",
    "(a; ((b) ))",
    "$( (a) )",
]


@pytest.mark.parametrize("text", NESTED)
def test_nested_subshells_parse(text: str) -> None:
    assert parse(SourceFile("t", text))


def test_a_parenthesis_in_a_word_is_still_an_error_elsewhere() -> None:
    with pytest.raises(XoxoSyntaxError) as info:
        parse(SourceFile("t", "echo ((a))"))
    assert info.value.diagnostic.message == "`(` inside a word"


def test_the_error_does_not_depend_on_what_follows() -> None:
    """A prefix that ends after the inner `)` reads nested subshells: more typing decides."""
    assert "ERROR" not in show("((i++)", stop=6)
    assert "ERROR" in show("((i++))", stop=7)


def test_a_subshell_of_a_subshell_has_its_shape() -> None:
    text = "((a) )"
    assert sexpr(parse(SourceFile("t", text))) == (
        "(module (ulist (pipe (subshell (ulist:compound (pipe (subshell (ulist:compound (pipe (cmd a))))))))))"
    )
