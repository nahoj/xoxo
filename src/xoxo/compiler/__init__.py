"""xoxo AST to Python AST to code. Standard library and ``syntax`` only."""

import ast
import linecache
from types import CodeType

from xoxo.compiler.lower import lower_module
from xoxo.syntax import SourceFile, parse

__all__ = ["compile_xoxo"]


def compile_xoxo(src: SourceFile, *, interactive: bool) -> CodeType:
    """Compile xoxo source to a code object; raises ``XoxoSyntaxError``.

    The source is registered in ``linecache`` under its name, so tracebacks show xoxo
    lines (ARCHITECTURE.md §9.1).
    """
    tree = lower_module(parse(src), src, interactive=interactive)
    ast.fix_missing_locations(tree)
    code = compile(tree, src.name, "exec")
    _register_source(src)
    return code


def _register_source(src: SourceFile) -> None:
    lines = [line + "\n" for line in src.text.split("\n")]
    if src.text.endswith("\n") or not src.text:
        lines.pop()
    # An `mtime` of None keeps the entry through `linecache.checkcache`.
    linecache.cache[src.name] = (len(src.text), None, lines, src.name)
