"""From the text before the cursor to a typed context.

The scanner reads ``text[:cursor]`` as a prefix; its open frames say where the cursor
is, and the tokens of the command say what is being typed. Nothing here looks at
runtime state: the same text gives the same context whatever PATH, the namespace or
the files are (completion criterion P1).

``Analyzer`` keeps the scan of the previous call, so a keystroke costs the statement
it edits, not the buffer: the readers walk only the tokens after the
last checkpoint.
"""

import re
from typing import cast

from xoxo.completion import braces
from xoxo.completion.analyze_p import python_context
from xoxo.completion.analyze_u import (
    CommandView,
    WordView,
    command_frame,
    decode,
    read_command,
)
from xoxo.completion.contexts import (
    EQUALS_WORD,
    CaptureFlags,
    CmdArg,
    CmdName,
    Context,
    EnvAssignVal,
    EnvVar,
    ExportName,
    GlobQualifiers,
    Nothing,
    Program,
    Quote,
    Redir,
    User,
    Word,
)
from xoxo.syntax.scan_cache import ScanCache
from xoxo.syntax.source import Span
from xoxo.syntax.tokens import (
    FLAG_OPENER_TEXT,
    FLAG_OPENERS,
    PAREN_OPENERS,
    BodyFrame,
    Frame,
    FrameKind,
    GlobFrame,
    Mode,
    QuoteFrame,
    ScanResult,
    Tok,
    Token,
    UListFrame,
)

# What is typed of a list of glob qualifiers that is not closed yet (`*(.`).
_OPEN_QUALIFIERS = re.compile(r"\([NnD./@*F^-]*")


class Analyzer:
    """``analyze`` that resumes the scan of the last text (F1)."""

    def __init__(self, cache: ScanCache | None = None) -> None:
        # The REPL shares its cache with the highlighting lexer.
        self._cache = cache or ScanCache()

    def analyze(self, text: str, cursor: int) -> Context:
        """What the user is completing at ``cursor`` in ``text``."""
        cursor = max(0, min(cursor, len(text)))
        return _context(text, cursor, self._cache.scan(text, stop=cursor))


def analyze(text: str, cursor: int) -> Context:
    """What the user is completing at ``cursor`` in ``text``, scanned from scratch."""
    return Analyzer().analyze(text, cursor)


def _statement_tokens(result: ScanResult) -> list[Token]:
    """The tokens after the last checkpoint: the statement at the end of the text; in
    an open body, those of its last logical line, what a line of the module is.

    Nothing before it can say what is being typed (a checkpoint is a line start with
    no frame open), so the readers never walk the buffer.
    """
    checkpoints = result.checkpoints
    tokens = result.tokens[checkpoints[-1].tokens :] if checkpoints else result.tokens
    body = next((f for f in reversed(result.stack) if isinstance(f, BodyFrame)), None)
    return tokens if body is None else tokens[_body_line(tokens, body) :]


def _body_line(tokens: list[Token], body: BodyFrame) -> int:
    """The index of the first token of the last logical line of the open ``body``."""
    depth = 0  # in the closed forms of the line
    for i in range(len(tokens) - 1, -1, -1):
        token = tokens[i]
        if token.start == body.start and token.kind is body.opener:
            return i + 1
        if token.kind is Tok.CLOSE:
            depth += 1
        elif token.kind in PAREN_OPENERS:
            depth = max(depth - 1, 0)
        elif token.kind is Tok.NEWLINE and not depth:
            return i + 1
    return 0


def _context(text: str, cursor: int, result: ScanResult) -> Context:
    last = _last_token(result)
    if last is not None and last.end == cursor:
        if last.kind is Tok.COMMENT:
            return Nothing("a comment")
        # a `(` in a word may open glob qualifiers: the reader decides
        if last.kind is Tok.ERROR and not (
            text[last.start : cursor] == "("
            and result.stack[-1].kind in (FrameKind.U_LIST, FrameKind.U_GLOB)
        ):
            assert last.diagnostic is not None
            return Nothing(last.diagnostic.message)
    top = result.stack[-1]
    if isinstance(top, BodyFrame) and last and last.kind is Tok.CAPTURE_FLAGS:
        # `|-e` on a line of its own
        if last.end == cursor and top.opener in FLAG_OPENERS:
            return _flags(cursor, top.opener, str(last.value))
        return Nothing("only the closer may follow the capture flags")
    if top.kind in (FrameKind.MODULE, FrameKind.BODY):
        if result.next_default is Mode.P:
            return python_context(text, cursor, result, _statement_tokens(result))
        return CmdName(Word("", ""), "", "", Span(cursor, cursor), stmt_start=True)
    frame = command_frame(result.stack)
    tokens = _statement_tokens(result)
    if frame is None or top.kind not in (
        FrameKind.U_LIST,
        FrameKind.U_DQ,
        FrameKind.U_SQ,
        FrameKind.U_GLOB,
        FrameKind.U_TEST,
    ):
        return python_context(text, cursor, result, tokens)
    return _Reader(text, cursor, result, frame, tokens).context()


def _flags(cursor: int, opener: Tok, typed: str) -> CaptureFlags:
    return CaptureFlags("", Span(cursor, cursor), FLAG_OPENER_TEXT[opener], typed)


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
        self.stack = result.stack
        self.view = read_command(tokens, frame)
        top = result.stack[-1]
        self.quote = cast("Quote", top.closer) if isinstance(top, QuoteFrame) else ""
        self.in_dq = top.kind is FrameKind.U_DQ
        self.last = _last_token(result)

    def context(self) -> Context:
        words = self.view.words
        if self.last is not None and self.last.kind is Tok.CAPTURE_FLAGS:
            return self._after_flags(self.last)
        if not words or words[-1].end != self.cursor:
            return self._new_word()
        if self._is_flag_word(words):
            opener = self._flag_form()
            assert opener is not None
            typed = self.text[words[0].start + 1 : self.cursor]
            return _flags(self.cursor, opener, typed)
        current = words[-1]
        assert self.last is not None
        if (error := current.error) is not None:
            return self._qualifiers(current) or Nothing(error.message)
        if self.last.kind in (Tok.VAR, Tok.VAR_BRACED, Tok.VAR_DEFAULT, Tok.STATUS):
            return self._variable(current, self.last)
        if program := self._program(current):
            return program
        if current.role == "target":
            word, prefix, span = self._typed(current.tokens, current.start)
            return Redir(word, prefix, self.quote, span)
        if current.role == "assign":
            name = str(current.tokens[0].value)
            start = current.tokens[0].end
            word, prefix, span = self._typed(current.tokens[1:], start)
            return EnvAssignVal(name, word, prefix, self.quote, span)
        if self.view.boundary is Tok.EXPORT:
            word, prefix, span = self._typed(current.tokens, current.start)
            if word.value is None:
                return Nothing("not a variable name")
            return ExportName(prefix, span)
        return self._argument(current)

    def _program(self, current: WordView) -> Program | None:
        """`=NAME` being typed where it is expanded: an argument, a redirection's
        target or an assigned value. One letter at least: `=` alone is text."""
        if self.view.glob or (
            current.role == "arg" and self.view.boundary is Tok.EXPORT
        ):
            return None
        tokens = current.tokens[1:] if current.role == "assign" else current.tokens
        if len(tokens) != 1 or tokens[0].kind is not Tok.W_TEXT:
            return None
        start = tokens[0].start
        if not EQUALS_WORD.fullmatch(self.text, start, self.cursor):
            return None
        return Program(self.text[start + 1 : self.cursor], Span(start + 1, self.cursor))

    def _qualifiers(self, current: WordView) -> GlobQualifiers | None:
        """The word's error is a `(` glued to it, with nothing but qualifiers up to
        the cursor, where a word is a glob. The scanner reads qualifiers once the
        `)` is there, so completion alone reads this form."""
        if (
            current.role == "assign"
            or (current.role == "arg" and self.view.boundary is Tok.EXPORT)
            or self.frame.kind is FrameKind.U_TEST
        ):
            return None
        paren = next(t for t in current.tokens if t.kind is Tok.ERROR)
        if paren is current.tokens[0]:
            return None
        if not _OPEN_QUALIFIERS.fullmatch(self.text, paren.start, self.cursor):
            return None
        typed = self.text[paren.start + 1 : self.cursor]
        return GlobQualifiers("", Span(self.cursor, self.cursor), typed)

    def _is_flag_word(self, words: list[WordView]) -> bool:
        """Whether the only word of the command is `-` and letters, after a `|` in a
        form that takes capture flags (`$(ls |-e`, `![make | -o`)."""
        word = words[0]
        return (
            self.view.boundary is Tok.PIPE
            and len(words) == 1
            and len(word.tokens) == 1
            and word.tokens[0].kind is Tok.W_TEXT
            and re.fullmatch(r"-[A-Za-z]*", self.text[word.start : self.cursor])
            is not None
            and self._flag_form() is not None
        )

    def _after_flags(self, flags: Token) -> Context:
        """The last token is a flag word: one more letter at its end, nothing after a
        blank (only the closer may follow)."""
        opener = self._flag_form()
        if flags.end == self.cursor and opener is not None:
            return _flags(self.cursor, opener, str(flags.value))
        return Nothing("only the closer may follow the capture flags")

    def _flag_form(self) -> Tok | None:
        """The opener of the form that a flag word here would end, if it takes flags:
        the frame of the command, or, for the pipeline after `|$ `, the one around
        it; for a statement of a body, the body."""
        frames = iter(reversed(self.stack))
        frame = next(f for f in frames if f is self.frame)
        while frame.opener is Tok.UPIPE:
            frame = next(frames, frame)
            if not isinstance(frame, UListFrame):
                return None
        if frame.opener is Tok.STMT_U:
            frame = next(frames, frame)
        return frame.opener if frame.opener in FLAG_OPENERS else None

    # --- positions ----------------------------------------------------------------

    def _new_word(self) -> Context:
        """The cursor follows whitespace or an operator: an empty word starts."""
        span = Span(self.cursor, self.cursor)
        if self.view.redirect_pending:
            return Redir(Word("", ""), "", "", span)
        args = self.view.args
        if self.view.boundary is Tok.EXPORT:
            return ExportName("", span)
        if self.view.boundary is Tok.TEST_CLOSE and not args:
            return Nothing("only an operator or a redirection may follow `]]`")
        if not args and not self.view.glob:
            return CmdName(Word("", ""), "", "", span, self._stmt_start())
        return CmdArg((*self._argv(args), Word("", "")), "", "", span, glob=self._glob)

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
        if len(args) == 1 and not self.view.glob:
            return CmdName(word, prefix, self.quote, span, self._stmt_start())
        if "{" in self.text[current.start : self.cursor]:
            found = braces.alternative(self.text, current.tokens, self.cursor)
            if found is braces.Closed:
                return Nothing("paths: not completed after a closed `{…}`")
            if isinstance(found, braces.Alternative):
                return self._brace_argument(current, found)
        start, tilde = self._value_start(current.tokens, word.value is None)
        return CmdArg(
            self._argv(args), prefix, self.quote, span, start, tilde, glob=self._glob
        )

    def _brace_argument(self, current: WordView, found: braces.Alternative) -> Context:
        """The argument whose last word has a brace alternative at the cursor: the
        path is what the alternative names."""
        pieces = found.pieces
        tokens = [t for piece in pieces for t in piece.tokens]
        value = decode(self.text, tokens)
        head = [p for p in pieces if p.start < found.alt_start]
        if value is None:  # source text: offsets are those of the text
            prefix = "".join(self.text[p.start : p.end] for p in pieces)
            brace_head = sum(p.end - p.start for p in head)
        else:
            prefix = value
            brace_head = len(
                decode(self.text, [t for p in head for t in p.tokens]) or ""
            )
        start, tilde = self._value_start(tokens, value is None)
        if start == 0 and not tilde:
            first = pieces[0] if pieces else None
            tilde = (
                first is not None
                and first.is_text
                and self.text.startswith("~", first.start)
            )
        word = Word(self.text[current.start : self.cursor], value)
        return CmdArg(
            (*self._argv(self.view.args[:-1]), word),
            prefix,
            self.quote,
            Span(found.alt_start, self.cursor),
            start,
            tilde,
            brace_head,
            self._glob,
        )

    def _value_start(self, tokens: list[Token], raw: bool) -> tuple[int, bool]:
        """For `--opt=value` and `a=b`: the offset of the value in the typed prefix
        (the path of a brace alternative: its pieces' tokens in order), and whether it
        starts with a home-directory `~`; (0, False) when there is no unquoted `=` after
        the first character. ``raw``: the prefix is source text, else decoded."""
        before = 0  # length of the prefix before the current token
        for index, token in enumerate(tokens):
            if token.kind is Tok.W_TEXT:
                eq = self.text.find("=", token.start + (index == 0), token.end)
                if eq >= 0:
                    return before + eq + 1 - token.start, self.text.startswith(
                        "~", eq + 1, token.end
                    )
            before += (
                token.end - token.start
                if raw
                else len(decode(self.text, [token]) or "")
            )
        return 0, False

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
            prefix = self.text[start : self.cursor]
            # The default is a word of its own, plain text: paths complete in it.
            argv = (*self._argv(self.view.args)[:-1], Word(prefix, prefix))
            return CmdArg(
                argv, prefix, self.quote, Span(start, self.cursor), glob=self._glob
            )
        if text.endswith("}"):
            return Nothing("the variable is complete")
        return EnvVar(text[2:], True, self.in_dq, Span(token.start + 2, self.cursor))

    # --- helpers ------------------------------------------------------------------

    @property
    def _glob(self) -> str:
        """The closer of the g-string that holds the cursor, else ""."""
        frame = self.frame
        return frame.closer if isinstance(frame, GlobFrame) else ""

    def _stmt_start(self) -> bool:
        return self.view.boundary is Tok.STMT_U and not self.view.has_assign

    def _argv(self, args: list[WordView]) -> tuple[Word, ...]:
        """The words of the command; a g-string has no name: an empty one stands for it
        (no command's options apply, paths do)."""
        return (Word("", ""),) * self.view.glob + tuple(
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
