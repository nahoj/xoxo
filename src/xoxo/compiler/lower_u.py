"""U nodes to Python AST.

Lists, pipelines, subshells, groups, captures, `![…]`, `!(…)` and the words of
commands, with the checks that the failure rules ask for. For example:

    ls -la | grep py  ->  __xoxo__.run([__xoxo__.cmd(['ls', '-la']),
                                        __xoxo__.cmd(['grep', 'py'])], joins=('|',))
    ls *.py           ->  __xoxo__.run([__xoxo__.cmd(
                              ['ls', __xoxo__.word(('bare', '*.py'))])])

A word without expansion is a constant; any other is a call of ``__xoxo__.word`` on its
parts, which gives a list of words.

`NAME=word` with no command (``Assigns``) is Python's `NAME = …`; as an operand, a
`:=` in a call of ``__xoxo__.assigned``. `export` as an operand (``Exports``) is that
call too, of marked items that ``compiler.exports`` rewrites.

A subshell, a group or a form runs the thunks of its body: a lambda per list; for a
body with Python statements, an assignment or a `:=`, one lambda that holds
statements, which ``bodies`` turns into a function.
"""

import ast
import re
from collections.abc import Callable
from typing import Literal

from xoxo.compiler import abi
from xoxo.compiler.checks import check_function_side, has_walrus
from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.nodes import (
    STDOUT,
    Assigns,
    Body,
    Brace,
    Capture,
    Compound,
    CondOp,
    EnvAssign,
    ExportItem,
    Exports,
    GlobQual,
    GlobString,
    Hole,
    JobForm,
    Lit,
    PRegion,
    ProcSub,
    PySubst,
    Redir,
    ResultForm,
    Status,
    UCommand,
    UList,
    UPipeline,
    UPipeRHS,
    UTest,
    Var,
    Word,
    WordPart,
    lone_assigns,
)
from xoxo.syntax.source import SourceFile, Span

# The statements of a body's region, its own lists checked (the leading ones, the
# last one), and the list that the last statement is, when it is one.
type Statements = Callable[[PRegion, bool, bool], tuple[list[ast.stmt], UList | None]]
# Whose what a body assigns is: its own, or the scope's around.
type Scope = Literal["subshell", "block"]


class ULowering:
    """Lowers the U nodes of one source. ``expression`` lowers the Python region of
    an `@(X)`, ``statements`` that of a body; an ``alias`` takes no Python
    statement."""

    def __init__(
        self,
        src: SourceFile,
        expression: Callable[[PRegion], ast.expr],
        statements: Statements,
        *,
        alias: bool = False,
    ) -> None:
        self.src = src
        self._expression = expression
        self._statements = statements
        self._alias = alias
        self.has_bodies = False  # a lambda that ``bodies`` has to lift was made
        # Whether the lists of the chain's subshells and groups are checked: ``run``
        # and ``feed`` are called back by the chain's fold, which cannot pass it on.
        self._chain_checked = False
        # The command of a list alias that ends in the words of the command that names
        # the alias: its words end in ``abi.ALIAS_ARGS``.
        self._args_target: UCommand | None = None

    def unsupported(self, span: Span, what: str) -> XoxoSyntaxError:
        return XoxoSyntaxError(
            Diagnostic(span, f"{what}: not implemented yet"), self.src
        )

    def at[N: ast.expr | ast.stmt](self, node: N, span: Span) -> N:
        """Give ``node`` the source location of ``span`` (columns are UTF-8 bytes)."""
        start, end = span.start, span.end
        node.lineno, _ = self.src.line_col(start)
        node.end_lineno, _ = self.src.line_col(end)
        node.col_offset = self.src.utf8_col(start)
        node.end_col_offset = self.src.utf8_col(end)
        return node

    def ulist(self, ulist: UList, *, checked: bool = False) -> ast.expr:
        """The expression that runs a list: its operands joined by `and` and `or`,
        left to right as in bash (`a || b && c` is `(a or b) and c`); a
        tail `@ X` is the last one.

        A ``checked`` list raises ``CommandError`` when its last operand fails, as
        bash's `set -e` does: not when the tail is last, nor for `! p`.
        """
        if ulist.background:  # `p &`: one pipeline; never checked or displayed
            (operand,) = ulist.operands
            (pipeline,) = (p.node for p in operand.pieces if isinstance(p, Hole))
            assert isinstance(pipeline, UPipeline)
            return self._start(pipeline, "", ulist.span, announce=True)
        last_index = len(ulist.operands) - 1
        values = [
            self._operand(
                o, checked=checked and index == last_index and ulist.tail is None
            )
            for index, o in enumerate(ulist.operands)
        ]
        last = ulist.operands[-1]
        if checked and ulist.tail is None and last.ends_in_u and not _bang(last):
            values[-1] = self.at(call(abi.CHECK, [values[-1]], []), last.span)
        if ulist.tail is not None:
            values.append(self._chain(ulist.tail, checked=False))
        folded: ast.expr = values[0]
        for op, value in zip(ulist.ops, values[1:], strict=True):
            kind = ast.And if op == "&&" else ast.Or
            if isinstance(folded, ast.BoolOp) and isinstance(folded.op, kind):
                folded.values.append(value)  # a run of one operator is one `BoolOp`
            else:
                folded = ast.BoolOp(kind(), [folded, value])
            folded = self.at(folded, ulist.span)
        return folded

    def assignments(self, node: Assigns) -> list[ast.stmt]:
        """`A=1 B=$A` as a statement: `A = '1'`, then `B = …`, each bound as Python
        binds it here. It runs no command: `$?` stays."""
        self._refuse_in_alias(node.span)
        found: list[ast.stmt] = []
        for item in node.items:
            assign = ast.Assign([self._target(item)], self._value_text(item))
            found.append(self.at(assign, item.span))
        return found

    def exports(self, node: Exports) -> list[ast.stmt]:
        """`export …` and `local -x …` in U (``compiler.exports``): an item with a
        value assigns `$NAME`, or `NAME` for `local -x`; one without is a marked read
        of `$NAME`, after which `local -x` declares the local."""
        self._refuse_in_alias(node.span)
        found: list[ast.stmt] = []
        for item in node.items:
            if item.value is not None:
                write = self.declared if node.how == "local" else self.env_item
                target = write(item.name, ast.Store(), item.span)
                assign = ast.Assign([target], self._value_text(item))
                found.append(self.at(assign, item.span))
                continue
            marker = self.env_item(item.name, ast.Load(), item.span)
            marker.xoxo_export = node.how  # type: ignore[attr-defined]
            found.append(self.at(ast.Expr(marker), item.span))
            if node.how == "local":  # `if False: NAME = None`: `NAME` is a local
                name = self.at(ast.Name(item.name, ast.Store()), item.span)
                name.xoxo_declaration = True  # type: ignore[attr-defined]
                nothing = self.at(ast.Constant(None), item.span)
                assign = self.at(ast.Assign([name], nothing), item.span)
                never = self.at(ast.Constant(False), item.span)
                found.append(self.at(ast.If(never, [assign], []), item.span))
        return found

    def env_item(self, name: str, context: ast.expr_context, span: Span) -> ast.expr:
        """`$NAME` in a Load, Store or Del position."""
        ops = self.at(ast.Name(abi.OPS, ast.Load()), span)
        env = self.at(ast.Attribute(ops, abi.ENV, ast.Load()), span)
        key = self.at(ast.Constant(name), span)
        item = self.at(ast.Subscript(env, key, context), span)
        item.xoxo_env = True  # type: ignore[attr-defined]  # `compiler.variables`
        return item

    def declared(self, name: str, context: ast.expr_context, span: Span) -> ast.Name:
        """The target of `local -x NAME = …`."""
        target = self.at(ast.Name(name, context), span)
        target.xoxo_local = True  # type: ignore[attr-defined]  # `compiler.exports`
        return target

    def _assigned(self, node: Assigns) -> ast.Call:
        """`A=1` as an operand of `&&` and `||`: `O.assigned((A := '1'))`, a
        success."""
        self._refuse_in_alias(node.span)
        values: list[ast.expr] = []
        for item in node.items:
            value = ast.NamedExpr(self._target(item), self._value_text(item))
            value.xoxo_assign = True  # type: ignore[attr-defined]  # `variables`
            values.append(self.at(value, item.span))
        return self.at(call(abi.ASSIGNED, values, []), node.span)

    def _exported(self, node: Exports) -> ast.Call:
        """`export A=1 B` as an operand of `&&` and `||`: `O.assigned(…)` of a marked
        item each, a write of the environment or a read of `$B`, which
        ``compiler.exports`` changes where the name is a local."""
        self._refuse_in_alias(node.span)
        values: list[ast.expr] = []
        for item in node.items:
            marker: ast.expr
            if item.value is None:
                marker = self.env_item(item.name, ast.Load(), item.span)
            else:
                ops = self.at(ast.Name(abi.OPS, ast.Load()), item.span)
                env = self.at(ast.Attribute(ops, abi.ENV, ast.Load()), item.span)
                setter = self.at(
                    ast.Attribute(env, "__setitem__", ast.Load()), item.span
                )
                name = self.at(ast.Constant(item.name), item.span)
                args = [name, self._value_text(item)]
                marker = self.at(ast.Call(setter, args, []), item.span)
            marker.xoxo_export = "operand"  # type: ignore[attr-defined]
            values.append(marker)
        return self.at(call(abi.ASSIGNED, values, []), node.span)

    def _refuse_in_alias(self, span: Span) -> None:
        if self._alias:
            diagnostic = Diagnostic(span, "an alias is commands, not Python")
            raise XoxoSyntaxError(diagnostic, self.src)

    def _target(self, item: EnvAssign) -> ast.Name:
        span = Span(item.span.start, item.span.start + len(item.name))
        return self.at(ast.Name(item.name, ast.Store()), span)

    def _value_text(self, item: EnvAssign | ExportItem) -> ast.expr:
        """The `str` that `NAME=word` alone assigns: the word as a prefix expands it."""
        assert item.value is not None
        value = self._word(item.value, glob=False)
        if isinstance(value, ast.Constant):
            return value
        args: list[ast.expr] = [ast.Constant(item.name), value]
        return self.at(call(abi.ONE_WORD, args, []), item.value.span)

    def capture(self, node: Capture) -> ast.Call:
        """`$(A; B)` as `O.capture(lambda: A, lambda: B)`, `${ A }` with
        `subshell=False`; no `await` or `yield` in the lists."""
        thunks = self._thunks(
            node.body,
            "`$(…)`" if node.subshell else "`${ … }`",
            "subshell" if node.subshell else "block",
            checked=False,
            leading=True,
            value=True,
        )
        keywords: list[ast.keyword] = []
        if node.streams != STDOUT:
            streams = ast.Constant(_STREAMS[node.streams])
            keywords.append(ast.keyword("streams", streams))
        if not node.subshell:
            keywords.append(ast.keyword("subshell", ast.Constant(False)))
        return self.at(call(abi.CAPTURE, thunks, keywords), node.span)

    def glob(self, node: GlobString) -> ast.Call:
        """`g"…"` as `O.glob(parts…)`, `paths=True` for `gp"…"`: never a constant, the
        files decide."""
        parts: list[ast.expr] = [self._part(p) for p in node.word.parts]
        keywords = [ast.keyword("paths", ast.Constant(True))] if node.paths else []
        return self.at(call(abi.GLOB, parts, keywords), node.span)

    def job(self, node: JobForm) -> ast.Call:
        """`!(p)`, `!(p |-o)` as `O.start([cmds], capture=…)`: a `Job`."""
        streams = _STREAMS.get(node.streams, "")
        return self._start(node.pipeline, streams, node.span)

    def _start(
        self, pipeline: UPipeline, capture: str, span: Span, *, announce: bool = False
    ) -> ast.Call:
        # A subshell or group that is a job checks its lists as a subshell does.
        cmds, keywords = self._pipeline_args(pipeline, capture, checked=True)
        if announce:  # `p &`: the interactive shell says when it ends
            keywords.append(ast.keyword("announce", ast.Constant(True)))
        return self.at(call(abi.START, [cmds], keywords), span)

    def result(self, node: ResultForm) -> ast.Call:
        """`![A; B]` as `O.result(lambda: A, lambda: B)`, `![L |-oe]` with
        `capture='both'`: not a subshell; every list but the last is checked.
        `$[A; B]` is `O.uncaptured(lambda: A, lambda: B)`."""
        thunks = self._thunks(
            node.body,
            "`$[…]`" if node.uncaptured else "`![…]`",
            "block",
            checked=False,
            leading=True,
            value=True,
        )
        if node.uncaptured:
            return self.at(call(abi.UNCAPTURED, thunks, []), node.span)
        keywords: list[ast.keyword] = []
        if node.streams:
            capture = ast.Constant(_STREAMS[node.streams])
            keywords.append(ast.keyword("capture", capture))
        return self.at(call(abi.RESULT, thunks, keywords), node.span)

    def _thunks(
        self,
        body: Body,
        what: str,
        scope: Scope,
        *,
        checked: bool,
        leading: bool | None = None,
        value: bool = False,
    ) -> list[ast.expr]:
        """One lambda per list of ``body``, which may not use `await` or `yield`; one
        lambda for all when it holds Python statements, an assignment or a `:=`, or when
        a group in a subshell does: its names are the subshell's. The last list is
        checked as ``checked`` says, the others as ``leading`` (``checked`` when None):
        a form that holds a value checks them, whatever it is used for; a subshell or a
        group does as the statement that holds it does, so a tested `(false; x) || y`
        goes on, as in bash. A ``value`` form must not end in a list that ends in
        Python."""
        leading = checked if leading is None else leading
        if body.region is not None:
            if self._alias:
                raise XoxoSyntaxError(
                    Diagnostic(body.region.span, "an alias is commands, not Python"),
                    self.src,
                )
            statements, last = self._statements(body.region, leading, checked)
            if value and last is not None and _ends_in_python(last):
                message = f"{what} must end in a command, not Python code"
                raise XoxoSyntaxError(Diagnostic(last.span, message), self.src)
            return [self._nested(statements, what, scope, body.span)]
        last_index = len(body.lists) - 1
        values: list[ast.expr] = []
        statements = []  # of the whole body, when one lambda holds them
        binds = False
        for index, ulist in enumerate(body.lists):
            if (assigns := lone_assigns(ulist)) is not None:
                statements += self.assignments(assigns)
                binds = True
                continue
            expression = self.ulist(
                ulist, checked=checked if index == last_index else leading
            )
            values.append(expression)
            statement = ast.copy_location(ast.Expr(expression), expression)
            if index == last_index:
                statement.xoxo_value = True  # type: ignore[attr-defined]
            statements.append(statement)
            binds = (
                binds
                or has_walrus(expression)
                or _holds_export(expression)  # which may bind, or copy, a local
                or (scope == "subshell" and _holds_block(expression))
            )
        if binds and not self._alias:  # in an alias, `check_function_side` says no
            return [self._nested(statements, what, scope, body.span)]
        thunks: list[ast.expr] = []
        for ulist, expression in zip(body.lists, values, strict=True):
            check_function_side(expression, self.src, what)
            thunks.append(self.at(self._lambda(expression), ulist.span))
        return thunks

    def _lambda(self, body: ast.expr) -> ast.Lambda:
        return ast.Lambda(ast.arguments([], [], None, [], [], None, []), body)

    def _nested(
        self, statements: list[ast.stmt], what: str, scope: Scope, span: Span
    ) -> ast.Lambda:
        """The lambda that stands for ``statements`` until ``bodies`` makes them a
        function."""
        thunk = self.at(self._lambda(ast.Constant(None)), span)
        thunk.xoxo_body = statements  # type: ignore[attr-defined]
        thunk.xoxo_scope = scope  # type: ignore[attr-defined]
        thunk.xoxo_form = what  # type: ignore[attr-defined]
        self.has_bodies = True
        return thunk

    def _compound(
        self,
        node: Compound,
        *,
        checked: bool,
        capture: str = "",
        stdin: ast.expr | None = None,
        bang: bool = False,
    ) -> ast.Call:
        """`( A ; B ) > f` as `O.subshell(lambda: A, lambda: B, redirects=[…])`, `{ A ;
        B }` as `O.block(…)`; the lists are checked when the statement that holds it
        is. As a stage of a chain it also takes the value of `<|`/`|$`
        (``stdin``, evaluated before the redirect targets) and the ``capture`` of a
        value that is read. With ``bang`` (`! ( A )`) the status is inverted and the
        lists are not checked: the statement tests it."""
        thunks = self._thunks(
            node.body,
            "a subshell" if node.subshell else "a group",
            "subshell" if node.subshell else "block",
            checked=checked and not bang,
        )
        keywords: list[ast.keyword] = []
        if bang:
            keywords.append(ast.keyword("bang", ast.Constant(True)))
        if stdin is not None:
            keywords.append(ast.keyword("stdin", stdin))
        if node.redirects:
            redirects = ast.List(
                elts=[self._redir(r) for r in node.redirects], ctx=ast.Load()
            )
            keywords.append(ast.keyword("redirects", redirects))
        if capture:
            keywords.append(ast.keyword("capture", ast.Constant(capture)))
        name = abi.SUBSHELL if node.subshell else abi.BLOCK
        return self.at(call(name, thunks, keywords), node.span)

    def _stage(self, node: Compound, *, checked: bool) -> ast.Call:
        """`( A ; B ) | c` as `O.stage(lambda: A, lambda: B, shown=…, redirects=[…])`
        among the commands: a command that runs it as a function alias stage does
        (decision 203). As outside a pipeline, the lists but the last are checked when
        the statement that holds the pipeline is checked; the pipeline tests the
        last."""
        form = "a subshell" if node.subshell else "a group"
        thunks = self._thunks(
            node.body, form, "subshell", checked=False, leading=checked
        )
        shown = "( … )" if node.subshell else "{ … }"
        keywords = [ast.keyword("shown", ast.Constant(shown))]
        if node.redirects:
            redirects = ast.List(
                elts=[self._redir(r) for r in node.redirects], ctx=ast.Load()
            )
            keywords.append(ast.keyword("redirects", redirects))
        return self.at(call(abi.STAGE, thunks, keywords), node.span)

    def _operand(self, operand: PRegion, *, checked: bool) -> ast.expr:
        """A plain pipeline runs; a chain is a Python expression with the pipeline as
        its first stage (T6.6)."""
        match operand.pieces:
            case (Hole(node=UPipeline() as pipeline),):
                return self._run(pipeline, checked=checked)
        return self._chain(operand, checked=checked)

    def _chain(self, region: PRegion, *, checked: bool) -> ast.expr:
        """A Python region that may hold a chain, lowered with the lists of the
        subshells and groups of its stages checked or not. Chains nest through `$(…)`:
        the flag is restored."""
        saved, self._chain_checked = self._chain_checked, checked
        try:
            return self._expression(region)
        finally:
            self._chain_checked = saved

    def run(
        self, pipeline: UPipeline, stdin: ast.expr | None, *, capture: bool
    ) -> ast.expr:
        """`p`, `p <| x`; when ``capture``, the stripped text of its output, which
        raises when the pipeline fails."""
        run = self._run(
            pipeline,
            checked=self._chain_checked,
            capture="out" if capture else "",
            stdin=stdin,
        )
        return self._text(run, pipeline) if capture else run

    def feed(self, value: ast.expr, pipeline: UPipeline, *, capture: bool) -> ast.expr:
        """`v |$ p` as `O.feed(V, [cmds], …)`: ``V`` comes before the words of `p`."""
        if isinstance(node := pipeline.elements[0], Compound) and not pipeline.joins:
            run = self._compound(
                node,
                checked=self._chain_checked,
                capture="out" if capture else "",
                stdin=value,
                bang=pipeline.bang,
            )
            return self._text(run, pipeline) if capture else run
        cmds, keywords = self._pipeline_args(
            pipeline,
            "out" if capture else "",
            checked=self._chain_checked and not pipeline.bang,
        )
        feed = self.at(call(abi.FEED, [value, cmds], keywords), pipeline.span)
        return self._text(feed, pipeline) if capture else feed

    def _text(self, result: ast.expr, pipeline: UPipeline) -> ast.expr:
        return self.at(call(abi.TEXT, [result], []), pipeline.span)

    def _run(
        self,
        pipeline: UPipeline,
        *,
        checked: bool = False,
        capture: str = "",
        stdin: ast.expr | None = None,
    ) -> ast.Call:
        if isinstance(node := pipeline.elements[0], Assigns):
            return self._assigned(node)
        if isinstance(node, Exports):
            return self._exported(node)
        if isinstance(node, Compound) and not pipeline.joins:
            return self._compound(
                node, checked=checked, capture=capture, stdin=stdin, bang=pipeline.bang
            )
        cmds, keywords = self._pipeline_args(
            pipeline, capture, stdin, checked=checked and not pipeline.bang
        )
        return self.at(call(abi.RUN, [cmds], keywords), pipeline.span)

    def _pipeline_args(
        self,
        pipeline: UPipeline,
        capture: str,
        stdin: ast.expr | None = None,
        *,
        checked: bool,
    ) -> tuple[ast.List, list[ast.keyword]]:
        """The command list and the keywords (`joins`, `capture`, `stdin`, `bang`) of
        a run."""
        cmds = ast.List(
            elts=[self._cmd(c, checked=checked) for c in pipeline.elements],
            ctx=ast.Load(),
        )
        keywords: list[ast.keyword] = []
        if pipeline.joins:
            joins = ast.Tuple(
                elts=[ast.Constant(join) for join in pipeline.joins], ctx=ast.Load()
            )
            keywords.append(ast.keyword("joins", joins))
        if capture:
            keywords.append(ast.keyword("capture", ast.Constant(capture)))
        if stdin is not None:
            keywords.append(ast.keyword("stdin", stdin))
        if pipeline.bang:
            keywords.append(ast.keyword("bang", ast.Constant(True)))
        return cmds, keywords

    def alias_result(self, pipeline: UPipeline, *, append: bool) -> ast.Tuple:
        """`(cmds, joins)` of a string alias's pipeline: the commands of
        `O.run` and its joins, with the name ``abi.ALIAS_ARGS`` (a list of words, which
        ``O.cmd`` flattens) ending the last command's words when ``append``."""
        cmds, keywords = self._pipeline_args(pipeline, "", checked=True)
        if append:
            last = cmds.elts[-1]
            assert isinstance(last, ast.Call)
            words = last.args[0]
            assert isinstance(words, ast.List)
            words.elts.append(ast.Name(abi.ALIAS_ARGS, ast.Load()))
        joins: ast.expr = ast.Tuple(elts=[], ctx=ast.Load())
        for keyword in keywords:
            if keyword.arg == "joins":
                joins = keyword.value
        return ast.Tuple(elts=[cmds, joins], ctx=ast.Load())

    def alias_block(
        self, lists: tuple[UList, ...], target: UCommand | None
    ) -> ast.Call:
        """`O.block(lambda: L, …)` for an alias of several commands: the
        lists are checked as those of a group are; the words of the alias's user end
        ``target``'s (None: the last element is a subshell or a group, which takes
        none)."""
        self._args_target = target
        body = Body(Span(0, len(self.src.text)), lists)
        thunks = self._thunks(body, "an alias", "block", checked=True)
        return call(abi.BLOCK, thunks, [])

    def _cmd(
        self,
        command: UCommand | Compound | UTest | Assigns | Exports,
        *,
        checked: bool,
    ) -> ast.Call:
        if isinstance(command, UTest):
            return self._test(command)
        if isinstance(command, Compound):
            return self._stage(command, checked=checked)
        assert isinstance(command, UCommand)
        words = ast.List(elts=[self._word(w) for w in command.words], ctx=ast.Load())
        if command is self._args_target:
            words.elts.append(ast.Name(abi.ALIAS_ARGS, ast.Load()))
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
        return self.at(call(abi.CMD, [words], keywords), command.span)

    def _test(self, test: UTest) -> ast.Call:
        """`[[ … ]]` as `O.test(script, operands)` (decision 165): the script is the
        text that bash runs, with the operators as written and a placeholder for each
        operand (`"${1}"` when the word is all quoted, else `${1}`, so that a pattern
        stays one); an operand is its context (`plain`, `pattern` after `==`, `=~`
        after a regex operator) and the parts of its word. The positions of the
        operands of `-eq` and the like are `ints`: they are checked before bash runs."""
        items = test.items
        operators = [_operator(i) if isinstance(i, Word) else None for i in items]
        script = ["[["]
        operands: list[ast.expr] = []
        slots: dict[int, int] = {}  # item -> operand number
        for index, item in enumerate(items):
            if isinstance(item, CondOp):
                script.append(item.op)
            elif (operator := operators[index]) is not None:
                script.append(operator)
            else:
                number = slots[index] = len(operands) + 1
                before = operators[index - 1] if index else None
                quoted = all(_quoted(part) for part in item.parts)
                script.append(f'"${{{number}}}"' if quoted else f"${{{number}}}")
                context = "plain" if quoted else _context(before)
                operands.append(self._cond_operand(item, context))
        script.append("]]")
        keywords: list[ast.keyword] = []
        ints = sorted(
            {
                slots[near]
                for index, operator in enumerate(operators)
                if operator in _INTEGER_OPERATORS
                for near in (index - 1, index + 1)
                if near in slots
            }
        )
        if ints:
            numbers = ast.List([ast.Constant(n) for n in ints], ast.Load())
            keywords.append(ast.keyword("ints", numbers))
        if test.redirects:
            redirects = ast.List(
                elts=[self._redir(r) for r in test.redirects], ctx=ast.Load()
            )
            keywords.append(ast.keyword("redirects", redirects))
        args = [
            ast.Constant(" ".join(script)),
            ast.List(operands, ast.Load()),
        ]
        return self.at(call(abi.TEST, args, keywords), test.span)

    def _cond_operand(self, word: Word, context: str) -> ast.Tuple:
        """An operand of `[[ … ]]`: ``(context, part, …)``. The runtime escapes its
        quoted parts when the operand is a `pattern` or a `regex`."""
        parts = [self._cond_part(part) for part in word.parts]
        return ast.Tuple([ast.Constant(context), *parts], ast.Load())

    def _cond_part(self, part: WordPart) -> ast.Tuple:
        """A part of an operand: as in a word, and `("quoted", part)` for a variable
        or `$?` inside `"…"` (a value inside quotes says so already)."""
        lowered = self._part(part)
        if isinstance(part, Var | Status) and part.in_dq:
            return ast.Tuple([ast.Constant("quoted"), lowered], ast.Load())
        return lowered

    def _redir(self, redir: Redir) -> ast.Call:
        """`O.redir(fd, op, target)`; a `dup` has the fd to merge into, not a word.

        A `<<<` string is not globbed.
        """
        target = redir.target
        if isinstance(target, int):
            value: ast.expr = ast.Constant(target)
        else:
            value = self._word(target, glob=redir.op != "<<<")
        args: list[ast.expr] = [ast.Constant(redir.fd), ast.Constant(redir.op), value]
        return self.at(call(abi.REDIR, args, []), redir.span)

    def _assign(self, assign: EnvAssign) -> ast.Tuple:
        """`NAME=value` as ``(name, word)``; the value is not globbed."""
        value = self._word(assign.value, glob=False)
        return ast.Tuple(elts=[ast.Constant(assign.name), value], ctx=ast.Load())

    def _word(self, word: Word, *, glob: bool = True) -> ast.expr:
        """A constant when nothing in the word expands, else ``O.word(parts…)``."""
        if (text := _constant(word, glob=glob)) is not None:
            return self.at(ast.Constant(text), word.span)
        parts: list[ast.expr] = [self._part(p) for p in word.parts]
        keywords = [] if glob else [ast.keyword("glob", ast.Constant(False))]
        return self.at(call(abi.WORD, parts, keywords), word.span)

    def _value(self, value: ast.expr, *, in_dq: bool) -> ast.Tuple:
        """A word part for a Python value: any list inside double quotes is an error."""
        kind = ast.Constant("scalar" if in_dq else "value")
        return ast.Tuple(elts=[kind, value], ctx=ast.Load())

    def _part(self, part: WordPart) -> ast.Tuple:
        """A word part as the tuple ``Ops.word`` takes."""
        items: tuple[str, ...]
        match part:
            case PySubst(region=region, in_dq=in_dq):
                return self._value(self._expression(region), in_dq=in_dq)
            case Capture(in_dq=in_dq):
                return self._value(self.capture(part), in_dq=in_dq)
            case ProcSub(body=body):
                thunks = self._thunks(
                    body,
                    "`<(…)`",
                    "subshell",
                    checked=False,
                    leading=True,
                    value=True,
                )
                call_ = self.at(call(abi.PROCSUB, thunks, []), part.span)
                return self._value(call_, in_dq=False)
            case Lit(text=text, quoted=quoted):
                items = ("lit" if quoted else "bare", text)
            case Var(name=name, default=None):
                return self._env(part.span, "env", name)
            case Var(name=name, default=str() as default):
                return self._env(part.span, "env_default", name, default)
            case Status():
                items = ("status",)
            case GlobQual(text=text):
                items = ("qual", text)
            case Brace(alternatives=alternatives):
                alts = [
                    ast.Tuple(elts=[self._part(p) for p in alt], ctx=ast.Load())
                    for alt in alternatives
                ]
                head = ast.Constant("brace")
                return ast.Tuple(elts=[head, *alts], ctx=ast.Load())
            case _:
                raise self.unsupported(part.span, "this word form")
        return ast.Tuple(elts=[ast.Constant(i) for i in items], ctx=ast.Load())

    def _env(self, span: Span, *items: str) -> ast.Tuple:
        """The part of a `$NAME`, marked for ``compiler.variables``."""
        part = ast.Tuple(elts=[ast.Constant(i) for i in items], ctx=ast.Load())
        part.xoxo_env = True  # type: ignore[attr-defined]
        return self.at(part, span)


# The `streams` and `capture` argument of the runtime for the streams of a form.
_STREAMS = {
    frozenset({"out"}): "out",
    frozenset({"err"}): "err",
    frozenset({"out", "err"}): "both",
}


# The words of `[[ … ]]` that are operators, written as bash writes them (`-o` is
# refused by the parser).
_UNARY_OPERATORS = frozenset({"-" + letter for letter in "abcdefghkprstuwxzGLNOSnvR"})
_INTEGER_OPERATORS = frozenset({"-eq", "-ne", "-lt", "-le", "-gt", "-ge"})
_PATTERN_OPERATORS = frozenset({"==", "!=", "="})
_BINARY_OPERATORS = (
    _INTEGER_OPERATORS | _PATTERN_OPERATORS | {"=~", "-nt", "-ot", "-ef"}
)


def _operator(word: Word) -> str | None:
    """The text of ``word`` when it is an operator of `[[ … ]]`: an unquoted literal."""
    match word.parts:
        case (Lit(text=text, quoted=False),) if (
            text in _UNARY_OPERATORS or text in _BINARY_OPERATORS
        ):
            return text
    return None


def _context(before: str | None) -> str:
    """What an operand is, by the operator written before it."""
    if before == "=~":
        return "regex"
    return "pattern" if before in _PATTERN_OPERATORS else "plain"


def _quoted(part: WordPart) -> bool:
    """Whether a part of a word is quoted: text in quotes or escaped, or a substitution
    in `"…"`."""
    match part:
        case Lit(quoted=quoted):
            return quoted
        case Var(in_dq=in_dq) | Status(in_dq=in_dq) | Capture(in_dq=in_dq):
            return in_dq
        case PySubst(in_dq=in_dq):
            return in_dq
    return False


def _ends_in_python(ulist: UList) -> bool:
    """Whether the value of the list may be Python's, not a command's."""
    return ulist.tail is not None or not ulist.operands[-1].ends_in_u


def _holds_block(expression: ast.expr) -> bool:
    """Whether a group or form in ``expression``, not in a subshell of its own, holds
    statements: their names are those of the body around."""
    return any(getattr(n, "xoxo_scope", None) == "block" for n in ast.walk(expression))


def _holds_export(expression: ast.expr) -> bool:
    """Whether ``expression`` has an `export` operand."""
    return any(hasattr(node, "xoxo_export") for node in ast.walk(expression))


def _bang(operand: PRegion) -> bool:
    """Whether the pipeline that gives the operand's value is a `! p`: the first one,
    or the one after the last `|$`."""
    pieces = operand.pieces
    match pieces[-1], pieces[0]:
        case Hole(node=UPipeRHS(pipeline=pipeline)), _:
            return pipeline.bang
        case _, Hole(node=UPipeline(bang=bang)):
            return bang
    return False


_EQUALS_NAME = re.compile(r"=[A-Za-z_]").match


def _constant(word: Word, *, glob: bool) -> str | None:
    """The text of a word that nothing expands, else None.

    Glob characters expand only when ``glob`` is set, a `~` at the start or after an
    unquoted `=` always, and so does an `=NAME` at the start (decision 200).
    """
    texts: list[str] = []
    for index, part in enumerate(word.parts):
        if not isinstance(part, Lit):
            return None
        if not part.quoted:
            if index == 0 and (part.text.startswith("~") or _EQUALS_NAME(part.text)):
                return None
            if "=~" in part.text:
                return None
            if glob and part.has_glob:
                return None
        texts.append(part.text)
    return "".join(texts)


def call(method: str, args: list[ast.expr], keywords: list[ast.keyword]) -> ast.Call:
    func = ast.Attribute(ast.Name(abi.OPS, ast.Load()), method, ast.Load())
    return ast.Call(func, args, keywords)
