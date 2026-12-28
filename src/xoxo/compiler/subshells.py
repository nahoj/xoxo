"""What the body of a subshell (``bodies``) needs for its variables, which the layer of
the subshell holds (``runtime.variables``).

A body that exports, assigns by `$X = …` or deletes by `del $X` a local of a function
around it reads the layers before that local (``read_layers``): a closure would hide
what the subshell did. An exported local, and a local of a body, is read through the
layers, guarded as a global is (``guard``), by all but its own function: a subshell,
which may run any of them, has its own copy of it. A body's own locals start with the
value that the name has around the subshell, those that are inherited variables are
variables of the subshell, and a file that it sources reads and assigns them all, so it
starts with ``Ops.inherit`` of all that it binds (``inherit_locals``). Standard library
only.
"""

import ast
from collections.abc import Iterator

from xoxo.compiler import abi
from xoxo.compiler.exports import is_subshell
from xoxo.compiler.lower_u import call
from xoxo.compiler.scopes import Scope, Scopes, analyse
from xoxo.syntax.shell_names import is_shell_name

__all__ = ["body_locals", "inherit_locals", "is_private", "maybe", "read_layers"]


def is_private(name: str) -> bool:
    """A name of a subshell's body that is never an inherited variable."""
    return name == "_" or name.startswith("__") or is_shell_name(name)


def read_layers(tree: ast.Module, exported: set[tuple[int, str]]) -> None:
    """Rewrite ``tree`` in place, before the `$NAME` of a closure becomes the name;
    ``exported``: the names that are exported, each with the ``id`` of the function it
    is a local of (``exports.export_locals``)."""
    scopes = analyse(tree)
    names = _Names(scopes)
    written = {
        found for node in ast.walk(tree) if (found := names.written(node)) is not None
    }
    shared = exported | {
        (id(scope.node), name)
        for scope in scopes.scopes
        if is_subshell(scope)
        for name in body_locals(scope)
    }
    if written or shared:
        _Reads(names, written, shared).visit(tree)
        ast.fix_missing_locations(tree)


def body_locals(scope: Scope) -> set[str]:
    """The names that the body of a subshell, whose scope is ``scope``, binds."""
    own = scope.bound - scope.declared_global - scope.declared_nonlocal
    return {name for name in own - scope.parameters if not is_private(name)}


# A variable that a subshell's body writes and a function around it holds: the body's
# function and the scope that binds the name.
_Key = tuple[ast.AST, ast.AST, str]


class _Names:
    def __init__(self, scopes: Scopes) -> None:
        self.scopes = scopes

    def bodies(self, scope: Scope, binder: Scope) -> Iterator[ast.AST]:
        """The subshell bodies that stand between ``scope`` and ``binder``."""
        inner: Scope | None = scope
        while inner is not None and inner is not binder:
            if is_subshell(inner):
                yield inner.node
            inner = inner.parent

    def outer(self, node: ast.AST, name: str) -> Scope | None:
        """The function that ``name``, used by ``node``, is a local of, if any."""
        binder = self.scopes.binder(self.scopes.scope_of(node), name)
        return None if binder.kind == "module" else binder

    def written(self, node: ast.AST) -> _Key | None:
        """The key when ``node`` writes a variable of a function around a subshell:
        that of the innermost body."""
        match node:
            case ast.Subscript(
                slice=ast.Constant(str() as name), ctx=ast.Store() | ast.Del()
            ) if hasattr(node, "xoxo_env"):
                pass
            case ast.Call() if hasattr(node, "xoxo_copy"):
                name = node.xoxo_copy
            case _:
                return None
        binder = self.outer(node, name)
        if binder is None:
            return None
        scope = self.scopes.scope_of(node)
        body = next(self.bodies(scope, binder), None)
        return None if body is None else (body, binder.node, name)


class _Reads(ast.NodeTransformer):
    """Each read, `del` and `+=` of a written variable, in its body and what is defined
    there, goes through the layers; so does each read of a shared local (exported, or a
    body's) from another scope than its function, while the layers have something."""

    def __init__(
        self, names: _Names, written: set[_Key], shared: set[tuple[int, str]]
    ) -> None:
        self._names = names
        self._written = written
        self._shared = shared

    def _is_shared(self, node: ast.AST, name: str) -> bool:
        binder = self._names.outer(node, name)
        if binder is None or (id(binder.node), name) not in self._shared:
            return False
        scope = self._names.scopes.scope_of(node)
        return scope is not binder and name not in scope.declared_nonlocal

    def _read(
        self, node: ast.expr, name: str, method: str, *before: ast.expr
    ) -> ast.expr:
        """What the read ``node`` of ``name``, by ``Ops.method``, becomes."""
        if self._is_written(node, name):
            return self._op(method, name, node, *before)
        if not self._is_shared(node, name):
            return node
        layers = ast.Name(abi.LAYERS, ast.Load())
        guarded = ast.IfExp(layers, self._op(method, name, node, *before), node)
        for part in (guarded, layers):
            ast.copy_location(part, node)
        return guarded

    def _is_written(self, node: ast.AST, name: str) -> bool:
        binder = self._names.outer(node, name)
        if binder is None:
            return False
        scope = self._names.scopes.scope_of(node)
        return any(
            (body, binder.node, name) in self._written
            for body in self._names.bodies(scope, binder)
        )

    def _op(self, method: str, name: str, node: ast.AST, *before: ast.expr) -> ast.Call:
        """``Ops.method(*before, 'NAME', lambda: NAME)``, at ``node``."""
        arguments = ast.arguments([], [], None, [], [], None, [])
        local = ast.Lambda(arguments, ast.Name(name, ast.Load()))
        found = call(method, [*before, ast.Constant(name), local], [])
        for part in ast.walk(found):
            if not hasattr(part, "lineno"):
                ast.copy_location(part, node)
        return found

    def visit_Name(self, node: ast.Name) -> ast.expr:
        if isinstance(node.ctx, ast.Load):
            return self._read(node, node.id, abi.OWN)
        return node

    def visit_Lambda(self, node: ast.Lambda) -> ast.expr:
        # not the lambdas that give the local itself
        if not (hasattr(node, "xoxo_local_value") or hasattr(node, "xoxo_cell")):
            self.generic_visit(node)
        return node

    def visit_Call(self, node: ast.Call) -> ast.expr:
        if hasattr(node, "xoxo_copy"):  # its lambda gives the local itself
            return node
        self.generic_visit(node)
        return node

    def visit_Subscript(self, node: ast.Subscript) -> ast.expr:
        self.generic_visit(node)
        match node:
            case ast.Subscript(slice=ast.Constant(str() as name), ctx=ast.Load()) if (
                hasattr(node, "xoxo_env")
            ):
                return self._read(node, name, abi.OWN_ENV)
        return node

    def visit_Tuple(self, node: ast.Tuple) -> ast.expr:
        """A part of a word that reads `$NAME`."""
        self.generic_visit(node)
        match node:
            case ast.Tuple(elts=[_, ast.Constant(str() as name), *_]) if hasattr(
                node, "xoxo_env"
            ):
                part = ast.copy_location(ast.Tuple(node.elts, ast.Load()), node)
                found = self._read(node, name, abi.OWN_PART, part)
                if found is not node and self._may_have_none(node, name):
                    # the call itself for a written name, guarded for a shared one
                    _let_be_unset(found.body if isinstance(found, ast.IfExp) else found)
                return found
        return node

    def _may_have_none(self, node: ast.Tuple, name: str) -> bool:
        """Whether ``node`` is the `${NAME:-d}` of a local that may have no value
        (``compiler.variables``)."""
        match node.elts[0]:
            case ast.Constant("env_default"):
                binder = self._names.outer(node, name)
                return hasattr(node, "xoxo_maybe") or (
                    binder is not None and is_subshell(binder)
                )
        return False

    def visit_AugAssign(self, node: ast.AugAssign) -> ast.stmt | list[ast.stmt]:
        self.generic_visit(node)
        match node.target:
            case ast.Subscript(slice=ast.Constant(str() as name)) if hasattr(
                node.target, "xoxo_env"
            ) and self._is_written(node.target, name):
                seed = ast.Expr(self._op(abi.SEED, name, node.target))
                return [ast.copy_location(seed, node), node]
        return node

    def visit_Delete(self, node: ast.Delete) -> ast.stmt | list[ast.stmt]:
        self.generic_visit(node)
        found: list[ast.stmt] = []
        for target in node.targets:
            match target:
                case ast.Subscript(slice=ast.Constant(str() as name)) if hasattr(
                    target, "xoxo_env"
                ) and self._is_written(target, name):
                    drop = call(abi.DROP, [ast.Constant(name)], [])
                    for part in ast.walk(drop):
                        ast.copy_location(part, target)
                    found.append(ast.copy_location(ast.Expr(drop), node))
                case _:
                    found.append(ast.copy_location(ast.Delete([target]), node))
        return found


def _let_be_unset(read: ast.expr) -> None:
    """Make the lambda of ``read``, ``Ops.own_part(part, 'NAME', lambda: NAME)``,
    give None where NAME has no value."""
    assert isinstance(read, ast.Call)
    local = read.args[-1]
    assert isinstance(local, ast.Lambda)
    local.body = maybe(local.body)


def maybe(read: ast.expr) -> ast.expr:
    """``Ops.maybe(lambda: NAME)``, for ``read``, a read of NAME."""
    arguments = ast.arguments([], [], None, [], [], None, [])
    found = call(abi.MAYBE, [ast.Lambda(arguments, read)], [])
    for part in ast.walk(found):
        if not hasattr(part, "lineno"):
            ast.copy_location(part, read)
    return found


def inherit_locals(tree: ast.Module) -> None:
    """Start each subshell body that binds names with ``Ops.inherit`` of them."""
    for scope in analyse(tree).scopes:
        if not is_subshell(scope):
            continue
        node = scope.node
        assert isinstance(node, ast.FunctionDef)
        names = sorted(body_locals(scope))
        if not names:
            continue
        arguments = ast.arguments([], [], None, [], [], None, [])
        keywords = [
            ast.keyword(name, ast.Lambda(arguments, ast.Name(name, ast.Load())))
            for name in names
        ]
        outer: list[ast.expr] = []  # the table of the locals around (``bodies``)
        if any(a.arg == abi.OUTER for a in node.args.args):
            outer.append(ast.Name(abi.OUTER, ast.Load()))
        inherit = ast.Expr(call(abi.INHERIT, outer, keywords))
        for part in ast.walk(inherit):
            ast.copy_location(part, node)
        node.body.insert(0, inherit)
