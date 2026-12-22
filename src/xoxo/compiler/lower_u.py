"""U nodes to Python AST.

Lists, pipelines, groups, captures, `![…]`, `!(…)` and the words of commands, with the
checks that the failure rules ask for. For example:

    ls -la | grep py  ->  __xoxo__.run([__xoxo__.cmd(['ls', '-la']),
                                        __xoxo__.cmd(['grep', 'py'])], joins=('|',))
    ls *.py           ->  __xoxo__.run([__xoxo__.cmd(
                              ['ls', __xoxo__.word(('bare', '*.py'))])])

A word without expansion is a constant; any other is a call of ``__xoxo__.word`` on its
parts, which gives a list of words.
"""

import ast
import re
from collections.abc import Callable

from xoxo.compiler import abi
from xoxo.compiler.checks import check_function_side
from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.nodes import (
    STDOUT,
    Body,
    Brace,
    Capture,
    CondOp,
    EnvAssign,
    GlobQual,
    GlobString,
    Group,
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
)
from xoxo.syntax.source import SourceFile, Span


class ULowering:
    """Lowers the U nodes of one source. ``expression`` lowers the Python region of
    an `@(X)`."""

    def __init__(
        self, src: SourceFile, expression: Callable[[PRegion], ast.expr]
    ) -> None:
        self.src = src
        self._expression = expression
        # Whether the group lists of the chain being lowered are checked: ``run`` and
        # ``feed`` are called back by the chain's fold, which cannot pass it on.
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

    def capture(self, node: Capture) -> ast.Call:
        """`$(A; B)` as `O.capture(lambda: A, lambda: B)`, `${ A }` with
        `subshell=False`; no `await`, `yield` or `:=` in the lists."""
        form = "`$(…)`" if node.subshell else "`${ … }`"
        thunks = self._thunks(self._lists(node.body), form, checked=False, leading=True)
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
        cmds, keywords = self._pipeline_args(pipeline, capture, checked=False)
        if announce:  # `p &`: the interactive shell says when it ends
            keywords.append(ast.keyword("announce", ast.Constant(True)))
        return self.at(call(abi.START, [cmds], keywords), span)

    def result(self, node: ResultForm) -> ast.Call:
        """`![A; B]` as `O.result(lambda: A, lambda: B)`, `![L |-oe]` with
        `capture='both'`: not a subshell; every list but the last is checked.
        `$[A; B]` is `O.uncaptured(lambda: A, lambda: B)`."""
        if node.uncaptured:
            thunks = self._thunks(
                self._lists(node.body), "`$[…]`", checked=False, leading=True
            )
            return self.at(call(abi.UNCAPTURED, thunks, []), node.span)
        thunks = self._thunks(
            self._lists(node.body), "`![…]`", checked=False, leading=True
        )
        keywords: list[ast.keyword] = []
        if node.streams:
            capture = ast.Constant(_STREAMS[node.streams])
            keywords.append(ast.keyword("capture", capture))
        return self.at(call(abi.RESULT, thunks, keywords), node.span)

    def _lists(self, body: Body) -> tuple[UList, ...]:
        """The lists of ``body``; one with Python statements has none yet."""
        if body.region is not None:
            raise self.unsupported(body.region.span, "Python statements in a group")
        return body.lists

    def _thunks(
        self,
        lists: tuple[UList, ...],
        what: str,
        *,
        checked: bool,
        leading: bool | None = None,
    ) -> list[ast.expr]:
        """One lambda per list, which may not use `await`, `yield` or `:=`. The last
        list is checked as ``checked`` says, the others as ``leading`` (``checked``
        when None): a form that holds a value checks them, whatever it is used for; a
        group does as the statement that holds it does, so a tested `(false; x) || y`
        goes on, as in bash."""
        thunks: list[ast.expr] = []
        last = len(lists) - 1
        for index, ulist in enumerate(lists):
            wanted = checked if index == last or leading is None else leading
            body = self.ulist(ulist, checked=wanted)
            check_function_side(body, self.src, what)
            arguments = ast.arguments([], [], None, [], [], None, [])
            thunks.append(self.at(ast.Lambda(arguments, body), ulist.span))
        return thunks

    def _subshell(
        self,
        group: Group,
        *,
        checked: bool,
        capture: str = "",
        stdin: ast.expr | None = None,
        bang: bool = False,
    ) -> ast.Call:
        """`( A ; B ) > f` as `O.subshell(lambda: A, lambda: B, redirects=[…])`, `{ A ;
        B }` as `O.block(…)`; the lists are checked when the statement that holds the
        group is. As a stage of a chain it also takes the value of `<|`/`|$`
        (``stdin``, evaluated before the redirect targets) and the ``capture`` of a
        value that is read. With ``bang`` (`! ( A )`) the status is inverted and the
        lists are not checked: the statement tests it."""
        thunks = self._thunks(
            self._lists(group.body), "a group", checked=checked and not bang
        )
        keywords: list[ast.keyword] = []
        if bang:
            keywords.append(ast.keyword("bang", ast.Constant(True)))
        if stdin is not None:
            keywords.append(ast.keyword("stdin", stdin))
        if group.redirects:
            redirects = ast.List(
                elts=[self._redir(r) for r in group.redirects], ctx=ast.Load()
            )
            keywords.append(ast.keyword("redirects", redirects))
        if capture:
            keywords.append(ast.keyword("capture", ast.Constant(capture)))
        name = abi.SUBSHELL if group.subshell else abi.BLOCK
        return self.at(call(name, thunks, keywords), group.span)

    def _stage(self, group: Group, *, checked: bool) -> ast.Call:
        """`( A ; B ) | c` as `O.stage(lambda: A, lambda: B, shown=…, redirects=[…])`
        among the commands: a command that runs the group as a function alias stage
        does (decision 203). As in a group, the lists but the last are checked when the
        statement that holds the pipeline is checked; the pipeline tests the last."""
        thunks = self._thunks(
            self._lists(group.body), "a group", checked=False, leading=checked
        )
        shown = "( … )" if group.subshell else "{ … }"
        keywords = [ast.keyword("shown", ast.Constant(shown))]
        if group.redirects:
            redirects = ast.List(
                elts=[self._redir(r) for r in group.redirects], ctx=ast.Load()
            )
            keywords.append(ast.keyword("redirects", redirects))
        return self.at(call(abi.STAGE, thunks, keywords), group.span)

    def _operand(self, operand: PRegion, *, checked: bool) -> ast.expr:
        """A plain pipeline runs; a chain is a Python expression with the pipeline as
        its first stage (T6.6)."""
        match operand.pieces:
            case (Hole(node=UPipeline() as pipeline),):
                return self._run(pipeline, checked=checked)
        return self._chain(operand, checked=checked)

    def _chain(self, region: PRegion, *, checked: bool) -> ast.expr:
        """A Python region that may hold a chain, lowered with the group lists of
        its stages checked or not. Chains nest through `$(…)`: the flag is restored."""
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
        if isinstance(group := pipeline.elements[0], Group) and not pipeline.joins:
            run = self._subshell(
                group,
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
        if isinstance(group := pipeline.elements[0], Group) and not pipeline.joins:
            return self._subshell(
                group, checked=checked, capture=capture, stdin=stdin, bang=pipeline.bang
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
        ``target``'s (None: the last element is a group, which takes none)."""
        self._args_target = target
        thunks = self._thunks(lists, "an alias", checked=True)
        return call(abi.BLOCK, thunks, [])

    def _cmd(self, command: UCommand | Group | UTest, *, checked: bool) -> ast.Call:
        if isinstance(command, UTest):
            return self._test(command)
        if isinstance(command, Group):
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
                    self._lists(body), "`<(…)`", checked=False, leading=True
                )
                call_ = self.at(call(abi.PROCSUB, thunks, []), part.span)
                return self._value(call_, in_dq=False)
            case Lit(text=text, quoted=quoted):
                items = ("lit" if quoted else "bare", text)
            case Var(name=name, default=None):
                items = ("env", name)
            case Var(name=name, default=str() as default):
                items = ("env_default", name, default)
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
