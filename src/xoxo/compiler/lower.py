"""xoxo AST to Python AST (ARCHITECTURE.md §9).

Only U statements made of pipelines of words are lowered so far:

    ls -la | grep py  ->  __xoxo__.run([__xoxo__.cmd(['ls', '-la']),
                                        __xoxo__.cmd(['grep', 'py'])], joins=('|',))
    ls *.py           ->  __xoxo__.run([__xoxo__.cmd(
                              ['ls', __xoxo__.word(('bare', '*.py'))])])

A word without expansion is a constant; any other is a call of ``__xoxo__.word`` on its
parts, which gives a list of words.
"""

import ast

from xoxo.compiler import abi
from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.nodes import (
    EnvAssign,
    Group,
    Hole,
    Lit,
    Module,
    PRegion,
    Redir,
    Status,
    UCommand,
    UList,
    UPipeline,
    Var,
    Word,
    WordPart,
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
            elif not _is_blank_text(piece.text):
                raise self._unsupported(mod.body.span, "Python statements")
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
        if pipeline.bang:
            keywords.append(ast.keyword("bang", ast.Constant(True)))
        return self._at(_call(abi.RUN, [cmds], keywords), pipeline.span)

    def _cmd(self, command: UCommand | Group) -> ast.Call:
        if not isinstance(command, UCommand):
            raise self._unsupported(command.span, "this command form")
        words = ast.List(elts=[self._word(w) for w in command.words], ctx=ast.Load())
        keywords: list[ast.keyword] = []
        if command.redirects:
            redirects = ast.List(
                elts=[self._redir(r) for r in command.redirects], ctx=ast.Load()
            )
            keywords.append(ast.keyword("redirects", redirects))
        if command.assigns:
            assigns = ast.List(
                elts=[self._assign(a) for a in command.assigns], ctx=ast.Load()
            )
            keywords.append(ast.keyword("env", assigns))
        return self._at(_call(abi.CMD, [words], keywords), command.span)

    def _redir(self, redir: Redir) -> ast.Call:
        """`O.redir(fd, op, target)`; a `dup` has the fd to merge into, not a word.

        A `<<<` string is not globbed (decision 47).
        """
        target = redir.target
        if isinstance(target, int):
            value: ast.expr = ast.Constant(target)
        else:
            value = self._word(target, glob=redir.op != "<<<")
        args: list[ast.expr] = [ast.Constant(redir.fd), ast.Constant(redir.op), value]
        return self._at(_call(abi.REDIR, args, []), redir.span)

    def _assign(self, assign: EnvAssign) -> ast.Tuple:
        """`NAME=value` as ``(name, word)``; the value is not globbed (decision 45)."""
        value = self._word(assign.value, glob=False)
        return ast.Tuple(elts=[ast.Constant(assign.name), value], ctx=ast.Load())

    def _word(self, word: Word, *, glob: bool = True) -> ast.expr:
        """A constant when nothing in the word expands, else ``O.word(parts…)``."""
        if (text := _constant(word, glob=glob)) is not None:
            return self._at(ast.Constant(text), word.span)
        parts: list[ast.expr] = [self._part(p) for p in word.parts]
        keywords = [] if glob else [ast.keyword("glob", ast.Constant(False))]
        return self._at(_call(abi.WORD, parts, keywords), word.span)

    def _part(self, part: WordPart) -> ast.Tuple:
        """A word part as the tuple ``Ops.word`` takes (ARCHITECTURE.md §9.4)."""
        items: tuple[str, ...]
        match part:
            case Lit(text=text, quoted=quoted):
                items = ("lit" if quoted else "bare", text)
            case Var(name=name, default=None):
                items = ("env", name)
            case Var(name=name, default=str() as default):
                items = ("env_default", name, default)
            case Status():
                items = ("status",)
            case _:
                raise self._unsupported(part.span, "this word form")
        return ast.Tuple(elts=[ast.Constant(i) for i in items], ctx=ast.Load())


def _constant(word: Word, *, glob: bool) -> str | None:
    """The text of a word that nothing expands, else None.

    Glob characters expand only when ``glob`` is set, a leading `~` always.
    """
    texts: list[str] = []
    for index, part in enumerate(word.parts):
        if not isinstance(part, Lit):
            return None
        if not part.quoted:
            if index == 0 and part.text.startswith("~"):
                return None
            if glob and part.has_glob:
                return None
        texts.append(part.text)
    return "".join(texts)


def _call(method: str, args: list[ast.expr], keywords: list[ast.keyword]) -> ast.Call:
    func = ast.Attribute(ast.Name(abi.OPS, ast.Load()), method, ast.Load())
    return ast.Call(func, args, keywords)


def _is_blank_text(text: str) -> bool:
    """Whether a text piece holds only whitespace, `;` and comments."""
    lines = (line.replace(";", " ").strip() for line in text.split("\n"))
    return all(not line or line.startswith("#") for line in lines)
