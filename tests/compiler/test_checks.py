"""``check_function_side``: what cannot be inside a `$(…)` body (decision 26)."""

import ast

import pytest

from xoxo.compiler.checks import check_function_side
from xoxo.syntax import SourceFile, XoxoSyntaxError

WHERE = "`$(…)`"

# (expression, the node that is refused)
REFUSED = [
    ("await x", "`await`", "await x"),
    ("(yield)", "`yield`", "yield"),
    ("(yield 1)", "`yield`", "yield 1"),
    ("(yield from y)", "`yield from`", "yield from y"),
    ("(x := 1)", "`:=`", "x := 1"),
    ("f((x := 1), 2)", "`:=`", "x := 1"),
    ("[y for z in q if (y := z)]", "`:=`", "y := z"),
    ("(é := 1) + 1", "`:=`", "é := 1"),
]

# What is fine: no refused node, or only inside a lambda of the user's own.
FINE = ["x", "f(a, b=2)", "(lambda: (y := 1))()", "(lambda: (yield))", "[i for i in q]"]


@pytest.mark.parametrize(("code", "what", "covered"), REFUSED)
def test_refused(code: str, what: str, covered: str) -> None:
    src = SourceFile("t", code)
    body = ast.parse(code, mode="eval").body
    with pytest.raises(XoxoSyntaxError) as raised:
        check_function_side(body, src, WHERE)
    diagnostic = raised.value.diagnostic
    assert diagnostic.message == f"{what} is not supported inside {WHERE} yet"
    assert code[diagnostic.span.start : diagnostic.span.end] == covered


@pytest.mark.parametrize("code", FINE)
def test_fine(code: str) -> None:
    check_function_side(ast.parse(code, mode="eval").body, SourceFile("t", code), WHERE)
