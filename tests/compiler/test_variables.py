"""``compiler.variables``: a `$NAME` of a local is the name, what follows a `del` of a
global, and the shell and process names."""

import ast
import warnings

import pytest

from xoxo.compiler import check, compile_xoxo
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
    rewrite_variables(tree, SourceFile("<t>", source))
    assert ast.unparse(tree) == ast.unparse(ast.parse(expected))


# A function's body as typed, then lowered; `O` stands for `__xoxo__`. A `$NAME` that
# is no local or closure stays as ``lower_module`` wrote it.
LOCALS = [
    ("x = 1\n    @ print($x)", "x = 1\nO.check(print(x))"),
    ("x = []\n    $x.append($y)", "x = []\nO.check(x.append(O.env['y']))"),
    ("x = 1\n    del $x", "x = 1\ndel x"),
    ("del $x", "del O.env['x']"),
    (
        "x = 1\n    $x = 2",
        "with O.exports():\n    x = 1\n    x = 2\n    O.export('x', lambda: x)",
    ),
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


# `$x = v` of a local or a closure exports it: the source, then the lowering.
EXPORTS = [
    (
        "def f():\n    'doc'\n    x = 1\n    $x += 2",
        "def f():\n    'doc'\n    with O.exports():\n        x = 1\n        x += 2\n"
        "        O.export('x', lambda: x)",
    ),
    (
        "def f():\n    for $x, $y in a: pass",
        "def f():\n    for O.env['x'], O.env['y'] in a:\n        pass",
    ),
    (
        "def f(x, *y):\n    for $x, *$y in a: pass",
        "def f(x, *y):\n    with O.exports():\n        for x, *y in a:\n"
        "            O.export('x', lambda: x)\n            O.export('y', lambda: y)\n"
        "            pass",
    ),
    (
        "def f(x):\n    def g():\n        $x = 1",
        "def f(x):\n\n    def g():\n        with O.exports():\n            nonlocal x\n"
        "            x = 1\n            O.export('x', lambda: x)",
    ),
    # a class body: in the layer of the function around it
    (
        "def f(x):\n    class C:\n        $x = 1",
        "def f(x):\n    with O.exports():\n\n        class C:\n            nonlocal x\n"
        "            x = 1\n            O.export('x', lambda: x)",
    ),
    # no local of a function: the environment's
    ("$x = 1", "O.env['x'] = 1"),
    ("x = 1\n$x = 2", "x = 1\nO.env['x'] = 2"),
    ("def f():\n    $x = 1", "def f():\n    O.env['x'] = 1"),
    (
        "def f():\n    global x\n    $x = 1",
        "def f():\n    global x\n    O.env['x'] = 1",
    ),
    ("class C:\n    x = 1\n    $x = 2", "class C:\n    x = 1\n    O.env['x'] = 2"),
    # `export` and `local -x` (T59)
    ("export X = 1", "O.env['X'] = 1"),
    ("export X=a", "O.env['X'] = 'a'"),
    ("x = 1\nexport x y", "x = 1\nO.export_name('x')\nO.export_name('y')"),
    ("def f():\n    export x", "def f():\n    O.export_name('x')"),
    (
        "def f(x):\n    export x",
        "def f(x):\n    with O.exports():\n        x\n        O.export('x', lambda: x)",
    ),
    (
        "def f():\n    local -x x = 1",
        "def f():\n    with O.exports():\n        O.before('x', lambda: x)\n"
        "        x = 1\n        O.export('x', lambda: x)",
    ),
    (
        "def f():\n    local -x x y=2",
        "def f():\n    with O.exports():\n        O.export('x', lambda: x)\n"
        "        if False:\n            x = None\n"
        "        O.before('y', lambda: y)\n        y = '2'\n"
        "        O.export('y', lambda: y)",
    ),
    # after `&&` or `||` (T73.9): expressions, `:=` for a local
    (
        "true && export X=1 y",
        "O.run([O.cmd(['true'])]) and O.check(O.assigned("
        "O.env.__setitem__('X', '1'), O.export_name('y')))",
    ),
    (
        "def f():\n    x = 1\n    $ true && export x=2 x Y=3",
        "def f():\n    with O.exports():\n        x = 1\n"
        "        O.run([O.cmd(['true'])]) and O.check(O.assigned("
        "(x := '2'), O.export('x', lambda: x), x, O.export('x', lambda: x), "
        "O.env.__setitem__('Y', '3')))",
    ),
]


@pytest.mark.parametrize(("source", "expected"), EXPORTS, ids=[r[0] for r in EXPORTS])
def test_export(source: str, expected: str) -> None:
    lowered = dump(SourceFile("<t>", source), "python").replace("__xoxo__", "O")
    assert ast.unparse(ast.parse(lowered)) == ast.unparse(ast.parse(expected))


# In the body of a subshell (`( … )`, a stage, `$(…)`), a name from outside it is not
# exported: its `$x = v` is the environment's. A `{ … }` is part of the function around
# it.
BODIES = [
    ("def f(x):\n    $ (\n        $x = 1\n    )", "O.env['x'] = 1"),
    ("def f(x):\n    $ {\n        $x = 1\n    } | a", "O.env['x'] = 1"),
    ("def f(x):\n    $ a && {\n        $x = 1\n    }", "O.exports(True)"),
    ("def f():\n    $ (\n        x = 1\n        $x = 2\n    )", "O.export('x'"),
    ("def f(x):\n    $ ( export x )", "O.export_name('x', lambda: x)"),
    ("def f():\n    $ ( local -x x = 1 )", "O.export('x'"),
    ("def f():\n    $ { local -x x = 1; }", "O.export('x'"),
    # a shell name in a subshell is its environment's, whatever assigns it
    ("def f():\n    $ ( PATH = 'a'; $PATH = 'b' )", "O.env['PATH'] = 'b'"),
    ("def f():\n    $ ( local -x PATH=a )", "O.env['PATH'] = 'a'"),
]


@pytest.mark.parametrize(
    "body",
    ["$ ( local -x x = 1 )", "x = 1\n    def g():\n        local -x x = 2"],
    ids=["subshell", "local around"],
)
def test_no_outside_value_is_given(body: str) -> None:
    source = SourceFile("<t>", f"def f():\n    {body}\n")
    assert "before" not in dump(source, "python")


# The source, the line of the error, its message and its hint.
NOT_LOCAL = "`local -x` is for the locals of a function"
REFUSED = [
    ("local -x x = 1", 1, NOT_LOCAL, "`export x …`"),
    ("local -x x", 1, NOT_LOCAL, "`export x …`"),
    ("$ { local -x x=1; }", 1, NOT_LOCAL, "`export x …`"),
    ("class C:\n    local -x x", 2, NOT_LOCAL, "`export x …`"),
    (
        "def f():\n    global x\n    local -x x = 1",
        3,
        "`x` is declared `global` here: it is no local",
        "`export x …`",
    ),
    (
        "def f():\n    x = 1\n    def g():\n        nonlocal x\n        local -x x",
        5,
        "`x` is declared `nonlocal` here: it is no local",
        "`export x …`",
    ),
    (
        "class C:\n    x = 1\n    export x",
        3,
        "`export` of a class variable: not implemented yet",
        None,
    ),
]


@pytest.mark.parametrize(
    ("source", "line", "message", "hint"), REFUSED, ids=[r[0] for r in REFUSED]
)
def test_what_cannot_be_exported(
    source: str, line: int, message: str, hint: str | None
) -> None:
    src = SourceFile("<t>", source)
    error = check(src)
    assert error is not None
    assert (error.diagnostic.message, error.diagnostic.hint) == (message, hint)
    assert src.line_col(error.diagnostic.span.start)[0] == line


@pytest.mark.parametrize(("source", "found"), BODIES, ids=[r[0] for r in BODIES])
def test_export_in_a_body(source: str, found: str) -> None:
    lowered = dump(SourceFile("<t>", source), "python").replace("__xoxo__", "O")
    assert found in lowered
    assert ("O.export(" in lowered) == (
        not found.startswith(("O.env", "O.export_name"))
    )


# The source, the line of the error, what cannot export and at what.
SUSPENDED = [
    ("def f(x):\n    $x = 1\n    yield", 2, "a generator", "yield"),
    ("def f(x):\n    yield from a\n    $x += 1", 3, "a generator", "yield"),
    ("async def f(x):\n    $x = 1", 2, "an `async` function", "await"),
    (
        "def f(x):\n    $ a && {\n        $x = 1\n    }\n    yield",
        3,
        "a generator",
        "yield",
    ),
    (
        "def f(x):\n    def g():\n        $x = 1\n        yield",
        3,
        "a generator",
        "yield",
    ),
    ("def f(x):\n    export x\n    yield", 2, "a generator", "yield"),
    ("async def f():\n    local -x x", 2, "an `async` function", "await"),
]


@pytest.mark.parametrize(
    ("source", "line", "what", "word"), SUSPENDED, ids=[r[0] for r in SUSPENDED]
)
def test_a_suspended_function_cannot_export(
    source: str, line: int, what: str, word: str
) -> None:
    src = SourceFile("<t>", source)
    error = check(src)
    assert error is not None
    assert error.diagnostic.message == (
        f"{what} cannot export a local: the value would leak at each `{word}`"
    )
    assert error.diagnostic.hint == "`@.env.swap(x=…)`"
    assert src.line_col(error.diagnostic.span.start)[0] == line


@pytest.mark.parametrize(
    "source",
    [
        "def f(x):\n    def g():\n        yield\n    $x = 1",
        "def f(x):\n    yield\n    def g():\n        y = 1\n        $y = 2",
        "def f():\n    $x = 1\n    yield",
    ],
)
def test_only_the_function_that_exports_matters(source: str) -> None:
    assert check(SourceFile("<t>", source)) is None


# A shell or process name that is no local of a function; `O` stands for `__xoxo__`.
SHELL_NAMES = [
    ("PATH = 'a'", "O.env['PATH'] = 'a'"),
    ("@ print(HOME, LC_ALL, LC)", "O.check(print(O.env['HOME'], O.env['LC_ALL'], LC))"),
    ("PATH += ['a']", "O.env['PATH'] += ['a']"),
    ("del LANG, x", "del O.env['LANG']\ndel x\nO.unset('x')"),
    ("@ TZ: str = 'a'", "O.env['TZ']: str = 'a'"),
    ("@ a, *PWD = b", "a, *O.env['PWD'] = b"),
    ("def f():\n    global LANG\n    LANG = 'C'", "global LANG\nO.env['LANG'] = 'C'"),
    ("def f(HOME):\n    HOME = 'a'", "HOME = 'a'"),
    ("def f():\n    @ print(HOME)", "O.check(print(O.env['HOME']))"),
    ("class C:\n    HOME = 'a'", "HOME = 'a'"),
    # `NAME=word` alone (T66): a statement, then an operand, which has no `:=`
    ("PATH=a", "O.env['PATH'] = 'a'"),
    (
        "true && PATH=a x=b",
        "O.run([O.cmd(['true'])]) and O.check(O.assigned("
        "O.assign('PATH', 'a'), x := 'b'))",
    ),
    (
        "def f():\n    $ true && PATH=a",
        "O.run([O.cmd(['true'])]) and O.check(O.assigned(PATH := 'a'))",
    ),
]


@pytest.mark.filterwarnings("ignore:.*is a plain local here:SyntaxWarning")
@pytest.mark.parametrize(
    ("source", "expected"), SHELL_NAMES, ids=[r[0] for r in SHELL_NAMES]
)
def test_shell_names(source: str, expected: str) -> None:
    lowered = dump(SourceFile("<t>", source), "python").replace("__xoxo__", "O")
    statements = ast.parse(lowered).body
    if source.startswith(("def", "class")):
        definition = statements[0]
        assert isinstance(definition, ast.FunctionDef | ast.ClassDef)
        statements = definition.body
    # `unparse` writes an annotated subscript as it was built
    assert "\n".join(map(ast.unparse, statements)) == "\n".join(
        map(ast.unparse, ast.parse(expected).body)
    )


BINDINGS = [
    ("for PATH in a: pass", "PATH", "for"),
    ("for x, (y, *PATH) in a: pass", "PATH", "for"),
    ("import PATH", "PATH", "import"),
    ("import os as TZ", "TZ", "import"),
    ("from os import sep as LANG", "LANG", "import"),
    ("def HOME(): pass", "HOME", "def"),
    ("class LC_ALL: pass", "LC_ALL", "class"),
    ("with a() as PWD: pass", "PWD", "with"),
    ("try: pass\nexcept Exception as CDPATH: pass", "CDPATH", "except"),
    ("if (OLDPWD := 1): pass", "OLDPWD", ":="),
    ("@ x = [PATH := y for y in a]", "PATH", ":="),
    ("match a:\n    case PATH: pass", "PATH", "match"),
    ("match a:\n    case [*PATH]: pass", "PATH", "match"),
    ("match a:\n    case {**PATH}: pass", "PATH", "match"),
    ("type PATH = int", "PATH", "type"),
    ("def f():\n    global PATH\n    for PATH in a: pass", "PATH", "for"),
    ("$ (\n    for PATH in a: pass\n)", "PATH", "for"),
]


@pytest.mark.parametrize(
    ("source", "name", "word"), BINDINGS, ids=[r[0] for r in BINDINGS]
)
def test_a_shell_name_is_only_assigned(source: str, name: str, word: str) -> None:
    error = check(SourceFile("<t>", source))
    assert error is not None
    assert error.diagnostic.message == f"`{name}` cannot be bound by `{word}`"
    assert error.diagnostic.hint == f"`{name} = …`"


BOUND_LOCALLY = [
    "def f():\n    for PATH in a: pass",
    "def f():\n    import os as TZ",
    "class C:\n    def HOME(self): pass",
    "@ x = [PATH for PATH in a]",
    "def f(PATH): pass",
    "x = lambda HOME: HOME",
]


@pytest.mark.filterwarnings("ignore:.*is a plain local here:SyntaxWarning")
@pytest.mark.parametrize("source", BOUND_LOCALLY)
def test_a_local_may_be_bound_any_way(source: str) -> None:
    assert check(SourceFile("<t>", source)) is None


# The source, then the line and name of each warning.
WARNED = [
    ("def f():\n    LC_ALL = 'C'\n    LC_ALL = 'D'", [(2, "LC_ALL")]),
    (
        "def f():\n    x, HOME = a\ndef g():\n    HOME += 'a'",
        [(2, "HOME"), (4, "HOME")],
    ),
    ("def f():\n    for PATH in a: pass", [(2, "PATH")]),
    ("def f():\n    $ true && {\n        PATH = 'a'\n    }", [(3, "PATH")]),
    ("def f(HOME):\n    HOME = 'a'", []),
    ("def f():\n    global HOME\n    HOME = 'a'", []),
    ("HOME = 'a'", []),
    ("class C:\n    HOME = 'a'", []),
    ("$ (\n    HOME = 'a'\n)", []),
    ("def f():\n    $HOME = 'a'", []),
    ("def f():\n    HOME = 'a'\n    $HOME = 'b'", []),
    ("def f():\n    $ PATH=a", [(2, "PATH")]),
    ("def f():\n    $ true && PATH=a", [(2, "PATH")]),
]


@pytest.mark.parametrize(("source", "expected"), WARNED, ids=[r[0] for r in WARNED])
def test_a_plain_local_of_a_shell_name_warns(
    source: str, expected: list[tuple[int, str]]
) -> None:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        compile_xoxo(SourceFile("<t>", source), interactive=False)
    assert [(w.lineno, str(w.message)) for w in caught] == [
        (
            line,
            f"`{name}` is a plain local here: commands do not see it\n"
            f"hint: `local -x {name} = …`",
        )
        for line, name in expected
    ]
    assert all(w.category is SyntaxWarning and w.filename == "<t>" for w in caught)


# What `f`'s exported `x` becomes where another scope reads it.
NESTED = [
    (
        "def g():\n        print(x)",
        "O.check(print(O.own('x', lambda: x) if __xoxo_n__ else x))",
    ),
    (
        "def g():\n        print($x)",
        "O.check(print(O.own_env('x', lambda: x) if __xoxo_n__ else x))",
    ),
    (
        "def g():\n        $ a $x",
        "O.check(O.run([O.cmd(['a', O.word(O.own_part(('env', 'x'), 'x', lambda: x) "
        "if __xoxo_n__ else ('var', 'x', x))])]))",
    ),
    ("def g():\n        nonlocal x\n        print(x)", "nonlocal x\nO.check(print(x))"),
]


@pytest.mark.parametrize(("body", "expected"), NESTED, ids=[r[0] for r in NESTED])
def test_a_read_of_an_exported_local_from_another_scope(
    body: str, expected: str
) -> None:
    source = f"def f():\n    local -x x = 1\n    {body}\n    print(x)\n"
    lowered = dump(SourceFile("<t>", source), "python").replace("__xoxo__", "O")
    function = ast.parse(lowered).body[0]
    assert isinstance(function, ast.FunctionDef)
    (exports,) = function.body
    assert isinstance(exports, ast.With)
    *_, nested, own = exports.body
    assert isinstance(nested, ast.FunctionDef)
    assert "\n".join(map(ast.unparse, nested.body)) == ast.unparse(ast.parse(expected))
    assert "own" not in ast.unparse(own)  # the function's own reads are Python's
    assert "O.export('x', lambda: x)" in lowered


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (
            '@ print([$(f=$f.bak; echo $f) for f in "ab"])',
            "O.inherit(__xoxo_outer__, f=lambda: f)",
        ),
        ("( x = 2 )", "O.inherit(x=lambda: x)"),
        ("( P=${P:-d} )", "('var_default', 'P', O.maybe(lambda: P), 'd')"),
    ],
)
def test_the_outside_values_of_a_subshells_names(source: str, expected: str) -> None:
    lowered = dump(SourceFile("<t>", source), "python").replace("__xoxo__", "O")
    assert expected in lowered


def test_a_read_of_a_bodys_local_from_another_scope() -> None:
    """A subshell has its own copy of it, which a sourced file may assign."""
    source = "( y = 1; ( print(y) ); print(y) )"
    lowered = dump(SourceFile("<t>", source), "python").replace("__xoxo__", "O")
    assert lowered.count("O.own('y', lambda: y) if __xoxo_n__ else y") == 1
    assert "O.inherit(y=lambda: y)" in lowered
