"""Exported locals: `$X = v` of a local, `export X` and `local -x X`.

In a function where `X` is local or a closure, the lowering's write of the environment
becomes `X = v` followed by ``Ops.export('X', lambda: X)``, and the body of the function
runs in ``Ops.exports()``, the layer that holds what it exports. A `{ … }` with
statements is part of the function around it. A subshell's body is not: there, the
write of a name from outside it stays one of the environment, and what the body exports
of its own goes to the subshell's layer, which the body needs no ``Ops.exports()`` for.

After `&&` or `||`, `export` is an argument of ``Ops.assigned``: each item is rewritten
there as the statement would be, as expressions, with `(X := v)` for the assignment.

`export X` exports the local or the closure that `X` is; else it is
``Ops.export_name('X')``, which flags the global. `local -x X` makes `X` a local of the
function and exports it, assigned or not. The value of `local -x X = v` reads the `X`
around: ``Ops.before`` gives it to a local that has none yet, unless the function is a
subshell's body, which starts with it anyway (``subshells``), or `X` is a local of a
function around, which the local hides.

A generator or an `async` function cannot: a `XoxoSyntaxError`. Standard library only.
"""

import ast
from collections.abc import Iterator

from xoxo.compiler import abi
from xoxo.compiler.checks import span_of
from xoxo.compiler.lower_u import call
from xoxo.compiler.scopes import Scope, Scopes, analyse
from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.shell_names import is_shell_name
from xoxo.syntax.source import SourceFile

__all__ = ["export_locals", "in_environment", "is_subshell"]

_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


def is_subshell(scope: Scope) -> bool:
    """Whether ``scope`` is the function of a subshell's body (``bodies``)."""
    return hasattr(scope.node, "xoxo_subshell")


def _is_block(scope: Scope) -> bool:
    return hasattr(scope.node, "xoxo_block")


def in_environment(scopes: Scopes, node: ast.AST, name: str) -> bool:
    """Whether ``name``, used by ``node``, is the environment's variable."""
    if not is_shell_name(name):
        return False
    binder = scopes.binder(scopes.scope_of(node), name)
    return binder.kind == "module" or (
        is_subshell(binder) and name not in binder.parameters
    )


def _written(node: ast.AST) -> str | None:
    """The NAME when ``node`` is the lowering's target of `$NAME = …` or of
    `local -x NAME = …`."""
    match node:
        case ast.Subscript(slice=ast.Constant(str() as name), ctx=ast.Store()):
            return name if hasattr(node, "xoxo_env") else None
        case ast.Name(id=name, ctx=ast.Store()):
            return name if hasattr(node, "xoxo_local") else None
    return None


def export_locals(tree: ast.Module, src: SourceFile) -> set[tuple[int, str]]:
    """Rewrite ``tree``, the lowering of the module ``src``, in place; the names that
    are exported, each with the ``id`` of the function it is a local of."""
    if not any(
        _written(node) is not None or hasattr(node, "xoxo_export")
        for node in ast.walk(tree)
    ):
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

    def visit_Expr(self, node: ast.Expr) -> ast.stmt | list[ast.stmt]:
        """`export NAME` or `local -x NAME`, with no value: a marked read of
        `$NAME`."""
        self.generic_visit(node)
        marker = node.value
        how = getattr(marker, "xoxo_export", None)
        if how is None:
            return node
        assert isinstance(marker, ast.Subscript)
        name = _marked(marker)
        if how == "local":
            if not self._declare(marker, name):  # the environment's: exported
                return ast.copy_location(ast.Pass(), node)
            return ast.copy_location(ast.Expr(self._export_call(marker, name)), node)
        return [
            ast.copy_location(ast.Expr(value), node)
            for value in self._named(marker, name)
        ]

    def visit_Call(self, node: ast.Call) -> ast.Call:
        """The items of an `export` after `&&` or `||`."""
        self.generic_visit(node)
        if not any(hasattr(item, "xoxo_export") for item in node.args):
            return node
        values: list[ast.expr] = []
        for item in node.args:
            match item:
                case ast.Subscript():
                    values += self._named(item, _marked(item))
                case ast.Call(args=[ast.Constant(str() as name), value]):
                    values += self._valued(item, name, value)
        node.args = values
        return node

    def _valued(self, item: ast.Call, name: str, value: ast.expr) -> list[ast.expr]:
        """``item``, the write of `$NAME` that an `export NAME=word` operand is, or
        the assignment and the export of the local ``name``."""
        if not self._export(item, name):
            return [item]
        target = ast.copy_location(ast.Name(name, ast.Store()), item)
        assign = ast.copy_location(ast.NamedExpr(target, value), item)
        assign.xoxo_assign = True  # type: ignore[attr-defined]  # `variables`
        return [assign, self._export_call(item, name)]

    def _named(self, marker: ast.Subscript, name: str) -> list[ast.expr]:
        """What `export NAME`, with no value, evaluates."""
        scope = self._scopes.scope_of(marker)
        if self._scopes.kind(scope, name) == "global" or in_environment(
            self._scopes, marker, name
        ):
            args: list[ast.expr] = [ast.copy_location(ast.Constant(name), marker)]
            return [ast.copy_location(call(abi.EXPORT_NAME, args, []), marker)]
        binder = self._scopes.binder(scope, name)
        if binder.kind == "class":
            raise self._error(
                marker, "`export` of a class variable: not implemented yet"
            )
        read = ast.copy_location(ast.Name(name, ast.Load()), marker)
        if _crosses_subshell(scope, binder):  # a copy, in the subshell's layer
            value = ast.copy_location(ast.Lambda(_no_arguments(), read), marker)
            args = [ast.copy_location(ast.Constant(name), marker), value]
            copy = ast.copy_location(call(abi.EXPORT_NAME, args, []), marker)
            copy.xoxo_copy = name  # type: ignore[attr-defined]
            return [copy]
        self._layer(scope, binder, marker, name)
        # read first: one with no value raises Python's `UnboundLocalError`
        return [read, self._export_call(marker, name)]

    def visit_Assign(self, node: ast.Assign) -> list[ast.stmt]:
        self.generic_visit(node)
        declared = [
            target
            for target in node.targets
            if isinstance(target, ast.Name) and hasattr(target, "xoxo_local")
        ]
        found: list[ast.stmt] = []
        node.targets = [self._target(target, found) for target in node.targets]
        before = [
            stmt
            for target in declared
            if (stmt := self._before(target, node.value)) is not None
        ]
        return [*before, node, *found]

    def _before(self, target: ast.Name, value: ast.expr) -> ast.stmt | None:
        """``Ops.before('NAME', lambda: NAME)``, for ``value`` to read the `NAME`
        around, where that is no local of a function; marks its `${NAME:-d}`, whose
        local may still have no value."""
        name = target.id
        holder = _function_of(self._scopes.scope_of(target))
        assert holder is not None and holder.parent is not None  # `_declare`
        if (
            is_subshell(holder)
            or self._scopes.binder(holder.parent, name).kind != "module"
        ):
            return None
        for node in ast.walk(value):
            match node:
                case ast.Tuple(elts=[_, ast.Constant(found), *_]) if found == name:
                    node.xoxo_maybe = True  # type: ignore[attr-defined]  # `variables`
        lambda_ = ast.Lambda(_no_arguments(), ast.Name(name, ast.Load()))
        lambda_.xoxo_cell = True  # type: ignore[attr-defined]  # not a read
        arguments: list[ast.expr] = [ast.Constant(name), lambda_]
        stmt = ast.Expr(call(abi.BEFORE, arguments, []))
        for part in ast.walk(stmt):
            ast.copy_location(part, target)
        return stmt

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
                check = self._declare if isinstance(target, ast.Name) else self._export
                if check(target, name):
                    export = ast.Expr(self._export_call(target, name))
                    found.append(ast.copy_location(export, target))
                    return ast.copy_location(ast.Name(name, ast.Store()), target)
        return target

    def _export_call(self, node: ast.expr, name: str) -> ast.expr:
        """``Ops.export('NAME', lambda: NAME)``, at ``node``."""
        lambda_ = ast.Lambda(_no_arguments(), ast.Name(name, ast.Load()))
        lambda_.xoxo_cell = True  # type: ignore[attr-defined]  # not a read
        arguments: list[ast.expr] = [ast.Constant(name), lambda_]
        return ast.copy_location(call(abi.EXPORT, arguments, []), node)

    def _export(self, node: ast.expr, name: str) -> bool:
        """Whether ``node``, a `$NAME` that is assigned, exports a local; notes what
        the functions around it then need."""
        scope = self._scopes.scope_of(node)
        kind = self._scopes.kind(scope, name)
        if kind == "global" or in_environment(self._scopes, node, name):
            return False
        binder = self._scopes.binder(scope, name)
        if binder.kind != "function" or _crosses_subshell(scope, binder):
            return False
        self._layer(scope, binder, node, name)
        if kind == "free" and name not in scope.declared_nonlocal:
            self._nonlocals.setdefault(scope.node, set()).add(name)
        return True

    def _declare(self, node: ast.expr, name: str) -> bool:
        """``_export`` for `local -x`, whose name must be a local of the function;
        False for one that is the environment's in a subshell."""
        scope = self._scopes.scope_of(node)
        holder = _function_of(scope)
        if holder is None:
            raise self._error(
                node,
                "`local -x` is for the locals of a function",
                f"`export {name} …`",
            )
        for declared, names in (
            ("global", holder.declared_global),
            ("nonlocal", holder.declared_nonlocal),
        ):
            if name in names:
                raise self._error(
                    node,
                    f"`{name}` is declared `{declared}` here: it is no local",
                    f"`export {name} …`",
                )
        if in_environment(self._scopes, node, name):
            return False
        self._layer(scope, holder, node, name)
        return True

    def _layer(self, scope: Scope, binder: Scope, node: ast.expr, name: str) -> None:
        """Note that ``node``, in ``scope``, exports the local ``name`` of
        ``binder``."""
        inner: Scope | None = scope
        while inner is not None and (inner.kind == "class" or _is_block(inner)):
            if _is_block(inner):
                self._layers[inner.node] = True
            inner = inner.parent
        assert inner is not None and inner.kind == "function"
        self._refuse_suspended(inner, node, name)
        if not is_subshell(inner):  # the subshell's own layer takes it
            self._layers[inner.node] = False
        self.exported.add((id(binder.node), name))

    def _error(
        self, node: ast.expr, message: str, hint: str | None = None
    ) -> XoxoSyntaxError:
        diagnostic = Diagnostic(span_of(node, self._src), message, hint)
        return XoxoSyntaxError(diagnostic, self._src)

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


def _no_arguments() -> ast.arguments:
    return ast.arguments([], [], None, [], [], None, [])


def _marked(marker: ast.Subscript) -> str:
    """The NAME of the marked read of `$NAME`."""
    assert isinstance(marker.slice, ast.Constant)
    assert isinstance(marker.slice.value, str)
    return marker.slice.value


def _function_of(scope: Scope) -> Scope | None:
    """The function whose locals are those of ``scope``, a `{ … }` being part of the
    one around it; None at the top level and in a class body."""
    found: Scope | None = scope
    while found is not None and _is_block(found):
        found = found.parent
    return found if found is not None and found.kind == "function" else None


def _crosses_subshell(scope: Scope, binder: Scope) -> bool:
    """Whether a subshell's body stands between ``scope`` and ``binder``."""
    inner: Scope | None = scope
    while inner is not None and inner is not binder:
        if is_subshell(inner):
            return True
        inner = inner.parent
    return False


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
