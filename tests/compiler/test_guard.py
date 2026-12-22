"""``compiler.guard``: which reads of globals an export can hide."""

import ast

import pytest

from xoxo.compiler.guard import guard_reads

GUARD = "(__xoxo__.read('{0}') if __xoxo_n__ and __xoxo__.hides('{0}') else {0})"

# Python source and what it becomes; `<x>` stands for the guarded read of `x`.
ROWS = [
    ("x", "<x>"),
    ("print(x.a, y[0])", "<print>(<x>.a, <y>[0])"),
    ("x = y\nx += z\ndel x", "x = <y>\nx += <z>\ndel x"),
    ("x[0] += 1", "<x>[0] += 1"),
    (
        "def f(a):\n    b = 1\n    return a, b, c",
        "def f(a):\n    b = 1\n    return (a, b, <c>)",
    ),
    ("def f():\n    global a\n    a", "def f():\n    global a\n    <a>"),
    (
        "def f():\n    a = 1\n    def g():\n        return a",
        "def f():\n    a = 1\n    def g():\n        return a",
    ),
    ("class C(B):\n    y = 1\n    y, z", "class C(<B>):\n    y = 1\n    (y, <z>)"),
    ("[a for a in b if c]", "[a for a in <b> if <c>]"),
    ("lambda a, b=c: (a, d)", "lambda a, b=<c>: (a, <d>)"),
    # xoxo's and Python's own names
    ("__xoxo__.run(__name__, __x)", "__xoxo__.run(__name__, __x)"),
    # annotations are lazy or text, and a pattern is no expression
    (
        "@d\ndef f(a: A = b, *c: C, e: E=g, **h: H) -> R:\n    x: int = y",
        "@<d>\ndef f(a: A=<b>, *c: C, e: E=<g>, **h: H) -> R:\n    x: int = <y>",
    ),
    ("a.b: int = c", "<a>.b: int = <c>"),
    ("type T = U", "type T = U"),
    (
        "match m:\n    case C.a | D(e=1) if g:\n        h",
        "match <m>:\n    case C.a | D(e=1) if <g>:\n        <h>",
    ),
]


def guarded(source: str) -> str:
    tree = ast.parse(source)
    guard_reads(tree)
    return ast.unparse(tree)


def expected(source: str) -> str:
    parts = source.split("<")
    text = parts[0]
    for part in parts[1:]:
        name, closed, rest = part.partition(">")
        if closed and name.isidentifier():
            text += GUARD.format(name) + rest
        else:
            text += "<" + part
    return ast.unparse(ast.parse(text))


@pytest.mark.parametrize(("source", "wanted"), ROWS, ids=[row[0] for row in ROWS])
def test_the_reads_of_globals_are_guarded(source: str, wanted: str) -> None:
    assert guarded(source) == expected(wanted)
