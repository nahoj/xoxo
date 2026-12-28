"""The shadow of the expression before a `.`."""

import pytest

from tests.completion.contexts import CURSOR
from xoxo.completion.analyze import analyze
from xoxo.completion.contexts import Expr, Nothing, Py, Shadow

RESULT = "from xoxo.runtime.types import Result\n__xoxo_s0__: Result\n"
PATH = "from pathlib import Path\n__xoxo_s0__: Path\n"
AT = "from xoxo.runtime.at_session import AtSession\n__xoxo_s0__: AtSession\n"
# (text with the cursor, source of the shadow, free names, env)
ROWS: list[tuple[str, str, tuple[str, ...], tuple[tuple[str, str], ...]]] = [
    (f"@ f(x).{CURSOR}", "f(x).", ("f", "x"), ()),
    (f"export x = f(a).sp{CURSOR}", "f(a).sp", ("f", "a"), ()),
    (f"export x = $PATH.{CURSOR}", "__xoxo_s0__.", (), (("__xoxo_s0__", "PATH"),)),
    (
        f"local -x d = a |> f |> .sp{CURSOR}",
        "__xoxo_v0__ = a\n__xoxo_v1__ = f(__xoxo_v0__)\nit = __xoxo_v1__\nit.sp",
        ("a", "f"),
        (),
    ),
    (f'@ d["k"][0].up{CURSOR}', 'd["k"][0].up', ("d",), ()),
    (f'@ "a b".spl{CURSOR}', '"a b".spl', (), ()),
    (f"@ Path(p).parent.na{CURSOR}", "Path(p).parent.na", ("Path", "p"), ()),
    (
        f"@ $(ls).split()[0].st{CURSOR}",
        "__xoxo_s0__: str\n__xoxo_s0__.split()[0].st",
        (),
        (),
    ),
    (f'@ p"/tmp".parent.na{CURSOR}', PATH + "__xoxo_s0__.parent.na", (), ()),
    (f'@ f(pf"{{a}}/b", 1).par{CURSOR}', PATH + "f(__xoxo_s0__, 1).par", ("f",), ()),
    (f"@ ![ls].out.spl{CURSOR}", RESULT + "__xoxo_s0__.out.spl", (), ()),
    (f"@ $[ls].out.spl{CURSOR}", RESULT + "__xoxo_s0__.out.spl", (), ()),
    (f"@ !(ls).stdout.re{CURSOR}", "from xoxo.runtime.types import Job\n__xoxo_s0__: Job\n__xoxo_s0__.stdout.re", (), ()),
    (f"@ $HOME.spl{CURSOR}", "__xoxo_s0__.spl", (), (("__xoxo_s0__", "HOME"),)),
    (f"@ @.lastcmd.out.spl{CURSOR}", AT + "__xoxo_s0__.lastcmd.out.spl", (), ()),
    (f"x = @.env.get('a').{CURSOR}", AT + "__xoxo_s0__.env.get('a').", (), ()),
    (f"@.env['a'].{CURSOR}", AT + "__xoxo_s0__.env['a'].", (), ()),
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
    # the stages before the one at the cursor (T8.6)
    (f'@ json.loads(s) |> it["items"][0].{CURSOR}', '__xoxo_v0__ = json.loads(s)\nit = __xoxo_v0__\nit["items"][0].', ("json", "s"), ()),
    (f"@ x |> f |> .{CURSOR}", "__xoxo_v0__ = x\n__xoxo_v1__ = f(__xoxo_v0__)\nit = __xoxo_v1__\nit.", ("x", "f"), ()),
    (f"@ A |> f |> .m() |> it[0].{CURSOR}", "__xoxo_v0__ = A\n__xoxo_v1__ = f(__xoxo_v0__)\n__xoxo_v2__ = __xoxo_v1__.m()\nit = __xoxo_v2__\nit[0].", ("A", "f"), ()),
    (f"ls |> .splitlines() |> it[0].st{CURSOR}", "__xoxo_v0__: str\n__xoxo_v1__ = __xoxo_v0__.splitlines()\nit = __xoxo_v1__\nit[0].st", (), ()),
    (f"ls | grep x |> .a.b().{CURSOR}", "__xoxo_v0__: str\nit = __xoxo_v0__\nit.a.b().", (), ()),
    (f'y = d |> .get("k") |> .{CURSOR}', '__xoxo_v0__ = d\n__xoxo_v1__ = __xoxo_v0__.get("k")\nit = __xoxo_v1__\nit.', ("d",), ()),
    (f"if xs |> len |> .bit{CURSOR}", "__xoxo_v0__ = xs\n__xoxo_v1__ = len(__xoxo_v0__)\nit = __xoxo_v1__\nit.bit", ("xs", "len"), ()),
    (f"@ x |$ wc |> .{CURSOR}", "__xoxo_v0__ = x\n__xoxo_v1__: str\nit = __xoxo_v1__\nit.", ("x",), ()),
    (f"@ f <| x |> .a.{CURSOR}", "__xoxo_v0__ = f\n__xoxo_v1__ = __xoxo_v0__(x)\nit = __xoxo_v1__\nit.a.", ("f", "x"), ()),
    (f"@ x |> (lambda y: y)  |> .{CURSOR}", "__xoxo_v0__ = x\n__xoxo_v1__ = ((lambda y: y))(__xoxo_v0__)\nit = __xoxo_v1__\nit.", ("x",), ()),
    (f"@ x |> g(it[0]).{CURSOR}", "__xoxo_v0__ = x\nit = __xoxo_v0__\ng(it[0]).", ("x", "g"), ()),
    (f"@ x |> it[0] |> it.up{CURSOR}", "__xoxo_v0__ = x\nit = __xoxo_v0__\n__xoxo_v1__ = it[0]\nit = __xoxo_v1__\nit.up", ("x",), ()),
    (f"@ (x |> f |> .a.{CURSOR}", "__xoxo_v0__ = x\n__xoxo_v1__ = f(__xoxo_v0__)\nit = __xoxo_v1__\nit.a.", ("x", "f"), ()),
    (f"@ $(ls) |> .strip() |> .{CURSOR}", "__xoxo_s0__: str\n__xoxo_v0__ = __xoxo_s0__\n__xoxo_v1__ = __xoxo_v0__.strip()\nit = __xoxo_v1__\nit.", (), ()),
    (f"@ $HOME |> f |> .{CURSOR}", "__xoxo_v0__ = __xoxo_s0__\n__xoxo_v1__ = f(__xoxo_v0__)\nit = __xoxo_v1__\nit.", ("f",), (("__xoxo_s0__", "HOME"),)),
    # arrow lambdas: a stage one that reads its parameter, at the cursor
    (f"@ x |> y => g(y).{CURSOR}", "__xoxo_v0__ = x\ny = __xoxo_v0__\ng(y).", ("x", "g"), ()),
    (f"@ x |> x => x.a.{CURSOR}", "__xoxo_v0__ = x\nx = __xoxo_v0__\nx.a.", ("x",), ()),
    (f"ls |> => _[0].{CURSOR}", "__xoxo_v0__: str\n_ = __xoxo_v0__\n_[0].", (), ()),
    (f"ls |> (x => x[0].{CURSOR}", "__xoxo_v0__: str\nx = __xoxo_v0__\nx[0].", (), ()),
    (f"ls |> .splitlines() |> x => x[0].st{CURSOR}", "__xoxo_v0__: str\n__xoxo_v1__ = __xoxo_v0__.splitlines()\nx = __xoxo_v1__\nx[0].st", (), ()),
    (f"@ a |> x => x.b() |> y => y.c().{CURSOR}", "__xoxo_v0__ = a\n__xoxo_v1__ = (lambda x: x.b())(__xoxo_v0__)\ny = __xoxo_v1__\ny.c().", ("a",), ()),
    (f"for p in ps: p |> x => x.a.{CURSOR}", "for p in ps:\n    __xoxo_v0__ = p\n    x = __xoxo_v0__\n    x.a.", ("ps",), ()),
    # … and before the cursor: a function applied to the value
    (f"@ $(ls) |> x => x.split() |> .{CURSOR}", "__xoxo_s0__: str\n__xoxo_v0__ = __xoxo_s0__\n__xoxo_v1__ = (lambda x: x.split())(__xoxo_v0__)\nit = __xoxo_v1__\nit.", (), ()),
    (f"@ a |> => _ + b |> .{CURSOR}", "__xoxo_v0__ = a\n__xoxo_v1__ = (lambda _=None: _ + b)(__xoxo_v0__)\nit = __xoxo_v1__\nit.", ("a", "b"), ()),
    (f"@ a |> (x, y=c) => x > y |> .{CURSOR}", "__xoxo_v0__ = a\n__xoxo_v1__ = (lambda x, y=c: x > y)(__xoxo_v0__)\nit = __xoxo_v1__\nit.", ("a", "c"), ()),
    (f"for p in xs |> x => x.y(): p.{CURSOR}", "__xoxo_v0__ = xs\n__xoxo_v1__ = (lambda x: x.y())(__xoxo_v0__)\nfor p in __xoxo_v1__:\n    p.", ("xs",), ()),
    # elsewhere, a `lambda`
    (f"@ (=> _)(a).{CURSOR}", "(lambda _=None: _)(a).", ("a",), ()),
    (f"@ (() => a)().{CURSOR}", "(lambda : a)().", ("a",), ()),
    # the headers of the line before the statement (M9)
    (f"for p in ps: p.na{CURSOR}", "for p in ps:\n    p.na", ("ps",), ()),
    (f"with open(f) as fh: for line in fh: print(line.st{CURSOR}", "with open(f) as fh:\n    for line in fh:\n        line.st", ("open", "f"), ()),
    (f"try: x()\nexcept OSError as e: e.er{CURSOR}", "try: pass\nexcept OSError as e:\n    e.er", ("OSError",), ()),
    (f"def f(x: str): x.up{CURSOR}", "def f(x: str):\n    x.up", ("str",), ()),
    (f"for i, s in enumerate(xs): if s: s.up{CURSOR}", "for i, s in enumerate(xs):\n    if s:\n        s.up", ("enumerate", "xs"), ()),
    (f"for f in $(ls) |> .split(): f.up{CURSOR}", "__xoxo_s0__: str\n__xoxo_v0__ = __xoxo_s0__\n__xoxo_v1__ = __xoxo_v0__.split()\nfor f in __xoxo_v1__:\n    f.up", (), ()),
    (f"else: for x in y: x.a{CURSOR}", "if True: pass\nelse:\n    for x in y:\n        x.a", ("y",), ()),
    (f"for p in ps: f(p).na{CURSOR}", "for p in ps:\n    f(p).na", ("f", "ps"), ()),
    (f"for p in ps: x = 1; p.na{CURSOR}", "for p in ps:\n    p.na", ("ps",), ()),
    (f"x(); for p in ps: p.na{CURSOR}", "for p in ps:\n    p.na", ("ps",), ()),  # T43
    (f"if a: x(); for p in ps: p.na{CURSOR}", "if a:\n    for p in ps:\n        p.na", ("a", "ps"), ()),
    (f"for p in ps: p |> f |> .a{CURSOR}", "for p in ps:\n    __xoxo_v0__ = p\n    __xoxo_v1__ = f(__xoxo_v0__)\n    it = __xoxo_v1__\n    it.a", ("ps", "f"), ()),
    (f"for p in $PATH: p.up{CURSOR}", "for p in __xoxo_s0__:\n    p.up", (), (("__xoxo_s0__", "PATH"),)),
    # a clause after a statement goes at its header's level after a `pass` body, and
    # the headers it closes are dropped (T12.4)
    (f"if a: x() else: f(p).na{CURSOR}", "if a:\n    pass\nelse:\n    f(p).na", ("f", "p", "a"), ()),
    (f"for p in ps: g(p) else: f(p).na{CURSOR}", "for p in ps:\n    pass\nelse:\n    f(p).na", ("f", "ps"), ()),
    (f"if a: for p in ps: g(p) else: f(p).na{CURSOR}", "if a:\n    for p in ps:\n        pass\n    else:\n        f(p).na", ("f", "a", "ps"), ()),
    (f"try: x() except E: y() else: f(1).na{CURSOR}", "try:\n    pass\nexcept E:\n    pass\nelse:\n    f(1).na", ("f", "E"), ()),
    (f"if a: x() elif b: f(b).na{CURSOR}", "if a:\n    pass\nelif b:\n    f(b).na", ("f", "b", "a"), ()),
    # a clause no header of the line takes gives no headers
    (f"for p in ps: g(p) elif q: f(p).na{CURSOR}", "f(p).na", ("f", "p"), ()),
    # a header that is not Python gives no headers (the shadow of M8)
    (f"if $ test -d x: f(x).{CURSOR}", "f(x).", ("f", "x"), ()),
    (f"for p in @(xs): f(p).{CURSOR}", "f(p).", ("f", "p"), ()),
    # P8: closers that the editor inserted after the cursor change nothing
    (f"ls @(f(x).na{CURSOR}", "f(x).na", ("f", "x"), ()),
    (f"ls @(f(x).na{CURSOR})", "f(x).na", ("f", "x"), ()),
]  # fmt: skip
ROWS = [row for row in ROWS if row[1] is not None]

NO_SHADOW = [
    f"@ |> .{CURSOR}",  # no first operand
    f"@ x <| .{CURSOR}",  # `<|` does not bind `it`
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


HEADER_NAMES = [
    ("for p in ps: p.na", {"p"}),
    ("if any(p.ok for p in ps): p.na", set()),
    ("for x in map(lambda q: q, z): q.re", {"x"}),
    ("if any((y := p) for p in ps): y.", {"y"}),
    ("with open(f) as fh, g() as gh: fh.re", {"fh", "gh"}),
]


@pytest.mark.parametrize(("text", "names"), HEADER_NAMES)
def test_the_names_a_header_binds(text: str, names: set[str]) -> None:
    from xoxo.completion.shadow import header_names
    from xoxo.syntax import SourceFile, scan

    tokens = scan(SourceFile("<t>", text)).tokens
    assert header_names(text, tokens) == frozenset(names)
