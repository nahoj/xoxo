"""xoxo AST to Python AST: P regions.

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
import warnings
from collections.abc import Iterator
from typing import Any

from xoxo.compiler import abi, pywarnings, vpipes
from xoxo.compiler.bodies import lift_bodies
from xoxo.compiler.checks import check_effect
from xoxo.compiler.lower_u import ULowering, call
from xoxo.compiler.posmap import PosMap, map_syntax_error, remap, source_line
from xoxo.compiler.prewrite import PLACEHOLDER_RE, Rewritten, rewrite
from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.nodes import (
    Capture,
    EnvRef,
    Exports,
    GlobString,
    Hole,
    JobForm,
    Module,
    PRegion,
    ResultForm,
    StatusRef,
    UCommand,
    UList,
    UPipeline,
    UPipeRHS,
    lone_assigns,
)
from xoxo.syntax.source import SourceFile


def lower_module(
    mod: Module, src: SourceFile, *, interactive: bool, reset: bool = False
) -> ast.Module:
    """Lower a parsed module to a Python module (not yet compiled).

    With ``interactive``, an expression statement of the module body is displayed;
    elsewhere it must have an effect. Outside the interactive top level a U
    statement that must not fail is wrapped in ``Ops.check``. With ``reset``, a
    statement of the module body that runs no command is followed by ``Ops.reset()``:
    `$?` is a success once a P statement ended (language reference, The Python side).
    """
    lowering = _Lowering(src, interactive=interactive, reset=reset)
    tree = lowering.region(mod.body)
    assert isinstance(tree, ast.Module)
    if lowering.u.has_bodies:
        lift_bodies(tree, src)
    return tree


def lower_alias(
    pipeline: UPipeline, src: SourceFile, *, append: bool = True
) -> ast.Module:
    """The module of a command or pipeline alias: it defines ``abi.ALIAS``, which takes
    the words of the command that names the alias and returns `(cmds, joins)`; they end
    the last command when ``append`` (else the text places them itself)."""
    lowering = _Lowering(src, interactive=False, alias=True)
    return _alias_module(lowering.u.alias_result(pipeline, append=append))


def lower_alias_list(
    lists: tuple[UList, ...], target: UCommand | None, src: SourceFile
) -> ast.Module:
    """The module of an alias of several commands: ``abi.ALIAS`` runs the lists and
    returns the last ``Result``; ``target`` is the command that takes the words."""
    lowering = _Lowering(src, interactive=False, alias=True)
    return _alias_module(lowering.u.alias_block(lists, target))


def _alias_module(value: ast.expr) -> ast.Module:
    arguments = ast.arguments(
        posonlyargs=[],
        args=[ast.arg(abi.ALIAS_ARGS)],
        kwonlyargs=[],
        kw_defaults=[],
        defaults=[],
    )
    function = ast.FunctionDef(
        abi.ALIAS, arguments, [ast.Return(value)], [], None, type_params=[]
    )
    return ast.Module([function], [])


class _Lowering:
    """The lowering of one compilation: the placeholder counter is shared by all of
    its regions."""

    def __init__(
        self,
        src: SourceFile,
        *,
        interactive: bool,
        reset: bool = False,
        alias: bool = False,
    ) -> None:
        self.src = src
        self.reset = reset
        self.interactive = interactive
        self.u = ULowering(src, self.expression, self.statements, alias=alias)
        self.names: Iterator[int] = itertools.count()

    def region(self, region: PRegion) -> ast.AST:
        """Rewrite, parse, move to source positions, substitute the holes."""
        rewritten = rewrite(region, self.names)
        tree = self._parse(rewritten, region)
        return _Substitution(self, rewritten).visit(tree)  # type: ignore[no-any-return]

    def expression(self, region: PRegion) -> ast.expr:
        """The expression of an `expr` region (`@(X)`)."""
        tree = self.region(region)
        assert isinstance(tree, ast.Expression)
        return tree.body

    def statements(
        self, region: PRegion, leading: bool, last: bool
    ) -> tuple[list[ast.stmt], UList | None]:
        """The statements of a body's region, with its own lists checked as
        ``leading`` and ``last`` say, and the list its last statement is, if it is
        one. None of them is displayed."""
        rewritten = rewrite(region, self.names)
        tree = self._parse(rewritten, region)
        tree = _Substitution(self, rewritten, body=(leading, last)).visit(tree)
        assert isinstance(tree, ast.Module)
        return tree.body, getattr(tree.body[-1], "xoxo_list", None)

    def _parse(self, rewritten: Rewritten, region: PRegion) -> ast.AST:
        generated = SourceFile("<rewritten>", rewritten.text)
        mode = "exec" if region.kind == "module" else "eval"
        caught: list[pywarnings.Caught] = []
        try:
            if pywarnings.active():
                # The language server's pool: a collector of this thread, no swap of
                # the filters.
                with pywarnings.collecting() as caught:
                    tree = ast.parse(rewritten.text, mode=mode)
            else:
                # The REPL compiles on the main thread (never from completion), so the
                # process-wide `catch_warnings` is safe here.
                with warnings.catch_warnings(record=True) as recorded:
                    warnings.simplefilter("always")
                    tree = ast.parse(rewritten.text, mode=mode)
                caught = [(str(w.message), generated.name, w.lineno) for w in recorded]
        except SyntaxError as error:
            names = {name: self.source_of(h) for name, h in rewritten.holes.items()}
            raise map_syntax_error(
                error, rewritten.posmap, generated, self.src, names
            ) from None
        for message, _, lineno in caught:
            self._warn_again(message, lineno, rewritten.posmap, generated)
        remap(tree, rewritten.posmap, generated, self.src)
        return tree

    def _warn_again(
        self, message: str, lineno: int, posmap: PosMap, generated: SourceFile
    ) -> None:
        """A `SyntaxWarning` of ``ast.parse`` issued again at the source name and the
        source line of its rewritten line, under the user's filters."""
        line = source_line(lineno, posmap, generated, self.src)
        warnings.warn_explicit(message, SyntaxWarning, self.src.name, line)

    def hole(self, hole: Hole, context: ast.expr_context) -> ast.expr:
        """The expression that a hole stands for, in a Load, Store or Del position."""
        node = hole.node
        if isinstance(node, EnvRef):
            if node.how == "local":  # `local -x X = v`: `X = v`, then exported
                return self.u.declared(node.name, context, hole.span)
            return self.u.env_item(node.name, context, hole.span)
        if not isinstance(context, ast.Load):
            verb = "assign to" if isinstance(context, ast.Store) else "delete"
            raise self.error(hole, f"cannot {verb} `{self.source_of(hole)}`")
        if isinstance(node, StatusRef):
            return self.u.at(call(abi.LAST, [], []), hole.span)
        if isinstance(node, UList):
            return self.u.ulist(node)
        if isinstance(node, Capture):
            return self.u.capture(node)
        if isinstance(node, GlobString):
            return self.u.glob(node)
        if isinstance(node, ResultForm):
            return self.u.result(node)
        if isinstance(node, JobForm):
            return self.u.job(node)
        raise self.u.unsupported(hole.span, "this form")

    def source_of(self, hole: Hole) -> str:
        return self.src.text[hole.span.start : hole.span.end]

    def error(self, hole: Hole, message: str) -> XoxoSyntaxError:
        return XoxoSyntaxError(Diagnostic(hole.span, message), self.src)


def _is_python_chain(ulist: UList) -> bool:
    """A U statement that is one chain ending in Python: `ls |> len`."""
    return (
        len(ulist.operands) == 1
        and ulist.tail is None
        and not ulist.operands[0].ends_in_u
    )


def _last_operand(value: ast.expr) -> ast.expr:
    """The operand of a `BoolOp` that gives its value when nothing short-circuits:
    the last, looked into."""
    while isinstance(value, ast.BoolOp):
        value = value.values[-1]
    return value


def _outside_bodies(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    """The statements of ``body`` and of the blocks inside it (`if`, `for`, `while`,
    `with`, `try`, `match`), but not of a `def` or `class`: what the prompt displays."""
    for stmt in body:
        yield stmt
        if isinstance(stmt, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            continue
        for _, value in ast.iter_fields(stmt):
            if isinstance(value, list):
                for item in value:
                    if isinstance(item, ast.stmt):
                        yield from _outside_bodies([item])
                    elif isinstance(item, ast.match_case | ast.ExceptHandler):
                        yield from _outside_bodies(item.body)


def _checked(value: ast.expr) -> ast.expr:
    """``Ops.check(value)``; of a `BoolOp`, its last operand: `![a] and ![b]` is
    dropped as bash drops `a && b`, where only `b` counts."""
    if isinstance(value, ast.BoolOp):
        value.values[-1] = _checked(value.values[-1])
        return value
    return ast.copy_location(call(abi.CHECK, [value], []), value)


class _Substitution(ast.NodeTransformer):
    """Replaces each placeholder name by its hole, and refuses any left elsewhere.
    For the statements of a ``body``, says whether its own lists are checked: the
    leading ones, the last one."""

    def __init__(
        self,
        lowering: _Lowering,
        rewritten: Rewritten,
        *,
        body: tuple[bool, bool] | None = None,
    ) -> None:
        self._lowering = lowering
        self._holes = rewritten.holes
        self._body = body
        self._checked: dict[int, bool] = {}  # the body's own statements
        self._top_level: set[int] = set()  # the statements outside def and class
        self._u_statements: set[int] = set()  # those that run commands: `$?` is theirs
        self._ends_in_u: dict[int, UPipeline] = {}  # chain -> the command it ends in

    def visit_Module(self, node: ast.Module) -> ast.AST:
        if self._body is not None:
            leading, last = self._body
            self._checked = {id(stmt): leading for stmt in node.body}
            self._checked[id(node.body[-1])] = last
            self.generic_visit(node)
            return node
        self._top_level = {id(stmt) for stmt in _outside_bodies(node.body)}
        self.generic_visit(node)
        if not self._lowering.reset:
            return node
        body: list[ast.stmt] = []
        for stmt in node.body:
            body.append(stmt)
            if id(stmt) not in self._u_statements:  # a P statement ended: `$?` is 0
                reset = ast.Expr(call(abi.RESET, [], []))
                body.append(ast.fix_missing_locations(ast.copy_location(reset, stmt)))
        node.body = body
        return node

    def visit(self, node: ast.AST) -> Any:
        result = super().visit(node)
        # a list: the statements of `A=1 B=2`
        for found in result if isinstance(result, list) else [result]:
            self._refuse_leftovers(found)
        return result

    def _assignments(self, node: object) -> list[ast.stmt] | None:
        """The statements of a U statement that runs no command: `A=1 B=2`,
        `export X`."""
        if isinstance(node, Exports):
            return self._lowering.u.exports(node)
        if isinstance(node, UList) and (found := lone_assigns(node)) is not None:
            return self._lowering.u.assignments(found)
        return None

    def visit_Expr(self, node: ast.Expr) -> ast.AST | list[ast.stmt]:
        """An expression statement: a U statement as it is; a Python expression is
        displayed at the interactive top level, and must have an effect elsewhere."""
        hole = self._placeholder(node.value)
        statements = self._assignments(hole.node) if hole else None
        if statements is not None:
            self._u_statements.update(map(id, statements))  # `$?` stays
            return statements
        shown = self._lowering.interactive and id(node) in self._top_level
        if hole and isinstance(hole.node, UList | ResultForm | JobForm | Capture):
            self._u_statements.add(id(node))
        if hole and isinstance(hole.node, UList) and hole.node.context == "stmt":
            ulist = hole.node
            shows_value = shown and _is_python_chain(ulist)
            checked = self._checked.get(id(node), not shows_value)
            node.value = self._lowering.u.ulist(ulist, checked=checked)
            node.xoxo_list = ulist  # type: ignore[attr-defined]
            node.xoxo_value = True  # type: ignore[attr-defined]
            if shows_value:  # `ls |> len` shows its value
                value = call(abi.DISPLAY, [node.value], [])
                node.value = ast.copy_location(value, node.value)
            return node
        pipes = vpipes.is_chain(node.value)
        tail = self._placeholder(_last_operand(node.value))  # `![a] and ![b]`
        if not shown and not (
            pipes
            or (hole and isinstance(hole.node, UList | ResultForm | JobForm))
            or (tail and isinstance(tail.node, ResultForm))
        ):
            capture = hole is not None and isinstance(hole.node, Capture)
            check_effect(node, self._lowering.src, capture=capture)
        self.generic_visit(node)
        last = self._ends_in_u.get(id(node.value))
        if last is not None:
            self._u_statements.add(id(node))
        if shown and last is None:
            # Displayed, then checked by `display`; a chain's last
            # operand is checked before, as `false and x` must not raise.
            keywords = []
            if isinstance(node.value, ast.BoolOp):
                node.value = _checked(node.value)
                keywords = [ast.keyword("raises", ast.Constant(False))]
            value = call(abi.DISPLAY, [node.value], keywords)
            node.value = ast.copy_location(value, node.value)
        elif not isinstance(node.value, ast.Constant) and (
            last is None or not last.bang
        ):
            node.value = _checked(node.value)  # dropped: checked (decision 188)
        return node

    def visit_BinOp(self, node: ast.BinOp) -> ast.AST:
        """A `|` is a value pipe chain when it holds sentinels. The operands of its
        left spine are visited first (inner chains, holes), then folded: the spine
        itself is not visited node by node, which would fold its prefixes."""
        if not isinstance(node.op, ast.BitOr):
            return self.generic_visit(node)
        nodes = vpipes.spine(node)
        items: list[ast.expr] = [
            item if self._u_stage(index, item) else self.visit_expr(item)
            for index, item in enumerate(vpipes.operands(nodes))
        ]
        if not any(vpipes.sentinel_op(item) for item in items):
            nodes[-1].left = items[0]
            for bitor, item in zip(reversed(nodes), items[1:], strict=True):
                bitor.right = item
            return node
        folded, last = vpipes.fold(items, self._lowering.src, self)
        if last is not None:
            self._ends_in_u[id(folded)] = last
        return folded

    def visit_expr(self, node: ast.expr) -> ast.expr:
        """``visit`` for an expression, which stays one."""
        result = self.visit(node)
        assert isinstance(result, ast.expr)
        return result

    def _u_stage(self, index: int, node: ast.expr) -> bool:
        """Whether ``node`` is the placeholder of a U pipeline, which is a first stage
        or after a `|$`: the fold takes it as it is."""
        return (index == 0 and self.pipeline(node) is not None) or (
            self.rhs(node) is not None
        )

    # What ``vpipes.fold`` asks of the U side (``vpipes.Lowerer``).

    def pipeline(self, node: ast.expr) -> UPipeline | None:
        hole = self._placeholder(node)
        return hole.node if hole and isinstance(hole.node, UPipeline) else None

    def rhs(self, node: ast.expr) -> UPipeline | None:
        hole = self._placeholder(node)
        return hole.node.pipeline if hole and isinstance(hole.node, UPipeRHS) else None

    def run(
        self, pipeline: UPipeline, stdin: ast.expr | None, *, capture: bool
    ) -> ast.expr:
        return self._lowering.u.run(pipeline, stdin, capture=capture)

    def feed(self, value: ast.expr, pipeline: UPipeline, *, capture: bool) -> ast.expr:
        return self._lowering.u.feed(value, pipeline, capture=capture)

    def visit_Call(self, node: ast.Call) -> ast.AST:
        """`__xoxo_paren__(x)` only kept a grouping apart from a chain: it is `x`."""
        self.generic_visit(node)
        func = node.func
        if isinstance(func, ast.Name) and func.id == abi.PAREN:
            return node.args[0]
        return node

    def visit_JoinedStr(self, node: ast.JoinedStr) -> ast.AST:
        """Python copies the source of `{x=}` into a string constant, here the
        rewritten text: give it the text the user wrote."""
        self.generic_visit(node)
        for value in node.values:
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                value.value = PLACEHOLDER_RE.sub(self._source_text, value.value)
        return node

    def _source_text(self, found: re.Match[str]) -> str:
        hole = self._holes.get(found[0])
        return found[0] if hole is None else self._lowering.source_of(hole)

    def _placeholder(self, node: ast.expr) -> Hole | None:
        return self._holes.get(node.id) if isinstance(node, ast.Name) else None

    def visit_Name(self, node: ast.Name) -> ast.AST:
        hole = self._holes.get(node.id)
        if hole is None:
            return node
        return self._lowering.hole(hole, node.ctx)

    def _refuse_leftovers(self, node: ast.AST) -> None:
        """A placeholder in a keyword, a parameter, an attribute or an import name has
        nowhere to go."""
        if isinstance(node, ast.Constant):
            return  # a string of the user's own
        for _, value in ast.iter_fields(node):
            for text in value if isinstance(value, list) else [value]:
                if not isinstance(text, str):
                    continue
                found = PLACEHOLDER_RE.search(text)
                if found and (hole := self._holes.get(found[0])) is not None:
                    message = "a xoxo form cannot be used here"
                    raise self._lowering.error(hole, message)
