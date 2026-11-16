"""Scanning between statements: lines, indentation and statement starts (§7.2, §7.3)."""

import re

from xoxo.syntax.keywords import HEADER_KEYWORDS, STATEMENT_KEYWORDS
from xoxo.syntax.scan_state import ScanState
from xoxo.syntax.tokens import Frame, FrameKind, Mode, Tok

_KEYWORD = re.compile(r"(?!\d)\w+(?=[ \t:(;\n]|$)")
_ASSIGNMENT = re.compile(
    r"\S+[ \t]+(?:[-+*/%@&|^]|//|\*\*|>>|<<)?=(?=[ \t\n]|$)"
)  # fmt: skip


class ModuleScanner(ScanState):
    """The handler of the ``MODULE`` frame: the stack holds nothing else."""

    def scan_module(self, frame: Frame) -> None:
        text, pos = self.text, self.pos
        if pos == 0 or text[pos - 1] == "\n":
            self._start_line(frame)
        self.skip_blanks()
        pos = self.pos
        if pos >= self.n:
            return
        char = text[pos]
        if char == "\n":
            self.emit(Tok.NEWLINE, pos, pos + 1, self.line_default)
            self.line_default = frame.stmt_default
        elif char == ";":
            self.emit(Tok.SEMI, pos, pos + 1, self.line_default)
        elif char == "#":
            self.emit(Tok.COMMENT, pos, self.line_end(pos), self.line_default)
        elif char == ")":
            self.error(pos, pos + 1, "unexpected `)`")
        else:
            self._start_statement(pos)

    def _start_line(self, frame: Frame) -> None:
        """Read the indentation of a line: an indented line is Python by default."""
        text, start = self.text, self.pos
        self.line_default = frame.stmt_default
        self.skip_blanks()
        if self.pos == start:
            return
        if self.pos >= self.n or text[self.pos] not in "\n#":
            self.line_default = Mode.P
            if self.pos < self.n:
                self.emit(Tok.INDENT, start, self.pos, Mode.P, self.pos - start)

    def _start_statement(self, pos: int) -> None:
        if self.line_default is Mode.P or self._starts_python(pos):
            header = self._header(pos)
            self.emit(Tok.STMT_P, pos, pos, Mode.P)
            self.push(
                Frame(
                    FrameKind.P_REGION,
                    pos,
                    Tok.STMT_P,
                    in_header=bool(header),
                    header=header,
                )
            )
        else:
            self.emit(Tok.STMT_U, pos, pos, Mode.U)
            self.push(Frame(FrameKind.U_LIST, pos, Tok.STMT_U, Mode.U, list_ctx=True))

    def _header(self, pos: int) -> str:
        """The compound keyword that starts the statement at ``pos``, if any."""
        keyword = _KEYWORD.match(self.text, pos)
        if keyword and keyword.group() in HEADER_KEYWORDS:
            return keyword.group()
        return ""

    def _starts_python(self, pos: int) -> bool:
        """Whether the statement at ``pos`` is Python (§7.3 rules 4-5)."""
        keyword = _KEYWORD.match(self.text, pos)
        if keyword and keyword.group() in STATEMENT_KEYWORDS:
            return True
        return _ASSIGNMENT.match(self.text, pos) is not None
