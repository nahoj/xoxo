"""``rewrite``: a P region as Python text, with its placeholders and position map."""

import itertools

import pytest

from xoxo.compiler.prewrite import Rewritten, rewrite
from xoxo.syntax import SourceFile, parse
from xoxo.syntax.nodes import EnvRef, Hole, PRegion, Text
from xoxo.syntax.sexpr import sexpr
from xoxo.syntax.source import Span


def rewritten(text: str) -> Rewritten:
    return rewrite(parse(SourceFile("t", text)).body, itertools.count())


def holes(result: Rewritten) -> dict[str, str]:
    return {name: sexpr(hole) for name, hole in result.holes.items()}


# (source, rewritten text, holes by placeholder)
ROWS = [
    ("x = 5", "x = 5", {}),
    ("x = $HOME", "x = __xh0__", {"__xh0__": "$HOME"}),
    ("@ print($?)", "print(__xh0__)", {"__xh0__": "$?"}),
    ("@ x = 1", "x = 1", {}),
    ("@ print($A, $B)", "print(__xh0__, __xh1__)", {"__xh0__": "$A", "__xh1__": "$B"}),
    ("$X += 'a'", "__xh0__ += 'a'", {"__xh0__": "$X"}),
    ("@@\nx = 1", "\nx = 1", {}),
    # a hole glued to a keyword gets a blank
    ("@ print($(echo a)if 1 else 2)", "print(__xh0__ if 1 else 2)", {"__xh0__": "(capture (ulist:capture (pipe (cmd echo a))))"}),
    ('@ print(g"*.md"or [])', "print(__xh0__ or [])", {"__xh0__": "(GlobString word=*.md paths=False)"}),
    # a U statement in a block is a hole like any other
    (
        "for f in xs:\n    $ wc -l f\n    @ y = 1",
        "for f in xs:\n    __xh0__\n    y = 1",
        {"__xh0__": "(ulist (pipe (cmd wc -l f)))"},
    ),
    ("for f in xs: $ echo a", "for f in xs: __xh0__", {"__xh0__": "(ulist (pipe (cmd echo a)))"}),
    # a hole that spans a continuation line is one name
    ("x = 1\nls \\\n  -l\ny = 2", "x = 1\n__xh0__\ny = 2", {"__xh0__": "(ulist (pipe (cmd ls -l)))"}),
]  # fmt: skip


# Value pipes (T6.5): sentinel names, `it` before a `.name`, a guard for a grouping `(`
PIPE_ROWS = [
    ("@ ls |> .splitlines() |> len",
     "ls | __xoxo_vp__ | __xoxo_it__.splitlines() | __xoxo_vp__ | len", {}),
    ("@ rows |> json.dumps |$ jq .",
     "rows | __xoxo_vp__ | json.dumps | __xoxo_up__ | __xh0__", {"__xh0__": "(rhs (pipe (cmd jq .)))"}),
    ("@ f <| g(x)", "f | __xoxo_lp__ | g(x)", {}),
    ("@ (x |> f) | y", "__xoxo_paren__(x | __xoxo_vp__ | f) | y", {}),
    ("@ f(x |> g) | y", "f(x | __xoxo_vp__ | g) | y", {}),
    ("@ x |>\n    len", "x | __xoxo_vp__ |len", {}),
    ("@ x |> .5 * it", "x | __xoxo_vp__ | .5 * it", {}),
    ("@ x |> . a", "x | __xoxo_vp__ | . a", {}),
    ("@ x |> ._p", "x | __xoxo_vp__ | __xoxo_it__._p", {}),
    ("@ x |> f.g", "x | __xoxo_vp__ | f.g", {}),
    ("@ x <| .a", "x | __xoxo_lp__ | .a", {}),
    ('@ s = "a |> b"', 's = "a |> b"', {}),
    ("x = $(git log) |> len", "x = __xh0__ | __xoxo_vp__ | len", {"__xh0__": "(capture (ulist:capture (pipe (cmd git log))))"}),
]  # fmt: skip


# Arrow lambdas
ARROW_ROWS = [
    ("@ f = x => x", "f = lambda x :  x", {}),
    ("@ f = (x, y=1) => x", "f = lambda x, y=1:  x", {}),
    ("@ f = () => 1", "f = lambda :  1", {}),
    ("@ f = => _", "f = lambda _=None:  _", {}),
    ("@ return(x) => x", "return lambda x:  x", {}),
    ("@ x if c else=> 1", "x if c else lambda _=None:  1", {}),
    ("@ a |> x => x", "a | __xoxo_vp__ | (lambda x :  x)", {}),
    ("@ (x=a |> f) => x", "lambda x=a | __xoxo_vp__ | f:  x", {}),
    ("@ f = (x,\n y) => x", "f = (lambda x,\n y:  x)", {}),
    ("@ f = x => $HOME", "f = lambda x :  __xh0__", {"__xh0__": "$HOME"}),
]  # fmt: skip


# `@.` (T16.1): the `@` becomes the name of the session object, the rest is copied
SESSION_ROWS = [
    ("@.env['X'] = 'c-t'", "__xoxo_at__.env['X'] = 'c-t'", {}),
    ("x = @.env.get('HOME')", "x = __xoxo_at__.env.get('HOME')", {}),
    ("@ f(@.lastcmd, $X)", "f(__xoxo_at__.lastcmd, __xh0__)", {"__xh0__": "$X"}),
    ("@@.imp.functools.cache\ndef f(): pass", "@__xoxo_at__.imp.functools.cache\ndef f(): pass", {}),
    ("@ a @.5", "a @.5", {}),
    ("@ x |> @.imp.json.loads", "x | __xoxo_vp__ | __xoxo_at__.imp.json.loads", {}),
]  # fmt: skip


@pytest.mark.parametrize(
    ("text", "expected", "expected_holes"),
    [*ROWS, *PIPE_ROWS, *ARROW_ROWS, *SESSION_ROWS],
)
def test_rewrite(text: str, expected: str, expected_holes: dict[str, str]) -> None:
    result = rewritten(text)
    assert (result.text, holes(result)) == (expected, expected_holes)


def test_the_map_leads_back_to_the_source() -> None:
    result = rewritten("@ x = $HOME + 1")
    assert result.text == "x = __xh0__ + 1"
    # `x` is at 0 (source 2), the placeholder stands for `$HOME` (source 6-11), and the
    # text after it goes on at source 11.
    assert result.posmap.to_source(0) == 2
    assert result.posmap.to_source(4) == 6
    assert result.posmap.to_source(11, end=True) == 11
    assert result.posmap.to_source(12) == 12


def test_a_dropped_sigil_in_a_block_keeps_the_indent() -> None:
    result = rewritten("if x:\n    @ y = 1")
    assert result.text == "if x:\n    y = 1"
    assert result.posmap.to_source(10) == 12  # the `y`


def test_the_counter_is_shared_between_regions() -> None:
    names = itertools.count()
    first = rewrite(parse(SourceFile("t", "x = $A")).body, names)
    second = rewrite(parse(SourceFile("t", "y = $B")).body, names)
    assert (list(first.holes), list(second.holes)) == (["__xh0__"], ["__xh1__"])


def test_an_expr_region_is_wrapped_in_parentheses() -> None:
    src = "@(\n  x +\n  1)"
    region = PRegion(Span(2, 12), (Text(Span(2, 12), src[2:12]),), "expr")
    result = rewrite(region, itertools.count())
    assert result.text == "(\n  x +\n  1)"
    # the added parentheses stand for nothing in the source
    assert result.posmap.to_source(0) == 2
    assert result.posmap.to_source(1) == 2
    assert result.posmap.to_source(len(result.text), end=True) == 12


def test_an_expr_region_with_a_hole() -> None:
    hole = Hole(Span(7, 12), EnvRef(Span(7, 12), "HOME"))
    region = PRegion(Span(7, 12), (hole,), "expr")
    result = rewrite(region, itertools.count())
    assert (result.text, list(result.holes)) == ("(__xh0__)", ["__xh0__"])


def test_the_map_leads_back_to_the_source_through_pipes() -> None:
    result = rewritten("@ x |> .a")
    assert result.text == "x | __xoxo_vp__ | __xoxo_it__.a"
    assert result.posmap.to_source(0) == 2  # `x`
    assert result.posmap.to_source(4) == 4  # the sentinel stands for `|>`
    assert result.posmap.to_source(result.text.index("__xoxo_it__")) == 7  # the dot
    assert result.posmap.to_source(len(result.text) - 1) == 8  # `a`


def test_the_map_leads_back_to_the_source_through_the_session_name() -> None:
    result = rewritten("@.env['X'] = 1")
    assert result.text == "__xoxo_at__.env['X'] = 1"
    assert result.posmap.to_source(0) == 0  # the name stands for the `@`
    assert result.posmap.to_source(len("__xoxo_at__")) == 1  # the dot
    assert result.posmap.to_source(len("__xoxo_at__.env")) == len("@.env")
