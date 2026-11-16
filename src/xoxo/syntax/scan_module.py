"""Scanning between statements: lines, indentation and statement starts (§7.2, §7.3)."""

from xoxo.syntax.scan_state import ScanState
from xoxo.syntax.starts import ASSIGNMENT_HINT, Start, classify_statement
from xoxo.syntax.tokens import Frame, FrameKind, Mode, Tok


class ModuleScanner(ScanState):
    """The handler of the ``MODULE`` frame: the stack holds nothing else."""

    def scan_module(self, frame: Frame) -> None:
        text, pos = self.text, self.pos
        if pos == 0 or text[pos - 1] == "\n":
            self._stmt_start_line(frame)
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
        elif char == "&":
            self.emit(Tok.AMP, pos, pos + 1, self.line_default)
        elif char == "#":
            self.emit(Tok.COMMENT, pos, self.line_end(pos), self.line_default)
        elif char == ")":
            self.error(pos, pos + 1, "unexpected `)`")
        else:
            self._stmt_start_statement(pos)

    def _stmt_start_line(self, frame: Frame) -> None:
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

    def _stmt_start_statement(self, pos: int) -> None:
        """Classify the statement at ``pos``, mark it and push its frame."""
        first, self.first_statement = self.first_statement, False
        start = classify_statement(
            self.text,
            pos,
            self.line_default,
            eof_is_eol=self.eof_is_eol,
            first_in_file=first,
        )
        if start is None:
            self.error(
                pos,
                pos + 2,
                "`@@` must be alone on the first statement line of a file",
                "write `@ ` before a Python statement",
            )
        elif start.sigil is Tok.FILE_DEFAULT_P:
            self.emit(Tok.FILE_DEFAULT_P, pos, start.sigil_end, Mode.P)
            self.stack[0].stmt_default = Mode.P
        elif start.mode is Mode.U:
            self.emit(Tok.STMT_U, pos, pos, Mode.U)
            frame = Frame(FrameKind.U_LIST, pos, Tok.STMT_U, Mode.U, list_ctx=True)
            self.push(frame)
            self._stmt_sigil(frame, start)
        else:
            self.emit(Tok.STMT_P, pos, pos, Mode.P)
            frame = Frame(FrameKind.P_REGION, pos, Tok.STMT_P)
            frame.header = start.header
            frame.in_header = bool(start.header)
            self.push(frame)
            self._stmt_sigil(frame, start)
            if start.bad_target_end:
                self.error(
                    pos,
                    start.bad_target_end,
                    "this assignment target cannot start a statement",
                    ASSIGNMENT_HINT,
                )

    def _stmt_sigil(self, frame: Frame, start: Start) -> None:
        """The token of an explicit `$ `, `@ ` or `@name` at the statement start."""
        if start.sigil is not None:
            self.emit(start.sigil, self.pos, start.sigil_end, start.mode)
            frame.after = start.sigil
