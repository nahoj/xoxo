"""`$X = v` of a local: an exported local.

In a function where `X` is local or a closure, the lowering's write of the environment
becomes `X = v` followed by ``Ops.export('X', lambda: X)``, and the body of the function
runs in ``Ops.exports()``, the layer that holds what it exports. A `{ … }` with
statements is part of the function around it. A subshell's body is not: there, the
write of a name from outside it stays one of the environment.

A generator or an `async` function cannot: a `XoxoSyntaxError`. Standard library only.
"""

import ast
from collections.abc import Iterator

from xoxo.compiler import abi
from xoxo.compiler.checks import span_of
from xoxo.compiler.lower_u import call
from xoxo.compiler.scopes import Scope, Scopes, analyse
from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.source import SourceFile

__all__ = ["export_locals", "is_subshell"]

_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


def is_subshell(scope: Scope) -> bool:
    """Whether ``scope`` is the function of a subshell's body (``bodies``)."""
    return hasattr(scope.node, "xoxo_subshell")


def _is_block(scope: Scope) -> bool:
    return hasattr(scope.node, "xoxo_block")


def _written(node: ast.AST) -> str | None:
    """The NAME when ``node`` is the lowering's target of `$NAME = …`."""
    match node:
        case ast.Subscript(slice=ast.Constant(str() as name), ctx=ast.Store()):
            return name if hasattr(node, "xoxo_env") else None
    return None


def export_locals(tree: ast.Module, src: SourceFile) -> set[tuple[int, str]]:
    """Rewrite ``tree``, the lowering of the module ``src``, in place; the names that
    are exported, each with the ``id`` of the function it is a local of."""
    if not any(_written(node) is not None for node in ast.walk(tree)):
        return set()
    exports = _Exports(analyse(tree), src)
    exports.visit(tree)
    exports.finish()
    ast.fix_missing_locations(tree)
    return exports.exported


class _Exports(ast.NodeTransformer):
    def __init__(self, scopes: Scopes, src: SourceFile) -> None:
        self._scopes = scopes
        self._src = src
        self.exported: set[tuple[int, str]] = set()
        # The functions that need a layer, and whether each is a `{ … }`'s.
        self._layers: dict[ast.AST, bool] = {}
        # The closures each function or class body assigns: to declare `nonlocal`.
        self._nonlocals: dict[ast.AST, set[str]] = {}

    def visit_Assign(self, node: ast.Assign) -> list[ast.stmt]:
        self.generic_visit(node)
        found: list[ast.stmt] = []
        node.targets = [self._target(target, found) for target in node.targets]
        return [node, *found]

    def visit_AugAssign(self, node: ast.AugAssign) -> list[ast.stmt]:
        self.generic_visit(node)
        found: list[ast.stmt] = []
        node.target = self._target(node.target, found)  # type: ignore[assignment]
        return [node, *found]

    def visit_AnnAssign(self, node: ast.AnnAssign) -> list[ast.stmt]:
        self.generic_visit(node)
        found: list[ast.stmt] = []
        if node.value is not None:
            node.target = self._target(node.target, found)  # type: ignore[assignment]
            if found:
                node.simple = 0
        return [node, *found]

    def visit_For(self, node: ast.For) -> ast.stmt:
        self.generic_visit(node)
        found: list[ast.stmt] = []
        node.target = self._target(node.target, found)
        node.body[:0] = found
        return node

    visit_AsyncFor = visit_For  # type: ignore[assignment]

    def visit_With(self, node: ast.With) -> ast.stmt:
        self.generic_visit(node)
        found: list[ast.stmt] = []
        for item in node.items:
            if item.optional_vars is not None:
                item.optional_vars = self._target(item.optional_vars, found)
        node.body[:0] = found
        return node

    visit_AsyncWith = visit_With  # type: ignore[assignment]

    def _target(self, target: ast.expr, found: list[ast.stmt]) -> ast.expr:
        """``target`` with each `$X` of a local made the name, its export added to
        ``found``."""
        match target:
            case ast.Tuple() | ast.List():
                target.elts = [self._target(item, found) for item in target.elts]
            case ast.Starred():
                target.value = self._target(target.value, found)
            case _ if (name := _written(target)) is not None:
                if self._export(target, name):
                    lambda_ = ast.Lambda(
                        ast.arguments([], [], None, [], [], None, []),
                        ast.Name(name, ast.Load()),
                    )
                    arguments: list[ast.expr] = [ast.Constant(name), lambda_]
                    export = ast.Expr(call(abi.EXPORT, arguments, []))
                    found.append(ast.copy_location(export, target))
                    return ast.copy_location(ast.Name(name, ast.Store()), target)
        return target

    def _export(self, node: ast.expr, name: str) -> bool:
        """Whether ``node``, a `$NAME` that is assigned, exports a local; notes what
        the functions around it then need."""
        scope = self._scopes.scope_of(node)
        kind = self._scopes.kind(scope, name)
        if kind == "global":
            return False
        binder = self._scopes.binder(scope, name)
        if binder.kind != "function":
            return False
        inner: Scope | None = scope
        while inner is not None and inner is not binder:
            if is_subshell(inner):
                return False
            inner = inner.parent
        holder: Scope | None = scope
        while holder is not None and (holder.kind == "class" or _is_block(holder)):
            if _is_block(holder):
                self._layers[holder.node] = True
            holder = holder.parent
        assert holder is not None and holder.kind == "function"
        self._refuse_suspended(holder, node, name)
        self._layers[holder.node] = False
        if kind == "free" and name not in scope.declared_nonlocal:
            self._nonlocals.setdefault(scope.node, set()).add(name)
        self.exported.add((id(binder.node), name))
        return True

    def _refuse_suspended(self, holder: Scope, node: ast.expr, name: str) -> None:
        function = holder.node
        assert isinstance(function, _FUNCTIONS)
        if isinstance(function, ast.AsyncFunctionDef):
            what, word = "an `async` function", "await"
        elif any(
            isinstance(found, ast.Yield | ast.YieldFrom)
            for stmt in function.body
            for found in _own(stmt)
        ):
            what, word = "a generator", "yield"
        else:
            return
        diagnostic = Diagnostic(
            span_of(node, self._src),
            f"{what} cannot export a local: the value would leak at each `{word}`",
            f"`@.env.swap({name}=…)`",
        )
        raise XoxoSyntaxError(diagnostic, self._src)

    def finish(self) -> None:
        """Declare the closures, then give the functions their layers."""
        for node, names in self._nonlocals.items():
            assert isinstance(node, (*_FUNCTIONS, ast.ClassDef))
            declaration = ast.copy_location(ast.Nonlocal(sorted(names)), node.body[0])
            node.body.insert(_after_docstring(node.body), declaration)
        for node, inside in self._layers.items():
            assert isinstance(node, _FUNCTIONS)
            at = _after_docstring(node.body)
            arguments: list[ast.expr] = [ast.Constant(True)] if inside else []
            layer = ast.withitem(call(abi.EXPORTS, arguments, []))
            body = node.body[at:]
            node.body[at:] = [ast.copy_location(ast.With([layer], body), body[0])]


def _after_docstring(body: list[ast.stmt]) -> int:
    match body[0]:
        case ast.Expr(ast.Constant(str())):
            return 1
    return 0


def _own(node: ast.AST) -> Iterator[ast.AST]:
    """``node`` and what is in it, the functions aside."""
    if isinstance(node, (*_FUNCTIONS, ast.Lambda)):
        return
    yield node
    for child in ast.iter_child_nodes(node):
        yield from _own(child)
