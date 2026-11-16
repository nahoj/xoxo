"""Tokens to xoxo AST (ARCHITECTURE.md §8).

Only literal pipelines are parsed for now. The scanner error that starts first in the
text, and every token kind not handled yet, raises ``XoxoSyntaxError``.
"""

import re
from typing import Literal

from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.nodes import (
    Hole,
    Lit,
    Module,
    PRegion,
    UCommand,
    UList,
    UPipeline,
    Word,
)
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile, Span
from xoxo.syntax.tokens import Mode, Tok, Token

# What the user sees for a token kind the parser does not handle yet.
_NOT_IMPLEMENTED = {
    Tok.W_ESC: "backslash escapes",
    Tok.W_SQ: "single quotes",
    Tok.W_TSQ: "single quotes",
    Tok.DQ_OPEN: "double quotes",
    Tok.VAR: "`$` forms",
    Tok.VAR_BRACED: "`$` forms",
    Tok.VAR_DEFAULT: "`$` forms",
    Tok.STATUS: "`$` forms",
    Tok.SUBST_OPEN: "`$(…)`",
    Tok.PSUBST_OPEN: "`@(…)`",
    Tok.ENV_ASSIGN: "`NAME=value` prefixes",
    Tok.BANG: "`!`",
    Tok.GROUP_OPEN: "groups",
    Tok.PIPE_AMP: "`|&`",
    Tok.AND_AND: "`&&` and `||`",
    Tok.OR_OR: "`&&` and `||`",
    Tok.AMP: "`&`",
    Tok.REDIR: "redirections",
    Tok.CAPTURE: "captures",
    Tok.VPIPE: "`|>`",
    Tok.LPIPE: "`<|`",
    Tok.RPIPE: "`?>`",
    Tok.UPIPE: "`|$`",
    Tok.OPEN_P: "`@ `",
    Tok.OPEN_U: "`$ `",
}
# Unquoted text that the shell would expand: errors until M3 implements expansion.
_GLOB = re.compile(r"[*?]|\[[^\]]+\]")

# Tokens that end a Python statement or start the next one.
_STATEMENT_ENDS = frozenset(
    {Tok.NEWLINE, Tok.SEMI, Tok.COMMENT, Tok.STMT_U, Tok.STMT_P}
)


def parse(src: SourceFile, *, default: Mode = Mode.U) -> Module:
    """Parse ``src`` into a ``Module``; raises ``XoxoSyntaxError``."""
    result = scan(src, default=default)
    if result.diagnostics:
        # Errors found after the fact come later in the list than the ones after them.
        first = min(result.diagnostics, key=lambda d: d.span.start)
        raise XoxoSyntaxError(first, src)
    tokens = result.tokens
    # Continuations only join lines; the parser does not need them.
    significant = [t for t in tokens if t.kind is not Tok.CONT]
    return _Parser(src, significant, default).module()


class _Parser:
    def __init__(self, src: SourceFile, tokens: list[Token], default: Mode) -> None:
        self.src = src
        self.tokens = tokens
        self.default = default
        self.i = 0

    # --- helpers -------------------------------------------------------------------

    def _peek(self) -> Token | None:
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def _next(self) -> Token:
        token = self.tokens[self.i]
        self.i += 1
        return token

    def _fail(self, token: Token, message: str) -> XoxoSyntaxError:
        diagnostic = Diagnostic(Span(token.start, token.end), message)
        return XoxoSyntaxError(diagnostic, self.src)

    def _not_implemented(self, token: Token) -> XoxoSyntaxError:
        what = _NOT_IMPLEMENTED.get(token.kind, token.kind.name)
        return self._fail(token, f"{what}: not implemented yet")

    # --- grammar -------------------------------------------------------------------

    def module(self) -> Module:
        text = self.src.text
        pieces: list[str | Hole] = []
        cursor = 0
        while (token := self._peek()) is not None:
            if token.kind is Tok.STMT_U:
                hole = self._statement()
                if cursor < hole.span.start:
                    pieces.append(text[cursor : hole.span.start])
                pieces.append(hole)
                cursor = hole.span.end
            elif token.kind in (Tok.NEWLINE, Tok.COMMENT):
                self.i += 1
            elif token.kind is Tok.SEMI:
                raise self._fail(token, "empty statement")
            elif token.kind is Tok.STMT_P:
                raise self._python_statement()
            else:
                raise self._not_implemented(token)
        if cursor < len(text):
            pieces.append(text[cursor:])
        whole = Span(0, len(text))
        return Module(whole, PRegion(whole, tuple(pieces), "module"), self.default)

    def _python_statement(self) -> XoxoSyntaxError:
        """The error for the Python statement that starts at the current token."""
        first = self._next()
        last = first
        while (token := self._peek()) is not None and token.kind not in _STATEMENT_ENDS:
            last = self._next()
        span = Span(first.start, max(first.end, last.end))
        diagnostic = Diagnostic(span, "Python statements: not implemented yet")
        return XoxoSyntaxError(diagnostic, self.src)

    def _statement(self) -> Hole:
        """STMT_U pipeline [comment] [NEWLINE | SEMI]: a hole for the pipeline."""
        start = self._next()
        pipeline = self._pipeline(start)
        if (token := self._peek()) is not None and token.kind is Tok.SEMI:
            self.i += 1
        span = pipeline.span
        operand = PRegion(span, (Hole(span, pipeline),), "expr")
        ulist = UList(span, (operand,), (), None, False, "stmt")
        return Hole(span, ulist)

    def _pipeline(self, start: Token) -> UPipeline:
        elements = [self._command(start)]
        joins: list[Literal["|", "|&"]] = []
        while (token := self._peek()) is not None:
            if token.kind is Tok.PIPE:
                self.i += 1
                joins.append("|")
                elements.append(self._command(token))
            elif token.kind in (Tok.NEWLINE, Tok.SEMI, Tok.COMMENT):
                break
            else:
                raise self._not_implemented(token)
        span = Span(elements[0].span.start, elements[-1].span.end)
        return UPipeline(span, False, tuple(elements), tuple(joins), frozenset())

    @staticmethod
    def _continues(token: Token) -> bool:
        """Whether ``token`` is more text of the word before it."""
        return token.kind is Tok.W_TEXT and not token.space_before

    def _command(self, previous: Token) -> UCommand:
        """Words up to the next operator; ``previous`` is the token before them."""
        words: list[Word] = []
        while (token := self._peek()) is not None and token.kind is Tok.W_TEXT:
            self.i += 1
            end = token.end
            text = self.src.text[token.start : token.end]
            while (nxt := self._peek()) is not None and self._continues(nxt):
                self.i += 1  # `a\<newline>b` is one word
                end = nxt.end
                text += self.src.text[nxt.start : nxt.end]
            span = Span(token.start, end)
            if _GLOB.search(text):
                raise self._fail(token, "glob patterns: not implemented yet")
            if text.startswith("~") and token.space_before:
                raise self._fail(token, "tilde expansion: not implemented yet")
            words.append(Word(span, (Lit(span, text, False, False),)))
        if not words:
            if previous.kind is Tok.PIPE:
                raise self._fail(previous, "missing command after `|`")
            # Only a `|` can follow a statement start that has no word.
            token = self._peek()
            assert token is not None
            raise self._fail(token, "missing command before `|`")
        span = Span(words[0].span.start, words[-1].span.end)
        return UCommand(span, (), tuple(words), ())
