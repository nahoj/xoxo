"""``file_shadow``: a whole file as Python text for jedi, and its position maps."""

import ast
import itertools

import pytest

from tests.programs import ALL
from tests.xocases import all_cases
from xoxo.compiler import check
from xoxo.compiler.file_shadow import FileShadow, changed, file_shadow
from xoxo.compiler.prewrite import rewrite
from xoxo.syntax import SourceFile, parse
from xoxo.syntax.nodes import Text
from xoxo.syntax.source import Span

TYPES = "__xoxo_types__"
RESULT = f"{TYPES}.Result"
PREAMBLE = (
    "import pathlib as __xoxo_pathlib__\n"
    "import xoxo.runtime.at_session as __xoxo_at_session__\n"
    "import xoxo.runtime.ops as __xoxo_ops__\n"
    "import xoxo.runtime.types as __xoxo_types__\n"
    "__xoxo__: __xoxo_ops__.Ops\n"
    "__xoxo_at__: __xoxo_at_session__.AtSession\n"
)


def shadow(src: str, sequences: frozenset[str] = frozenset()) -> FileShadow:
    return file_shadow(parse(SourceFile("t", src)), src, lambda name: name in sequences)


def call(name: str, type_: str) -> str:
    return f"def {name}(*_: object) -> {type_}: ...\n"


def bare(name: str, type_: str) -> str:
    return f"{name}: {type_}\n"


# (source, body after the declarations, declarations)
ROWS = [
    (
        "import os\nls -l | wc -l\n",
        "import os\n__xh0__((__xh1__))\n",
        call("__xh0__", RESULT) + bare("__xh1__", RESULT),
    ),
    (
        "out = $(git status)",
        "out = __xh0__((__xh1__))",
        call("__xh0__", "str") + bare("__xh1__", RESULT),
    ),
    (
        "make && echo ok",
        "__xh0__((__xh1__), (__xh2__))",
        call("__xh0__", RESULT) + bare("__xh1__", RESULT) + bare("__xh2__", RESULT),
    ),
    (
        'make && @ notify("built")',
        '__xh0__((__xh1__), (notify("built")))',
        call("__xh0__", RESULT) + bare("__xh1__", RESULT),
    ),
    (
        "def f(name):\n    $ echo hello @(name)\n",
        "def f(name):\n    __xh0__((__xh1__((name))))\n",
        call("__xh0__", RESULT) + call("__xh1__", RESULT),
    ),
    (
        "ls |> len",
        "__xh0__((__xh1__ | __xoxo_vp__ | len))",
        call("__xh0__", RESULT) + bare("__xh1__", RESULT),
    ),
    ("x = $HOME", "x = __xh0__", bare("__xh0__", "str")),
    # `NAME=word` alone binds a `str` (decision 209)
    ("x=3", 'x = ""', ""),
    ("A=1 B=$A", 'A = ""; B = ""', ""),
    ("for p in q: $ x=", 'for p in q: x = ""', ""),
    ("x=@(a)", "x = __xh0__((a))", call("__xh0__", "str")),
    ("x=$(ls)", "x = __xh0__((__xh1__))", call("__xh0__", "str") + bare("__xh1__", RESULT)),
    (
        "a && x=1 y=2",
        '__xh0__((__xh1__), (x := "", y := ""))',
        call("__xh0__", RESULT) + bare("__xh1__", RESULT),
    ),
    (
        "a && export X=1 Y",
        '__xh0__((__xh1__), (X := "", Y))',
        call("__xh0__", RESULT) + bare("__xh1__", RESULT),
    ),
    ("$X = 'a'", "__xh0__ = 'a'", bare("__xh0__", "str")),
    # `export X = v` is `X = v`, so that the name is typed (T59)
    ("export x = 1; local -x y = 2", "x = 1; y = 2", ""),
    ("export A=1 B; local -x C", 'A = ""; B; C', ""),
    ("export x=$(ls)", "x = __xh0__((__xh1__))", call("__xh0__", "str") + bare("__xh1__", RESULT)),
    (
        'for f in g"*.md": print(f)',
        "for f in __xh0__: print(f)",
        bare("__xh0__", "list[str]"),
    ),
    (
        'for f in gp"*.md": print(f)',
        "for f in __xh0__: print(f)",
        bare("__xh0__", "list[__xoxo_pathlib__.Path]"),
    ),
    ('p = p"~/a"', 'p = __xoxo__.path("~/a")', ""),
    ("j = !(make)", "j = __xh0__", bare("__xh0__", f"{TYPES}.Job")),
    (
        "r = ![make]",
        "r = __xh0__((__xh1__))",
        call("__xh0__", RESULT) + bare("__xh1__", RESULT),
    ),
    (
        "r = $[make]",
        "r = __xh0__((__xh1__))",
        call("__xh0__", RESULT) + bare("__xh1__", RESULT),
    ),
    ("s = $?", "s = __xh0__", bare("__xh0__", RESULT)),
    ("if a: for b in c: print(b)", "if a:\n      for b in c: print(b)", ""),
    # the statements of a body are lines after the form's placeholder
    (
        "y = $(for i in r: $ echo @(i))\nz = 1",
        "y = __xh0__\nfor i in r: __xh1__((__xh2__((i))))\n0\nz = 1",
        bare("__xh0__", "str")
        + call("__xh1__", RESULT)
        + call("__xh2__", RESULT),
    ),
    (
        "def f():\n    $ ( x = 1\n      x.real )\n",
        "def f():\n    __xh0__\n    x = 1\n    __xh1__((__xh2__)) \n    0\n",
        bare("__xh0__", RESULT)
        + call("__xh1__", RESULT)
        + bare("__xh2__", RESULT),
    ),
    # no line can follow a header's colon: the body is left out
    ("if ![x = 1]: pass", "if __xh0__: pass", bare("__xh0__", RESULT)),
]  # fmt: skip


@pytest.mark.parametrize(("src", "body", "declarations"), ROWS)
def test_shadow(src: str, body: str, declarations: str) -> None:
    result = shadow(src)
    assert result.text == PREAMBLE + declarations + body
    assert result.source == src


def test_a_sequence_variable_is_a_list() -> None:
    result = shadow("x = $PATH\ny = $HOME", frozenset({"PATH"}))
    assert result.text.removeprefix(PREAMBLE).startswith(
        "__xh0__: list[str]\n__xh1__: str\n"
    )


def test_every_hole_is_declared_once() -> None:
    result = shadow("x = $(echo @($(date)))\n")
    assert result.text.removeprefix(PREAMBLE).splitlines()[:3] == [
        call("__xh0__", "str").strip(),
        call("__xh1__", RESULT).strip(),
        call("__xh2__", "str").strip(),
    ]


def test_without_nested_the_rewriting_is_the_lowering_s() -> None:
    region = parse(SourceFile("t", "echo @(a) $(b)")).body
    plain = rewrite(region, itertools.count())
    nested = rewrite(region, itertools.count(), nested=True)
    assert plain.text == "__xh0__"
    assert nested.text != plain.text
    assert list(plain.holes) == ["__xh0__"]
    assert len(nested.holes) > 1


# --- maps -------------------------------------------------------------------------

SRC = "def f(name):\n    $ echo hello @(name)\n"


def test_maps_of_a_python_name_inside_a_form() -> None:
    result = shadow(SRC)
    inside = SRC.index("@(name)") + 2
    mapped = result.to_shadow(inside)
    assert mapped is not None
    assert result.text[mapped : mapped + 4] == "name"
    assert result.to_source(mapped) == inside
    assert result.span_to_source(mapped, mapped + 4) == Span(inside, inside + 4)


@pytest.mark.parametrize(
    ("form", "region"),
    [("@(name)", "name"), ("@name", "name"), ("@name(1)", "name(1)")],
)
def test_the_short_forms_of_at_are_regions_as_well(form: str, region: str) -> None:
    """`@name` and `@name(args)` are shadowed as `@(name)` and `@(name(args))` (T36.1)."""
    src = f"def f(name):\n    $ echo hello {form}\n"
    result = shadow(src)
    assert result.text.endswith(f"def f(name):\n    __xh0__((__xh1__(({region}))))\n")
    inside = src.index("name", src.index("hello"))
    mapped = result.to_shadow(inside)
    assert mapped is not None
    assert result.text[mapped : mapped + 4] == "name"
    assert result.to_source(mapped) == inside


def test_maps_of_text_that_stands_for_a_form() -> None:
    result = shadow(SRC)
    assert result.to_shadow(SRC.index("echo")) is None
    assert result.to_source(0) is None  # the preamble
    assert result.to_source(result.text.index("__xh0__((")) is None
    assert result.span_to_source(0, 5) is None


def test_a_form_s_whole_text_is_its_statement() -> None:
    result = shadow(SRC)
    start = result.text.index("__xh0__((")
    end = result.text.index("\n", start)
    statement = SRC.index("$ echo")
    assert result.span_to_source(start, end) == Span(statement, len(SRC) - 1)


# --- splice -----------------------------------------------------------------------

# (old source, new source, the new body ends with, or None: only the maps are checked)
SPLICES = [
    ("a = 1\nb = a\n", "a = 1\nb = a.up\n", "a = 1\nb = a.up\n"),
    ("f(1)\n", "f(1, \n", "f(1, \n"),
    ("ls -l\n", "lss -l\n", "__xh0__((lss -l))\n"),
    ("x = $(ls)\n", "x = $(ls)\ny = x\n", "x = __xh0__((__xh1__))\ny = x\n"),
    ("x = 1\n", "x = 12\n", "x = 12\n"),
    ("x = @(a)\n", "x = @(a.\n", None),
    ("echo @(name)\n", "echo @(nam)\n", "__xh0__((__xh1__((nam))))\n"),
    ("echo @(name)\n", "echo @(name.up)\n", "__xh0__((__xh1__((name.up))))\n"),
]


@pytest.mark.parametrize(("old", "new", "body"), SPLICES)
def test_splice(old: str, new: str, body: str | None) -> None:
    spliced = shadow(old).splice(new)
    assert spliced.source == new
    if body is not None:
        assert spliced.body.endswith(body)


@pytest.mark.parametrize(
    ("old", "new"), [(old, new) for old, new, _ in SPLICES if old != new]
)
def test_splice_maps_round_trip(old: str, new: str) -> None:
    spliced = shadow(old).splice(new)
    assert spliced.text.startswith(PREAMBLE)
    for offset, char in enumerate(new):
        mapped = spliced.to_shadow(offset)
        if mapped is not None:
            assert spliced.text[mapped] == char
            assert spliced.to_source(mapped) == offset


def test_splice_of_the_same_text_is_the_shadow() -> None:
    result = shadow(SRC)
    assert result.splice(SRC).text == result.text


def test_a_splice_moves_the_map_after_it() -> None:
    old = "x = 1\ny = $(ls)\nz = w\n"
    new = "x = 123\ny = $(ls)\nz = w\n"
    spliced = shadow(old).splice(new)
    offset = new.index("w\n")
    mapped = spliced.to_shadow(offset)
    assert mapped is not None
    assert spliced.text[mapped] == "w"
    assert spliced.to_source(mapped) == offset
    start = spliced.text.index("__xh0__((")
    end = spliced.text.index("))\n", start) + 2
    form = new.index("$(ls)")
    assert spliced.span_to_source(start, end) == Span(form, form + 5)


CHANGES = [
    ("abc", "abc", (3, 3, 3)),
    ("abc", "abXc", (2, 2, 3)),
    ("abc", "ac", (1, 2, 1)),
    ("aaa", "aa", (2, 3, 2)),
    ("", "x", (0, 0, 1)),
    ("ab", "", (0, 2, 0)),
]


@pytest.mark.parametrize(("old", "new", "expected"), CHANGES)
def test_changed(old: str, new: str, expected: tuple[int, int, int]) -> None:
    assert changed(old, new) == expected


# --- properties -------------------------------------------------------------------

SOURCES = sorted({*ALL, *(case.text for case in all_cases())})


@pytest.mark.filterwarnings("ignore:.*is a plain local here:SyntaxWarning")  # a row
@pytest.mark.parametrize("src", SOURCES)
def test_shadow_is_python_and_round_trips(src: str) -> None:
    source = SourceFile("t", src)
    if check(source) is not None:
        pytest.skip("does not compile")
    module = parse(source)
    result = file_shadow(module, src)
    ast.parse(result.text)
    for piece in module.body.pieces:
        if isinstance(piece, Text):
            for offset in range(piece.span.start, piece.span.end):
                mapped = result.to_shadow(offset)
                assert mapped is not None, (src, offset)
                assert result.text[mapped] == src[offset]
                assert result.to_source(mapped) == offset
