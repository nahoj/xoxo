"""The nesting plan (T12.3), as the skeleton it gives
Python and the errors E1-E4."""

import re

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.programs import ALL
from tests.syntax.test_rule1 import FRAGMENTS
from xoxo.syntax.nesting import NestPlan, levels, plan
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import BODY_OPENERS, Tok

DOT = "·"


def planned(text: str) -> tuple[NestPlan, str]:
    """The plan of ``text`` and its skeleton: what Python gets, each space that the
    plan writes shown as a dot (the user's own text is copied)."""
    tokens = [t for t in scan(SourceFile("t", text)).tokens if t.kind is not Tok.CONT]
    result = plan(text, tokens)
    edits: dict[int, tuple[int, str]] = {}  # start -> (end, new text)
    for index, indent in result.nests.items():
        token = tokens[index]
        if token.kind is Tok.HEADER_COLON:
            edits[token.end] = (tokens[index + 1].start, "\n" + indent)
        else:  # a same-line clause: the blanks before its marker
            edits[tokens[index - 1].end] = (token.start, "\n" + indent)
    for index, indent in result.reindents.items():
        token = tokens[index]
        edits[token.start] = (
            token.end if token.kind is Tok.INDENT else token.start,
            indent,
        )
    for index, token in enumerate(tokens):  # `@ ` is dropped, as the parser does
        if (
            token.kind is Tok.OPEN_P
            and index + 1 < len(tokens)
            and tokens[index - 1].kind in (Tok.STMT_P, Tok.STMT_U)
        ):
            edits.setdefault(token.start, (tokens[index + 1].start, ""))
    out: list[str] = []
    pos = 0
    for start in sorted(edits):
        end, new = edits[start]
        out.append(text[pos:start])
        out.append(new.replace(" ", DOT))
        pos = end
    out.append(text[pos:])
    return result, "".join(out)


def skeleton(text: str) -> str:
    return planned(text)[1]


# (text, skeleton)
ROWS = [
    ("x = 1\nif a: x()\nelse: y()", "x = 1\nif a: x()\nelse: y()"),
    ("if a: if b: x()\nelse: y()", "if a:\n······if b: x()\nelse: y()"),
    # a compound statement after `;` (T43): a line of its own in the block before it
    ("x(); if a: y()", "x();\nif a: y()"),
    ("x(); if a: y() else: z()", "x();\nif a: y()\nelse: z()"),
    ("if a: x(); for b in c: d()", "if a:\n······x();\n······for b in c: d()"),
    ("if a:\n    x(); for b in c: d()", "if a:\n    x();\n····for b in c: d()"),
    ("x(); for f in fs:\n         print(f)", "x();\nfor f in fs:\n         print(f)"),
    (
        "x(); match v:\n         case 1: f()",
        "x();\nmatch v:\n         case 1: f()",
    ),
    ("x(); @ if a: y()", "x();\nif a: y()"),
    ("if a: @ if b: x()", "if a:\n········if b: x()"),
    (
        "if a: with lock: n += 1\nelse: n -= 1",
        "if a:\n······with lock: n += 1\nelse: n -= 1",
    ),
    (
        "if a: if b: x()\n      elif c: y()\nelse: z()",
        "if a:\n······if b: x()\n      elif c: y()\nelse: z()",
    ),
    (
        "if a: for x in y: f(x)\nelif c: g()",
        "if a:\n······for x in y: f(x)\nelif c: g()",
    ),
    (
        "if a: for f in fs: g(f)\n      else: y()",
        "if a:\n······for f in fs: g(f)\n      else: y()",
    ),
    (
        "if a: for f in fs: g(f)\n      h()",
        "if a:\n······for f in fs: g(f)\n      h()",
    ),
    (
        "try: if a: x()\nexcept E: y()",
        "try:\n·····if a: x()\nexcept E: y()",
    ),
    (
        "if a: try: x()\n      except E: y()\n      finally: z()",
        "if a:\n······try: x()\n      except E: y()\n      finally: z()",
    ),
    (
        "with open(p) as fh: for line in fh:\n"
        "                        n += 1\n"
        "                        print(n)\ndone()",
        "with open(p) as fh:\n····················for line in fh:\n"
        "                        n += 1\n                        print(n)\ndone()",
    ),
    (
        "with f() as g: for x in g: h(x)\n               else: z()",
        "with f() as g:\n···············for x in g: h(x)\n               else: z()",
    ),
    (
        "for x in xs: if x: break\n             else: z()",
        "for x in xs:\n·············if x: break\n             else: z()",
    ),
    (
        "for x in xs: match x:\n                 case 1: f()\n                 case _: g()",
        "for x in xs:\n·············match x:\n                 case 1: f()\n"
        "                 case _: g()",
    ),
    (
        "if a: x()\nelse: for f in fs: g(f)",
        "if a: x()\nelse:\n······for f in fs: g(f)",
    ),
    (
        "def f():\n    if a: if b: f(x)\n          else: g()",
        "def f():\n    if a:\n··········if b: f(x)\n          else: g()",
    ),
    (
        "def f():\n    if a: if b: f(x)\n    else: g()",
        "def f():\n    if a:\n··········if b: f(x)\n    else: g()",
    ),
    (
        "if a: for x in y:\n          f(x)\n          g(x)\nh()",
        "if a:\n······for x in y:\n          f(x)\n          g(x)\nh()",
    ),
    (
        "if a: for f in fs: g(f)\n\n# c\n\n      else: y()",
        "if a:\n······for f in fs: g(f)\n\n# c\n\n      else: y()",
    ),
    ("with a: b()\nelse: c()", "with a: b()\nelse: c()"),
    (
        "for f in fs: if f: $ rm @(f)",
        "for f in fs:\n·············if f: $ rm @(f)",
    ),
    (
        "if a: \\\n  if b: x()",
        "if a:\n··if b: x()",
    ),
    (
        "\tif a: if b: x()\n\t      else: y()",
        "\tif a:\n\t······if b: x()\n\t      else: y()",
    ),
    (
        "if a: x()\nelse: y()\nif b: z()",
        "if a: x()\nelse: y()\nif b: z()",
    ),
    (
        "if a: if b: x()  # note\nelse: y()",
        "if a:\n······if b: x()  # note\nelse: y()",
    ),
    (
        "  if a: for b in c: d()",
        "  if a:\n········for b in c: d()",
    ),
    # a clause on the same line: the innermost header that takes it
    ("if a: if b: x() else: y()", "if a:\n······if b: x()\n······else: y()"),
    (
        "if a: for f in fs: g(f) else: y()",
        "if a:\n······for f in fs: g(f)\n······else: y()",
    ),
    (
        "if a: with l: n += 1 else: n -= 1",
        "if a:\n······with l: n += 1\nelse: n -= 1",
    ),
    ("try: x() except OSError: y()", "try: x()\nexcept OSError: y()"),
    (
        "try: x() except A: y() except B: z() finally: w()",
        "try: x()\nexcept A: y()\nexcept B: z()\nfinally: w()",
    ),
    ("if a: x(); y() else: z()", "if a: x(); y()\nelse: z()"),
    (
        "if a: x() else: for f in fs: g(f) else: z()",
        "if a: x()\nelse:\n················for f in fs: g(f)\n"
        "················else: z()",
    ),
    (
        "if a: v = 1 if c else 2 else: v = 0",
        "if a: v = 1 if c else 2\nelse: v = 0",
    ),
    # `@ `: a header's column is its keyword's
    ("@ if a: x()\n  else: y()", "if a: x()\nelse: y()"),
    ("@ if a: x()\n@ else: y()", "if a: x()\nelse: y()"),
    (
        "@ if a:\n    x()\n  else:\n    y()",
        "if a:\n    x()\nelse:\n    y()",
    ),
    (
        "if a: @ if b: x()\n      @ else: y()",
        "if a:\n········if b: x()\n········else: y()",
    ),
    ("@ if a: if b: x()", "if a:\n········if b: x()"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), ROWS)
def test_the_skeleton(text: str, expected: str) -> None:
    result, shown = planned(text)
    assert shown == expected
    assert not result.diagnostics
    if "@" not in text:
        assert not result.reindents  # Python binds what it can see


def test_the_indentation_text_of_a_nest_point_is_its_lines_plus_spaces() -> None:
    result, _ = planned("  if a: for b in c: d()")
    assert list(result.nests.values()) == ["  " + " " * 6]
    result, _ = planned("\tif a: if b: x()")
    assert list(result.nests.values()) == ["\t" + " " * 6]


def test_a_reindent_is_the_headers_indentation() -> None:
    result, _ = planned("  @ if a: x()\n    else: y()")
    assert list(result.reindents.values()) == ["  "]


def test_a_clause_lines_up_with_a_compound_after_a_semicolon() -> None:
    result, shown = planned("x(); if a: y()\n     else: z()")
    assert shown == "x();\nif a: y()\nelse: z()"
    assert list(result.reindents.values()) == [""]
    assert not result.diagnostics


# E1-E4: text, the text under the span, the message, the hint (None: any)
ERRORS = [
    # E1: lines up with no header
    (
        "if a: for f in fs: g(f)\n   else: y()",
        "else",
        "this `else` lines up with no header",
        "the `for` of line 1 starts at column 6",
    ),
    (
        "if a: x()\n@ else: y()",
        "else",
        "this `else` lines up with no header",
        "the `if` of line 1 starts at column 0",
    ),
    (
        "@ if a: x()\nelse: y()",
        "else",
        "this `else` lines up with no header",
        "the `if` of line 1 starts at column 2",
    ),
    (
        "@ if a:\n    x()\nelse:\n    y()",
        "else",
        "this `else` lines up with no header",
        "the `if` of line 1 starts at column 2",
    ),
    (
        "if a: for f in fs: g(f)\n      h()\n      else: y()",
        "else",
        "this `else` lines up with no header",
        "the `if` of line 1 starts at column 0",
    ),
    # E2: the header takes no such clause
    (
        "if a: x() else: y()\nelse: z()",
        "else",
        "the `if` of line 1 has its `else` already",
        None,
    ),
    (
        "if a: with l: x()\n      else: y()",
        "else",
        "the `with` of line 1 takes no `else`",
        None,
    ),
    (
        "if a: if b: x()\nelse: y()\nelse: z()",
        "else",
        "the `if` of line 1 has its `else` already",
        None,
    ),
    (
        "if a: for f in fs: g(f)\n      except E: y()",
        "except",
        "the `for` of line 1 takes no `except`",
        None,
    ),
    (
        "x(); if a: y()\nelse: z()",
        "else",
        "this `else` lines up with no header",
        None,
    ),
    (
        "x(); for f in fs:\n    print(f)",
        "print",
        "the block of `for` (line 1) must be indented past its column 5",
        "indent it to column 9",
    ),
    # E3: the block is indented past its header's column
    (
        "@ if a:\n  x()",
        "x",
        "the block of `if` (line 1) must be indented past its column 2",
        "indent it to column 6",
    ),
    (
        "for x in xs: match x:\n    case 1: f()",
        "case",
        "the block of `match` (line 1) must be indented past its column 13",
        "indent it to column 17",
    ),
    (
        "with open(p) as fh: for line in fh:\n    n += 1",
        "n",
        "the block of `for` (line 1) must be indented past its column 20",
        "indent it to column 24",
    ),
    (
        "if a: x() else:\nelse: y()",
        "else",
        "the `if` of line 1 has its `else` already",
        None,
    ),
    (
        # found by fuzzing: the head is the last token (a line of a lone backslash)
        "@ if a:  \n \\\n",
        "",
        "the block of `if` (line 1) must be indented past its column 2",
        "indent it to column 6",
    ),
    # E4: no header of the line takes the clause
    (
        "if a: with l: x() except E: y()",
        "except",
        "no header of this line takes `except`",
        None,
    ),
    (
        "for f in fs: with l: x() elif c: y()",
        "elif",
        "no header of this line takes `elif`",
        None,
    ),
]


@pytest.mark.parametrize(("text", "covered", "message", "hint"), ERRORS)
def test_the_errors(text: str, covered: str, message: str, hint: str | None) -> None:
    result, _ = planned(text)
    diagnostic = result.diagnostics[0]
    assert text[diagnostic.span.start : diagnostic.span.end] == covered
    assert diagnostic.message == message
    if hint is not None:
        assert diagnostic.hint == hint


# no clause, no plan: Python's own messages (a header's column is then the line's)
NO_DIAGNOSTIC = [
    "if a:\n    x() else: y()",  # no header colon on the clause's line
    "if a: x()\nelse: y()\nelse: z()",
    "if a:\n    x()\n   else: y()",
    "else: y()",
    "x = 1\nelse: y()",
]


@pytest.mark.parametrize("text", NO_DIAGNOSTIC)
def test_plain_text_keeps_pythons_messages(text: str) -> None:
    result, shown = planned(text)
    assert not result.diagnostics
    assert shown == text


def test_forms_with_newlines_are_one_line() -> None:
    text = "if a: for f in $(ls\n  b): g(f)\nelse: z()"
    result, shown = planned(text)
    assert not result.diagnostics  # the `else` is the `if`'s, by its column
    assert shown == "if a:\n······for f in $(ls\n  b): g(f)\nelse: z()"


def test_a_subshell_with_newlines_is_one_line() -> None:
    assert skeleton("if a: if b: (cd x\n  ls)\nelse: y()") == (
        "if a:\n······if b: (cd x\n  ls)\nelse: y()"
    )


# --- bodies: a plan each (decision 208) ------------------------------------------------

# the lines of a body with Python statements, dedented to its base
BODY_PLANS = [
    ("(\n    x()\n    y()\n)", "(\nx()\ny()\n)"),
    ("{\n  for f in x:\n      f()\n}", "{\nfor f in x:\n····f()\n}"),
    ("(\n  if a:\n      b()\n  else:\n      c()\n)", "(\nif a:\n····b()\nelse:\n····c()\n)"),
    ("x = $(\n    y = 1\n)", "x = $(\ny = 1\n)"),
    # one-line nesting inside a body, columns counted in the source
    ("( if a: for f in x: g()\n  else: h() )", "( if a:\n······for f in x: g()\nelse: h() )"),
    # a body of lists needs none, and its newlines do not split the line around it
    ("if a: for f in $(ls\n  b): g(f)", "if a:\n······for f in $(ls\n  b): g(f)"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "shown"), BODY_PLANS)
def test_the_plan_of_a_body(text: str, shown: str) -> None:
    result, got = planned(text)
    assert not result.diagnostics
    assert got == shown


# --- no nest point, no plan ------------------------------------------------------------


def has_something_to_plan(text: str) -> bool:
    """A nest point, a clause that follows a statement, or an `@ ` header."""
    tokens = [t for t in scan(SourceFile("t", text)).tokens if t.kind is not Tok.CONT]
    kinds = [t.kind for t in tokens]
    for i, kind in enumerate(kinds):
        if kind not in (Tok.STMT_P, Tok.STMT_U):
            continue
        before = kinds[i - 1] if i else None
        if before is Tok.SEMI:  # a compound statement after `;` is a nest point
            rest = text[tokens[i].start :].lstrip("$ ")
            if re.match(r"(if|for|while|with|try|def|class|match|case|async)\b", rest):
                return True
        if before is Tok.HEADER_COLON:
            return True
        starts = {None, Tok.NEWLINE, Tok.INDENT, Tok.SEMI} | BODY_OPENERS
        if before not in starts:
            return True
        if i + 1 < len(kinds) and kinds[i + 1] is Tok.OPEN_P:
            return True
    return False


def check_empty(text: str) -> None:
    result, _ = planned(text)
    if not has_something_to_plan(text):
        tokens = [
            t for t in scan(SourceFile("t", text)).tokens if t.kind is not Tok.CONT
        ]
        # the lines of a body are dedented to its base, nest point or not
        of_the_module = set(levels(tokens)[0].indices) & set(result.reindents)
        assert not result.nests and not of_the_module, text


@pytest.mark.parametrize("text", ALL)
def test_the_spec_lines_have_no_plan_unless_nested(text: str) -> None:
    check_empty(text)


@settings(max_examples=300, deadline=None)
@given(st.lists(st.sampled_from(FRAGMENTS), max_size=14).map("".join))
def test_a_text_without_a_nest_point_has_an_empty_plan(text: str) -> None:
    check_empty(text)
