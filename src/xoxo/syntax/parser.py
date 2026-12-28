"""Tokens to xoxo AST.

The module is a P region whose holes are the U forms (lists of pipelines, subshells,
groups, captures, jobs), value pipes, guards and the heads and parentheses of arrow
lambdas. The first scanner error in the text
and every construct the language does not have yet raise ``XoxoSyntaxError``.
"""

import itertools
import keyword
from dataclasses import dataclass, field
from typing import Literal, TypeGuard

from xoxo.syntax import nesting
from xoxo.syntax.arrows import Arrow, arrows
from xoxo.syntax.braces import BraceError, has_unquoted_brace, parse_braces
from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.keywords import RESERVED_NAME
from xoxo.syntax.nodes import (
    BOTH_STREAMS,
    NO_STREAMS,
    STDOUT,
    Assigns,
    Body,
    Brace,
    Capture,
    Compound,
    CondOp,
    EnvAssign,
    EnvRef,
    ExportItem,
    Exports,
    GlobQual,
    GlobString,
    Guard,
    Hole,
    JobForm,
    LambdaColon,
    LambdaHead,
    Lit,
    Module,
    Nest,
    PathClose,
    PathOpen,
    Piece,
    Pipe,
    PRegion,
    ProcSub,
    PySubst,
    Redir,
    RedirOp,
    Reindent,
    ResultForm,
    Session,
    Status,
    StatusRef,
    Streams,
    Text,
    UCommand,
    UList,
    UPipeline,
    UPipeRHS,
    UTest,
    Var,
    Word,
    WordPart,
    WrapClose,
    WrapOpen,
)
from xoxo.syntax.redirect_rules import refused_redirect
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile, Span
from xoxo.syntax.tokens import (
    BODY_OPENERS,
    BRACE_OPENERS,
    FLAG_OPENERS,
    PAREN_OPENERS,
    Frame,
    Mode,
    QuoteFrame,
    Tok,
    Token,
    UListFrame,
)

# What the user sees for a token kind the parser does not handle yet.
_NOT_IMPLEMENTED = {
    Tok.OPEN_U: "`$ `",
}
# The redirection operators as (fd, operation, fd merged into when it is a `dup`).
_REDIRECTS: dict[str, tuple[int, RedirOp, int | None]] = {
    "<": (0, "<", None), "<<<": (0, "<<<", None),
    ">": (1, ">", None), ">>": (1, ">>", None),
    "&>": (1, "&>", None), "&>>": (1, "&>>", None),
    "2>": (2, ">", None), "2>>": (2, ">>", None),
    "2>&1": (2, "dup", 1), "1>&2": (1, "dup", 2), ">&2": (1, "dup", 2),
}  # fmt: skip
_JOINS: dict[Tok, Literal["|", "|&"]] = {Tok.PIPE: "|", Tok.PIPE_AMP: "|&"}
# Tokens that start or continue a word.
_WORD_START = frozenset(
    {
        Tok.W_TEXT, Tok.W_ESC, Tok.W_SQ, Tok.W_TSQ, Tok.DQ_OPEN, Tok.VAR,
        Tok.VAR_BRACED, Tok.VAR_DEFAULT, Tok.STATUS, Tok.SUBST_OPEN, Tok.PSUBST_OPEN,
        Tok.CSUBST_OPEN, Tok.PROC_OPEN, Tok.GLOB_QUAL,
    }
)  # fmt: skip
# What ends the words of `export` and `local -x`.
_EXPORT_ENDS = frozenset(
    {Tok.NEWLINE, Tok.SEMI, Tok.COMMENT, Tok.CLOSE, Tok.CAPTURE_FLAGS}
)  # fmt: skip
# After these, a `;` has no statement before it.
_NO_STATEMENT = BODY_OPENERS | {
    None, Tok.SEMI, Tok.NEWLINE, Tok.COMMENT, Tok.INDENT, Tok.HEADER_COLON
}  # fmt: skip
# The value pipe operators.
_VALUE_PIPES: dict[Tok, Literal["|>", "<|", "|$"]] = {
    Tok.VPIPE: "|>",
    Tok.LPIPE: "<|",
    Tok.UPIPE: "|$",
}
# Tokens that open and close a bracket or a form, for matching them up.
_CLOSERS = frozenset({Tok.PY_CLOSE, Tok.CLOSE})
# Tokens that hold no code.
_BLANK = frozenset({Tok.NEWLINE, Tok.COMMENT})
# Tokens that end a pipeline: the statement, a header's colon, an enclosing form.
_LIST_OPS: dict[Tok, Literal["&&", "||"]] = {Tok.AND_AND: "&&", Tok.OR_OR: "||"}
_PIPELINE_ENDS = frozenset(
    {Tok.NEWLINE, Tok.SEMI, Tok.COMMENT, Tok.HEADER_COLON, Tok.CLOSE, Tok.CAPTURE_FLAGS}
    | _LIST_OPS.keys()
)
# Tokens that end the `@ X` that closes a list (it extends as far as Python text does).
_TAIL_ENDS = _PIPELINE_ENDS | {Tok.AMP}
# A pipeline after `|$` may stand in a P bracket, whose closer ends it too.
_U_ENDS = _TAIL_ENDS | {Tok.PY_CLOSE}
# The list contexts whose last operand must end in a command.
_VALUE_FORMS = frozenset({"capture", "result", "uncaptured", "job"})
# The closer of each form that takes capture flags.
_CLOSERS_OF = {
    "$(": ")",
    "<(": ")",
    "![": "]",
    "$[": "]",
    "!(": ")",
    "(": ")",
    "${ ": " }",
    "{ ": " }",
}
_COMPOUND_OPENERS = frozenset({Tok.SUBSHELL_OPEN, Tok.BRACE_OPEN})
# The operators of `[[ … ]]` that are not words, as the scanner gives them.
_COND_OPS: dict[str, Literal["&&", "||", "!", "(", ")", "<", ">"]] = {
    "&&": "&&", "||": "||", "!": "!", "(": "(", ")": ")", "<": "<", ">": ">",
}  # fmt: skip
# After these an operand may start: `-o` there would be bash's option test.
_UNARY_AFTER = frozenset({"&&", "||", "(", "!"})
_STREAM_FLAGS: dict[str, Literal["out", "err"]] = {"o": "out", "e": "err"}
# Tokens of Python text that stay as they are in the source.
_P_TEXT = frozenset(
    {
        Tok.PY, Tok.PY_STR, Tok.PY_OPEN, Tok.PY_CLOSE, Tok.INDENT, Tok.NEWLINE,
        Tok.COMMENT, Tok.HEADER_COLON, Tok.DECORATOR_AT, Tok.SEMI, Tok.STMT_P,
        Tok.ARROW,
    }
)  # fmt: skip


def parse(src: SourceFile, *, default: Mode = Mode.U) -> Module:
    """Parse ``src`` into a ``Module``; raises ``XoxoSyntaxError``."""
    result = scan(src, default=default)
    # Errors found after the fact come later in the list than the ones after them.
    errors = [
        *result.diagnostics,
        *_unclosed_quotes(result.stack),
        *_unclosed_brackets(result.stack),
    ]
    if errors:
        raise XoxoSyntaxError(min(errors, key=lambda d: d.span.start), src)
    tokens = result.tokens
    # Continuations only join lines; the parser does not need them, nor a comment
    # that ends a line that goes on (`ls | # c`, `[ -f x # c`, 2026-11-22).
    significant = [
        t
        for i, t in enumerate(tokens)
        if t.kind is not Tok.CONT
        and not (
            t.kind is Tok.COMMENT
            and i + 1 < len(tokens)
            and tokens[i + 1].kind is Tok.CONT
        )
    ]
    return _Parser(src, significant, default).module()


def _unclosed_quotes(stack: list[Frame]) -> list[Diagnostic]:
    """A quote frame left open at the end of a whole text is an error at its opener."""
    return [
        Diagnostic(Span(f.start, f.start + len(f.closer)), "unclosed quote")
        for f in stack
        if isinstance(f, QuoteFrame)
    ]


def _unclosed_brackets(stack: list[Frame]) -> list[Diagnostic]:
    """A `[` or `{` of a U word left open at the end of a whole text."""
    return [
        Diagnostic(
            Span(start, start + 1),
            f"unclosed `{char}`",
            "a group is `{ cmd; … }`, with a space after the `{`"
            if command_word
            else f"close it, or quote or escape it: `\\{char}`",
        )
        for f in stack
        if isinstance(f, UListFrame)
        for char, start, command_word in f.brackets
    ]


class _Parser:
    def __init__(self, src: SourceFile, tokens: list[Token], default: Mode) -> None:
        self.src = src
        self.tokens = tokens
        self.default = default
        self.file_default_p = False  # `@@` was seen
        self.i = 0
        self.lambdas = _Lambdas(src.text, tokens)
        # the parentheses of a lambda's parameters do not group, whatever they hold
        self.guards = _guard_indices(src.text, tokens) - self.lambdas.heads.keys()
        self.nesting = nesting.plan(src.text, tokens)
        self.flow = _Flow()  # of the region read last
        self._forms: list[str] = []  # the openers of the `$(`, `![`, `!(` being read

    # --- helpers -------------------------------------------------------------------

    def _peek(self) -> Token | None:
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def _next(self) -> Token:
        token = self.tokens[self.i]
        self.i += 1
        return token

    def _fail(
        self, token: Token, message: str, hint: str | None = None
    ) -> XoxoSyntaxError:
        diagnostic = Diagnostic(Span(token.start, token.end), message, hint)
        return XoxoSyntaxError(diagnostic, self.src)

    def _fail_span(
        self, span: Span, message: str, hint: str | None = None
    ) -> XoxoSyntaxError:
        return XoxoSyntaxError(Diagnostic(span, message, hint), self.src)

    def _not_implemented(self, token: Token) -> XoxoSyntaxError:
        if (what := _NOT_IMPLEMENTED.get(token.kind)) is None:
            return self._fail(token, f"unexpected `{self._text(token)}`")
        return self._fail(token, f"{what}: not implemented yet")

    # --- grammar -------------------------------------------------------------------

    def module(self) -> Module:
        """The module; of the parser's error and the plan's first diagnostic,
        the one that starts first is raised."""
        plan_errors = self.nesting.diagnostics
        try:
            region = self._region("module", 0, frozenset())
        except XoxoSyntaxError as error:
            if plan_errors and plan_errors[0].span.start < error.diagnostic.span.start:
                raise XoxoSyntaxError(plan_errors[0], self.src) from None
            raise
        if plan_errors:
            raise XoxoSyntaxError(plan_errors[0], self.src)
        return Module(
            region.span, region, Mode.P if self.file_default_p else self.default
        )

    def _region(
        self,
        kind: Literal["module", "expr"],
        start: int,
        enders: frozenset[Tok],
        leading: Hole | None = None,
    ) -> PRegion:
        """The Python text from ``start`` and the xoxo forms in it: tokens are read up
        to one of ``enders`` (not consumed) or the last one. Text pieces are exact
        source slices; each form is a hole, each value pipe a ``Pipe`` and each P
        bracket that holds one a ``Guard``; `@ ` and `@@` are dropped.
        ``leading`` is the U pipeline that starts an operand. ``self.flow`` says
        what the region does with its value pipes."""
        pieces = _Pieces(self.src.text, start)
        flow = _Flow()
        if leading is not None:
            pieces.hole(leading)
            if isinstance(leading.node, UPipeline):
                flow.left = leading.node
        wrapped: list[int] = []  # where the body of each open `WrapOpen` ends
        while (token := self._peek()) is not None and token.kind not in enders:
            self._close_wraps(pieces, wrapped)
            indent = self.nesting.reindents.get(self.i) if kind == "module" else None
            if indent is not None:
                stop = token.end if token.kind is Tok.INDENT else token.start
                pieces.reindent(Reindent(Span(token.start, stop), indent))
            if token.kind in _VALUE_PIPES:
                self._value_pipe(token, pieces, flow)
                continue
            flow.left = None
            self._lambda_pieces(pieces, wrapped)
            match token.kind:
                case Tok.HEADER_COLON if nest := self.nesting.nests.get(self.i):
                    self.i += 1
                    marker = self.tokens[self.i]
                    pieces.nest(Nest(Span(token.end, marker.start), nest))
                    continue
                case Tok.STMT_P if (nest := self.nesting.nests.get(self.i)) is not None:
                    before = self.tokens[self.i - 1]
                    pieces.nest(Nest(Span(before.end, token.start), nest))
                    self.i += 1
                    continue
                case Tok.STMT_U:
                    pieces.hole(self._statement())
                    if (
                        self.tokens[self.i - 1].kind is Tok.AMP
                        and self._starts_statement()
                    ):
                        pieces.text(self.tokens[self.i - 1].end, "; ")  # `a & b`
                    continue
                case Tok.OPEN_U:
                    pieces.hole(self._open_form())
                    continue
                case Tok.RESULT_OPEN | Tok.UNCAPTURED_OPEN:
                    pieces.hole(self._result_form())
                    continue
                case Tok.JOB_OPEN:
                    pieces.hole(self._job_form())
                    continue
                case Tok.SUBST_OPEN | Tok.CSUBST_OPEN:
                    self.i += 1
                    capture = self._capture(token, in_dq=False)
                    pieces.hole(Hole(capture.span, capture))
                    continue
                case Tok.GLOB_OPEN:
                    self.i += 1
                    glob = self._glob_string(token)
                    pieces.hole(Hole(glob.span, glob))
                    continue
                case Tok.EXPORT:
                    pieces.hole(self._export_target())
                    continue
                case Tok.VAR:
                    node: EnvRef | StatusRef = EnvRef(_span(token), str(token.value))
                    pieces.hole(Hole(_span(token), node))
                case Tok.STATUS:
                    pieces.hole(Hole(_span(token), StatusRef(_span(token))))
                case Tok.SESSION:
                    pieces.session(Session(_span(token)))
                case Tok.PATH_OPEN:
                    pieces.path_open(PathOpen(_span(token), str(token.value)))
                case Tok.PATH_CLOSE:
                    pieces.path_close(PathClose(_span(token)))
                case Tok.OPEN_P:
                    pieces.drop(token.start, self._after_blanks(token.end))
                case Tok.FILE_DEFAULT_P:
                    self.file_default_p = True
                    pieces.drop(token.start, token.end)
                case Tok.SEMI if self._empty_statement():
                    raise self._fail(token, "empty statement")
                case Tok.AMP:
                    raise self._lone_amp(token)
                case Tok.CAPTURE_FLAGS:
                    raise self._misplaced_flags(token)
                case Tok.ARROW if error := self.lambdas.arrows[self.i].diagnostic:
                    raise XoxoSyntaxError(error, self.src)
                case Tok.PY_OPEN if self.i in self.guards:
                    pieces.guard(Guard(_span(token)))
                    flow.open_brackets.append(False)
                case Tok.PY_OPEN:
                    flow.open_brackets.append(False)
                case Tok.PY_CLOSE:
                    if flow.open_brackets:
                        flow.open_brackets.pop()
                case Tok.PY if reserved := RESERVED_NAME.search(self._text(token)):
                    start = token.start + reserved.start()
                    raise self._fail_span(
                        Span(start, start + len(reserved.group())),
                        f"`{reserved.group()}` is a name reserved by xoxo",
                        "choose another name",
                    )
                case Tok.PY if flow.open_brackets and "," in self._text(token):
                    flow.open_brackets[-1] = False  # a new argument or element
                case _ if token.kind in _P_TEXT:
                    pass
                case _:
                    raise self._not_implemented(token)
            self.i += 1
        self._close_wraps(pieces, wrapped)
        end = len(self.src.text) if token is None else token.start
        self.flow = flow
        ends_in_u = flow.ends_in_u or leading is None
        return PRegion(Span(start, end), pieces.finish(end), kind, ends_in_u)

    def _lambda_pieces(self, pieces: "_Pieces", wrapped: list[int]) -> None:
        """What the arrow lambdas put in place of the current token, or before it."""
        token = self.tokens[self.i]
        if (arrow := self.lambdas.heads.get(self.i)) is not None:
            if self.lambdas.is_wrapped(arrow):
                pieces.add(WrapOpen(Span(token.start, token.start)))
                wrapped.append(arrow.end)
            if arrow.params:
                stop = token.end if len(arrow.params) > 1 else token.start
                pieces.add(LambdaHead(Span(token.start, stop)))
        if (arrow := self.lambdas.colons.get(self.i)) is not None:
            stop = self.tokens[arrow.index].end
            pieces.add(LambdaColon(Span(token.start, stop), not arrow.params))

    def _close_wraps(self, pieces: "_Pieces", wrapped: list[int]) -> None:
        """The `)` of the wrapped lambdas whose body the tokens read so far end."""
        for end in [end for end in wrapped if end <= self.i]:
            wrapped.remove(end)
            at = self.tokens[end - 1].end
            pieces.add(WrapClose(Span(at, at)))

    def _value_pipe(self, token: Token, pieces: "_Pieces", flow: "_Flow") -> None:
        """A `|>`, `<|` or `|$` (and the U pipeline after it) in a region, with the
        checks that need to know what stands on its left."""
        op = _VALUE_PIPES[token.kind]
        following = self.tokens[self.i + 1] if self.i + 1 < len(self.tokens) else None
        end = token.end
        if following is not None and "\n" in self.src.text[token.end : following.start]:
            end = following.start  # the pipe, the newline and the indentation
        pipe = Pipe(Span(token.start, end), op)
        top = not flow.open_brackets
        if op == "<|":
            # one `<|` per bracket frame (or per statement outside any bracket)
            chained = (
                flow.open_brackets[-1]
                if flow.open_brackets
                else any(p.op == "<|" for p in flow.top)
            )
            if chained:
                raise self._fail_span(
                    pipe.span, "`<|` cannot be chained", "write `x |> g |> f`"
                )
            if flow.open_brackets:
                flow.open_brackets[-1] = True
        if op == "<|" and top:
            left = flow.left
            if left is not None and (flow.fed or _reads_stdin(left) is not None):
                raise self._fail_span(pipe.span, "stdin is given twice")
        if top:
            flow.top.append(pipe)
            flow.ends_in_u = op == "|$" or (op == "<|" and flow.left is not None)
        flow.left = None
        pieces.pipe(pipe)
        self.i += 1
        if op != "|$":
            return
        rhs = self._pipeline(token)
        if (redir := _reads_stdin(rhs)) is not None:
            raise self._fail_span(redir.span, "stdin is given twice")
        pieces.drop(pipe.span.end, rhs.span.start)
        pieces.hole(Hole(rhs.span, UPipeRHS(rhs.span, rhs)))
        if top:
            flow.left, flow.fed = rhs, True

    def _lone_amp(self, token: Token) -> XoxoSyntaxError:
        """A `&` that no Unix pipeline came before."""
        before = self.tokens[self.i - 1].kind if self.i else None
        if before in _NO_STATEMENT:
            following = (
                self.tokens[self.i + 1] if self.i + 1 < len(self.tokens) else None
            )
            if (
                following is not None
                and following.kind is Tok.AMP
                and following.start == token.end
            ):
                span = Span(token.start, following.end)
                return self._fail_span(span, "missing command before `&&`")
            return self._fail(token, "missing command before `&`")
        return self._fail(
            token,
            "`&` can only end a Unix pipeline",
            "in Python text it is the bitwise and, which needs an operand",
        )

    def _starts_statement(self) -> bool:
        """Whether a statement starts at the current token."""
        token = self._peek()
        return token is not None and token.kind in (Tok.STMT_U, Tok.STMT_P)

    def _blank_since(self, first: int) -> bool:
        """Whether the tokens read since index ``first`` hold no code: a region made of
        them would be an empty tuple once wrapped in parentheses."""
        return all(t.kind in _BLANK for t in self.tokens[first : self.i])

    def _after_blanks(self, offset: int) -> int:
        """``offset`` moved past the spaces and tabs that follow it."""
        text = self.src.text
        while offset < len(text) and text[offset] in " \t":
            offset += 1
        return offset

    def _empty_statement(self) -> bool:
        """Whether the `;` at the current token has no statement before it."""
        before = self.tokens[self.i - 1].kind if self.i else None
        return before in _NO_STATEMENT

    def _statement(self) -> Hole:
        """STMT_U [`$ `] list: a hole for the list, from its first token to its last
        (the comment, `;` and newline after it stay text)."""
        start = self._next()
        following = self._peek()
        if following and following.kind is Tok.EXPORT:
            return self._exports()
        opener = self._next() if following and following.kind is Tok.OPEN_U else start
        first = opener.start if opener.kind is Tok.OPEN_U else None
        ulist = self._list(opener, "stmt", first)
        if (amp := self._peek()) is not None and amp.kind is Tok.AMP:
            ulist = self._background(ulist, amp)
        if (
            opener.kind is not Tok.OPEN_U
            and (lone := _lone_subst_pipeline(ulist)) is not None
        ):
            raise XoxoSyntaxError(
                Diagnostic(
                    lone.span,
                    "`@(…)` alone is not a statement",
                    "write `$ @(x)` to run the command, `@ x` for the value",
                ),
                self.src,
            )
        return Hole(ulist.span, ulist)

    def _export_target(self) -> Hole:
        """`export X` or `local -x X` before the `=` of the Python form: a hole in the
        place of the target."""
        start = self._next()
        how = _how(start)
        name = self._next()  # a `PY` chunk: the scanner saw a name, a blank and `=`
        operator = self._peek()
        assert operator is not None
        self._exported_name(name, self._text(name))
        span = Span(start.start, name.end)
        return Hole(span, EnvRef(span, self._text(name), how))

    def _exports(self) -> Hole:
        """`export` or `local -x` and the names and `NAME=word` items after it, up to
        the end of the statement."""
        start = self._next()
        how = _how(start)
        keyword_text = self._text(start)
        items: list[ExportItem] = []
        while (token := self._peek()) is not None and token.kind not in _EXPORT_ENDS:
            if token.kind is Tok.ENV_ASSIGN:
                assign = self._env_assign()
                self._exported_name(token, assign.name)
                items.append(ExportItem(assign.span, assign.name, assign.value))
                continue
            following = (
                self.tokens[self.i + 1] if self.i + 1 < len(self.tokens) else None
            )
            glued = (
                following is not None
                and following.kind in _WORD_START
                and not following.space_before
            )
            text = self._text(token)
            if token.kind is not Tok.W_TEXT or not text.isidentifier() or glued:
                if token.kind in _WORD_START:
                    raise self._fail(
                        token, f"`{keyword_text}` takes `X`, `X=word` or `X = value`"
                    )
                raise self._fail(
                    token, f"`{text}` after `{keyword_text}`: not implemented yet"
                )
            self.i += 1
            self._exported_name(token, text)
            items.append(ExportItem(_span(token), text, None))
        if not items:
            raise self._fail(start, f"`{keyword_text}` needs a name")
        span = Span(start.start, items[-1].span.end)
        return Hole(span, Exports(span, how, tuple(items)))

    def _exported_name(self, token: Token, name: str) -> None:
        """``name`` must be one that Python binds."""
        if keyword.iskeyword(name):
            raise self._fail(
                token,
                f"`{name}` is a Python keyword: it cannot be assigned",
                f"`${name} = …` sets the environment variable",
            )
        if RESERVED_NAME.search(name):
            raise self._fail(token, f"`{name}` is a name reserved by xoxo")

    def _background(self, ulist: UList, amp: Token) -> UList:
        """`p &`: the statement starts the pipeline in the background. Only one
        pipeline of commands, or one subshell or group alone: no list, value pipe or
        `!`."""
        pipeline = _single_pipeline(ulist)
        if not (_commands_only(pipeline) or _lone_compound(pipeline)):
            raise self._fail(
                amp,
                "`&` can only follow one pipeline of commands, a subshell or a group",
                f"`{self._as_job(ulist)}` runs it all as one job",
            )
        self.i += 1
        span = Span(ulist.span.start, amp.end)
        return UList(span, ulist.operands, ulist.ops, ulist.tail, True, ulist.context)

    def _as_job(self, ulist: UList) -> str:
        """``ulist`` written as a background statement."""
        text = self.src.text[ulist.span.start : ulist.span.end].strip()
        if "\n" in text:
            return "( … ) &"
        if _lone_compound(_single_pipeline(ulist)):
            return f"{text} &"
        return f"( {text} ) &"

    def _open_form(self) -> Hole:
        """`$ L` in Python text: the list runs to the end of its frame (a header colon,
        the end of the statement, the `)` of an enclosing form)."""
        opener = self._next()
        ulist = self._list(opener, "open", opener.start)
        return Hole(ulist.span, ulist)

    def _result_form(self) -> Hole:
        """`![L]`, `![A; B]`, `![L |-oe]`: lists separated by `;` or newlines. `$[L]`
        reads the same, without flags."""
        opener = self._next()
        uncaptured = opener.kind is Tok.UNCAPTURED_OPEN
        streams, body, whole = self._delimited(
            opener, "uncaptured" if uncaptured else "result"
        )
        return Hole(whole, ResultForm(whole, body, streams, uncaptured))

    def _job_form(self) -> Hole:
        """`!(p)`, `!(p |-o)`: one pipeline of commands."""
        streams, body, whole = self._delimited(self._next(), "job")
        lists = body.lists  # `!(` is a U list: it holds no Python statement
        if len(lists) > 1:
            raise self._fail_span(
                lists[1].span,
                "`!(…)` holds one pipeline",
                "use `![…]`, a subshell or a group",
            )
        pipeline = self._job_pipeline(lists[0])
        return Hole(whole, JobForm(whole, pipeline, streams))

    def _delimited(
        self,
        opener: Token,
        context: Literal["capture", "result", "uncaptured", "job"],
    ) -> tuple[Streams, Body, Span]:
        """The form that ``opener`` (`$(`, `![`, `!(`, already read) starts: its body,
        its flags and its whole span, with the closer read. A form with no statement,
        or whose closer is missing, is an error."""
        default = {"capture": STDOUT, "job": BOTH_STREAMS}.get(context, NO_STREAMS)
        form = self._form_text(opener)
        self._forms.append(form)
        body = self._body(opener, context)
        flags = self._peek()
        streams = default
        if flags is not None and flags.kind is Tok.CAPTURE_FLAGS:
            self.i += 1
            following = self._skip_blank_lines()
            if following is not None and following.kind is not Tok.CLOSE:
                raise self._misplaced_flags(flags, form)
            streams = self._streams(flags, form, default)
        self._forms.pop()
        closer = self._peek()
        if closer is None:
            raise self._fail(opener, f"unclosed `{form.strip()}`")
        if _no_statement(body):
            raise self._fail_span(Span(opener.start, closer.end), "missing command")
        self.i += 1
        return streams, body, Span(opener.start, closer.end)

    def _misplaced_flags(
        self, token: Token, form: str | None = None
    ) -> XoxoSyntaxError:
        """A flag word where it cannot be: not last in its form (``form`` is the form
        it should end) or in no `$(…)`, `![…]` or `!(…)` at all."""
        quote = f"quote a command named `-{token.value}`: `| '-{token.value}'`"
        if form is None:
            message = "capture flags only end `$(…)`, `![…]` or `!(…)`"
            return self._fail(token, message, quote)
        move = f"move it before the `{_CLOSERS_OF[form]}`"
        return self._fail(token, "capture flags end the form", f"{move}; {quote}")

    def _form_text(self, opener: Token) -> str:
        """How the form that ``opener`` starts is named in messages: `$(`, `${ `."""
        text = self._text(opener)
        return text + " " if opener.kind in BRACE_OPENERS else text

    def _job_pipeline(self, ulist: UList) -> UPipeline:
        """The pipeline of commands that `!(…)` holds: no `&&`, `||`, `@ X`, subshell,
        group, value pipe or `!`."""
        pipeline = _single_pipeline(ulist)
        if pipeline is not None and _commands_only(pipeline):
            return pipeline
        raise self._fail_span(
            ulist.span,
            "`!(…)` holds one pipeline of commands",
            f"`{self._as_job(ulist)}` runs it as a job, `![…]` runs it and waits",
        )

    def _streams(self, token: Token, form: str, default: Streams) -> Streams:
        """The flag word ``token`` resolved against the form's ``default`` (language
        reference, Capture flags): a lowercase letter adds a stream, an uppercase one
        removes it. A flag that changes nothing is accepted; an unknown
        letter and `$(…)` left with no stream are errors."""
        streams = set(default)
        letters = str(token.value)
        for offset, letter in enumerate(letters):
            at = token.end - len(letters) + offset
            span = Span(at, at + 1)
            name = _STREAM_FLAGS.get(letter.lower())
            if name is None:
                raise self._fail_span(
                    span,
                    f"unknown capture flag `{letter}`",
                    "flags are `o` and `e` (add a stream), `O` and `E` (remove it)",
                )
            if letter.islower():
                streams.add(name)
            else:
                streams.discard(name)
        if not streams and default == STDOUT:  # only `$(…)` has to have a value
            raise self._fail_span(
                _span(token), f"`{form}…{_CLOSERS_OF[form]}` would capture nothing"
            )
        return frozenset(streams)

    def _list(
        self,
        previous: Token,
        context: Literal[
            "stmt", "open", "capture", "result", "uncaptured", "job", "compound"
        ],
        start: int | None = None,
    ) -> UList:
        """pipeline (`&&` or `||` pipeline)* [`&&` or `||` `@ X`]: the list that starts
        after ``previous``, with its span from ``start`` (where its opener is)."""
        operands = [self._operand(previous)]
        flows = [self.flow]
        ops: list[Literal["&&", "||"]] = []
        tail: PRegion | None = None
        while (token := self._peek()) is not None and token.kind in _LIST_OPS:
            if not flows[-1].ends_in_u:
                raise self._fail_span(
                    operands[-1].span,
                    "an operand of `&&` and `||` must end in a command",
                    "use `if …:` or Python's `and`",
                )
            self.i += 1
            ops.append(_LIST_OPS[token.kind])
            following = self._peek()
            if following is None or following.kind is not Tok.OPEN_P:
                operands.append(self._operand(token))
                flows.append(self.flow)
                continue
            tail = self._tail()
            if (after := self._peek()) is not None and after.kind in _LIST_OPS:
                raise self._fail(
                    after, "`@ X` must be the last operand", "use `if …:` instead"
                )
            break
        first = operands[0].span.start if start is None else start
        flags = self._peek()
        if (
            flags is not None
            and flags.kind is Tok.CAPTURE_FLAGS
            and context not in _VALUE_FORMS
            and not (context == "stmt" and self._forms)  # the flags of the body
        ):
            raise self._misplaced_flags(flags)
        if context in _VALUE_FORMS and tail is not None:
            self._tail_in_form(tail)
        if tail is None and context in _VALUE_FORMS and not flows[-1].ends_in_u:
            self._ends_in_python(context, first, operands[-1], flows[-1])
        span = Span(first, (tail or operands[-1]).span.end)
        return UList(span, tuple(operands), tuple(ops), tail, False, context)

    def _tail_in_form(self, tail: PRegion) -> None:
        """`$(a && @ x)`: the value of the form is that of a command."""
        opener = self._forms[-1]
        form = f"{opener}…{_CLOSERS_OF[opener]}"
        raise self._fail_span(
            tail.span,
            f"`{form}` must end in a command, not Python code",
            f"move the Python part out of `{form}`, or use `if …:`",
        )

    def _ends_in_python(
        self, context: str, first: int, operand: PRegion, flow: "_Flow"
    ) -> None:
        """`$(git log |> len)`: the form holds a command; the Python part goes out."""
        opener = self._forms[-1]
        closer = _CLOSERS_OF[opener]
        pipe = flow.top[0]
        inside = self.src.text[first : pipe.span.start].strip()
        outside = self.src.text[pipe.span.start : operand.span.end].strip()
        raise self._fail_span(
            operand.span,
            f"`{opener}…{closer}` must end in a command, not Python code",
            f"write `{opener}{inside}{closer} {outside}`",
        )

    def _operand(self, previous: Token) -> PRegion:
        """A pipeline as an operand of a list; value pipes after it make the operand
        a chain, a region that starts with the pipeline's hole."""
        pipeline = self._pipeline(previous)
        hole = Hole(pipeline.span, pipeline)
        following = self._peek()
        if following is None or following.kind not in _VALUE_PIPES:
            self.flow = _Flow(ends_in_u=True)
            return PRegion(pipeline.span, (hole,), "expr")
        return self._region("expr", pipeline.span.start, _TAIL_ENDS, hole)

    def _tail(self) -> PRegion:
        """`@ X` as the last operand: Python up to the end of the list."""
        opener = self._next()
        start = self._after_blanks(opener.end)
        first = self.i
        region = self._region("expr", start, _TAIL_ENDS)
        if self._blank_since(first):
            raise self._fail(opener, "`@` needs an expression")
        return region

    def _pipeline(self, start: Token) -> UPipeline:
        """[`!`] element (`|` or `|&` element)*: a command, a subshell,
        a group or `[[ … ]]`."""
        first = self._peek()
        bang = first if first is not None and first.kind is Tok.BANG else None
        if bang is not None:
            self.i += 1
        if start.kind in _LIST_OPS and self._at_export():
            return self._export_operand(bang)
        elements = [self._element(bang or start)]
        joins: list[Literal["|", "|&"]] = []
        while (token := self._peek()) is not None:
            if token.kind in _JOINS:
                self.i += 1
                joins.append(_JOINS[token.kind])
                elements.append(self._element(token))
            elif token.kind is Tok.AMP and self._forms:
                opener = self._forms[-1]
                raise self._fail(
                    token,
                    f"`&` is not allowed inside `{opener}…{_CLOSERS_OF[opener]}`",
                    "use `!(p)` for a job you keep",
                )
            elif token.kind in _U_ENDS or token.kind in _VALUE_PIPES:
                break
            else:
                raise self._not_implemented(token)
        commands = [e for e in elements if isinstance(e, UCommand)]
        if (refused := refused_redirect(commands)) is not None:
            redir, message = refused
            raise self._fail_span(redir.span, message)
        begin = elements[0].span.start if bang is None else bang.start
        span = Span(begin, elements[-1].span.end)
        return UPipeline(span, bang is not None, tuple(elements), tuple(joins))

    def _at_export(self) -> bool:
        """Whether the word at the current token is a plain `export`."""
        token = self._peek()
        if token is None or token.kind is not Tok.W_TEXT:
            return False
        following = self.tokens[self.i + 1] if self.i + 1 < len(self.tokens) else None
        return self._text(token) == "export" and (
            following is None
            or following.kind not in _WORD_START
            or following.space_before
        )

    def _export_operand(self, bang: Token | None) -> UPipeline:
        """`export NAME NAME=word …` as an operand of `&&` or `||`: its words, read as
        a command's, are the `Exports` that is the whole pipeline."""
        if bang is not None:
            raise self._fail(bang, "`!` before `export`: not implemented yet")
        start = self._next()
        items: list[ExportItem] = []
        while (token := self._peek()) is not None and token.kind in _WORD_START:
            word = self._word(braces=False)
            items.append(self._export_word(token, word, items))
        if token is not None:
            if token.kind is Tok.REDIR:
                message = "a redirection of `export`: not implemented yet"
                raise self._fail(token, message)
            if (
                token.kind in _JOINS
                or token.kind in _VALUE_PIPES
                or token.kind is Tok.AMP
            ):
                message = f"`{self._text(token)}` after `export`: not implemented yet"
                raise self._fail(token, message)
            if token.kind not in _U_ENDS:
                raise self._not_implemented(token)
        if not items:
            raise self._fail(start, "`export` alone: not implemented yet")
        span = Span(start.start, items[-1].span.end)
        exports = Exports(span, "export", tuple(items))
        return UPipeline(span, False, (exports,), ())

    def _export_word(
        self, token: Token, word: Word, before: list[ExportItem]
    ) -> ExportItem:
        """The item that ``word``, which starts at ``token``, is, split at the first
        `=` of its leading unquoted text."""
        first = word.parts[0]
        if isinstance(first, Lit) and not first.quoted:
            name, sign, rest = first.text.partition("=")
            if name.isidentifier() and (sign or len(word.parts) == 1):
                self._exported_name(token, name)
                if not sign:
                    return ExportItem(word.span, name, None)
                start = first.span.start + len(name) + 1
                parts = word.parts[1:]
                if rest:
                    lit = Lit(Span(start, first.span.end), rest, False, False)
                    parts = (lit, *parts)
                end = word.span.end if parts else start
                value = Word(Span(start, end), parts)
                self._no_qualifiers(value, "the value of `NAME=value` is not globbed")
                return ExportItem(word.span, name, value)
        text = self.src.text[word.span.start : word.span.end]
        if text == "-n":
            message = "`export -n` is not in the language"
            raise self._fail_span(word.span, message, "`del $X`")
        if text.startswith("-"):
            message = "`export` options: not implemented yet"
            raise self._fail_span(word.span, message)
        hint = None
        if text == "=" and before and before[-1].value is None:
            following = self._peek()
            value_text = ""
            if following is not None and following.kind in _WORD_START:
                span = self._word(braces=False).span
                value_text = self.src.text[span.start : span.end]
            hint = f"`export {before[-1].name}={value_text}`"
        raise self._fail_span(word.span, "`export` takes `X` or `X=word` here", hint)

    def _element(self, previous: Token) -> UCommand | Compound | UTest | Assigns:
        """A subshell, a group or a `[[ … ]]` where one starts, else a command."""
        token = self._peek()
        if token is not None and token.kind in _COMPOUND_OPENERS:
            return self._compound()
        if token is not None and token.kind is Tok.TEST_OPEN:
            return self._test()
        return self._command(previous)

    def _test(self) -> UTest:
        """`[[ … ]]` and the redirections after its `]]`; the opener is next."""
        opener = self._next()
        items: list[CondOp | Word] = []
        while (token := self._peek()) is not None and token.kind is not Tok.TEST_CLOSE:
            if token.kind is Tok.TEST_OP:
                self.i += 1
                items.append(CondOp(_span(token), _COND_OPS[str(token.value)]))
            elif token.kind in _WORD_START:
                items.append(self._word(braces=False))  # bash expands none in `[[`
            else:
                raise self._not_implemented(token)
        closer = self._peek()
        if closer is None:
            raise self._fail(opener, "unclosed `[[`", "close it with a word `]]`")
        self.i += 1
        self._check_cond(items)
        redirects: list[Redir] = []
        while (token := self._peek()) is not None and token.kind is Tok.REDIR:
            redirects.append(self._redirect())
        end = redirects[-1].span.end if redirects else closer.end
        return UTest(Span(opener.start, end), tuple(items), tuple(redirects))

    def _check_cond(self, items: list[CondOp | Word]) -> None:
        """`-o` where an operand starts tests a bash option: xoxo has none."""
        starts = True
        for item in items:
            if starts and isinstance(item, Word) and _literal_text(item) == "-o":
                raise self._fail_span(
                    item.span,
                    "`-o` tests a bash option",
                    "an xoxo option is tested with `shopt -q NAME`",
                )
            starts = isinstance(item, CondOp) and item.op in _UNARY_AFTER

    def _compound(self) -> Compound:
        """`( L ; L … )` or `{ L ; L … }` and the redirections after the closer."""
        opener = self._next()
        subshell = opener.kind is Tok.SUBSHELL_OPEN
        form = self._form_text(opener)
        self._forms.append(form)
        body = self._body(opener, "compound")
        self._forms.pop()
        closer = self._peek()
        if closer is None:
            raise self._fail(opener, f"unclosed `{form.strip()}`")
        if _no_statement(body):
            raise self._fail_span(Span(opener.start, closer.end), "missing command")
        self.i += 1
        redirects: list[Redir] = []
        while (token := self._peek()) is not None and token.kind is Tok.REDIR:
            redirects.append(self._redirect())
        token = self._peek()
        if token is not None and token.kind in _WORD_START:
            what = "a subshell" if subshell else "a group"
            raise self._fail(token, f"{what} takes redirections, not arguments")
        end = redirects[-1].span.end if redirects else closer.end
        return Compound(Span(opener.start, end), body, tuple(redirects), subshell)

    def _command(self, previous: Token) -> UCommand | Assigns:
        """Env assignments and words up to the next operator; ``previous`` is the
        token before them. Assignments alone are not a command."""
        assigns: list[EnvAssign] = []
        words: list[Word] = []
        redirects: list[Redir] = []
        while (token := self._peek()) is not None:
            if token.kind is Tok.ENV_ASSIGN and not words:
                assigns.append(self._env_assign())
            elif token.kind is Tok.REDIR:
                redirects.append(self._redirect())
            elif token.kind is Tok.BANG:
                raise self._fail(token, "`!` can only start a pipeline")
            elif token.kind is Tok.TEST_OPEN:  # after `NAME=value`
                raise self._fail(
                    token, "`NAME=value` before `[[ … ]]`: not implemented yet"
                )
            elif token.kind in _WORD_START:
                words.append(self._word())
            else:
                break
        if assigns and not words and not redirects:
            return self._assigns(assigns)
        if not words:
            if redirects:  # a redirection needs a command to apply to
                raise self._fail_span(redirects[0].span, "missing command")
            if (
                previous.kind in _JOINS
                or previous.kind in _LIST_OPS
                or previous.kind is Tok.BANG
            ):
                symbol = self._text(previous)
                raise self._fail(previous, f"missing command after `{symbol}`")
            token = self._peek()
            if token is None:  # only line continuations follow the statement start
                end = len(self.src.text)
                raise self._fail_span(Span(previous.end, end), "missing command")
            if token.kind in _JOINS or token.kind in _LIST_OPS:  # an operator follows
                raise self._fail(token, f"missing command before `{self._text(token)}`")
            raise self._fail(previous, "missing command")
        self._check_command_name(words[0])
        items: list[EnvAssign | Word | Redir] = [*assigns, *words, *redirects]
        span = Span(min(i.span.start for i in items), max(i.span.end for i in items))
        return UCommand(span, tuple(assigns), tuple(words), tuple(redirects))

    def _assigns(self, items: list[EnvAssign]) -> Assigns:
        """`NAME=value` items with no command: each name must be one Python binds."""
        for item in items:
            if keyword.iskeyword(item.name):
                raise self._fail_span(
                    item.span,
                    f"`{item.name}` is a Python keyword: it cannot be assigned",
                    f"`${item.name} = …` sets the environment variable",
                )
        span = Span(items[0].span.start, items[-1].span.end)
        return Assigns(span, tuple(items))

    def _check_command_name(self, word: Word) -> None:
        """A glob or a brace expansion in command position is an error (language
        reference, Words)."""
        for part in word.parts:
            if (isinstance(part, Lit) and part.has_glob) or isinstance(part, GlobQual):
                raise self._fail_span(part.span, "a glob cannot be a command name")
            if isinstance(part, Brace):
                raise self._fail_span(
                    part.span, "brace expansion cannot be a command name"
                )

    def _redirect(self) -> Redir:
        """A redirection and its target word (a `dup` has none)."""
        token = self._next()
        fd, op, merged = _REDIRECTS[str(token.value)]
        if merged is not None:
            return Redir(Span(token.start, token.end), fd, op, merged)
        following = self._peek()
        if following is None or following.kind not in _WORD_START:
            raise self._fail(token, f"`{token.value}` needs a target")
        target = self._word()
        if op == "<<<":
            self._no_qualifiers(target, "a `<<<` string is not globbed")
        for part in target.parts:
            if isinstance(part, Brace):
                raise self._fail_span(
                    part.span,
                    "a redirection target is one word; brace expansion gives several",
                )
        return Redir(Span(token.start, target.span.end), fd, op, target)

    def _no_qualifiers(self, word: Word, message: str) -> None:
        """A word that is never globbed takes no glob qualifiers."""
        for part in word.parts:
            if isinstance(part, GlobQual):
                raise self._fail_span(part.span, message, "quote the parentheses")

    def _env_assign(self) -> EnvAssign:
        """`NAME=` and the word attached to it, which may be empty."""
        token = self._next()
        following = self._peek()
        if (
            following is None
            or following.kind not in _WORD_START
            or following.space_before
        ):
            value = Word(Span(token.end, token.end), ())
        else:
            value = self._word(braces=False)  # literal, as in bash
            self._no_qualifiers(value, "the value of `NAME=value` is not globbed")
        return EnvAssign(Span(token.start, value.span.end), str(token.value), value)

    # --- words ---------------------------------------------------------------------

    def _word(self, *, braces: bool = True) -> Word:
        """The word at the current token: its parts up to the next whitespace, with
        its brace expansions parsed unless ``braces`` is off."""
        first = self.i
        parts: list[WordPart] = []
        while True:
            self._part(parts)
            token = self._peek()
            if token is None or token.kind not in _WORD_START or token.space_before:
                break
        span = Span(self.tokens[first].start, self.tokens[self.i - 1].end)
        if braces and has_unquoted_brace(parts):
            try:
                return Word(span, parse_braces(tuple(parts), span))
            except BraceError as error:
                raise self._fail_span(error.span, error.message) from None
        return Word(span, tuple(parts))

    def _part(self, parts: list[WordPart]) -> None:
        """Read the token at the current position as a part of the word."""
        token = self._next()
        span = Span(token.start, token.end)
        match token.kind:
            case Tok.W_TEXT:
                _add(parts, Lit(span, self._text(token), False, False))
            case Tok.GLOB_QUAL:
                parts.append(GlobQual(span, str(token.value)))
            case Tok.W_ESC:
                _add(parts, Lit(span, str(token.value), True, False))
            case Tok.W_SQ | Tok.W_TSQ:
                width = 3 if token.kind is Tok.W_TSQ else 1
                inner = self.src.text[token.start + width : token.end - width]
                _add(parts, Lit(span, inner, True, False))
            case Tok.DQ_OPEN:
                self._double_quoted(parts, token)
            case Tok.PSUBST_OPEN:
                parts.append(self._py_subst(token, in_dq=False))
            case Tok.SUBST_OPEN | Tok.CSUBST_OPEN:
                parts.append(self._capture(token, in_dq=False))
            case Tok.PROC_OPEN:
                _, body, whole = self._delimited(token, "capture")
                parts.append(ProcSub(whole, body))
            case Tok.VAR | Tok.VAR_BRACED | Tok.VAR_DEFAULT | Tok.STATUS:
                parts.append(self._substitution(token, in_dq=False))
            case _:
                self.i -= 1
                raise self._not_implemented(token)

    def _glob_string(self, opener: Token) -> GlobString:
        """The word between the quotes of `g"…"`, braces parsed as in a word; an empty
        one is one empty quoted text, as `""`. The opener is read."""
        parts: list[WordPart] = []
        while (token := self._peek()) is not None and token.kind is not Tok.GLOB_CLOSE:
            self._part(parts)
        closer = self._next()  # the scanner closed every g-string of a whole text
        inner = Span(opener.end, closer.start)
        if not parts:
            parts.append(Lit(inner, "", True, False))
        elif has_unquoted_brace(parts):
            try:
                parts = list(parse_braces(tuple(parts), inner))
            except BraceError as error:
                raise self._fail_span(error.span, error.message) from None
        word = Word(inner, tuple(parts))
        return GlobString(Span(opener.start, closer.end), word, opener.value == "p")

    def _double_quoted(self, parts: list[WordPart], opener: Token) -> None:
        """The parts between `"` and `"`, added to ``parts`` (an empty text if none)."""
        before = len(parts)
        while (token := self._peek()) is not None and token.kind is not Tok.DQ_CLOSE:
            span = Span(token.start, token.end)
            match token.kind:
                case Tok.DQ_TEXT:
                    _add(parts, Lit(span, self._text(token), True, True))
                case Tok.DQ_ESC:
                    escaped = "" if token.value == "\n" else str(token.value)
                    _add(parts, Lit(span, escaped, True, True))
                case Tok.VAR | Tok.VAR_BRACED | Tok.VAR_DEFAULT | Tok.STATUS:
                    parts.append(self._substitution(token, in_dq=True))
                case Tok.PSUBST_OPEN:
                    self.i += 1
                    parts.append(self._py_subst(token, in_dq=True))
                    continue
                case Tok.SUBST_OPEN | Tok.CSUBST_OPEN:
                    self.i += 1
                    parts.append(self._capture(token, in_dq=True))
                    continue
                case _:
                    raise self._not_implemented(token)
            self.i += 1
        closer = self._next()  # the scanner closed every quote of a whole text
        if len(parts) == before:  # `""` is a word: one empty argument
            _add(parts, Lit(Span(opener.end, closer.start), "", True, True))

    def _capture(self, opener: Token, *, in_dq: bool) -> Capture:
        """`$(L)`, `$(A; B)` (newlines separate too) or `${ L }`; the opener is
        read."""
        streams, body, whole = self._delimited(opener, "capture")
        subshell = opener.kind is Tok.SUBST_OPEN
        return Capture(whole, body, in_dq, streams, subshell)

    def _body(
        self,
        opener: Token,
        context: Literal["capture", "result", "uncaptured", "job", "compound"],
    ) -> Body:
        """The statements after ``opener``, up to its closer or its capture flags (not
        consumed): lists, or a region when one of them is Python."""
        lists: tuple[UList, ...] = ()
        region = None
        if self._holds_python():
            first = self._skip_blank_lines()
            assert first is not None  # a `STMT_P` follows
            if first.kind is Tok.SEMI:
                raise self._fail(first, "empty statement")
            enders = frozenset({Tok.CLOSE, Tok.CAPTURE_FLAGS})
            region = self._region("module", first.start, enders)
        else:
            lists = self._lists(opener, context)
        token = self._peek()
        if (
            token is not None
            and token.kind is Tok.CAPTURE_FLAGS
            and opener.kind not in FLAG_OPENERS  # `${ L |-e }`
        ):
            raise self._misplaced_flags(token)
        end = len(self.src.text) if token is None else token.start
        return Body(Span(opener.end, end), lists, region)

    def _holds_python(self) -> bool:
        """Whether a statement of the body that starts here is Python (those of the
        bodies inside it are theirs)."""
        depth = 0
        for token in itertools.islice(self.tokens, self.i, None):
            if token.kind in PAREN_OPENERS:
                depth += 1
            elif token.kind is Tok.CLOSE:
                if not depth:
                    break
                depth -= 1
            elif token.kind in (Tok.STMT_P, Tok.EXPORT) and not depth:
                return True
        return False

    def _lists(
        self,
        opener: Token,
        context: Literal["capture", "result", "uncaptured", "job", "compound"],
    ) -> tuple[UList, ...]:
        """The lists up to the closer of ``opener``'s form, its capture flags (neither
        consumed) or the end of the tokens. `;` and newlines separate them, comments
        may stand between them, and a `;` with no list before it is an error."""
        lists: list[UList] = []
        previous = opener
        after_list = False
        while (token := self._skip_comments()) and token.kind is not Tok.CLOSE:
            if token.kind is Tok.CAPTURE_FLAGS:
                break  # the form reads it
            match token.kind:
                case Tok.STMT_U | Tok.INDENT:  # a list starts; a line is indented
                    self.i += 1
                case Tok.OPEN_U:  # `$ L`
                    self.i += 1
                    lists.append(self._list(token, context, token.start))
                    after_list = True
                case Tok.NEWLINE:
                    self.i += 1
                    previous = token
                    after_list = False
                case Tok.SEMI if after_list:
                    self.i += 1
                    previous = token
                    after_list = False
                case Tok.SEMI:
                    raise self._fail(token, "empty statement")
                case _:
                    lists.append(self._list(previous, context))
                    after_list = True
        return tuple(lists)

    def _skip_blank_lines(self) -> Token | None:
        """The next token that is not a comment, a newline or an indentation (not
        consumed)."""
        blank = (Tok.COMMENT, Tok.NEWLINE, Tok.INDENT)
        while (token := self._peek()) is not None and token.kind in blank:
            self.i += 1
        return token

    def _skip_comments(self) -> Token | None:
        """The next token that is not a comment (not consumed)."""
        while (token := self._peek()) is not None and token.kind is Tok.COMMENT:
            self.i += 1
        return token

    def _py_subst(self, opener: Token, *, in_dq: bool) -> PySubst:
        """`@(X)` as a part of a word; the opener is read, the region follows it."""
        first = self.i
        region = self._region("expr", opener.end, frozenset({Tok.CLOSE}))
        closer = self._peek()
        if closer is None:
            raise self._fail(opener, "unclosed `@(`")
        if self._blank_since(first):
            raise self._fail_span(Span(opener.start, closer.end), "empty `@()`")
        self.i += 1
        return PySubst(Span(opener.start, closer.end), region, in_dq)

    def _substitution(self, token: Token, *, in_dq: bool) -> Var | Status:
        """`$NAME`, `${NAME}`, `${NAME:-default}` or `$?` as a part of a word."""
        span = Span(token.start, token.end)
        if token.kind is Tok.STATUS:
            return Status(span, in_dq)
        name = str(token.value)
        default = None
        if token.kind is Tok.VAR_DEFAULT:
            text = self._text(token)
            default = text[text.index(":-") + 2 :].removesuffix("}")
        return Var(span, name, default, in_dq)

    def _text(self, token: Token) -> str:
        return self.src.text[token.start : token.end]


def _literal_text(word: Word) -> str | None:
    """The text of a word that is one unquoted literal (an operator of `[[`), else
    None."""
    match word.parts:
        case (Lit(text=text, quoted=False),):
            return text
    return None


def _single_pipeline(ulist: UList) -> UPipeline | None:
    """The pipeline of a list that is one operand holding one pipeline: no `&&`, no
    `||`, no tail, no value pipe."""
    match ulist:
        case UList(
            operands=(PRegion(pieces=(Hole(node=UPipeline() as pipeline),)),), tail=None
        ):
            return pipeline
    return None


def _no_statement(body: Body) -> bool:
    return not body.lists and body.region is None


def _how(token: Token) -> Literal["export", "local"]:
    return "local" if token.value == "local" else "export"


def _commands_only(pipeline: UPipeline | None) -> TypeGuard[UPipeline]:
    """Whether ``pipeline`` has no `!`, subshell or group."""
    return (
        pipeline is not None
        and not pipeline.bang
        and all(isinstance(e, UCommand) for e in pipeline.elements)
    )


def _lone_compound(pipeline: UPipeline | None) -> bool:
    """Whether ``pipeline`` is one subshell or group and nothing else (no `!`)."""
    return (
        pipeline is not None
        and not pipeline.bang
        and len(pipeline.elements) == 1
        and isinstance(pipeline.elements[0], Compound)
    )


def _lone_subst_pipeline(ulist: UList) -> UPipeline | None:
    """The pipeline of a statement that is `@(x)` and nothing else."""
    if (pipeline := _single_pipeline(ulist)) is None:
        return None
    match pipeline:
        case UPipeline(
            elements=(
                UCommand(
                    assigns=(),
                    redirects=(),
                    words=(Word(parts=(PySubst(),)),),
                ),
            ),
            bang=False,
        ):
            return pipeline
    return None


class _Lambdas:
    """The arrow lambdas of a text by the tokens where the rewriting touches them;
    one with a diagnostic is only in ``arrows``."""

    def __init__(self, text: str, tokens: list[Token]) -> None:
        self._text, self._tokens = text, tokens
        found = arrows(text, tokens)
        self.arrows = {a.index: a for a in found}
        good = [a for a in found if a.diagnostic is None]
        # by the first token of the parameters, or the `=>` when implicit
        self.heads = {a.params.start if a.params else a.index: a for a in good}
        # by the `)` of a parameter list, else by the `=>`
        self.colons = {a.params[-1] if len(a.params) > 1 else a.index: a for a in good}

    def is_wrapped(self, arrow: Arrow) -> bool:
        """Whether the lambda needs parentheses: a stage, or parameters over several
        lines (the list's own parentheses are gone). Else Python's precedence says."""
        if arrow.pipe is not None:
            return True
        if not arrow.params:
            return False
        first, last = self._tokens[arrow.params[0]], self._tokens[arrow.params[-1]]
        return "\n" in self._text[first.start : last.end]


class _Pieces:
    """The pieces of a region: the text of the source between its holes."""

    def __init__(self, text: str, cursor: int) -> None:
        self._text = text
        self._cursor = cursor
        self._pieces: list[Piece] = []

    def hole(self, hole: Hole) -> None:
        """A form at ``hole.span``, in place of its text."""
        self.drop(hole.span.start, hole.span.end)
        self._pieces.append(hole)

    def session(self, session: Session) -> None:
        """The `@` of `@.` at ``session.span``, in place of its text."""
        self.drop(session.span.start, session.span.end)
        self._pieces.append(session)

    def path_open(self, opening: PathOpen) -> None:
        """The prefix of a p-string at ``opening.span``, in place of its text."""
        self.drop(opening.span.start, opening.span.end)
        self._pieces.append(opening)

    def path_close(self, closing: PathClose) -> None:
        """The end of a p-string, at ``closing.span`` (zero width)."""
        self.drop(closing.span.start, closing.span.end)
        self._pieces.append(closing)

    def pipe(self, pipe: Pipe) -> None:
        """A value pipe at ``pipe.span``, in place of its text."""
        self.drop(pipe.span.start, pipe.span.end)
        self._pieces.append(pipe)

    def guard(self, guard: Guard) -> None:
        """A bracket that holds a value pipe, in place of its `(`."""
        self.drop(guard.span.start, guard.span.end)
        self._pieces.append(guard)

    def nest(self, nest: Nest) -> None:
        """The blanks of a nest point at ``nest.span``, in place of their text."""
        self.drop(nest.span.start, nest.span.end)
        self._pieces.append(nest)

    def reindent(self, reindent: Reindent) -> None:
        """A clause line's indentation at ``reindent.span``, in place of its text."""
        self.drop(reindent.span.start, reindent.span.end)
        self._pieces.append(reindent)

    def add(self, piece: LambdaHead | LambdaColon | WrapOpen | WrapClose) -> None:
        """A piece of an arrow lambda, in place of the text of its span."""
        self.drop(piece.span.start, piece.span.end)
        self._pieces.append(piece)

    def text(self, at: int, text: str) -> None:
        """Text the source does not hold, at ``at``, after a hole that ends there."""
        self._cut(at)
        self._pieces.append(Text(Span(at, at), text))

    def drop(self, start: int, end: int) -> None:
        """The text from ``start`` to ``end`` is not part of the region."""
        self._cut(start)
        self._cursor = end

    def finish(self, end: int) -> tuple[Piece, ...]:
        self._cut(end)
        return tuple(self._pieces)

    def _cut(self, end: int) -> None:
        if self._cursor < end:
            span = Span(self._cursor, end)
            self._pieces.append(Text(span, self._text[self._cursor : end]))
            self._cursor = end


@dataclass(slots=True)
class _Flow:
    """What the value pipes of a region say about it, while it is read."""

    ends_in_u: bool = False  # the region ends in a command
    top: list[Pipe] = field(default_factory=list)  # the pipes outside any bracket
    # the P brackets open, each: a `<|` was read in it
    open_brackets: list[bool] = field(default_factory=list)
    left: UPipeline | None = None  # the pipeline just before the next token
    fed: bool = False  # `left` already has its stdin from a `|$`


def _reads_stdin(pipeline: UPipeline) -> Redir | None:
    """The stdin redirection of the first command of a pipeline, or of its subshell
    or group."""
    first = pipeline.elements[0]
    if isinstance(first, Assigns | Exports):
        return None
    return next((r for r in first.redirects if r.fd == 0), None)


def _guard_indices(text: str, tokens: list[Token]) -> frozenset[int]:
    """The tokens of the P `(` that group a value pipe: a bracket whose own depth holds
    a `|>`, `<|` or `|$`, and that is not the parenthesis of a call."""
    guards: set[int] = set()
    open_brackets: list[tuple[int, bool]] = []  # (index, holds a pipe)
    for index, token in enumerate(tokens):
        if token.kind in PAREN_OPENERS or token.kind is Tok.PY_OPEN:
            open_brackets.append((index, False))
        elif token.kind in _CLOSERS:
            if open_brackets:
                opened, holds = open_brackets.pop()
                first = tokens[opened]
                grouping = first.kind is Tok.PY_OPEN and text[first.start] == "("
                if holds and grouping and not _is_call(text, tokens, opened):
                    guards.add(opened)
        elif token.kind in _VALUE_PIPES and open_brackets:
            open_brackets[-1] = (open_brackets[-1][0], True)
    return frozenset(guards)


def _is_call(text: str, tokens: list[Token], index: int) -> bool:
    """Whether the `(` at ``index`` follows what it could be called on."""
    if index == 0:
        return False
    before = tokens[index - 1]
    if before.kind in (Tok.PY_CLOSE, Tok.PY_STR, Tok.PATH_CLOSE, Tok.GLOB_CLOSE):
        return True
    name = text[before.start : before.end]
    return before.kind is Tok.PY and name.isidentifier() and not keyword.iskeyword(name)


def _span(token: Token) -> Span:
    return Span(token.start, token.end)


def _add(parts: list[WordPart], lit: Lit) -> None:
    """Append a text part, merging it into the one before when they are alike."""
    last = parts[-1] if parts else None
    if isinstance(last, Lit) and (last.quoted, last.in_dq) == (lit.quoted, lit.in_dq):
        span = Span(last.span.start, lit.span.end)
        parts[-1] = Lit(span, last.text + lit.text, lit.quoted, lit.in_dq)
    else:
        parts.append(lit)
