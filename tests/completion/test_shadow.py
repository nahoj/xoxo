"""The shadow of the expression before a `.` (ARCHITECTURE.md §13.9)."""

import pytest

from tests.completion.contexts import CURSOR
from xoxo.completion.analyze import analyze
from xoxo.completion.contexts import Expr, Nothing, Py, Shadow

RESULT = "from xoxo.runtime.types import Result\n__xoxo_s0__: Result\n"
# (text with the cursor, source of the shadow, free names, env)
ROWS: list[tuple[str, str, tuple[str, ...], tuple[tuple[str, str], ...]]] = [
    (f"@ f(x).{CURSOR}", "f(x).", ("f", "x"), ()),
    (f'@ d["k"][0].up{CURSOR}', 'd["k"][0].up', ("d",), ()),
    (f'@ "a b".spl{CURSOR}', '"a b".spl', (), ()),
    (f"@ Path(p).parent.na{CURSOR}", "Path(p).parent.na", ("Path", "p"), ()),
    (
        f"@ $(ls).split()[0].st{CURSOR}",
        "__xoxo_s0__: str\n__xoxo_s0__.split()[0].st",
        (),
        (),
    ),
    (f"@ ![ls].out.spl{CURSOR}", RESULT + "__xoxo_s0__.out.spl", (), ()),
    (f"@ !(ls).stdout.re{CURSOR}", "from xoxo.runtime.types import Job\n__xoxo_s0__: Job\n__xoxo_s0__.stdout.re", (), ()),
    (f"@ $HOME.spl{CURSOR}", "__xoxo_s0__.spl", (), (("__xoxo_s0__", "HOME"),)),
    (
        f"@ f($(ls), $PATH).{CURSOR}",
        "__xoxo_s0__: str\nf(__xoxo_s0__, __xoxo_s1__).",
        ("f",),
        (("__xoxo_s1__", "PATH"),),
    ),
    (f"@ $(ls $(pwd)).strip().sp{CURSOR}", "__xoxo_s0__: str\n__xoxo_s0__.strip().sp", (), ()),
    (f"@ (a + b).{CURSOR}", "(a + b).", ("a", "b"), ()),
    (f"@ x[1:2].{CURSOR}", "x[1:2].", ("x",), ()),
    (f"@ obj.m(a, b=f(c)).{CURSOR}", "obj.m(a, b=f(c)).", ("obj", "a", "f", "c"), ()),
    (f"@ [1, 2].{CURSOR}", "[1, 2].", (), ()),
    (f"@ {{1: 2}}.{CURSOR}", "{1: 2}.", (), ()),
    (f"@ f(x)(y).{CURSOR}", "f(x)(y).", ("f", "x", "y"), ()),
    (f"@ print(f(x).{CURSOR}", "f(x).", ("f", "x"), ()),  # the primary starts at `f`
    (f"@ y = g().{CURSOR}", "g().", ("g",), ()),
    (f"@ if f().{CURSOR}", "f().", ("f",), ()),
    (f"@ [i for i in x][0].{CURSOR}", "[i for i in x][0].", ("x",), ()),
    (f"@ (lambda k: k)(a).{CURSOR}", "(lambda k: k)(a).", ("a",), ()),
    (f"@ 1.5.is{CURSOR}", None, (), ()),  # a number is static: see below
    (f"@ x |> f(y).{CURSOR}", "f(y).", ("f", "y"), ()),  # a stage's base is its call
    (f"@ f(x).\n@ g(y).{CURSOR}", "g(y).", ("g", "y"), ()),
    (f"if a:\n    f(\n        x, y).{CURSOR}", "f(\n        x, y).", ("f", "x", "y"), ()),
    # P8: closers that the editor inserted after the cursor change nothing
    (f"ls @(f(x).na{CURSOR}", "f(x).na", ("f", "x"), ()),
    (f"ls @(f(x).na{CURSOR})", "f(x).na", ("f", "x"), ()),
]  # fmt: skip
ROWS = [row for row in ROWS if row[1] is not None]

NO_SHADOW = [
    f"@ x |> .a.{CURSOR}",  # the shorthand of a value pipe (T8.6)
    f"@ x |> f |> .a.b().{CURSOR}",
    f"@ ls |> it[0].{CURSOR}",  # `it` after a pipe (T8.6)
    f"@ (x |> f).{CURSOR}",  # a value pipe inside the expression
    f"@ lambda.{CURSOR}",
]


def run(marked: str) -> tuple[str, int]:
    return marked.replace(CURSOR, ""), marked.index(CURSOR)


@pytest.mark.parametrize(("marked", "source", "free", "env"), ROWS)
def test_shadow(
    marked: str, source: str, free: tuple[str, ...], env: tuple[tuple[str, str], ...]
) -> None:
    text, cursor = run(marked)
    ctx = analyze(text, cursor)
    assert isinstance(ctx, Py)
    assert isinstance(ctx.base, Expr)
    shadow = ctx.base.shadow
    assert (shadow.source, shadow.free_names, shadow.env) == (source, free, env)
    # the cursor is at the end of the source
    lines = source.split("\n")
    assert (shadow.line, shadow.column) == (len(lines), len(lines[-1]))
    assert source.endswith(ctx.prefix)


@pytest.mark.parametrize("marked", NO_SHADOW)
def test_no_shadow(marked: str) -> None:
    text, cursor = run(marked)
    assert analyze(text, cursor) == Nothing("needs inference")


def test_the_shadow_is_a_function_of_the_text() -> None:
    text, cursor = run(f"@ f($(ls).split()[0]).na{CURSOR}")
    first = analyze(text, cursor)
    assert first == analyze(text, cursor)
    assert isinstance(first, Py) and isinstance(first.base, Expr)
    assert first.base.shadow == Shadow(
        "__xoxo_s0__: str\nf(__xoxo_s0__.split()[0]).na", 2, 28, ("f",)
    )
