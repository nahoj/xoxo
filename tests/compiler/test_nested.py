"""One-line nested blocks lowered (T9.5, A§8.1, A§9.2, decision 95).

Two properties: a text with no nest point lowers exactly as before M9, and joining a
header with its sole compound child on one line (as S§2 allows) leaves the AST that
Python reads from the indented original unchanged.
"""

import ast
import itertools
import warnings
from dataclasses import dataclass
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.cases import ALL
from tests.syntax.test_rule1 import FRAGMENTS
from xoxo.compiler import abi
from xoxo.compiler.lower import lower_module
from xoxo.compiler.posmap import PosMap
from xoxo.compiler.prewrite import PLACEHOLDER, Rewritten, _emit, _text, rewrite
from xoxo.syntax import SourceFile, XoxoSyntaxError, parse
from xoxo.syntax.nodes import Guard, Hole, Nest, Pipe, PRegion, Shift, Text
from xoxo.syntax.source import Span

# --- no nest point, no change ---------------------------------------------------------


def old_rewrite(region: PRegion, names: Any) -> Rewritten:
    """``rewrite`` as it was before M9: no ``Nest``, no ``Shift``."""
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
    if any(isinstance(p, Nest | Shift) for p in module.body.pieces):
        return  # this text has a nest point (or a block under one)
    new = rewrite(module.body, itertools.count())
    old = old_rewrite(module.body, itertools.count())
    assert new.text == old.text
    assert [new.posmap.to_source(i) for i in range(len(new.text) + 1)] == [
        old.posmap.to_source(i) for i in range(len(old.text) + 1)
    ]


# --- the collapse property ------------------------------------------------------------

Slot = tuple[str, str | None]  # (the compound keyword, the last clause it took)


@dataclass
class Compound:
    kind: str
    clauses: list[tuple[str, list["Compound | str"]]]  # (header text, body)


def accepts(slot: Slot, clause: str) -> bool:
    """Python's rule, written again for the test: whether a statement that took
    ``slot[1]`` last can take ``clause`` next."""
    kind, last = slot
    if kind == "if":
        return last in (None, "elif") and clause in ("elif", "else")
    if kind in ("for", "while"):
        return last is None and clause == "else"
    if kind == "try":
        if last is None:
            return clause in ("except", "finally")
        if last == "except":
            return clause in ("except", "else", "finally")
        return last == "else" and clause == "finally"
    return False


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


def joined(
    stmt: "Compound | str", width: int, outer: list[Slot], draw: Any
) -> tuple[list[str], list[Slot]] | None:
    """``stmt`` as lines (the first without its indentation) and the headers that stay
    open after it; headers are joined with their sole compound child when that changes
    nothing. None: its `else` would be taken for an outer header's (decision 93)."""
    if isinstance(stmt, str):
        return [stmt], []
    pad = " " * width
    lines: list[str] = []
    alive: list[Slot] = []
    for index, (header, body) in enumerate(stmt.clauses):
        clause = header.split()[0]
        if (
            clause == "else"
            and stmt.kind != "if"
            and any(accepts(slot, "else") for slot in outer)
        ):
            return None
        last = clause if index else None
        text = (pad if index else "") + header + ":"
        child = body[0] if len(body) == 1 else None
        sub = None
        if isinstance(child, Compound) and draw(st.booleans()):
            sub = joined(child, width, [*outer, (stmt.kind, last)], draw)
            following = (
                stmt.clauses[index + 1][0].split()[0]
                if index + 1 < len(stmt.clauses)
                else None
            )
            if (
                sub is not None
                and following is not None
                and any(accepts(slot, following) for slot in sub[1])
            ):
                sub = None  # the child would take the next clause
        if sub is not None:
            lines.append(text + " " + sub[0][0])
            lines.extend(sub[0][1:])
            alive = [(stmt.kind, last), *sub[1]]
        elif isinstance(child, str) and draw(st.booleans()):
            lines.append(text + " " + child)
            alive = [(stmt.kind, last)]
        else:
            lines.append(text)
            for item in body:
                result = joined(item, width + 4, [], draw)
                assert result is not None
                lines.append(" " * (width + 4) + result[0][0])
                lines.extend(result[0][1:])
            alive = [(stmt.kind, last)]
    return lines, alive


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


def lowered_dump(text: str) -> str:
    src = SourceFile("<collapse>", text)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        tree = lower_module(parse(src), src, interactive=False)
    return ast.dump(tree)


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
        result = joined(stmt, 0, [], data.draw)
        assert result is not None
        out.extend(result[0])
    text = "\n".join(out) + "\n"
    assert "__xoxo__" not in text
    assert lowered_dump(text) == expected, text


# --- the lowering of the examples --------------------------------------------------------

REWRITTEN = [
    ("if a: if b: x()", "if a:\n\tif b: x()"),
    ("if a: @ if b: x()", "if a:\n\tif b: x()"),
    ("if a: if b: x()\nelse: y()", "if a:\n\tif b: x()\n\telse: y()"),
    (
        "if a: for x in y:\n    f(x)\n    g(x)\nh()",
        "if a:\n\tfor x in y:\n\t    f(x)\n\t    g(x)\nh()",
    ),
    ("with a: for x in y: if x: f()", "with a:\n\tfor x in y:\n\t\tif x: f()"),
    ("if a: \\\n  if b: x()", "if a:\n\tif b: x()"),
    (
        "def f():\n    if a: if b: x()\n    else: y()",
        "def f():\n    if a:\n\t    if b: x()\n\t    else: y()",
    ),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), REWRITTEN)
def test_rewritten_text(text: str, expected: str) -> None:
    result = rewrite(parse(SourceFile("t", text)).body, itertools.count())
    assert result.text == expected
