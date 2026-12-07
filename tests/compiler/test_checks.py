"""``check_function_side``: what cannot be inside a `$(…)` body."""

import ast

import pytest

from xoxo.compiler.checks import check_effect, check_function_side, free_it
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


# (statement, refused)
EFFECTS = [
    ("f()", False),
    ("a.b(c)", False),
    ("await f()", False),
    ("(yield)", False),
    ("(yield from x)", False),
    ("'doc'", False),
    ("...", False),
    ("x", True),
    ("x + 1", True),
    ("1", True),
    ("None", True),
    ("[f()]", True),
    ("f'{x}'", True),
    ("x.y", True),
    ("(a, b)", True),
]


@pytest.mark.parametrize(("code", "refused"), EFFECTS)
def test_check_effect(code: str, refused: bool) -> None:
    wrapped = f"async def f():\n    {code}"
    src = SourceFile("t", wrapped)
    stmt = ast.parse(wrapped).body[0].body[0]  # type: ignore[attr-defined]
    if refused:
        with pytest.raises(XoxoSyntaxError) as raised:
            check_effect(stmt, src)
        span = raised.value.diagnostic.span
        assert wrapped[span.start : span.end] == code
    else:
        check_effect(stmt, src)


# (expression, whether `it` is free in it)
IT = [
    ("it", True),
    ("f(it, 1)", True),
    ("it.a", True),
    ("x", False),
    ("item", False),
    ("it = 1" and "(lambda it: it)", False),
    ("(lambda: it)", True),
    ("(lambda a=it: a)", True),
    ("(lambda it=1: it)", False),
    ("(lambda *it: it)", False),
    ("[i for i in it]", True),
    ("[it for it in xs]", False),
    ("[it for x in xs for it in x]", False),
    ("[x for it in xs for x in it]", False),
    ("[x for x in xs if it]", True),
    ("{it: 1 for it in xs}", False),
    ("{k: it for k in xs}", True),
    ("(it for it in it)", True),
    ("f(it)[it for it in xs]" and "f([i for i in xs], it)", True),
]


@pytest.mark.parametrize(("code", "free"), IT)
def test_free_it(code: str, free: bool) -> None:
    assert free_it(ast.parse(code, mode="eval").body) is free


# Nested bodies follow the effect rule too: the error is at the expression.
@pytest.mark.parametrize("text", ["if True: if True: ls", "for x in y: if x: ls"])
def test_a_nested_statement_must_be_a_call(text: str) -> None:
    """In a script; the prompt displays it (decision 194)."""
    from xoxo.compiler import compile_xoxo

    compile_xoxo(SourceFile("<nested>", text), interactive=True)
    with pytest.raises(XoxoSyntaxError) as raised:
        compile_xoxo(SourceFile("<nested>", text), interactive=False)
    span = raised.value.diagnostic.span
    assert text[span.start : span.end] == "ls"
