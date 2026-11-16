"""xoxo AST to Python AST (ARCHITECTURE.md §9).

Only U statements made of literal pipelines are lowered so far:

    ls -la | grep py  ->  __xoxo__.run([__xoxo__.cmd(['ls', '-la']),
                                        __xoxo__.cmd(['grep', 'py'])], joins=('|',))
"""

import ast

from xoxo.compiler import abi
from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.nodes import (
    Group,
    Hole,
    Lit,
    Module,
    PRegion,
    UCommand,
    UList,
    UPipeline,
    Word,
)
from xoxo.syntax.source import SourceFile, Span


def lower_module(mod: Module, src: SourceFile, *, interactive: bool) -> ast.Module:
    """Lower a parsed module to a Python module (not yet located or compiled).

    ``interactive`` has no effect until failure rules exist (milestone M6): every
    statement is lowered as an interactive top-level one.
    """
    return _Lowering(src).module(mod)


class _Lowering:
    def __init__(self, src: SourceFile) -> None:
        self.src = src

    def _unsupported(self, span: Span, what: str) -> XoxoSyntaxError:
        return XoxoSyntaxError(
            Diagnostic(span, f"{what}: not implemented yet"), self.src
        )

    def _at[N: ast.expr | ast.stmt](self, node: N, span: Span) -> N:
        """Give ``node`` the source location of ``span`` (columns are UTF-8 bytes)."""
        start, end = span.start, span.end
        node.lineno, _ = self.src.line_col(start)
        node.end_lineno, _ = self.src.line_col(end)
        node.col_offset = self.src.utf8_col(start)
        node.end_col_offset = self.src.utf8_col(end)
        return node

    def module(self, mod: Module) -> ast.Module:
        body: list[ast.stmt] = []
        for piece in mod.body.pieces:
            if isinstance(piece, Hole) and isinstance(piece.node, UList):
                body.append(self._statement(piece.node))
            elif isinstance(piece, Hole):
                raise self._unsupported(piece.span, "this form")
            elif not _is_blank_text(piece):
                raise self._unsupported(mod.body.span, "Python code")
        return ast.Module(body=body, type_ignores=[])

    def _statement(self, ulist: UList) -> ast.stmt:
        if len(ulist.operands) != 1 or ulist.tail or ulist.background:
            raise self._unsupported(ulist.span, "lists and background commands")
        pipeline = self._single_pipeline(ulist.operands[0])
        return self._at(ast.Expr(self._run(pipeline)), ulist.span)

    def _single_pipeline(self, operand: PRegion) -> UPipeline:
        match operand.pieces:
            case (Hole(node=UPipeline() as pipeline),):
                return pipeline
        raise self._unsupported(operand.span, "Python expressions")

    def _run(self, pipeline: UPipeline) -> ast.Call:
        cmds = ast.List(elts=[self._cmd(c) for c in pipeline.elements], ctx=ast.Load())
        keywords: list[ast.keyword] = []
        if pipeline.joins:
            joins = ast.Tuple(
                elts=[ast.Constant(join) for join in pipeline.joins], ctx=ast.Load()
            )
            keywords.append(ast.keyword("joins", joins))
        return self._at(_call(abi.RUN, [cmds], keywords), pipeline.span)

    def _cmd(self, command: UCommand | Group) -> ast.Call:
        if not isinstance(command, UCommand) or command.assigns or command.redirects:
            raise self._unsupported(command.span, "this command form")
        words = ast.List(elts=[self._word(w) for w in command.words], ctx=ast.Load())
        return self._at(_call(abi.CMD, [words], []), command.span)

    def _word(self, word: Word) -> ast.expr:
        match word.parts:
            case (Lit(text=text, quoted=False, in_dq=False),):
                return self._at(ast.Constant(text), word.span)
        raise self._unsupported(word.span, "this word form")


def _call(method: str, args: list[ast.expr], keywords: list[ast.keyword]) -> ast.Call:
    func = ast.Attribute(ast.Name(abi.OPS, ast.Load()), method, ast.Load())
    return ast.Call(func, args, keywords)


def _is_blank_text(text: str) -> bool:
    """Whether a text piece holds only whitespace, `;` and comments."""
    lines = (line.replace(";", " ").strip() for line in text.split("\n"))
    return all(not line or line.startswith("#") for line in lines)
