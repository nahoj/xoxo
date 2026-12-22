"""What a lowered tree needs for Python names and shell variables to be one thing.

The lowering marks, with ``xoxo_env``, what stands for a read or a `del` of a
`$NAME`: a subscript of ``__xoxo__.env``, and the `("env", …)` part of a word. Where
NAME is a local or a closure, it becomes the Python name itself, so that `$x` and `x`
are looked up the same way; elsewhere the runtime looks it up (``runtime.variables``).

`del x` of a global is followed by ``Ops.unset('x')``: the name is then no variable
any more. Every other way of binding a name needs nothing, as the environment reads
the namespace. Standard library only.
"""

import ast

from xoxo.compiler import abi
from xoxo.compiler.lower_u import call
from xoxo.compiler.scopes import Scopes, analyse

__all__ = ["env_name", "rewrite_variables"]

# The part of a word that reads a local, by the one that reads the environment.
_LOCAL_PARTS = {"env": "var", "env_default": "var_default"}


def env_name(node: ast.AST) -> str | None:
    """The NAME of the `$NAME` that ``node``, marked by the lowering, reads or
    deletes; None for any other node."""
    if not hasattr(node, "xoxo_env"):
        return None
    match node:
        case ast.Subscript(
            slice=ast.Constant(str() as name), ctx=ast.Load() | ast.Del()
        ):
            return name
        case ast.Tuple(elts=[_, ast.Constant(str() as name), *_]):
            return name
    return None


def rewrite_variables(tree: ast.Module) -> None:
    """Rewrite ``tree``, the lowering of a module, in place."""
    if any(env_name(node) is not None for node in ast.walk(tree)):
        _Locals(analyse(tree)).visit(tree)
        ast.fix_missing_locations(tree)
    # after `_Locals`: a `del $x` that became `del x` makes `x` a local
    if any(isinstance(node, ast.Delete) for node in ast.walk(tree)):
        _Deletions(analyse(tree)).visit(tree)
        ast.fix_missing_locations(tree)


class _Locals(ast.NodeTransformer):
    """A `$NAME` of a local or a closure is the name."""

    def __init__(self, scopes: Scopes) -> None:
        self._scopes = scopes

    def _local(self, node: ast.AST) -> str | None:
        """The name that ``node`` stands for, when it is not a global."""
        name = env_name(node)
        if name is None:
            return None
        scope = self._scopes.scope_of(node)
        return name if self._scopes.kind(scope, name) != "global" else None

    def visit_Subscript(self, node: ast.Subscript) -> ast.expr:
        self.generic_visit(node)
        if name := self._local(node):
            return ast.copy_location(ast.Name(name, node.ctx), node)
        return node

    def visit_Tuple(self, node: ast.Tuple) -> ast.expr:
        self.generic_visit(node)
        if name := self._local(node):
            part, written, *default = node.elts
            assert isinstance(part, ast.Constant) and isinstance(part.value, str)
            kind = ast.copy_location(ast.Constant(_LOCAL_PARTS[part.value]), part)
            value = ast.copy_location(ast.Name(name, ast.Load()), node)
            node.elts = [kind, written, value, *default]
        return node


def _targets(targets: list[ast.expr]) -> list[ast.expr]:
    """What `del` deletes, in order: `del (a, [b, c])` is `del a, b, c`."""
    found: list[ast.expr] = []
    for target in targets:
        if isinstance(target, ast.Tuple | ast.List):
            found += _targets(target.elts)
        else:
            found.append(target)
    return found


class _Deletions(ast.NodeTransformer):
    def __init__(self, scopes: Scopes) -> None:
        self._scopes = scopes

    def _global(self, target: ast.expr) -> str | None:
        """The name of ``target`` when it is a global."""
        if not isinstance(target, ast.Name):
            return None
        scope = self._scopes.scope_of(target)
        return target.id if self._scopes.kind(scope, target.id) == "global" else None

    def visit_Delete(self, node: ast.Delete) -> ast.stmt | list[ast.stmt]:
        targets = _targets(node.targets)
        if all(self._global(target) is None for target in targets):
            return node
        # one `del` per target: one that raises leaves those before it unset too
        found: list[ast.stmt] = []
        for target in targets:
            found.append(ast.copy_location(ast.Delete([target]), node))
            if name := self._global(target):
                unset = ast.Expr(call(abi.UNSET, [ast.Constant(name)], []))
                found.append(ast.copy_location(unset, node))
        return found
