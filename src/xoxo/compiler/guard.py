"""Reads of globals that an export can hide.

An exported local of a calling function, or a `swap`, comes before the globals
(``runtime.variables``), so each read of a name whose scope is the module's, builtins
included, becomes `__xoxo__.read('x') if __xoxo_n__ and __xoxo__.hides('x') else x`:
while nothing is exported it costs the test of a global, and Python's own read, with
its errors, stays for a name that no export holds. It comes last, after every other
rewriting; `--dump python` shows the tree without it. Standard library only.
"""

import ast

from xoxo.compiler import abi
from xoxo.compiler.lower_u import call
from xoxo.compiler.scopes import Scopes, analyse

__all__ = ["guard_reads"]


def guard_reads(tree: ast.Module) -> None:
    """Rewrite ``tree``, the lowering of a module or an alias, in place."""
    _Guard(analyse(tree)).visit(tree)
    ast.fix_missing_locations(tree)


class _Guard(ast.NodeTransformer):
    """Left as they are: xoxo's own and dunder names, annotations and type parameters
    (Python reads them lazily, or as text), and patterns, where no expression may
    stand."""

    def __init__(self, scopes: Scopes) -> None:
        self._scopes = scopes

    def visit_Name(self, node: ast.Name) -> ast.expr:
        name = node.id
        if (
            not isinstance(node.ctx, ast.Load)
            or name.startswith("__")
            or self._scopes.kind(self._scopes.scope_of(node), name) != "global"
        ):
            return node
        key: list[ast.expr] = [ast.Constant(name)]
        hidden = ast.BoolOp(
            ast.And(),
            [ast.Name(abi.LAYERS, ast.Load()), call(abi.HIDES, key, [])],
        )
        guarded = ast.IfExp(hidden, call(abi.READ, key, []), node)
        for part in ast.walk(guarded):  # the carets of an error are the name's
            ast.copy_location(part, node)
        return guarded

    def visit_arg(self, node: ast.arg) -> ast.arg:
        return node

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.stmt:
        node.decorator_list = [self.visit(item) for item in node.decorator_list]
        node.args = self.visit(node.args)  # the defaults
        node.body = [self.visit(stmt) for stmt in node.body]
        return node

    visit_AsyncFunctionDef = visit_FunctionDef  # type: ignore[assignment]

    def visit_ClassDef(self, node: ast.ClassDef) -> ast.stmt:
        node.decorator_list = [self.visit(item) for item in node.decorator_list]
        node.bases = [self.visit(item) for item in node.bases]
        node.keywords = [self.visit(item) for item in node.keywords]
        node.body = [self.visit(stmt) for stmt in node.body]
        return node

    def visit_AnnAssign(self, node: ast.AnnAssign) -> ast.stmt:
        node.target = self.visit(node.target)
        if node.value is not None:
            node.value = self.visit(node.value)
        return node

    def visit_TypeAlias(self, node: ast.TypeAlias) -> ast.stmt:
        return node

    def generic_visit(self, node: ast.AST) -> ast.AST:
        if isinstance(node, ast.pattern):
            return node
        return super().generic_visit(node)
