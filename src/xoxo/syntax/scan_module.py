"""Scanning between statements: lines, indentation and statement starts (§7.2, §7.3)."""

from xoxo.syntax.scan_state import ScanState
from xoxo.syntax.starts import (
    ALIAS_MESSAGE,
    ASSIGNMENT_HINT,
    Start,
    alias_hint,
    classify_statement,
)
from xoxo.syntax.tokens import (
    Mode,
    ModuleFrame,
    PRegionFrame,
    Tok,
    UListFrame,
)


def scan_module(state: ScanState, frame: ModuleFrame) -> None:
    """Read between statements: indentation, line ends, `;`, `&`, a statement start."""
    text, pos = state.text, state.pos
    if pos == 0 or text[pos - 1] == "\n":
        _line_start(state, frame)
    state.skip_blanks()
    pos = state.pos
    if pos >= state.n:
        return
    char = text[pos]
    if char == "\n":
        state.emit(Tok.NEWLINE, pos, pos + 1, state.line_default)
        state.line_default = state.statement_mode = frame.stmt_default
        state.checkpoint(frame)
    elif char == ";":
        state.emit(Tok.SEMI, pos, pos + 1, state.line_default)
        state.line_default = state.statement_mode  # decision 53
    elif char == "&":
        state.emit(Tok.AMP, pos, pos + 1, state.line_default)
    elif char == "#":
        state.emit(Tok.COMMENT, pos, state.line_end(pos), state.line_default)
    elif char == ")":
        state.error(pos, pos + 1, "unexpected `)`")
    else:
        _statement(state, frame, pos)


def _line_start(state: ScanState, frame: ModuleFrame) -> None:
    """Read the indentation of a line: an indented line is Python by default."""
    text, start = state.text, state.pos
    state.line_default = state.statement_mode = frame.stmt_default
    state.skip_blanks()
    if state.pos == start:
        return
    if state.pos >= state.n or text[state.pos] not in "\n#":
        state.line_default = state.statement_mode = Mode.P
        if state.pos < state.n:
            state.emit(Tok.INDENT, start, state.pos, Mode.P, state.pos - start)


def _statement(state: ScanState, frame: ModuleFrame, pos: int) -> None:
    """Classify the statement at ``pos``, mark it and push its frame."""
    first, state.first_statement = state.first_statement, False
    start = classify_statement(
        state.text,
        pos,
        state.line_default,
        eof_is_eol=state.eof_is_eol,
        first_in_file=first,
    )
    if start is None:
        state.error(
            pos,
            pos + 2,
            "`@@` must be alone on the first statement line of a file",
            "write `@ ` before a Python statement",
        )
        return
    state.statement_mode = start.mode  # a `;` keeps it for the next one (decision 53)
    if start.sigil is Tok.FILE_DEFAULT_P:
        state.emit(Tok.FILE_DEFAULT_P, pos, start.sigil_end, Mode.P)
        frame.stmt_default = Mode.P
    elif start.mode is Mode.U:
        state.emit(Tok.STMT_U, pos, pos, Mode.U)
        u_frame = UListFrame(pos, Tok.STMT_U)
        state.push(u_frame)
        _sigil(state, u_frame, start)
    else:
        state.emit(Tok.STMT_P, pos, pos, Mode.P)
        p_frame = PRegionFrame(
            pos, Tok.STMT_P, header=start.header, in_header=bool(start.header)
        )
        state.push(p_frame)
        _sigil(state, p_frame, start)
        if start.bad_target_end:
            state.error(
                pos,
                start.bad_target_end,
                "this assignment target cannot start a statement",
                ASSIGNMENT_HINT,
            )
        elif start.alias is not None:
            begin, end, name = start.alias
            state.error(begin, end, ALIAS_MESSAGE, alias_hint(name))


def _sigil(state: ScanState, frame: UListFrame | PRegionFrame, start: Start) -> None:
    """The token of an explicit `$ `, `@ ` or `@name` at the statement start."""
    if start.sigil is not None:
        state.emit(start.sigil, state.pos, start.sigil_end, start.mode)
        frame.after = start.sigil
