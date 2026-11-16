"""Static rules on the Python AST (ARCHITECTURE.md §9.5, decision 26).

The body of `$(…)` becomes a lambda, so `await`, `yield` and `:=` inside it would not
mean what they say; they are compile errors, at their position in the source.
"""

import ast

from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.source import SourceFile, Span

_FORBIDDEN: dict[type[ast.expr], str] = {
    ast.Await: "await",
    ast.Yield: "yield",
    ast.YieldFrom: "yield from",
    ast.NamedExpr: ":=",
}


def check_function_side(expr: ast.expr, src: SourceFile, where: str) -> None:
    """Refuse `await`, `yield`, `yield from` and `:=` in ``expr``, which will be the
    body of a lambda (``where`` names the construct: "`$(…)`"). A lambda of the
    user's own is its own scope and is not looked into."""
    for node in _walk_outside_lambdas(expr):
        for kind, name in _FORBIDDEN.items():
            if isinstance(node, kind):
                message = f"`{name}` is not supported inside {where} yet"
                raise XoxoSyntaxError(Diagnostic(_span(node, src), message), src)


def _walk_outside_lambdas(node: ast.AST) -> list[ast.AST]:
    if isinstance(node, ast.Lambda):
        return []
    found = [node]
    for child in ast.iter_child_nodes(node):
        found += _walk_outside_lambdas(child)
    return found


def _span(node: ast.AST, src: SourceFile) -> Span:
    """The source span of a node that carries source positions."""
    line, col = getattr(node, "lineno", 1), getattr(node, "col_offset", 0)
    end_line = getattr(node, "end_lineno", None) or line
    end_col = getattr(node, "end_col_offset", None)
    start = src.offset_of_utf8(line, col)
    end = start if end_col is None else src.offset_of_utf8(end_line, end_col)
    return Span(start, end)
