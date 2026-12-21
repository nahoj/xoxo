"""``compiler.variables``: what follows a `del` of a global."""

import ast

import pytest

from xoxo.compiler.variables import rewrite_variables

ROWS = [
    ("del x", "del x\n__xoxo__.unset('x')"),
    ("if y:\n    del x", "if y:\n    del x\n    __xoxo__.unset('x')"),
    (
        "del x, (a.b, [y])",
        "del x\n__xoxo__.unset('x')\ndel a.b\ndel y\n__xoxo__.unset('y')",
    ),
    (
        "def f():\n    global x\n    del x",
        "def f():\n    global x\n    del x\n    __xoxo__.unset('x')",
    ),
    ("def f():\n    x = 1\n    del x", "def f():\n    x = 1\n    del x"),
    (
        "def f():\n    x = 1\n\n    def g():\n        nonlocal x\n        del x",
        "def f():\n    x = 1\n\n    def g():\n        nonlocal x\n        del x",
    ),
    ("class C:\n    x = 1\n    del x", "class C:\n    x = 1\n    del x"),
    ("del a.b, c[0]", "del a.b, c[0]"),
]


@pytest.mark.parametrize(("source", "expected"), ROWS, ids=[row[0] for row in ROWS])
def test_del(source: str, expected: str) -> None:
    tree = ast.parse(source)
    rewrite_variables(tree)
    assert ast.unparse(tree) == ast.unparse(ast.parse(expected))
