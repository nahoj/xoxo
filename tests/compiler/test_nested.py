"""One-line nested blocks lowered (T9.5, T12.3).

Two properties: a text with no nest point lowers exactly as before M9, and joining a
header with its sole compound child on one line (as language reference, Statements allows), with the child's
block and clauses at the columns it has there, leaves the AST that Python reads from
the indented original unchanged.
"""

import ast
import itertools
import warnings
from dataclasses import dataclass
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.programs import ALL
from tests.syntax.test_rule1 import FRAGMENTS
from xoxo.compiler import abi
from xoxo.compiler.lower import lower_module
from xoxo.compiler.posmap import PosMap
from xoxo.compiler.prewrite import PLACEHOLDER, Rewritten, _emit, _text, rewrite
from xoxo.syntax import SourceFile, XoxoSyntaxError, parse
from xoxo.syntax.nodes import (
    Guard,
    Hole,
    LambdaColon,
    Nest,
    Pipe,
    PRegion,
    Reindent,
    Session,
    Text,
)
from xoxo.syntax.source import Span

# --- no nest point, no change ---------------------------------------------------------


def old_rewrite(region: PRegion, names: Any) -> Rewritten:
    """``rewrite`` as it was before M9: no ``Nest``, no ``Reindent``."""
    posmap = PosMap()
    holes: dict[str, Hole] = {}
    parts: list[str] = []
    wrapped = region.kind == "expr"
    if wrapped:
        _emit(posmap, parts, "(", Span(region.span.start, region.span.start))
    previous: Pipe | None = None
    for piece in region.pieces:
        match piece:
            case Text():
                _text(posmap, parts, piece, after_pipe=previous is not None)
            case Pipe(op=op, span=span):
                tail = " " if op == "|$" else ""
                _emit(posmap, parts, f"| {abi.PIPE_SENTINELS[op]} |{tail}", span)
            case Guard(span=span):
                _emit(posmap, parts, f"{abi.PAREN}(", span)
            case Session(span=span):
                _emit(posmap, parts, abi.SESSION, span)
            case Hole():
                name = PLACEHOLDER.format(next(names))
                holes[name] = piece
                _emit(posmap, parts, name, piece.span)
            case _:
                raise AssertionError(f"a nest point where there is none: {piece!r}")
        previous = piece if isinstance(piece, Pipe) and piece.op == "|>" else None
    if wrapped:
        _emit(posmap, parts, ")", Span(region.span.end, region.span.end))
    return Rewritten("".join(parts), holes, posmap)


@pytest.mark.parametrize("text", [*ALL, *FRAGMENTS])
def test_no_nest_point_no_change(text: str) -> None:
    try:
        module = parse(SourceFile("t", text))
    except XoxoSyntaxError:
        return
    if any(isinstance(p, Nest | Reindent | LambdaColon) for p in module.body.pieces):
        return  # a nest point (or a block under one), or an arrow lambda
    new = rewrite(module.body, itertools.count())
    old = old_rewrite(module.body, itertools.count())
    assert new.text == old.text
    assert [new.posmap.to_source(i) for i in range(len(new.text) + 1)] == [
        old.posmap.to_source(i) for i in range(len(old.text) + 1)
    ]


# --- the collapse property ------------------------------------------------------------


@dataclass
class Compound:
    kind: str
    clauses: list[tuple[str, list["Compound | str"]]]  # (header text, body)


def original(stmt: "Compound | str", indent: int) -> list[str]:
    """The program as Python reads it: every block on its own lines."""
    pad = " " * indent
    if isinstance(stmt, str):
        return [pad + stmt]
    lines: list[str] = []
    for header, body in stmt.clauses:
        lines.append(f"{pad}{header}:")
        for child in body:
            lines.extend(original(child, indent + 4))
    return lines


def joined(stmt: "Compound | str", column: int, draw: Any) -> list[str]:
    """``stmt`` as lines, the first without its indentation, the others indented by
    their absolute columns. ``column`` is where its first line starts. A header is
    joined with its sole child when ``draw`` says so: the child then starts at the
    column after `header: ` and its clauses and block are written at its columns."""
    if isinstance(stmt, str):
        return [stmt]
    pad = " " * column
    lines: list[str] = []
    for index, (header, body) in enumerate(stmt.clauses):
        text = (pad if index else "") + header + ":"
        child = body[0] if len(body) == 1 else None
        if isinstance(child, Compound) and draw(st.booleans()):
            sub = joined(child, column + len(header) + 2, draw)
            lines.append(text + " " + sub[0])
            lines.extend(sub[1:])
        elif isinstance(child, str) and draw(st.booleans()):
            lines.append(text + " " + child)
        else:
            lines.append(text)
            for item in body:
                sub = joined(item, column + 4, draw)
                lines.append(" " * (column + 4) + sub[0])
                lines.extend(sub[1:])
    return lines


@st.composite
def statements(draw: Any, depth: int, in_loop: bool) -> "Compound | str":
    simple = ["f()", "x = 1", "pass", *(["break"] if in_loop else [])]
    if depth == 0 or draw(st.integers(0, 5)) == 0:
        return draw(st.sampled_from(simple))

    def body(loop: bool) -> list["Compound | str"]:
        size = draw(st.sampled_from([1, 1, 1, 2]))
        return [draw(statements(depth - 1, loop)) for _ in range(size)]

    kind = draw(st.sampled_from(["if", "for", "while", "with", "try", "def", "class"]))
    match kind:
        case "if":
            clauses = [("if a", body(in_loop))]
            clauses += [
                ("elif b", body(in_loop)) for _ in range(draw(st.integers(0, 2)))
            ]
            if draw(st.booleans()):
                clauses.append(("else", body(in_loop)))
        case "for" | "while":
            head = "for i in y" if kind == "for" else "while a"
            clauses = [(head, body(True))]
            if draw(st.booleans()):
                clauses.append(("else", body(in_loop)))
        case "with":
            clauses = [("with c()", body(in_loop))]
        case "try":
            clauses = [("try", body(in_loop))]
            if draw(st.booleans()):
                clauses += [
                    ("except E", body(in_loop)) for _ in range(draw(st.integers(1, 2)))
                ]
                if draw(st.booleans()):
                    clauses.append(("else", body(in_loop)))
            if not clauses[1:] or draw(st.booleans()):
                clauses.append(("finally", body(in_loop)))
        case "def":
            clauses = [("def g()", body(False))]
        case _:
            clauses = [("class C", body(False))]
    return Compound(kind, clauses)


class _Unchecked(ast.NodeTransformer):
    """Takes the `Ops.check` off an expression statement: the property is about the
    layout, and every dropped value is checked (decision 188)."""

    def visit_Expr(self, node: ast.Expr) -> ast.Expr:
        value = node.value
        if (
            isinstance(value, ast.Call)
            and isinstance(value.func, ast.Attribute)
            and value.func.attr == abi.CHECK
        ):
            node.value = value.args[0]
        self.generic_visit(node)
        return node


def lowered_dump(text: str) -> str:
    src = SourceFile("<collapse>", text)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        tree = lower_module(parse(src), src, interactive=False)
    return ast.dump(_Unchecked().visit(tree))


@settings(max_examples=300, deadline=None)
@given(data=st.data())
def test_collapsed_blocks_read_as_the_original(data: st.DataObject) -> None:
    program = [
        data.draw(statements(3, False)) for _ in range(data.draw(st.integers(1, 3)))
    ]
    lines = [line for stmt in program for line in original(stmt, 0)]
    expected = ast.dump(ast.parse("\n".join(lines) + "\n"))
    out: list[str] = []
    for stmt in program:
        out.extend(joined(stmt, 0, data.draw))
    text = "\n".join(out) + "\n"
    assert lowered_dump(text) == expected, text


# --- the lowering of the examples --------------------------------------------------------

REWRITTEN = [
    ("if a: if b: x()", "if a:\n      if b: x()"),
    ("if a: @ if b: x()", "if a:\n        if b: x()"),
    ("if a: if b: x()\nelse: y()", "if a:\n      if b: x()\nelse: y()"),
    (
        "if a: for x in y:\n          f(x)\n          g(x)\nh()",
        "if a:\n      for x in y:\n          f(x)\n          g(x)\nh()",
    ),
    (
        "with a: for x in y: if x: f()",
        "with a:\n        for x in y:\n                    if x: f()",
    ),
    ("if a: \\\n  if b: x()", "if a:\n  if b: x()"),
    (
        "def f():\n    if a: if b: x()\n          else: y()",
        "def f():\n    if a:\n          if b: x()\n          else: y()",
    ),
    ("if a: if b: x() else: y()", "if a:\n      if b: x()\n      else: y()"),
    (
        "if a: for f in fs: g(f) else: y()",
        "if a:\n      for f in fs: g(f)\n      else: y()",
    ),
    ("try: x() except OSError: y()", "try: x()\nexcept OSError: y()"),
    ("@ if a: x()\n  else: y()", "if a: x()\nelse: y()"),
    ("@ if a:\n    x()\n  else:\n    y()", "if a:\n    x()\nelse:\n    y()"),
    ("x(); if a: y()", "x();\nif a: y()"),
    ("x(); if a: y() else: z()", "x();\nif a: y()\nelse: z()"),
    ("x(); if a: y()\n     else: z()", "x();\nif a: y()\nelse: z()"),
    ("if a: x(); for b in c: d()", "if a:\n      x();\n      for b in c: d()"),
    ("x(); for f in fs:\n         print(f)", "x();\nfor f in fs:\n         print(f)"),
    ("if a:\n    x(); if b: y()", "if a:\n    x();\n    if b: y()"),
    (
        "if a: x(); if b: y(); for c in d: e()",
        "if a:\n      x();\n      if b:\n                 y();\n                 for c in d: e()",
    ),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), REWRITTEN)
def test_rewritten_text(text: str, expected: str) -> None:
    result = rewrite(parse(SourceFile("t", text)).body, itertools.count())
    assert result.text == expected
