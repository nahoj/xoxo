"""The bounds of arrow lambdas."""

import pytest

from xoxo.syntax.arrows import Arrow, arrows
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import Token

_NAME = "`=>` needs a name or a parenthesized list of parameters before it"
_ANNOTATED = "a lambda's parameters have no annotations"
_EMPTY = "`=>` needs an expression after it"
_DEBUG = "`=>` in a `{…=}` field: not implemented yet"


def render(text: str) -> str:
    """One `[stage] parameters => body` per arrow, separated by ` ; `; the parameters
    and the body as their source text, a stage as its pipe; or the message."""
    tokens = scan(SourceFile("t", text)).tokens

    def source(part: list[Token]) -> str:
        return text[part[0].start : part[-1].end] if part else ""

    def one(arrow: Arrow) -> str:
        if arrow.diagnostic is not None:
            assert arrow.diagnostic.span.start == tokens[arrow.index].start
            return arrow.diagnostic.message
        stage = "" if arrow.pipe is None else source([tokens[arrow.pipe]]) + " "
        params = source([tokens[i] for i in arrow.params])
        body = source(tokens[arrow.index + 1 : arrow.end])
        return f"{stage}{params} => {body}"

    return " ; ".join(one(a) for a in arrows(text, tokens))


ROWS = [
    ("ls -l", ""),
    ("x => 1", ""),  # a command
    # parameters
    ("f = x => x + 1", "x => x + 1"),
    ("f = (x, y=1, *rest) => x", "(x, y=1, *rest) => x"),
    ("f = () => 1", "() => 1"),
    ("f = (x=lambda: 0, y={1: 2}) => x", "(x=lambda: 0, y={1: 2}) => x"),
    ("f = (x,\n y) => x", "(x,\n y) => x"),
    ("f = (x\n=> x)", "x => x"),
    ("f = match => 1", "match => 1"),
    ("f = _ => 1", "_ => 1"),
    ("@ (x) => 1", "(x) => 1"),
    ("@ return(x) => 1", "(x) => 1"),
    ("@ x => 1", "x => 1"),
    ("f(x => 1)", "x => 1"),
    ("echo @(x => 1)", "x => 1"),
    ('x = f"{y => y}{z => z}"', "y => y ; z => z"),
    # implicit
    ("f = => _", " => _"),
    ("map(=> _ + 1, xs)", " => _ + 1"),
    ("f(a, => _)", " => _"),
    ("@ => _", " => _"),
    ("f = () => => _", "() => => _ ;  => _"),
    # stages
    ("@ a |> x => x", "|> x => x"),
    ("@ a |> => _", "|>  => _"),
    ("@ f <| x => x", "<| x => x"),
    ("@ (a |>\n # c\n x => x)", "|> x => x"),
    ("ls |> (x, y) => x", "|> (x, y) => x"),
    ("@ a |> (x => x |> g)", "x => x |> g"),
    ("f = x => x |> g", "x => x |> g"),
    # where a body ends
    ("@ a |> x => x |> f", "|> x => x"),
    ("@ a |> x => x <| f", "|> x => x"),
    ("ls |> x => x.upper() |$ wc -l", "|> x => x.upper()"),
    ("f = x => x |$ wc -l", "x => x |$ wc -l"),
    ("f = x => x |$ grep $(y) | wc; g()", "x => x |$ grep $(y) | wc"),
    ("f = x => x |$ cat |> len", "x => x |$ cat |> len"),
    ("@ (x => x)", "x => x"),
    ("@ [x => x]", "x => x"),
    ("x = $(echo @(y => y))", "y => y"),
    ("f(x => x, 1)", "x => x"),
    ("f(k=x => x)", "x => x"),
    ("f = x => x = 1", "x => x"),
    ("d = {a => 1: 2}", "a => 1"),
    ("if xs |> x => x: pass", "|> x => x"),
    ("f = x => lambda y: y", "x => lambda y: y"),
    ("@ [x => x for y in z]", "x => x"),
    ("@ [x => x async for y in z]", "x => x"),
    ("with x => x as y: pass", "x => x"),
    ("yield x => x from z", "x => x"),
    ("3 if xs |> x => x else 4", "|> x => x"),
    ("@ a |> x => x if x else []", "|> x => x if x else []"),
    ("x => 1\nf = x => x\ny", "x => x"),
    ("f = x => x; y", "x => x"),
    ("@ x => x && ls", "x => x"),
    ("@ x => x & ", "x => x"),
    # what a body holds
    ("f = x => (x, 1)[0]", "x => (x, 1)[0]"),
    ("f = x => $(echo $x, |$ a)", "x => $(echo $x, |$ a)"),
    ("f = x => !(a) and ![b] and $[c] and ${ d; }", "x => !(a) and ![b] and $[c] and ${ d; }"),
    ('f = x => g"*.py" + [p"a", $x, $?, @.env]', 'x => g"*.py" + [p"a", $x, $?, @.env]'),
    ('x = f"{xs |> x => x[0]}"', "|> x => x[0]"),
    ('x = f"{y => y!r:>3}"', "y => y"),
    ('f = x => f"{$A}b" + x', 'x => f"{$A}b" + x'),
    ('f = x => pf"{x}/{x}" / x', 'x => pf"{x}/{x}" / x'),
    # nested, and chains
    ("@ x => y => x + y", "x => y => x + y ; y => x + y"),
    ("@ a |> x => y => x |> g", "|> x => y => x ; y => x"),
    ("@ a |> x => y => |> f", "|> x => y => ; " + _EMPTY),
    ("@ a |> x => (x |> y => y) and w => w |> g",
     "|> x => (x |> y => y) and w => w ; |> y => y ; w => w"),
    ("@ a |> x => x |> y => y |> => _", "|> x => x ; |> y => y ; |>  => _"),
    # comments after a body
    ("f = x => x  # c", "x => x"),
    ("f = (x => x  # c\n)", "x => x"),
    # unfinished texts
    ("f = (x => x", "x => x"),
    ("f(x => [x,", "x => [x,"),
    ("ls |> x => x.", "|> x => x."),
    ('x = f"{y => y', "y => y"),
    ("f = x =>", _EMPTY),
    # errors
    ("a |> x => |> f", _EMPTY),
    ("f = x =>\n1", _EMPTY),
    ("f(x =>, 1)", _EMPTY),
    ('x = f"{(x => x)(1)=}"', _DEBUG),
    ('x = f"{x => x = !r}"', _DEBUG),
    ('x = f"{(x => x)(1)!r}{a=}"', "x => x"),
    ("@ f(x) => 1", _NAME),
    ("@ a.x => 1", _NAME),
    ("@ 1 => 1", _NAME),
    ("@ None => 1", _NAME),
    ("@ $x => 1", _NAME),
    ("@ a[0] => 1", _NAME),
    ("@ ... => 1", _NAME),
    ("f = (x: int) => x", _ANNOTATED),
    ("f = (a, x: int = 1) => x", _ANNOTATED),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), ROWS)
def test_arrows(text: str, expected: str) -> None:
    assert render(text) == expected


def test_every_prefix_is_read() -> None:
    text = '@ a |> (x, y=f"{z => z}") => $(echo |$ b) |> => _ if _ else (\n'
    for end in range(len(text) + 1):
        arrows(text[:end], scan(SourceFile("t", text[:end])).tokens)
