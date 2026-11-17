"""From the text before the cursor to a typed context (ARCHITECTURE.md §13.1).

The scanner reads ``text[:cursor]`` as a prefix; its open frames say where the cursor
is, and the tokens of the command say what is being typed. Nothing here looks at
runtime state: the same text gives the same context whatever PATH, the namespace or
the files are (completion criterion P1).

``Analyzer`` keeps the scan of the previous call, so a keystroke costs the statement
it edits, not the buffer (decision 44): the readers walk only the tokens after the
last checkpoint.
"""

import re
from typing import cast

from xoxo.completion.analyze_p import python_context
from xoxo.completion.analyze_u import (
    CommandView,
    WordView,
    command_frame,
    decode,
    read_command,
)
from xoxo.completion.contexts import (
    CaptureFlags,
    CmdArg,
    CmdName,
    Context,
    EnvAssignVal,
    EnvVar,
    Nothing,
    Quote,
    Redir,
    User,
    Word,
)
from xoxo.syntax.scan_cache import ScanCache
from xoxo.syntax.source import Span
from xoxo.syntax.tokens import (
    FLAG_OPENERS,
    Frame,
    FrameKind,
    Mode,
    QuoteFrame,
    ScanResult,
    Tok,
    Token,
)


class Analyzer:
    """``analyze`` that resumes the scan of the last text (A§13.8, decision 44)."""

    def __init__(self) -> None:
        self._cache = ScanCache()

    def analyze(self, text: str, cursor: int) -> Context:
        """What the user is completing at ``cursor`` in ``text``."""
        cursor = max(0, min(cursor, len(text)))
        return _context(text, cursor, self._cache.scan(text, stop=cursor))


def analyze(text: str, cursor: int) -> Context:
    """What the user is completing at ``cursor`` in ``text``, scanned from scratch."""
    return Analyzer().analyze(text, cursor)


def _statement_tokens(result: ScanResult) -> list[Token]:
    """The tokens after the last checkpoint: the statement at the end of the text.

    Nothing before it can say what is being typed (a checkpoint is a line start with
    no frame open), so the readers never walk the buffer.
    """
    checkpoints = result.checkpoints
    return result.tokens[checkpoints[-1].tokens :] if checkpoints else result.tokens


def _context(text: str, cursor: int, result: ScanResult) -> Context:
    last = _last_token(result)
    if last is not None and last.end == cursor:
        if last.kind is Tok.COMMENT:
            return Nothing("a comment")
        if last.kind is Tok.ERROR:
            assert last.diagnostic is not None
            return Nothing(last.diagnostic.message)
    top = result.stack[-1]
    if top.kind is FrameKind.MODULE:
        if result.next_default is Mode.P:
            return python_context(text, cursor, result, _statement_tokens(result))
        return CmdName(Word("", ""), "", "", Span(cursor, cursor), stmt_start=True)
    frame = command_frame(result.stack)
    tokens = _statement_tokens(result)
    if frame is None or top.kind not in (
        FrameKind.U_LIST,
        FrameKind.U_DQ,
        FrameKind.U_SQ,
    ):
        return python_context(text, cursor, result, tokens)
    return _Reader(text, cursor, result, frame, tokens).context()


def _last_token(result: ScanResult) -> Token | None:
    """The last token that covers text (the statement markers have no width)."""
    for token in reversed(result.tokens):
        if token.end > token.start:
            return token
    return None


class _Reader:
    """The context of a cursor inside the command of a Unix list."""

    def __init__(
        self,
        text: str,
        cursor: int,
        result: ScanResult,
        frame: Frame,
        tokens: list[Token],
    ) -> None:
        self.text = text
        self.cursor = cursor
        self.frame = frame
        self.view = read_command(tokens, frame)
        top = result.stack[-1]
        self.quote = cast("Quote", top.closer) if isinstance(top, QuoteFrame) else ""
        self.in_dq = top.kind is FrameKind.U_DQ
        self.last = _last_token(result)

    def context(self) -> Context:
        words = self.view.words
        if not words or words[-1].end != self.cursor:
            return self._new_word()
        if self._is_flag_word(words):
            return CaptureFlags("", Span(self.cursor, self.cursor))
        current = words[-1]
        assert self.last is not None
        if (error := current.error) is not None:
            return Nothing(error.message)
        if self.last.kind in (Tok.VAR, Tok.VAR_BRACED, Tok.VAR_DEFAULT, Tok.STATUS):
            return self._variable(current, self.last)
        if current.role == "target":
            word, prefix, span = self._typed(current.tokens, current.start)
            return Redir(word, prefix, self.quote, span)
        if current.role == "assign":
            name = str(current.tokens[0].value)
            start = current.tokens[0].end
            word, prefix, span = self._typed(current.tokens[1:], start)
            return EnvAssignVal(name, word, prefix, self.quote, span)
        return self._argument(current)

    def _is_flag_word(self, words: list[WordView]) -> bool:
        """Whether the only word so far is `-` and letters, right after the opener of
        a form that takes capture flags (`$(-e`, `![-o`)."""
        frame, word = self.frame, words[0]
        return (
            frame.opener in FLAG_OPENERS
            and len(words) == 1
            and word.start == frame.start + 2
            and len(word.tokens) == 1
            and word.tokens[0].kind is Tok.W_TEXT
            and re.fullmatch(r"-[A-Za-z]*", self.text[word.start : self.cursor])
            is not None
        )

    # --- positions ----------------------------------------------------------------

    def _new_word(self) -> Context:
        """The cursor follows whitespace or an operator: an empty word starts."""
        span = Span(self.cursor, self.cursor)
        if self.view.redirect_pending:
            return Redir(Word("", ""), "", "", span)
        args = self.view.args
        if not args:
            return CmdName(Word("", ""), "", "", span, self._stmt_start())
        return CmdArg((*self._argv(args), Word("", "")), "", "", span)

    def _argument(self, current: WordView) -> Context:
        args = self.view.args
        word, prefix, span = self._typed(current.tokens, current.start)
        if (
            current.tokens[0].kind is Tok.W_TEXT
            and self.text[current.start] == "~"
            and "/" not in prefix
            and self.quote == ""
            and decode(self.text, current.tokens) is not None
        ):
            return User(prefix[1:], Span(current.start + 1, self.cursor))
        if len(args) == 1:
            return CmdName(word, prefix, self.quote, span, self._stmt_start())
        return CmdArg(self._argv(args), prefix, self.quote, span)

    def _variable(self, current: WordView, token: Token) -> Context:
        """`$NAME`, `${NAME` being typed; text after `${NAME:-` is a plain word."""
        if token.kind is Tok.STATUS:
            return Nothing("`$?` is not completed")
        text = self.text[token.start : token.end]
        if token.kind is Tok.VAR:
            return EnvVar(
                text[1:], False, self.in_dq, Span(token.start + 1, self.cursor)
            )
        if token.kind is Tok.VAR_DEFAULT:
            colon = text.index(":")  # `${NAME:` may not have its `-` yet
            start = (
                token.start + colon + (2 if text[colon + 1 :].startswith("-") else 1)
            )
            args = self.view.args
            prefix = self.text[start : self.cursor]
            return CmdArg(
                self._argv(args), prefix, self.quote, Span(start, self.cursor)
            )
        if text.endswith("}"):
            return Nothing("the variable is complete")
        return EnvVar(text[2:], True, self.in_dq, Span(token.start + 2, self.cursor))

    # --- helpers ------------------------------------------------------------------

    def _stmt_start(self) -> bool:
        return self.view.boundary is Tok.STMT_U and not self.view.has_assign

    def _argv(self, args: list[WordView]) -> tuple[Word, ...]:
        return tuple(
            Word(self.text[w.start : w.end], decode(self.text, w.tokens)) for w in args
        )

    def _typed(self, tokens: list[Token], start: int) -> tuple[Word, str, Span]:
        """What is typed of a word: the word, its prefix (unquoted, or as written when
        it has a substitution) and the span a candidate replaces."""
        raw = self.text[start : self.cursor]
        value = decode(self.text, tokens)
        return (
            Word(raw, value),
            raw if value is None else value,
            Span(start, self.cursor),
        )


__all__ = ["Analyzer", "CommandView", "analyze"]
