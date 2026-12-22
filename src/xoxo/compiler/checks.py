"""Static rules on the Python AST.

Outside the interactive top level an expression statement must do something (it is a
call, an `await`, a `yield`, a string or `...`): a bare `make` or `ls -la` is a mistake
for a command. The body of `$(…)` becomes a lambda, so `await`, `yield` and `:=` inside
it would not mean what they say. Both are compile errors, at their source position.
"""

import ast

from xoxo.compiler.bash_forms import COMMAND_HINT
from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.source import SourceFile, Span

_FORBIDDEN: dict[type[ast.expr], str] = {
    ast.Await: "await",
    ast.Yield: "yield",
    ast.YieldFrom: "yield from",
    ast.NamedExpr: ":=",
}


_EFFECTS = (ast.Call, ast.Await, ast.Yield, ast.YieldFrom)


def check_effect(stmt: ast.Expr, src: SourceFile, *, capture: bool = False) -> None:
    """Refuse an expression statement that is not a call, `await`, `yield`, a string
    or `...`. (A U form such as `![ls]` is a call once lowered; the caller checks the
    statement before that, so that a bare `$(…)` is refused too, with its own message
    when ``capture`` says the statement is one.)"""
    value = stmt.value
    if isinstance(value, _EFFECTS):
        return
    if isinstance(value, ast.Constant) and (
        isinstance(value.value, str) or value.value is Ellipsis
    ):
        return
    if capture:
        diagnostic = Diagnostic(
            span_of(stmt, src),
            "the output of `$(…)` is not used",
            "run it with `$ cmd`, or keep it: `x = $(cmd)`",
        )
        raise XoxoSyntaxError(diagnostic, src)
    diagnostic = Diagnostic(
        span_of(stmt, src),
        "an expression statement must be a call",
        COMMAND_HINT,
    )
    raise XoxoSyntaxError(diagnostic, src)


def check_function_side(expr: ast.expr, src: SourceFile, where: str) -> None:
    """Refuse `await`, `yield`, `yield from` and `:=` in ``expr``, which will be the
    body of a lambda (``where`` names the construct: "`$(…)`"). A lambda of the
    user's own is its own scope and is not looked into."""
    for node in _walk_outside_lambdas(expr):
        for kind, name in _FORBIDDEN.items():
            if isinstance(node, kind):
                message = f"`{name}` is not supported inside {where} yet"
                raise XoxoSyntaxError(Diagnostic(span_of(node, src), message), src)


def has_walrus(expr: ast.expr) -> bool:
    """Whether ``expr`` has a `:=` outside its lambdas."""
    return any(isinstance(n, ast.NamedExpr) for n in _walk_outside_lambdas(expr))


def _walk_outside_lambdas(node: ast.AST) -> list[ast.AST]:
    if isinstance(node, ast.Lambda):
        return []
    found = [node]
    for child in ast.iter_child_nodes(node):
        found += _walk_outside_lambdas(child)
    return found


def span_of(node: ast.AST, src: SourceFile) -> Span:
    """The source span of a node that carries source positions."""
    line, col = getattr(node, "lineno", 1), getattr(node, "col_offset", 0)
    end_line = getattr(node, "end_lineno", None) or line
    end_col = getattr(node, "end_col_offset", None)
    start = src.offset_of_utf8(line, col)
    end = start if end_col is None else src.offset_of_utf8(end_line, end_col)
    return Span(start, end)


_COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)


def free_it(node: ast.AST, *, bound: bool = False) -> bool:
    """Whether ``it`` occurs free in ``node`` (language reference, The function
    side): not bound by a lambda parameter or a comprehension target (nested value
    pipes are lowered first, to lambdas, so they bind it the same way)."""
    if isinstance(node, ast.Name):
        return node.id == "it" and isinstance(node.ctx, ast.Load) and not bound
    if isinstance(node, ast.Lambda):
        if (body := getattr(node, "xoxo_body", None)) is not None:  # ``bodies``
            return any(free_it(stmt, bound=bound) for stmt in body)
        args = node.args
        names = [a.arg for a in (*args.posonlyargs, *args.args, *args.kwonlyargs)]
        names += [a.arg for a in (args.vararg, args.kwarg) if a is not None]
        defaults = [*args.defaults, *(d for d in args.kw_defaults if d is not None)]
        inner = bound or "it" in names
        return any(free_it(d, bound=bound) for d in defaults) or free_it(
            node.body, bound=inner
        )
    if isinstance(node, _COMPREHENSIONS):
        targets = (
            n.id
            for g in node.generators
            for n in ast.walk(g.target)
            if isinstance(n, ast.Name)
        )
        inner = bound or "it" in targets
        first, *rest = node.generators
        outside = free_it(first.iter, bound=bound)
        inside = [first.ifs, *(g.ifs for g in rest), *([g.iter] for g in rest)]
        parts: list[ast.AST] = [i for group in inside for i in group]
        if isinstance(node, ast.DictComp):
            parts += [node.key, node.value]
        else:
            parts.append(node.elt)
        return outside or any(free_it(p, bound=inner) for p in parts)
    return any(free_it(c, bound=bound) for c in ast.iter_child_nodes(node))
