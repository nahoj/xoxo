"""Tokens to xoxo AST (ARCHITECTURE.md §8).

Pipelines of commands made of words (with their parts) and `NAME=value` prefixes are
parsed so far. The scanner error that starts first in the text, an unclosed quote, and
every token kind not handled yet, raises ``XoxoSyntaxError``.
"""

from typing import Literal

from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.nodes import (
    Capture,
    EnvAssign,
    EnvRef,
    Group,
    Hole,
    Lit,
    Module,
    PRegion,
    PySubst,
    Redir,
    RedirOp,
    ResultForm,
    Status,
    StatusRef,
    Text,
    UCommand,
    UList,
    UPipeline,
    Var,
    Word,
    WordPart,
)
from xoxo.syntax.redirect_rules import refused_redirect
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile, Span
from xoxo.syntax.tokens import Frame, Mode, QuoteFrame, Tok, Token

# What the user sees for a token kind the parser does not handle yet.
_NOT_IMPLEMENTED = {
    Tok.AMP: "`&`",
    Tok.CAPTURE: "captures",
    Tok.VPIPE: "`|>`",
    Tok.LPIPE: "`<|`",
    Tok.RPIPE: "`?>`",
    Tok.UPIPE: "`|$`",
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
    }
)  # fmt: skip
# After these, a `;` has no statement before it.
_NO_STATEMENT = frozenset(
    {None, Tok.SEMI, Tok.NEWLINE, Tok.COMMENT, Tok.INDENT, Tok.HEADER_COLON}
)
# Tokens that hold no code.
_BLANK = frozenset({Tok.NEWLINE, Tok.COMMENT})
# Tokens that end a pipeline: the statement, a header's colon, an enclosing form.
_LIST_OPS: dict[Tok, Literal["&&", "||"]] = {Tok.AND_AND: "&&", Tok.OR_OR: "||"}
_PIPELINE_ENDS = frozenset(
    {Tok.NEWLINE, Tok.SEMI, Tok.COMMENT, Tok.HEADER_COLON, Tok.CLOSE, *_LIST_OPS}
)
# Tokens that end the `@ X` that closes a list (it extends as far as Python text does).
_TAIL_ENDS = _PIPELINE_ENDS | {Tok.AMP}
# Tokens of Python text that stay as they are in the source.
_P_TEXT = frozenset(
    {
        Tok.PY, Tok.PY_STR, Tok.PY_OPEN, Tok.PY_CLOSE, Tok.INDENT, Tok.NEWLINE,
        Tok.COMMENT, Tok.HEADER_COLON, Tok.DECORATOR_AT, Tok.SEMI, Tok.STMT_P,
    }
)  # fmt: skip


def parse(src: SourceFile, *, default: Mode = Mode.U) -> Module:
    """Parse ``src`` into a ``Module``; raises ``XoxoSyntaxError``."""
    result = scan(src, default=default)
    # Errors found after the fact come later in the list than the ones after them.
    errors = [*result.diagnostics, *_unclosed_quotes(result.stack)]
    if errors:
        raise XoxoSyntaxError(min(errors, key=lambda d: d.span.start), src)
    tokens = result.tokens
    # Continuations only join lines; the parser does not need them.
    significant = [t for t in tokens if t.kind is not Tok.CONT]
    return _Parser(src, significant, default).module()


def _unclosed_quotes(stack: list[Frame]) -> list[Diagnostic]:
    """A quote frame left open at the end of a whole text is an error at its opener."""
    return [
        Diagnostic(Span(f.start, f.start + len(f.closer)), "unclosed quote")
        for f in stack
        if isinstance(f, QuoteFrame)
    ]


class _Parser:
    def __init__(self, src: SourceFile, tokens: list[Token], default: Mode) -> None:
        self.src = src
        self.tokens = tokens
        self.default = default
        self.file_default_p = False  # `@@` was seen
        self.i = 0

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
        what = _NOT_IMPLEMENTED.get(token.kind, token.kind.name)
        return self._fail(token, f"{what}: not implemented yet")

    # --- grammar -------------------------------------------------------------------

    def module(self) -> Module:
        region = self._region("module", 0, frozenset())
        return Module(
            region.span, region, Mode.P if self.file_default_p else self.default
        )

    def _region(
        self, kind: Literal["module", "expr"], start: int, enders: frozenset[Tok]
    ) -> PRegion:
        """The Python text from ``start`` and the xoxo forms in it: tokens are read up
        to one of ``enders`` (not consumed) or the last one. Text pieces are exact
        source slices; each form is a hole; `@ ` and `@@` are dropped (A§8, A§9.2)."""
        pieces = _Pieces(self.src.text, start)
        while (token := self._peek()) is not None and token.kind not in enders:
            match token.kind:
                case Tok.STMT_U:
                    pieces.hole(self._statement())
                    continue
                case Tok.OPEN_U:
                    pieces.hole(self._open_form())
                    continue
                case Tok.RESULT_OPEN:
                    pieces.hole(self._result_form())
                    continue
                case Tok.SUBST_OPEN:
                    self.i += 1
                    capture = self._capture(token, in_dq=False)
                    pieces.hole(Hole(capture.span, capture))
                    continue
                case Tok.VAR:
                    node: EnvRef | StatusRef = EnvRef(_span(token), str(token.value))
                    pieces.hole(Hole(_span(token), node))
                case Tok.STATUS:
                    pieces.hole(Hole(_span(token), StatusRef(_span(token))))
                case Tok.OPEN_P:
                    pieces.drop(token.start, self._after_blanks(token.end))
                case Tok.FILE_DEFAULT_P:
                    self.file_default_p = True
                    pieces.drop(token.start, token.end)
                case Tok.SEMI if self._empty_statement():
                    raise self._fail(token, "empty statement")
                case _ if token.kind in _P_TEXT:
                    pass
                case _:
                    raise self._not_implemented(token)
            self.i += 1
        end = len(self.src.text) if token is None else token.start
        return PRegion(Span(start, end), pieces.finish(end), kind)

    def _blank_since(self, first: int) -> bool:
        """Whether the tokens read since index ``first`` hold no code: a region made of
        them would be an empty tuple once wrapped in parentheses (A§9.2)."""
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
        opener = self._next() if following and following.kind is Tok.OPEN_U else start
        first = opener.start if opener.kind is Tok.OPEN_U else None
        ulist = self._list(opener, "stmt", first)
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

    def _open_form(self) -> Hole:
        """`$ L` in Python text: the list runs to the end of its frame (a header colon,
        the end of the statement, the `)` of an enclosing form)."""
        opener = self._next()
        ulist = self._list(opener, "open", opener.start)
        return Hole(ulist.span, ulist)

    def _result_form(self) -> Hole:
        """`?(L)`: one list, which `;` or a newline cannot split (A§8)."""
        opener = self._next()
        body = self._lists(opener, "result")
        closer = self._peek()
        if closer is None:
            raise self._fail(opener, "unclosed `?(`")
        if not body:
            raise self._fail_span(Span(opener.start, closer.end), "missing command")
        if len(body) > 1:
            raise self._fail_span(
                body[1].span, "`?(…)` holds one list", "use `$(…)` or a group"
            )
        self.i += 1
        whole = Span(opener.start, closer.end)
        return Hole(whole, ResultForm(whole, body[0]))

    def _list(
        self,
        previous: Token,
        context: Literal["stmt", "open", "capture", "result", "group"],
        start: int | None = None,
    ) -> UList:
        """pipeline (`&&` or `||` pipeline)* [`&&` or `||` `@ X`]: the list that starts
        after ``previous``, with its span from ``start`` (where its opener is)."""
        operands = [self._operand(previous)]
        ops: list[Literal["&&", "||"]] = []
        tail: PRegion | None = None
        while (token := self._peek()) is not None and token.kind in _LIST_OPS:
            self.i += 1
            ops.append(_LIST_OPS[token.kind])
            following = self._peek()
            if following is None or following.kind is not Tok.OPEN_P:
                operands.append(self._operand(token))
                continue
            tail = self._tail()
            if (after := self._peek()) is not None and after.kind in _LIST_OPS:
                raise self._fail(
                    after, "`@ X` must be the last operand", "use `if …:` instead"
                )
            break
        first = operands[0].span.start if start is None else start
        span = Span(first, (tail or operands[-1]).span.end)
        return UList(span, tuple(operands), tuple(ops), tail, False, context)

    def _operand(self, previous: Token) -> PRegion:
        """A pipeline as an operand of a list."""
        pipeline = self._pipeline(previous)
        return PRegion(pipeline.span, (Hole(pipeline.span, pipeline),), "expr")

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
        """[`!`] element (`|` or `|&` element)*, an element being a command or a group
        (which must be alone)."""
        first = self._peek()
        bang = first if first is not None and first.kind is Tok.BANG else None
        if bang is not None:
            self.i += 1
            if (group := self._peek()) is not None and group.kind is Tok.GROUP_OPEN:
                raise self._fail(group, "`! ( … )`: not implemented yet")
        elements = [self._element(bang or start)]
        joins: list[Literal["|", "|&"]] = []
        while (token := self._peek()) is not None:
            if token.kind in _JOINS:
                self.i += 1
                joins.append(_JOINS[token.kind])
                elements.append(self._element(token))
            elif token.kind in _PIPELINE_ENDS:
                break
            else:
                raise self._not_implemented(token)
        if len(elements) > 1:
            for element in elements:
                if isinstance(element, Group):
                    raise self._fail_span(
                        element.span, "a group cannot be part of a pipeline"
                    )
        commands = [e for e in elements if isinstance(e, UCommand)]
        if (refused := refused_redirect(commands)) is not None:
            redir, message = refused
            raise self._fail_span(redir.span, message)
        begin = elements[0].span.start if bang is None else bang.start
        span = Span(begin, elements[-1].span.end)
        return UPipeline(
            span, bang is not None, tuple(elements), tuple(joins), frozenset()
        )

    def _element(self, previous: Token) -> UCommand | Group:
        """A group where one starts, else a command."""
        token = self._peek()
        if token is not None and token.kind is Tok.GROUP_OPEN:
            return self._group()
        return self._command(previous)

    def _group(self) -> Group:
        """`( L ; L … )` and the redirections after the `)`."""
        opener = self._next()
        body = self._lists(opener, "group")
        closer = self._peek()
        if closer is None:
            raise self._fail(opener, "unclosed `(`")
        if not body:
            raise self._fail_span(Span(opener.start, closer.end), "missing command")
        self.i += 1
        redirects: list[Redir] = []
        while (token := self._peek()) is not None and token.kind is Tok.REDIR:
            redirects.append(self._redirect())
        token = self._peek()
        if token is not None and token.kind in _WORD_START:
            raise self._fail(token, "a group takes redirections, not arguments")
        end = redirects[-1].span.end if redirects else closer.end
        return Group(Span(opener.start, end), body, tuple(redirects))

    def _command(self, previous: Token) -> UCommand:
        """Env assignments and words up to the next operator; ``previous`` is the
        token before them."""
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
            elif token.kind in _WORD_START:
                words.append(self._word())
            else:
                break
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

    def _check_command_name(self, word: Word) -> None:
        """A glob in command position is an error (SPEC §5.1)."""
        for part in word.parts:
            if isinstance(part, Lit) and part.has_glob:
                raise self._fail_span(part.span, "a glob cannot be a command name")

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
        return Redir(Span(token.start, target.span.end), fd, op, target)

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
            value = self._word()
        return EnvAssign(Span(token.start, value.span.end), str(token.value), value)

    # --- words ---------------------------------------------------------------------

    def _word(self) -> Word:
        """The word at the current token: its parts up to the next whitespace."""
        first = self.i
        parts: list[WordPart] = []
        while True:
            self._part(parts)
            token = self._peek()
            if token is None or token.kind not in _WORD_START or token.space_before:
                break
        span = Span(self.tokens[first].start, self.tokens[self.i - 1].end)
        return Word(span, tuple(parts))

    def _part(self, parts: list[WordPart]) -> None:
        """Read the token at the current position as a part of the word."""
        token = self._next()
        span = Span(token.start, token.end)
        match token.kind:
            case Tok.W_TEXT:
                _add(parts, Lit(span, self._text(token), False, False))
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
            case Tok.SUBST_OPEN:
                parts.append(self._capture(token, in_dq=False))
            case Tok.VAR | Tok.VAR_BRACED | Tok.VAR_DEFAULT | Tok.STATUS:
                parts.append(self._substitution(token, in_dq=False))
            case _:
                self.i -= 1
                raise self._not_implemented(token)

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
                case Tok.SUBST_OPEN:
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
        """`$(L)` or `$(A; B)` (newlines separate too); the opener is read."""
        lists = self._lists(opener, "capture")
        closer = self._peek()
        if closer is None:
            raise self._fail(opener, "unclosed `$(`")
        if not lists:
            raise self._fail_span(Span(opener.start, closer.end), "missing command")
        self.i += 1
        return Capture(Span(opener.start, closer.end), lists, in_dq)

    def _lists(
        self, opener: Token, context: Literal["capture", "result", "group"]
    ) -> tuple[UList, ...]:
        """The lists up to the `)` that closes ``opener``'s form (not consumed) or the
        end of the tokens. `;` and newlines separate them, comments may stand between
        them, and a separator with no list before it is an error (A§8)."""
        lists: list[UList] = []
        previous = opener
        after_list = False
        while (token := self._skip_comments()) and token.kind is not Tok.CLOSE:
            if token.kind is not Tok.SEMI:
                lists.append(self._list(previous, context))
                after_list = True
            elif after_list:
                self.i += 1
                previous = token
                after_list = False
            else:
                raise self._fail(token, "empty statement")
        return tuple(lists)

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


def _lone_subst_pipeline(ulist: UList) -> UPipeline | None:
    """The pipeline of a statement that is `@(x)` and nothing else (decision 34)."""
    match ulist:
        case UList(
            operands=(PRegion(pieces=(Hole(node=UPipeline() as pipeline),)),), tail=None
        ):
            pass
        case _:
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


class _Pieces:
    """The pieces of a region: the text of the source between its holes."""

    def __init__(self, text: str, cursor: int) -> None:
        self._text = text
        self._cursor = cursor
        self._pieces: list[Text | Hole] = []

    def hole(self, hole: Hole) -> None:
        """A form at ``hole.span``, in place of its text."""
        self.drop(hole.span.start, hole.span.end)
        self._pieces.append(hole)

    def drop(self, start: int, end: int) -> None:
        """The text from ``start`` to ``end`` is not part of the region."""
        self._cut(start)
        self._cursor = end

    def finish(self, end: int) -> tuple[Text | Hole, ...]:
        self._cut(end)
        return tuple(self._pieces)

    def _cut(self, end: int) -> None:
        if self._cursor < end:
            span = Span(self._cursor, end)
            self._pieces.append(Text(span, self._text[self._cursor : end]))
            self._cursor = end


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
