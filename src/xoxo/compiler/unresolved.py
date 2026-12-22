"""The names that a module reads and does not bind: a run would take them from the
environment, or find them nowhere (for editors; a run does not ask).

It reads the lowered tree, before ``variables`` rewrites it. To what Python's scopes
say (``Scopes.unresolved``) it adds xoxo's ways to bind a name: `$NAME = …` and the
like, and a `source…` command, which may bind anything. Standard library and ``syntax``
only.
"""

import ast
from collections.abc import Collection

from xoxo.compiler import abi
from xoxo.compiler.checks import span_of
from xoxo.compiler.scopes import analyse
from xoxo.syntax.source import SourceFile, Span

__all__ = ["unresolved_names"]


def unresolved_names(
    tree: ast.Module, src: SourceFile, provided: Collection[str]
) -> list[tuple[str, Span]]:
    """Each read of such a name in ``tree``, the lowering of ``src``, and its span;
    ``provided``: the names that the session defines."""
    nodes = list(ast.walk(tree))
    if any(map(_sources, nodes)):
        return []
    written = {name for node in nodes if (name := _written(node)) is not None}
    found = analyse(tree).unresolved(written | set(provided))
    return [(node.id, span_of(node, src)) for node in found]


def _written(node: ast.AST) -> str | None:
    """The NAME of the `$NAME` that ``node`` assigns."""
    match node:
        case ast.Subscript(slice=ast.Constant(str() as name), ctx=ast.Store()) if (
            hasattr(node, "xoxo_env")
        ):
            return name
    return None


def _sources(node: ast.AST) -> bool:
    """Whether ``node`` is a command `source`, `source-bash`, etc."""
    match node:
        case ast.Call(
            func=ast.Attribute(value=ast.Name(id=abi.OPS), attr=abi.CMD),
            args=[ast.List(elts=[ast.Constant(str() as command), *_]), *_],
        ):
            return command == "source" or command.startswith("source-")
    return False
