"""``lsp.symbols``: the outline of a file shadow."""

import pytest

from xoxo.compiler.file_shadow import FileShadow, file_shadow
from xoxo.lsp.symbols import Symbol, symbols
from xoxo.syntax import SourceFile, parse


def shadow_of(src: str) -> FileShadow:
    return file_shadow(parse(SourceFile("t", src)), src)


def outline(found: list[Symbol]) -> list[object]:
    """Names, with the kind of a method or class and the children when there are
    some: `f`, `C(class)[x, m(method)]`."""
    out: list[object] = []
    for symbol in found:
        tag = symbol.kind if symbol.kind in ("method", "class") else ""
        text = f"{symbol.name}({tag})" if tag else symbol.name
        out.append((text, outline(list(symbol.children))) if symbol.children else text)
    return out


# (source, the outline: a name, or (name, children))
ROWS: list[tuple[str, list[object]]] = [
    (
        "def f(): pass\nclass C:\n    x = 1\n    def m(self): pass\ny = 2\n",
        ["f", ("C(class)", ["x", "m(method)"]), "y"],
    ),
    ("if a: def g(): pass\n", ["g"]),
    ("$X = 1\nls\n", []),
    ("x = 1\nx = 2\n", ["x"]),
    ("f = x => x\n", ["f"]),
    ("def f():\n    y = 1\n", ["f"]),
    ("def f():\n    def g(): pass\n    class K: pass\n", [("f", ["g", "K(class)"])]),
    ("@ a, b = 1, 2\n", ["a", "b"]),
    ("@ x: int = 1\nx += 1\n@ y: int\n", ["x", "y"]),
    ("for i in r:\n    z = i\nwhile a:\n    w = 1\n", ["z", "w"]),
    ("try:\n    a = 1\nexcept E:\n    b = 2\nfinally:\n    c = 3\n", ["a", "b", "c"]),
    ("with a:\n    q = 1\n", ["q"]),
    ("match v:\n    case 1:\n        m = 1\n", ["m"]),
    ("import os\nfrom a import b\n", []),
    ("out = $(git status)\nr = ![make]\n", ["out", "r"]),
    ("def f(name):\n    $ echo @(name)\nasync def g(): pass\n", ["f", "g"]),
    ("x = 1\nx.a = 2\nd['k'] = 3\n", ["x"]),
    ("def f(\n", []),
]


@pytest.mark.parametrize(("src", "expected"), ROWS, ids=[r[0] for r in ROWS])
def test_outline(src: str, expected: list[object]) -> None:
    assert outline(symbols(shadow_of(src))) == expected


def test_a_name_in_a_condition_is_at_its_column() -> None:
    src = "if a: def g(): pass\n"
    (symbol,) = symbols(shadow_of(src))
    assert src[symbol.name_span.start : symbol.name_span.end] == "g"
    assert symbol.name_span.start == 10


def test_a_decorated_function_starts_at_its_decorator() -> None:
    src = "x = 1\n@deco\ndef h(): pass\n"
    h = symbols(shadow_of(src))[1]
    assert h.name == "h"
    assert h.span.start == src.index("@")
    assert h.span.end == len(src) - 1


def test_a_function_spans_to_the_end_of_its_last_form() -> None:
    src = "def f():\n    $ make\n"
    (f,) = symbols(shadow_of(src))
    assert src[f.span.start : f.span.end] == "def f():\n    $ make"
    assert f.name_span.start == 4


def test_a_variable_spans_its_statement() -> None:
    src = "out = $(git status)\n"
    (out,) = symbols(shadow_of(src))
    assert src[out.span.start : out.span.end] == "out = $(git status)"
    assert src[out.name_span.start : out.name_span.end] == "out"


def test_the_names_are_those_of_the_source_after_non_ascii_text() -> None:
    src = "é = 'é'; f = 1\ndef é(): pass\n"
    found = symbols(shadow_of(src))
    assert [s.name for s in found] == ["é", "f"]
    assert [src[s.name_span.start : s.name_span.end] for s in found] == ["é", "f"]


def test_a_stale_shadow_moves_its_symbols_to_the_text() -> None:
    old = shadow_of("def f(): pass\ndef g(): pass\n")
    text = "def f(): pass\nde\ndef g(): pass\n"
    f, g = symbols(old, text)
    assert (f.name, f.name_span.start) == ("f", 4)
    assert (g.name, g.name_span.start) == ("g", 18 + 3)
    assert text[g.name_span.start : g.name_span.end] == "g"
    assert text[g.span.start : g.span.end].endswith(
        "def g(): pass"
    )  # the edit is inside


def test_a_symbol_whose_name_is_edited_is_dropped_and_its_children_stay() -> None:
    old = shadow_of("class C:\n    def m(self): pass\n    x = 1\n")
    found = symbols(old, "class Cc:\n    def m(self): pass\n    x = 1\n")
    assert outline(found) == ["m(method)", "x"]
    text = "class Cc:\n    def m(self): pass\n    x = 1\n"
    assert text[found[0].name_span.start : found[0].name_span.end] == "m"


def test_an_edit_inside_a_body_grows_the_symbol() -> None:
    old = shadow_of("def f():\n    pass\nx = 1\n")
    text = "def f():\n    pass(\nx = 1\n"
    f, x = symbols(old, text)
    assert text[f.span.start : f.span.end] == "def f():\n    pass("
    assert text[x.name_span.start : x.name_span.end] == "x"


def test_a_shadow_that_does_not_parse_as_python_has_no_symbols() -> None:
    src = "a.up(\n"
    shadow = shadow_of("x = 1\n").splice(src)
    assert symbols(shadow) == []
