"""xoxo AST to Python AST: P regions (ARCHITECTURE.md §9.1, §9.2).

A region is rewritten to Python text, parsed by ``ast.parse``, its positions moved back
to the xoxo source, and then each placeholder name is replaced by the lowering of the
hole it stands for (``lower_u`` for U forms):

    $ ls | wc    ->  __xh0__  ->  __xoxo__.run([...])
    $X = 'a'     ->  __xh0__ = 'a'  ->  __xoxo__.env['X'] = 'a'
    $?           ->  __xoxo__.last()
"""

import ast
import itertools
import re
from typing import TYPE_CHECKING

from xoxo.compiler import abi
from xoxo.compiler.lower_u import ULowering, call
from xoxo.compiler.posmap import map_syntax_error, remap
from xoxo.compiler.prewrite import Rewritten, rewrite
from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.nodes import (
    Capture,
    EnvRef,
    Hole,
    Module,
    PRegion,
    ResultForm,
    StatusRef,
    UList,
)
from xoxo.syntax.source import SourceFile

if TYPE_CHECKING:
    from collections.abc import Iterator

_PLACEHOLDER = re.compile(r"__xh\d+__")


def lower_module(mod: Module, src: SourceFile, *, interactive: bool) -> ast.Module:
    """Lower a parsed module to a Python module (not yet compiled).

    ``interactive`` has no effect until failure rules exist (milestone M6): every
    statement is lowered as an interactive top-level one.
    """
    tree = _Lowering(src).region(mod.body)
    assert isinstance(tree, ast.Module)
    return tree


class _Lowering:
    """The lowering of one compilation: the placeholder counter is shared by all of
    its regions."""

    def __init__(self, src: SourceFile) -> None:
        self.src = src
        self.u = ULowering(src, self.expression)
        self.names: Iterator[int] = itertools.count()

    def region(self, region: PRegion) -> ast.AST:
        """Rewrite, parse, move to source positions, substitute the holes."""
        rewritten = rewrite(region, self.names)
        tree = self._parse(rewritten, region)
        return _Substitution(self, rewritten).visit(tree)

    def expression(self, region: PRegion) -> ast.expr:
        """The expression of an `expr` region (`@(X)`)."""
        tree = self.region(region)
        assert isinstance(tree, ast.Expression)
        return tree.body

    def _parse(self, rewritten: Rewritten, region: PRegion) -> ast.AST:
        generated = SourceFile("<rewritten>", rewritten.text)
        try:
            if region.kind == "module":
                tree: ast.AST = ast.parse(rewritten.text)
            else:
                tree = ast.parse(rewritten.text, mode="eval")
        except SyntaxError as error:
            names = {
                name: self.src.text[hole.span.start : hole.span.end]
                for name, hole in rewritten.holes.items()
            }
            raise map_syntax_error(
                error, rewritten.posmap, generated, self.src, names
            ) from None
        remap(tree, rewritten.posmap, generated, self.src)
        return tree

    def hole(self, hole: Hole, context: ast.expr_context) -> ast.expr:
        """The expression that a hole stands for, in a Load, Store or Del position."""
        node = hole.node
        if isinstance(node, EnvRef):
            env = ast.Attribute(ast.Name(abi.OPS, ast.Load()), abi.ENV, ast.Load())
            target = ast.Subscript(env, ast.Constant(node.name), context)
            return self.u.at(target, hole.span)
        if not isinstance(context, ast.Load):
            verb = "assign to" if isinstance(context, ast.Store) else "delete"
            raise self.error(hole, f"cannot {verb} `{self._source_of(hole)}`")
        if isinstance(node, StatusRef):
            return self.u.at(call(abi.LAST, [], []), hole.span)
        if isinstance(node, UList):
            return self.u.ulist(node)
        if isinstance(node, Capture):
            return self.u.capture(node)
        if isinstance(node, ResultForm):
            return self.u.ulist(node.body)
        raise self.u.unsupported(hole.span, "this form")

    def _source_of(self, hole: Hole) -> str:
        return self.src.text[hole.span.start : hole.span.end]

    def error(self, hole: Hole, message: str) -> XoxoSyntaxError:
        return XoxoSyntaxError(Diagnostic(hole.span, message), self.src)


class _Substitution(ast.NodeTransformer):
    """Replaces each placeholder name by its hole, and refuses any left elsewhere."""

    def __init__(self, lowering: _Lowering, rewritten: Rewritten) -> None:
        self._lowering = lowering
        self._holes = rewritten.holes

    def visit(self, node: ast.AST) -> ast.AST:
        result = super().visit(node)
        self._refuse_leftovers(result)
        return result  # type: ignore[no-any-return]

    def visit_Name(self, node: ast.Name) -> ast.AST:
        hole = self._holes.get(node.id)
        if hole is None:
            return node
        return self._lowering.hole(hole, node.ctx)

    def _refuse_leftovers(self, node: ast.AST) -> None:
        """A placeholder in a keyword, a parameter, an attribute or an import name has
        nowhere to go (A§9.2)."""
        if isinstance(node, ast.Constant):
            return  # a string of the user's own
        for _, value in ast.iter_fields(node):
            for text in value if isinstance(value, list) else [value]:
                if not isinstance(text, str):
                    continue
                found = _PLACEHOLDER.search(text)
                if found and (hole := self._holes.get(found[0])) is not None:
                    message = "a xoxo form cannot be used here"
                    raise self._lowering.error(hole, message)
