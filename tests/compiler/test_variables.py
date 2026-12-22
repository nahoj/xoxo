"""``compiler.variables``: a `$NAME` of a local is the name, and what follows a `del`
of a global."""

import ast

import pytest

from xoxo.compiler.variables import rewrite_variables
from xoxo.interpreter.dump import dump
from xoxo.syntax import SourceFile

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


# A function's body as typed, then lowered; `O` stands for `__xoxo__`. A `$NAME` that
# is no local or closure stays as ``lower_module`` wrote it.
LOCALS = [
    ("x = 1\n    @ print($x)", "x = 1\nO.check(print(x))"),
    ("x = []\n    $x.append($y)", "x = []\nO.check(x.append(O.env['y']))"),
    ("x = 1\n    del $x", "x = 1\ndel x"),
    ("del $x", "del O.env['x']"),
    ("x = 1\n    $x = 2", "x = 1\nO.env['x'] = 2"),  # T58's
    (
        "global x\n    x = 1\n    @ print($x)",
        "global x\nx = 1\nO.check(print(O.env['x']))",
    ),
    (
        "x = 1\n    $ a $x ${x:-d} $y",
        "x = 1\nO.check(O.run([O.cmd(['a', O.word(('var', 'x', x)), "
        "O.word(('var_default', 'x', x, 'd')), O.word(('env', 'y'))])]))",
    ),
]


@pytest.mark.parametrize(("body", "expected"), LOCALS, ids=[r[0] for r in LOCALS])
def test_env_of_a_local(body: str, expected: str) -> None:
    lowered = dump(SourceFile("<t>", f"def f():\n    {body}\n"), "python")
    function = ast.parse(lowered.replace("__xoxo__", "O")).body[0]
    assert isinstance(function, ast.FunctionDef)
    assert [ast.unparse(s) for s in function.body] == [
        ast.unparse(s) for s in ast.parse(expected).body
    ]
