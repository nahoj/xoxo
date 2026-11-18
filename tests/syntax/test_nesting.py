"""The nesting plan (T9.4, A§8.1, decisions 91-93), as the skeleton it gives Python."""

import itertools

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.cases import ALL
from tests.syntax.test_rule1 import FRAGMENTS
from xoxo.syntax.nesting import NestPlan, plan
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import Tok

ARROW = "→"


def planned(text: str) -> tuple[NestPlan, str]:
    """The plan of ``text`` and its skeleton: each shift as an arrow per depth at its
    line start, each nest point as a newline, arrows and the line's indentation."""
    tokens = [t for t in scan(SourceFile("t", text)).tokens if t.kind is not Tok.CONT]
    result = plan(text, tokens)
    inserts: dict[int, str] = {}
    cuts: dict[int, int] = {}
    for index, depth in result.shifts.items():
        inserts[tokens[index].start] = ARROW * depth
    for index, (depth, indent) in result.nests.items():
        colon = tokens[index]
        following = tokens[index + 1]
        inserts[colon.end] = "\n" + ARROW * depth + indent
        cuts[colon.end] = following.start
    out: list[str] = []
    pos = 0
    for at in sorted(inserts):
        out.append(text[pos:at])
        out.append(inserts[at])
        pos = cuts.get(at, at)
    out.append(text[pos:])
    return result, "".join(out)


def skeleton(text: str) -> str:
    return planned(text)[1]


# (text, skeleton)
ROWS = [
    ("x = 1\nif a: x()\nelse: y()", "x = 1\nif a: x()\nelse: y()"),
    ("if a: if b: x()\nelse: y()", "if a:\n→if b: x()\n→else: y()"),
    ("if a: @ if b: x()", "if a:\n→@ if b: x()"),
    (
        "if a: if b: x()\nelse: y()\nelse: z()",
        "if a:\n→if b: x()\n→else: y()\nelse: z()",
    ),
    (
        "if a: with lock: n += 1\nelse: n -= 1",
        "if a:\n→with lock: n += 1\nelse: n -= 1",
    ),
    (
        "if a: if b: x()\nelif c: y()\nelse: z()",
        "if a:\n→if b: x()\n→elif c: y()\n→else: z()",
    ),
    (
        "if a: for x in y: f(x)\nelif c: g()",
        "if a:\n→for x in y: f(x)\nelif c: g()",
    ),
    (
        "try: if a: x()\nexcept E: y()",
        "try:\n→if a: x()\nexcept E: y()",
    ),
    (
        "if a: try: x()\nexcept E: y()\nfinally: z()",
        "if a:\n→try: x()\n→except E: y()\n→finally: z()",
    ),
    (
        "with open(p) as fh: for line in fh:\n    n += 1\n    print(n)\ndone()",
        "with open(p) as fh:\n→for line in fh:\n→    n += 1\n→    print(n)\ndone()",
    ),
    (
        "with f() as g: for x in g: h(x)\nelse: z()",
        "with f() as g:\n→for x in g: h(x)\n→else: z()",
    ),
    (
        "for x in xs: if x: break\nelse: z()",
        "for x in xs:\n→if x: break\n→else: z()",
    ),
    (
        "for x in xs: match x:\n    case 1: f()\n    case _: g()",
        "for x in xs:\n→match x:\n→    case 1: f()\n→    case _: g()",
    ),
    (
        "if a: x()\nelse: for f in fs: g(f)",
        "if a: x()\nelse:\n→for f in fs: g(f)",
    ),
    (
        "def f():\n    if a: if b: f(x)\n    else: g()",
        "def f():\n    if a:\n→    if b: f(x)\n→    else: g()",
    ),
    (
        "def f():\n    if a: for x in y: f(x)\n    elif b: g()",
        "def f():\n    if a:\n→    for x in y: f(x)\n    elif b: g()",
    ),
    (
        "if a: for x in y:\n    f(x)\n    g(x)\nh()",
        "if a:\n→for x in y:\n→    f(x)\n→    g(x)\nh()",
    ),
    (
        "if a: if b: x()\n\n# c\n\nelse: y()",
        "if a:\n→if b: x()\n\n# c\n\n→else: y()",
    ),
    ("with a: b()\nelse: c()", "with a: b()\nelse: c()"),
    (
        "for f in fs: if f: $ rm @(f)",
        "for f in fs:\n→if f: $ rm @(f)",
    ),
    (
        "if a: \\\n  if b: x()",
        "if a:\n→if b: x()",
    ),
    (
        "\tif a: if b: x()\n\telse: y()",
        "\tif a:\n→\tif b: x()\n→\telse: y()",
    ),
    (
        "if a: x()\nelse: y()\nif b: z()",
        "if a: x()\nelse: y()\nif b: z()",
    ),
    (
        "if a: if b: x()  # note\nelse: y()",
        "if a:\n→if b: x()  # note\n→else: y()",
    ),
    (
        "  if a: for b in c: d()",
        "  if a:\n→  for b in c: d()",
    ),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), ROWS)
def test_the_skeleton(text: str, expected: str) -> None:
    result, shown = planned(text)
    assert shown == expected
    assert not result.diagnostics


def test_the_indentation_text_of_a_nest_point_is_its_lines() -> None:
    result, _ = planned("  if a: for b in c: d()")
    assert [indent for _, indent in result.nests.values()] == ["  "]


# decision 93 (interim): text, the text under the span, the line named
AMBIGUOUS = [
    ("if a: for x in y:\n    f(x)\nelse: z()", "else", 1),
    ("if a: for f in fs: g(f)\nelse: y()", "else", 1),
    ("if a: while c: g()\nelse: y()", "else", 1),
    ("x = 1\nif a: try: x()\nexcept E: y()\nelse: z()", "else", 2),
    ("def f():\n    if a: for x in y: f(x)\n    else: g()", "else", 2),
    ("if a: if b: for x in y: f(x)\nelse: g()", "else", 1),
]


@pytest.mark.parametrize(("text", "covered", "line"), AMBIGUOUS)
def test_an_ambiguous_else_is_an_error(text: str, covered: str, line: int) -> None:
    result, _ = planned(text)
    (diagnostic,) = result.diagnostics
    assert text[diagnostic.span.start : diagnostic.span.end] == covered
    assert f"line {line}," in diagnostic.message
    assert diagnostic.message.startswith("this `else` would belong to the ")
    assert diagnostic.hint


def test_the_error_names_the_loop_and_the_if() -> None:
    result, _ = planned("if a: for x in y: f(x)\nelse: z()")
    assert result.diagnostics[0].message == (
        "this `else` would belong to the `for` loop of line 1, not to the `if`"
    )


def test_a_try_is_named_as_a_statement() -> None:
    result, _ = planned("if a: try: x()\nexcept E: y()\nelse: z()")
    assert "`try` statement" in result.diagnostics[0].message


# the hint names the inner header and the outer one (T10.0c)
HINTS = [
    ("if a: for x in y: f(x)\nelse: z()", "the `for` loop", "`if`"),
    ("if a: while c: g()\nelse: y()", "the `while` loop", "`if`"),
    ("for i in r: try: x()\nexcept E: y()\nelse: z()", "the `try`", "`for`"),
    ("if a: try: x()\nexcept E: y()\nelse: z()", "the `try`", "`if`"),
]


@pytest.mark.parametrize(("text", "inner", "outer"), HINTS)
def test_the_hint_names_both_headers(text: str, inner: str, outer: str) -> None:
    hint = planned(text)[0].diagnostics[0].hint
    assert hint == (
        f"write {inner} on its own line for its `else`, "
        f"or the body of the {outer} on the next lines"
    )


# Not ambiguous: no outer header takes the `else`, or the `else` has its own place.
NOT_AMBIGUOUS = [
    "for x in xs: if x: break\nelse: z()",
    "with f() as g: for x in g: h(x)\nelse: z()",
    "for x in xs: f(x)\nelse: z()",
    "if a: x()\nelse: y()",
    "try: x()\nexcept E: y()\nelse: z()",
]


@pytest.mark.parametrize("text", NOT_AMBIGUOUS)
def test_what_is_not_an_ambiguous_else(text: str) -> None:
    assert not planned(text)[0].diagnostics


def test_a_while_with_a_nested_loop_is_ambiguous_for_the_outer_while() -> None:
    # `while c: for …` then `else`: the for takes it, and the while could too.
    result, _ = planned("while c: for x in y: f(x)\nelse: g()")
    assert len(result.diagnostics) == 1


def test_forms_with_newlines_are_one_line() -> None:
    text = "if a: for f in $(ls\n  b): g(f)\nelse: z()"
    # no NEWLINE token inside `$(…)`: the line is whole (and `else` is ambiguous)
    assert len(planned(text)[0].diagnostics) == 1


def test_a_group_with_newlines_is_one_line() -> None:
    assert skeleton("if a: if b: (cd x\n  ls)\nelse: y()") == (
        "if a:\n→if b: (cd x\n  ls)\n→else: y()"
    )


def test_a_tab_indented_block_keeps_its_text() -> None:
    assert skeleton("if a: for b in c:\n\tf(b)\n\tg(b)\nh()") == (
        "if a:\n→for b in c:\n→\tf(b)\n→\tg(b)\nh()"
    )


# --- no nest point, no plan ------------------------------------------------------------


def no_nest_point(text: str) -> bool:
    tokens = scan(SourceFile("t", text)).tokens
    kinds = [t.kind for t in tokens]
    return not any(
        a is Tok.HEADER_COLON and b in (Tok.STMT_P, Tok.STMT_U)
        for a, b in itertools.pairwise(kinds)
    )


def check_empty(text: str) -> None:
    result, _ = planned(text)
    if no_nest_point(text):
        assert not result.nests and not result.shifts, text
    elif not result.nests:
        assert not result.shifts, text  # a nest point of a non-header: no depth either


@pytest.mark.parametrize("text", ALL)
def test_the_spec_lines_have_no_plan_unless_nested(text: str) -> None:
    check_empty(text)


@settings(max_examples=300, deadline=None)
@given(st.lists(st.sampled_from(FRAGMENTS), max_size=14).map("".join))
def test_a_text_without_a_nest_point_has_an_empty_plan(text: str) -> None:
    check_empty(text)
