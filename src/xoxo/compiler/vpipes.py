"""Value pipe chains to calls.

The rewritten text of a region holds each `|>` as `| __xoxo_vp__ |`, so Python parses a
chain as one left spine of `BitOr`s with sentinel names in it. ``fold`` takes the
operands of such a spine, splits them at the sentinels (the operands between two of
them are joined back with `|`: they are one stage), and folds from the left:

    x |> f          ->  f(x)
    x |> .m(a)      ->  x.m(a)
    x |> g(it, 1)   ->  (lambda it: g(it, 1))(x)

A stage that is an arrow lambda comes in parentheses, so it is one operand:
`x |> y => f(y, 1)` is `(lambda y: f(y, 1))(x)`.

A U pipeline is a stage too: `p` takes no input, `p <| x` takes `x` on stdin, and
`v |$ p` takes `v`; its output is the text that follows when a `|>` or `|$` comes
next. Anything that is not a ``|>`` on the left of `<|` is the function side.
"""

import ast
from dataclasses import dataclass
from typing import Protocol

from xoxo.compiler import abi
from xoxo.compiler.checks import check_function_side, free_it
from xoxo.syntax.nodes import UPipeline
from xoxo.syntax.source import SourceFile

_OPS = {name: op for op, name in abi.PIPE_SENTINELS.items()}


def sentinel_op(node: ast.AST) -> str | None:
    """The value pipe operator that the sentinel name ``node`` stands for, if it is
    one."""
    return _OPS.get(node.id) if isinstance(node, ast.Name) else None


def spine(node: ast.BinOp) -> list[ast.BinOp]:
    """The `BitOr`s of the left spine of ``node``, from ``node`` down."""
    found = [node]
    while isinstance(left := found[-1].left, ast.BinOp) and isinstance(
        left.op, ast.BitOr
    ):
        found.append(left)
    return found


def operands(nodes: list[ast.BinOp]) -> list[ast.expr]:
    """The operands of a spine, left to right."""
    return [nodes[-1].left, *(n.right for n in reversed(nodes))]


def is_chain(node: ast.expr) -> bool:
    """Whether ``node`` is a value pipe chain (before it is folded)."""
    if not (isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr)):
        return False
    return any(sentinel_op(o) for o in operands(spine(node)))


class Lowerer(Protocol):
    """What ``fold`` needs of U nodes: which names stand for U pipelines, and how a U
    pipeline runs (``capture``: its stripped text is wanted, as a Python value)."""

    def pipeline(self, node: ast.expr) -> UPipeline | None:
        """The pipeline that the name ``node`` stands for as a first stage."""

    def rhs(self, node: ast.expr) -> UPipeline | None:
        """The pipeline that the name ``node`` stands for after a `|$`."""

    def run(
        self, pipeline: UPipeline, stdin: ast.expr | None, *, capture: bool
    ) -> ast.expr:
        """`p` or `p <| x`."""

    def feed(self, value: ast.expr, pipeline: UPipeline, *, capture: bool) -> ast.expr:
        """`v |$ p`."""


@dataclass(frozen=True, slots=True)
class _Pending:
    """A U stage that has not said yet whether its output is wanted as a value (the
    next stage is a `|>` or a `|$`) or it is the end of the chain."""

    pipeline: UPipeline
    stdin: ast.expr | None  # `p <| x`
    value: ast.expr | None  # `v |$ p`

    def build(self, low: Lowerer, *, capture: bool) -> ast.expr:
        if self.value is not None:
            return low.feed(self.value, self.pipeline, capture=capture)
        return low.run(self.pipeline, self.stdin, capture=capture)


def fold(
    items: list[ast.expr], src: SourceFile, low: Lowerer
) -> tuple[ast.expr, UPipeline | None]:
    """The chain whose spine operands are ``items`` as one expression, and the
    pipeline it ends in when the last stage is a U one (`p <| x`, `v |$ p`: a
    ``Result``, not a Python value)."""
    ops: list[str] = []
    stages: list[list[ast.expr]] = [[]]
    for item in items:
        if op := sentinel_op(item):
            ops.append(op)
            stages.append([])
        else:
            stages[-1].append(item)
    head = _join(stages[0])
    first = low.pipeline(head)
    state: ast.expr | _Pending = head if first is None else _Pending(first, None, None)
    for op, parts in zip(ops, stages[1:], strict=True):
        stage = _join(parts)
        if op == "|$":
            pipeline = low.rhs(stage)
            assert pipeline is not None  # the parser puts one after every `|$`
            state = _Pending(pipeline, None, _value(state, low))
        elif op == "<|":
            if isinstance(state, _Pending):
                state = _Pending(state.pipeline, stage, None)
            else:
                state = _apply(stage, state, src)
        else:
            state = _apply(_value(state, low), stage, src)
    if isinstance(state, _Pending):
        return state.build(low, capture=False), state.pipeline
    return state, None


def _value(state: ast.expr | _Pending, low: Lowerer) -> ast.expr:
    """The state as a Python value: a U stage gives its output as text."""
    return state.build(low, capture=True) if isinstance(state, _Pending) else state


def _join(parts: list[ast.expr]) -> ast.expr:
    """The operands of one stage, joined with `|` as they were written."""
    joined = parts[0]
    for part in parts[1:]:
        both = ast.BinOp(joined, ast.BitOr(), part)
        both.lineno, both.col_offset = joined.lineno, joined.col_offset
        both.end_lineno, both.end_col_offset = part.end_lineno, part.end_col_offset
        joined = both
    return joined


def _apply(value: ast.expr, stage: ast.expr, src: SourceFile) -> ast.expr:
    """``value |> stage``."""
    replaced = _Dotted(value)
    filled: ast.expr = replaced.visit(stage)
    if replaced.found:
        return filled
    if free_it(stage):
        check_function_side(stage, src, "a value pipe")
        arguments = ast.arguments([], [ast.arg("it")], None, [], [], None, [])
        func: ast.expr = ast.copy_location(ast.Lambda(arguments, stage), stage)
    else:
        func = stage
    return ast.copy_location(ast.Call(func, [value], []), stage)


class _Dotted(ast.NodeTransformer):
    """Puts the value where a stage that starts with `.name` has the placeholder."""

    def __init__(self, value: ast.expr) -> None:
        self._value = value
        self.found = False

    def visit_Name(self, node: ast.Name) -> ast.AST:
        if node.id != abi.IT:
            return node
        self.found = True
        return self._value
