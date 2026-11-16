"""Scanning of Python text (ARCHITECTURE.md §7.4).

P text is opaque to xoxo: names, numbers and operators become ``PY`` tokens, and the
scanner only tracks what decides where a P region ends: strings, brackets, newlines,
`;` and the colon of a compound header.
"""

import re

from xoxo.syntax.keywords import OPEN_FORM_AFTER
from xoxo.syntax.pylex import scan_py_string, string_start
from xoxo.syntax.scan_state import ScanState
from xoxo.syntax.tokens import Frame, FrameKind, Mode, Tok

_NAME = re.compile(r"[^\W\d]\w*")
_NUMBER = re.compile(
    r"0[xXoObB][\da-fA-F_]+"
    r"|(?:\d[\d_]*\.?[\d_]*|\.\d[\d_]*)(?:[eE][+-]?\d+)?[jJ]?"
)
_OPERATOR = re.compile(
    r"\*\*=|//=|>>=|<<=|\.\.\.|->|:=|==|!=|<=|>=|\*\*|//|<<|>>|[-+*/%&|^@]=|."
)
_ASSIGNMENT_OPERATORS = frozenset(
    {"=", "+=", "-=", "*=", "/=", "//=", "%=", "**=", "@=", "&=", "|=", "^=", ">>=",
     "<<=", ":="}
)  # fmt: skip
_CLOSERS = {"(": ")", "[": "]", "{": "}"}
# Previous tokens after which a line ends without ending the P statement.
_CONTINUES_LINE = frozenset({Tok.VPIPE, Tok.LPIPE, Tok.RPIPE, Tok.UPIPE})


class PScanner(ScanState):
    """Handlers of ``P_REGION``, ``P_BRACKET``, ``P_STR`` and ``P_FFIELD`` frames."""

    @staticmethod
    def bracketed(frame: Frame) -> bool:
        """Whether newlines in ``frame`` continue the line (it sits inside brackets)."""
        return frame.kind is not FrameKind.P_REGION or frame.opener is Tok.PSUBST_OPEN

    def scan_p(self, frame: Frame) -> None:
        """Read one token of P text for the innermost ``P_REGION``, bracket or field."""
        self.skip_blanks()
        pos = self.pos
        if pos >= self.n:
            return
        if frame.kind is FrameKind.P_FFIELD:
            assert frame.replacement is not None
            if pos >= frame.replacement.expr_end:
                self.pop()  # the rest of the field belongs to the string's next piece
                return
        char = self.text[pos]
        if char.isalpha() or char == "_":
            self._p_name(frame, pos)
        elif char in "'\"":
            self._p_string(frame, pos)
        elif char.isdigit():
            self._p_token(frame, Tok.PY, pos, _NUMBER.match(self.text, pos))
        elif char == "\n":
            self._p_newline(frame, pos)
        elif char in "([{":
            self._p_open(frame, pos, char)
        elif char in ")]}":
            self._p_close(frame, pos, char)
        elif char == "#":
            self.emit(Tok.COMMENT, pos, self.line_end(pos), Mode.P)
        elif char == ";" and not self.bracketed(frame):
            self.pop()  # ends the statement; the frame below consumes it
        elif char == "$":
            self._p_dollar(frame, pos)
        elif char == "\\" and self.text.startswith("\n", pos + 1):
            self.emit(Tok.CONT, pos, pos + 2, Mode.P, "\\")
        elif char == ":" and self._p_header_colon(frame, pos):
            return
        else:
            self._p_operator(frame, pos)

    # --- tokens --------------------------------------------------------------------

    def _p_touch(self, frame: Frame, kind: Tok, text: str = "") -> None:
        """Remember the token just read, for the rules that look at the one before."""
        frame.after = kind
        frame.after_text = text

    def _p_token(
        self, frame: Frame, kind: Tok, pos: int, match: re.Match[str] | None
    ) -> None:
        assert match is not None
        self.emit(kind, pos, match.end(), Mode.P)
        self._p_touch(frame, kind, match.group())

    def _p_name(self, frame: Frame, pos: int) -> None:
        match = _NAME.match(self.text, pos)
        assert match is not None
        if string_start(self.text, pos) is not None:  # a string prefix: `rb"…"`
            self._p_string(frame, pos)
            return
        word = match.group()
        if word == "lambda":
            frame.lambdas += 1
        elif frame.header == "async" and frame.after_text == "async":
            frame.header = word  # `async for`, `async with`, `async def`
        self._p_token(frame, Tok.PY, pos, match)

    def _p_operator(self, frame: Frame, pos: int) -> None:
        match = _OPERATOR.match(self.text, pos)
        assert match is not None
        operator = match.group()
        if operator in _ASSIGNMENT_OPERATORS and frame.kind is FrameKind.P_REGION:
            frame.assign_seen = True
        self._p_token(frame, Tok.PY, pos, match)

    def _p_dollar(self, frame: Frame, pos: int) -> None:
        after = self.text[pos + 1 : pos + 2]
        if after in (" ", "\t", "\n") or (not after and self.eof_is_eol):
            self._p_open_form(frame, pos)
        else:
            self.not_implemented(pos, pos + 1, "`$` forms")

    def _p_open_form(self, frame: Frame, pos: int) -> None:
        """`$ L` in Python text: legal only where an expression starts (§7)."""
        if not self._p_open_form_legal(frame):
            self.error(
                pos,
                pos + 1,
                "`$ ` is not allowed here",
                "use `?(…)` for a Result or `$(…)` for the output",
            )
            return
        self.emit(Tok.OPEN_U, pos, pos + 1, Mode.U)
        frame.after = Tok.OPEN_U
        form = Frame(FrameKind.U_LIST, pos, Tok.OPEN_U, Mode.U, list_ctx=True)
        form.in_header = frame.in_header
        form.after = Tok.OPEN_U
        self.push(form)

    @staticmethod
    def _p_open_form_legal(frame: Frame) -> bool:
        """Not in brackets or an assignment value; at a statement start or after one
        of the words of ``OPEN_FORM_AFTER``."""
        if frame.opener is not Tok.STMT_P or frame.assign_seen:
            return False
        if frame.after is None:
            return True
        word = frame.after_text
        if word == "in":
            return frame.header == "for"
        return frame.after is Tok.PY and word in OPEN_FORM_AFTER

    def _p_newline(self, frame: Frame, pos: int) -> None:
        if self.bracketed(frame) or frame.after in _CONTINUES_LINE:
            self.emit(Tok.CONT, pos, pos + 1, Mode.P)
        else:
            self.pop()  # ends the statement; the frame below consumes it

    def _p_header_colon(self, frame: Frame, pos: int) -> bool:
        """The colon that ends a compound header; the text after it is a statement."""
        if self.text.startswith(":=", pos):
            return False
        if frame.kind is not FrameKind.P_REGION or self.bracketed(frame):
            return False
        if frame.lambdas:  # the colon of a lambda
            frame.lambdas -= 1
            self._p_touch(frame, Tok.PY, ":")
            self.emit(Tok.PY, pos, pos + 1, Mode.P)
            return True
        if not frame.in_header:
            return False
        self.emit(Tok.HEADER_COLON, pos, pos + 1, Mode.P)
        self.pop()
        self.line_default = Mode.P
        return True

    # --- brackets ------------------------------------------------------------------

    def _p_open(self, frame: Frame, pos: int, char: str) -> None:
        self.emit(Tok.PY_OPEN, pos, pos + 1, Mode.P)
        self._p_touch(frame, Tok.PY_OPEN, char)
        self.push(Frame(FrameKind.P_BRACKET, pos, Tok.PY_OPEN, closer=_CLOSERS[char]))

    def _p_close(self, frame: Frame, pos: int, char: str) -> None:
        if frame.opener is Tok.PSUBST_OPEN and char == ")":  # the end of `@(…)`
            self.pop()
            self.emit(Tok.CLOSE, pos, pos + 1, self.mode_of(self.top))
        elif frame.kind is FrameKind.P_BRACKET and char == frame.closer:
            self.emit(Tok.PY_CLOSE, pos, pos + 1, Mode.P)
            self.pop()
            self._p_touch(self.top, Tok.PY_CLOSE, char)
        elif frame.kind is FrameKind.P_BRACKET:
            self.error(
                pos, pos + 1, f"unexpected `{char}`", f"expected `{frame.closer}`"
            )
        else:
            self.error(pos, pos + 1, f"unmatched `{char}`")

    # --- strings -------------------------------------------------------------------

    def _p_string(self, frame: Frame, pos: int) -> None:
        """A string literal: one PY_STR token, or frames when it holds xoxo forms."""
        literal = scan_py_string(self.text, pos)
        assert literal is not None
        if (
            not literal.closed and literal.end < self.n
        ):  # a newline ends a one-line string
            self.error(pos, literal.end, "unterminated string literal")
            return
        text = self.text
        has_forms = any("$" in text[f.start : f.end] for f in literal.fields)
        if literal.fields and (has_forms or not literal.closed):
            self.push(Frame(FrameKind.P_STR, pos, string=literal))
            return
        self.emit(Tok.PY_STR, pos, literal.end, Mode.P)
        self._p_touch(frame, Tok.PY_STR)
        if not literal.closed:  # the text ends inside it
            self.push(Frame(FrameKind.P_STR, pos, string=literal))

    def scan_p_str(self, frame: Frame) -> None:
        """One piece of an f-string: its text up to the next field, or to its end."""
        literal = frame.string
        assert literal is not None
        pos = self.pos
        if frame.next_field < len(literal.fields):
            replacement = literal.fields[frame.next_field]
            frame.next_field += 1
            self.emit(Tok.PY_STR, pos, replacement.start + 1, Mode.P)
            self.push(
                Frame(FrameKind.P_FFIELD, replacement.start, replacement=replacement)
            )
            return
        self.emit(Tok.PY_STR, pos, literal.end, Mode.P)
        if literal.closed:
            self.pop()
            self._p_touch(self.top, Tok.PY_STR)
