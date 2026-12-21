"""What a lowered tree needs for the session's globals to be environment variables.

`del x` of a global is followed by ``Ops.unset('x')``: the name is then no variable
any more. Every other way of binding a name needs nothing, as the environment reads
the namespace (``runtime.variables``). Standard library only.
"""

import ast

from xoxo.compiler import abi
from xoxo.compiler.lower_u import call
from xoxo.compiler.scopes import Scopes, analyse

__all__ = ["rewrite_variables"]


def rewrite_variables(tree: ast.Module) -> None:
    """Rewrite ``tree``, the lowering of a module, in place."""
    if any(isinstance(node, ast.Delete) for node in ast.walk(tree)):
        _Deletions(analyse(tree)).visit(tree)
        ast.fix_missing_locations(tree)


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
