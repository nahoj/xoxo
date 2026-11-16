"""Scanning of Unix text (ARCHITECTURE.md §7.5): words and their parts."""

import re

from xoxo.syntax.pylex import PREFIXES
from xoxo.syntax.scan_state import ScanState
from xoxo.syntax.tokens import Frame, FrameKind, Mode, Tok

# Characters a backslash can escape in a word (A§7.5); before any other character the
# backslash stands for itself (`rg \bfoo\b`). A newline is a line continuation.
_ESCAPABLE = " \t'\"\\$@;&|<>()*?[]{}~#!"

# Bare text: any run without a character that starts another kind of part.
_BARE = re.compile(
    r"(?:[^ \t\n'\"\\$@;|&<>()]|@(?!\()|\\(?![ \t\n'\"\\$@;&|<>()*?\[\]{}~#!]|\Z))+"
)
_ENV_ASSIGN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
# `${NAME}` and `${NAME:-default}`, possibly cut short by the end of the text.
_BRACED = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)?(?:(:-)([^\s}]*)|(:))?(\})?")
# `{a,b}` and `{1..5}` are brace expansions; `{}`, `{x}` and `HEAD@{1}` are literal.
_BRACE_PATTERN = re.compile(r"\{(?:[^{},\s]*,[^{}\s]*|[^{},\s.]+\.\.[^{},\s]+)\}")

# Text in double quotes: no quote, no backslash escape, no substitution.
_DQ_TEXT = {
    '"': re.compile(r'(?:[^"\\$@]|@(?!\()|\\(?![\\"$@\n])|\$(?![A-Za-z_{(?]))+'),
    '"""': re.compile(
        r'(?:[^"\\$@]|"(?!"")|@(?!\()|\\(?![\\"$@\n])|\$(?![A-Za-z_{(?]))+'
    ),
}

# What the scanner does not do yet (M2 tasks T2.5 and T2.6): an ERROR token.
_NOT_IMPLEMENTED = {
    "&": "`&`, `&&` and `&>`",
    "<": "input redirection",
    ">": "output redirection",
}
_PIPE_FORMS = "|&>$"  # `||`, `|&`, `|>`, `|$`

_DELIMITERS = frozenset({Tok.SUBST_OPEN, Tok.RESULT_OPEN, Tok.GROUP_OPEN})


class UScanner(ScanState):
    """Handlers of ``U_LIST`` and ``U_DQ`` frames."""

    # --- lists ---------------------------------------------------------------------

    def scan_u_list(self, frame: Frame) -> None:
        """Read one token of Unix text: a word part or an operator."""
        self.skip_blanks()
        if self.pos >= self.n:
            return
        pos = self.pos
        char = self.text[pos]
        boundary = self._u_word_boundary(frame, pos)
        if char == "\n":
            self._u_newline(frame, pos)
        elif char == ";":
            self._u_semicolon(frame, pos)
        elif char == "#" and boundary:
            self.emit(Tok.COMMENT, pos, self.line_end(pos), Mode.U)
        elif char == "|":
            self._u_pipe(frame, pos)
        elif char == ")":
            self._u_close(frame, pos)
        elif char in _NOT_IMPLEMENTED:
            self.not_implemented(pos, pos + 1, _NOT_IMPLEMENTED[char])
            frame.cmd_pos = False
        else:
            self._u_word_part(frame, pos, boundary)

    def _u_word_boundary(self, frame: Frame, pos: int) -> bool:
        """Whether a word starts at ``pos``; the word after `NAME=v` is a command."""
        boundary = self.space_before(pos)
        if frame.assigns and boundary and not frame.cmd_pos:
            frame.cmd_pos = True
        return boundary or frame.cmd_pos or frame.redir_pending

    def _u_emit(
        self, frame: Frame, kind: Tok, start: int, end: int, value: str | None = None
    ) -> None:
        self.emit(kind, start, end, Mode.U, value)
        frame.after = kind

    def _u_begin_word(self, frame: Frame) -> None:
        """A word starts: it is the command name, a redirect target, or an argument."""
        if frame.cmd_pos:
            frame.assigns = False
        frame.cmd_pos = False
        frame.redir_pending = False

    # --- line and list ends --------------------------------------------------------

    @staticmethod
    def delimited(frame: Frame) -> bool:
        """Whether ``frame`` is closed by a `)` (`$(`, `?(`, a group)."""
        return frame.opener in _DELIMITERS

    def _u_newline(self, frame: Frame, pos: int) -> None:
        if not self.delimited(frame):
            self.pop()  # ends the statement; the frame below consumes it
        elif frame.cmd_pos:
            self.emit(Tok.CONT, pos, pos + 1, Mode.U)  # nothing to separate
        else:
            self.emit(Tok.SEMI, pos, pos + 1, Mode.U)  # a newline is a `;` here (G1)
            frame.cmd_pos = True

    def _u_semicolon(self, frame: Frame, pos: int) -> None:
        if self.delimited(frame):
            self._u_emit(frame, Tok.SEMI, pos, pos + 1)
            frame.cmd_pos = True
        else:
            self.pop()

    def _u_close(self, frame: Frame, pos: int) -> None:
        if self.delimited(frame):
            self.pop()
            self.emit(Tok.CLOSE, pos, pos + 1, self.mode_of(self.top))
        elif any(self.delimited(f) for f in self.stack if f.kind is FrameKind.U_LIST):
            self.pop()  # the `)` belongs to a form below
        else:
            self.error(pos, pos + 1, "unexpected `)`")

    def _u_pipe(self, frame: Frame, pos: int) -> None:
        if self.text[pos + 1 : pos + 2] in tuple(_PIPE_FORMS):
            self.not_implemented(pos, pos + 2, f"`{self.text[pos : pos + 2]}`")
        else:
            self._u_emit(frame, Tok.PIPE, pos, pos + 1)
        frame.cmd_pos = True

    # --- word parts ----------------------------------------------------------------

    def _u_word_part(self, frame: Frame, pos: int, boundary: bool) -> None:
        char = self.text[pos]
        if char == "'":
            self._u_single_quoted(frame, pos)
        elif char == '"':
            self._u_double_quote_open(frame, pos)
        elif char == "$":
            self._u_dollar(frame, pos, in_dq=False)
        elif char == "\\" and self._u_escapes(pos):
            self._u_escape(frame, pos)
        elif char == "(":
            self._u_paren(frame, pos)
        elif char == "@" and self.text.startswith("(", pos + 1):
            self._u_begin_word(frame)
            self._u_emit(frame, Tok.PSUBST_OPEN, pos, pos + 2)
            self.push(Frame(FrameKind.P_REGION, pos, Tok.PSUBST_OPEN))
        else:
            self._u_bare(frame, pos, boundary)

    def _u_bare(self, frame: Frame, pos: int, boundary: bool) -> None:
        """A run of unquoted text, or the `NAME=` and `!` of a command position."""
        match = _BARE.match(self.text, pos)
        assert match is not None  # the other characters were dispatched before
        end = match.end()
        text = match.group()
        if frame.cmd_pos and boundary:
            if assign := _ENV_ASSIGN.match(text):
                self._u_env_assign(frame, pos, pos + assign.end(), assign.group()[:-1])
                return
            if text == "!" and (self.at_eol(end) or self.text[end] in " \t"):
                self._u_emit(frame, Tok.BANG, pos, end)
                return
        brace = _BRACE_PATTERN.search(text)
        if brace:
            end = pos + brace.start()
        if end > pos:
            self._u_text(frame, pos, end, boundary)
        if brace:
            self._u_begin_word(frame)
            self.not_implemented(
                pos + brace.start(), pos + brace.end(), "brace expansion"
            )

    def _u_text(self, frame: Frame, pos: int, end: int, boundary: bool) -> None:
        word = self.text[pos:end]
        if (
            boundary
            and word.lower() in PREFIXES
            and self.text[end : end + 1] in ("'", '"')
        ):
            self._u_begin_word(frame)
            self.error(
                pos,
                end,
                f"`{word}` before a quote is not a string prefix in a word",
                'use `@(f"…")` for a Python string',
            )
            return
        self._u_begin_word(frame)
        self._u_emit(frame, Tok.W_TEXT, pos, end)

    def _u_env_assign(self, frame: Frame, pos: int, end: int, name: str) -> None:
        if not frame.assigns:
            frame.assign_start = pos
        frame.assigns = True
        frame.cmd_pos = False
        self._u_emit(frame, Tok.ENV_ASSIGN, pos, end, name)

    def _u_escapes(self, pos: int) -> bool:
        """Whether the backslash at ``pos`` is an escape, a continuation or the end."""
        nxt = self.text[pos + 1 : pos + 2]
        return nxt in ("", "\n") or nxt in _ESCAPABLE

    def _u_escape(self, frame: Frame, pos: int) -> None:
        """`\\c` for a U-special `c`, or a line continuation."""
        nxt = self.text[pos + 1 : pos + 2]
        if nxt in ("", "\n"):  # a lone backslash may end the text
            self.emit(Tok.CONT, pos, pos + 1 + len(nxt), Mode.U, "\\")
        else:
            self._u_begin_word(frame)
            self._u_emit(frame, Tok.W_ESC, pos, pos + 2, nxt)

    def _u_paren(self, frame: Frame, pos: int) -> None:
        if frame.cmd_pos:
            self._u_emit(frame, Tok.GROUP_OPEN, pos, pos + 1)
            frame.cmd_pos = False
            self.push(
                Frame(FrameKind.U_LIST, pos, Tok.GROUP_OPEN, Mode.U, list_ctx=True)
            )
        else:
            self.error(
                pos,
                pos + 1,
                "`(` inside a word",
                "quote it, or use `$(…)` or `@(…)`",
            )

    # --- quotes --------------------------------------------------------------------

    def _u_single_quoted(self, frame: Frame, pos: int) -> None:
        """`'…'` and `'''…'''`: a whole literal; an unclosed one leaves a frame."""
        quote = "'''" if self.text.startswith("'''", pos) else "'"
        kind = Tok.W_TSQ if len(quote) == 3 else Tok.W_SQ
        close = self.text.find(quote, pos + len(quote))
        self._u_begin_word(frame)
        if close < 0:
            self._u_emit(frame, kind, pos, self.n)
            self.push(Frame(FrameKind.U_SQ, pos, closer=quote))
        else:
            self._u_emit(frame, kind, pos, close + len(quote))

    def _u_double_quote_open(self, frame: Frame, pos: int) -> None:
        quote = '"""' if self.text.startswith('"""', pos) else '"'
        self._u_begin_word(frame)
        self._u_emit(frame, Tok.DQ_OPEN, pos, pos + len(quote))
        self.push(Frame(FrameKind.U_DQ, pos, closer=quote))

    def scan_u_dq(self, frame: Frame) -> None:
        """Read one token inside `"…"` or `\"\"\"…\"\"\"`."""
        text, pos = self.text, self.pos
        char = text[pos]
        if text.startswith(frame.closer, pos):
            self.pop()
            self.emit(Tok.DQ_CLOSE, pos, pos + len(frame.closer), Mode.U)
            self.top.after = Tok.DQ_CLOSE
        elif char == "\\" and text[pos + 1 : pos + 2] in ("\\", '"', "$", "@", "\n"):
            self.emit(Tok.DQ_ESC, pos, pos + 2, Mode.U, text[pos + 1])
        elif char == "$":
            self._u_dollar(frame, pos, in_dq=True)
        elif char == "@" and text.startswith("(", pos + 1):
            self.emit(Tok.PSUBST_OPEN, pos, pos + 2, Mode.U)
            self.push(Frame(FrameKind.P_REGION, pos, Tok.PSUBST_OPEN))
        else:
            match = _DQ_TEXT[frame.closer].match(text, pos)
            end = match.end() if match else pos + 1  # a lone `$` or backslash
            self.emit(Tok.DQ_TEXT, pos, end, Mode.U)

    # --- `$` -----------------------------------------------------------------------

    def _u_dollar(self, frame: Frame, pos: int, *, in_dq: bool) -> None:
        """A `$` form: `$NAME`, `${NAME}`, `${NAME:-x}`, `$?` or `$(`; else an error."""
        text = self.text
        nxt = text[pos + 1 : pos + 2]
        if not in_dq:
            self._u_begin_word(frame)
        if nxt == "(":
            self._u_emit_form(frame, Tok.SUBST_OPEN, pos, pos + 2, in_dq)
            self.push(
                Frame(FrameKind.U_LIST, pos, Tok.SUBST_OPEN, Mode.U, list_ctx=True)
            )
        elif nxt == "?":
            self._u_emit_form(frame, Tok.STATUS, pos, pos + 2, in_dq)
        elif nxt == "{":
            self._u_braced(frame, pos, in_dq)
        elif name := _NAME.match(text, pos + 1):
            self._u_emit_form(frame, Tok.VAR, pos, name.end(), in_dq, name.group())
        elif not nxt and not self.eof_is_eol:  # `$` is the start of a name being typed
            self._u_emit_form(frame, Tok.VAR, pos, pos + 1, in_dq, "")
        elif in_dq:
            self.emit(Tok.DQ_TEXT, pos, pos + 1, Mode.U)  # a lone `$` is literal
        else:
            self.error(
                pos, pos + 1, "`$` must be followed by a name, `{`, `(` or `?`",
                "write `\\$` or quote it",
            )  # fmt: skip

    def _u_emit_form(
        self,
        frame: Frame,
        kind: Tok,
        start: int,
        end: int,
        in_dq: bool,
        value: str | None = None,
    ) -> None:
        """Emit a `$` form: inside quotes the frame is the quote's, with no `after`."""
        if in_dq:
            self.emit(kind, start, end, Mode.U, value)
        else:
            self._u_emit(frame, kind, start, end, value)

    def _u_braced(self, frame: Frame, pos: int, in_dq: bool) -> None:
        """`${NAME}` or `${NAME:-default}`; cut short only when the text may go on."""
        match = _BRACED.match(self.text, pos)
        assert match is not None
        name, dash, _default, colon, closing = match.groups()
        end = match.end()
        if closing:
            well_formed = name is not None and not colon
        else:
            well_formed = end == self.n and not self.eof_is_eol  # still being typed
        if well_formed:
            kind = Tok.VAR_DEFAULT if dash or colon else Tok.VAR_BRACED
            self._u_emit_form(frame, kind, pos, end, in_dq, name or "")
        else:
            self.error(
                pos,
                max(end, pos + 2),
                "malformed `${…}`",
                "write `${NAME}` or `${NAME:-default}`; the default has no space",
            )
