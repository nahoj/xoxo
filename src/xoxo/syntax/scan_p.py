"""Scanning of Python text (ARCHITECTURE.md §7.4).

P text is opaque to xoxo: names, numbers and operators become ``PY`` tokens, and the
scanner only tracks what decides where a P region ends: strings, brackets, newlines,
`;` and the colon of a compound header.
"""

import re

from xoxo.syntax.pylex import scan_py_string, string_start
from xoxo.syntax.scan_pforms import PFormScanner
from xoxo.syntax.scan_state import BLANKS
from xoxo.syntax.tokens import (
    Frame,
    Mode,
    PBracketFrame,
    PFieldFrame,
    PFrame,
    PRegionFrame,
    PStringFrame,
    Tok,
    UListFrame,
)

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
_FORM = re.compile(r"\$|\?\(")  # the start of a xoxo form inside an f-string field
_CLOSERS = {"(": ")", "[": "]", "{": "}"}
# Previous tokens after which a line ends without ending the P statement. (A line
# that ends in `|$ ` continues in the Unix pipeline that it starts.)
_CONTINUES_LINE = frozenset({Tok.VPIPE, Tok.LPIPE, Tok.RPIPE})


def _in_header(frame: Frame) -> bool:
    """Whether a U list or P region sits in a compound header."""
    return isinstance(frame, UListFrame | PRegionFrame) and frame.in_header


class PScanner(PFormScanner):
    """Handlers of ``P_REGION``, ``P_BRACKET``, ``P_STR`` and ``P_FFIELD`` frames."""

    def scan_p(self, frame: PFrame) -> None:
        """Read one token of P text for the innermost ``P_REGION``, bracket or field."""
        text, pos, n = self.text, self.pos, self.n
        while pos < n and text[pos] in BLANKS:
            pos += 1
        self.pos = pos
        if pos >= n:
            return
        if isinstance(frame, PFieldFrame) and pos >= frame.replacement.expr_end:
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
            self._pf_dollar(frame, pos)
        elif char == "\\" and self.text.startswith("\n", pos + 1):
            self.emit(Tok.CONT, pos, pos + 2, Mode.P, "\\")
        elif char == ":" and self._p_header_colon(frame, pos):
            return
        else:
            self._p_operator(frame, pos, char)

    # --- tokens --------------------------------------------------------------------

    def _p_token(
        self, frame: PFrame, kind: Tok, pos: int, match: re.Match[str] | None
    ) -> None:
        assert match is not None
        self.emit(kind, pos, match.end(), Mode.P)
        self.touch(frame, kind, match.group())

    def _p_name(self, frame: PFrame, pos: int) -> None:
        match = _NAME.match(self.text, pos)
        assert match is not None
        if string_start(self.text, pos) is not None:  # a string prefix: `rb"…"`
            self._p_string(frame, pos)
            return
        word = match.group()
        if isinstance(frame, PRegionFrame):
            if word == "lambda":
                frame.lambdas += 1
            elif frame.header == "async" and frame.after_text == "async":
                frame.header = word  # `async for`, `async with`, `async def`
        self._p_token(frame, Tok.PY, pos, match)

    def _p_operator(self, frame: PFrame, pos: int, char: str) -> None:
        """An operator: a xoxo form if it is one, else a ``PY`` token."""
        if (
            (char == "?" and self._pf_question(frame, pos))
            or (char == "|" and self._pf_bar(frame, pos))
            or (char == "<" and self._pf_angle(frame, pos))
            or (char == "&" and self._pf_ampersand(frame, pos))
            or self._pf_arrow(pos)
        ):
            return
        match = _OPERATOR.match(self.text, pos)
        assert match is not None
        operator = match.group()
        if operator in _ASSIGNMENT_OPERATORS and isinstance(frame, PRegionFrame):
            frame.assign_seen = True
        self._p_token(frame, Tok.PY, pos, match)

    def _p_newline(self, frame: PFrame, pos: int) -> None:
        if self.bracketed(frame) or frame.after in _CONTINUES_LINE:
            self.emit(Tok.CONT, pos, pos + 1, Mode.P)
        else:
            self.pop()  # ends the statement; the frame below consumes it

    def _p_header_colon(self, frame: PFrame, pos: int) -> bool:
        """The colon that ends a compound header; the text after it is a statement."""
        if self.text.startswith(":=", pos):
            return False
        if not isinstance(frame, PRegionFrame) or self.bracketed(frame):
            return False
        if frame.lambdas:  # the colon of a lambda
            frame.lambdas -= 1
            self.touch(frame, Tok.PY, ":")
            self.emit(Tok.PY, pos, pos + 1, Mode.P)
            return True
        if not frame.in_header:
            return False
        if frame.opener is Tok.STMT_P:
            self.emit(Tok.HEADER_COLON, pos, pos + 1, Mode.P)
            self.pop()
            self.line_default = Mode.P
        else:  # inside a form of the header: the colon ends all of them
            self.pop()
            while _in_header(self.top) and self.top.opener is not Tok.STMT_P:
                self.pop()
        return True

    # --- brackets ------------------------------------------------------------------

    def _p_open(self, frame: PFrame, pos: int, char: str) -> None:
        self.emit(Tok.PY_OPEN, pos, pos + 1, Mode.P)
        self.touch(frame, Tok.PY_OPEN, char)
        self.push(PBracketFrame(pos, Tok.PY_OPEN, closer=_CLOSERS[char]))

    def _p_close(self, frame: PFrame, pos: int, char: str) -> None:
        if frame.opener is Tok.PSUBST_OPEN and char == ")":  # the end of `@(…)`
            self.pop()
            self.emit(Tok.CLOSE, pos, pos + 1, self.mode_of(self.top))
        elif char == ")" and not self.bracketed(frame) and self.paren_closes_below():
            self.pop()  # a Python stage ends at the `)` of the form around it
        elif isinstance(frame, PBracketFrame) and char == frame.closer:
            self.emit(Tok.PY_CLOSE, pos, pos + 1, Mode.P)
            self.pop()
            self.touch(self.top, Tok.PY_CLOSE, char)
        elif isinstance(frame, PBracketFrame):
            self.error(
                pos, pos + 1, f"unexpected `{char}`", f"expected `{frame.closer}`"
            )
        else:
            self.error(pos, pos + 1, f"unmatched `{char}`")

    # --- strings -------------------------------------------------------------------

    def _p_string(self, frame: PFrame, pos: int) -> None:
        """A string literal: one PY_STR token, or frames when it holds xoxo forms."""
        literal = scan_py_string(self.text, pos)
        assert literal is not None
        if (
            not literal.closed and literal.end < self.n
        ):  # a newline ends a one-line string
            self.error(pos, literal.end, "unterminated string literal")
            return
        text = self.text
        has_forms = any(_FORM.search(text, f.start, f.end) for f in literal.fields)
        if literal.fields and (has_forms or not literal.closed):
            self.push(PStringFrame(pos, string=literal))
            return
        self.emit(Tok.PY_STR, pos, literal.end, Mode.P)
        self.touch(frame, Tok.PY_STR)
        if not literal.closed:  # the text ends inside it
            self.push(PStringFrame(pos, string=literal))

    def scan_p_str(self, frame: PStringFrame) -> None:
        """One piece of an f-string: its text up to the next field, or to its end."""
        literal = frame.string
        pos = self.pos
        if frame.next_field < len(literal.fields):
            replacement = literal.fields[frame.next_field]
            frame.next_field += 1
            self.emit(Tok.PY_STR, pos, replacement.start + 1, Mode.P)
            self.push(PFieldFrame(replacement.start, replacement=replacement))
            return
        self.emit(Tok.PY_STR, pos, literal.end, Mode.P)
        if literal.closed:
            self.pop()
            self.touch(self.top, Tok.PY_STR)
