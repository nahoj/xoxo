"""Value pipe chains to calls (ARCHITECTURE.md §9.3).

The rewritten text of a region holds each `|>` as `| __xoxo_vp__ |`, so Python parses a
chain as one left spine of `BitOr`s with sentinel names in it. ``fold`` takes the
operands of such a spine, splits them at the sentinels (the operands between two of
them are joined back with `|`: they are one stage), and folds from the left:

    x |> f          ->  f(x)
    x |> .m(a)      ->  x.m(a)
    x |> g(it, 1)   ->  (lambda it: g(it, 1))(x)

The caller decides what the first stage is when it is a U pipeline.
"""

import ast
from collections.abc import Callable

from xoxo.compiler import abi
from xoxo.compiler.checks import check_function_side, free_it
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


def fold(
    items: list[ast.expr],
    src: SourceFile,
    first_stage: Callable[[ast.Name], ast.expr | None],
) -> ast.expr:
    """The chain whose spine operands are ``items`` as calls. ``first_stage`` gives the
    value of a first stage that is a name standing for a U pipeline (None when it is
    not one)."""
    stages: list[list[ast.expr]] = [[]]
    for item in items:
        if sentinel_op(item):
            stages.append([])
        else:
            stages[-1].append(item)
    value: ast.expr = _join(stages[0])
    if isinstance(value, ast.Name) and (lowered := first_stage(value)) is not None:
        value = lowered
    for stage in stages[1:]:
        value = _apply(value, _join(stage), src)
    return value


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
    stage = replaced.visit(stage)
    if replaced.found:
        return stage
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
