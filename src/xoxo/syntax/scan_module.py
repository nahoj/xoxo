"""Scanning between statements: lines, indentation and statement starts."""

import re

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

_WORD = re.compile(r"\w+")


def scan_module(state: ScanState, frame: ModuleFrame) -> None:
    """Read between statements: indentation, line ends, `;`, `&`, a statement start."""
    text, pos = state.text, state.pos
    if (pos == 0 or text[pos - 1] == "\n") and not _continued(state, pos):
        _line_start(state, frame)
    state.skip_blanks()
    pos = state.pos
    if pos >= state.n:
        return
    char = text[pos]
    if char == "\n":
        state.emit(Tok.NEWLINE, pos, pos + 1, state.line_default)
        state.line_default = state.statement_mode = frame.stmt_default
        state.after_stmt = None
        state.line_colon = False
        state.checkpoint(frame)
    elif char == ";":
        state.emit(Tok.SEMI, pos, pos + 1, state.line_default)
        state.line_default = state.statement_mode
        state.after_stmt = (Tok.SEMI, "")
    elif char == "\\" and state.after_stmt and text.startswith("\n", pos + 1):
        # A backslash-newline after a colon or a `;` is skipped before the statement
        # is classified (T9.2): what follows is the statement.
        state.emit(Tok.CONT, pos, pos + 2, state.line_default, "\\")
    elif char == "&":
        state.emit(Tok.AMP, pos, pos + 1, state.line_default)
        state.line_default = state.statement_mode  # as after `;`
        state.after_stmt = (Tok.AMP, "")
    elif char == "#":
        state.emit(Tok.COMMENT, pos, state.line_end(pos), state.line_default)
    elif char == ")":
        state.error(pos, pos + 1, "unexpected `)`")
    else:
        _statement(state, frame, pos)


def _continued(state: ScanState, pos: int) -> bool:
    """Whether ``pos`` follows the backslash-newline that skipped to the next line
    after a header colon or a `;`: not a line start."""
    last = state.tokens[-1] if state.tokens else None
    return bool(state.after_stmt and last and last.kind is Tok.CONT and last.end == pos)


def _line_start(state: ScanState, frame: ModuleFrame) -> None:
    """Read the indentation of a line: an indented line is Python by default."""
    text, start = state.text, state.pos
    state.line_default = state.statement_mode = frame.stmt_default
    state.after_stmt = None
    state.line_colon = False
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
    state.follows, state.after_stmt = state.after_stmt, None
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
    state.statement_mode = start.mode  # a `;` keeps it for the next one
    if start.sigil is Tok.FILE_DEFAULT_P:
        state.emit(Tok.FILE_DEFAULT_P, pos, start.sigil_end, Mode.P)
        frame.stmt_default = Mode.P
    elif start.mode is Mode.U:
        state.emit(Tok.STMT_U, pos, pos, Mode.U)
        u_frame = UListFrame(pos, Tok.STMT_U)
        state.push(u_frame)
        _sigil(state, u_frame, start)
        _misplaced(state, pos, start)
    else:
        state.emit(Tok.STMT_P, pos, pos, Mode.P)
        p_frame = PRegionFrame(
            pos, Tok.STMT_P, header=start.header, in_header=bool(start.header)
        )
        state.push(p_frame)
        _sigil(state, p_frame, start)
        if _misplaced(state, pos, start):
            pass
        elif start.bad_target_end:
            state.error(
                pos,
                start.bad_target_end,
                "this assignment target cannot start a statement",
                ASSIGNMENT_HINT,
            )
        elif start.at_keyword:
            word = start.at_keyword
            state.error(
                pos,
                pos + 1 + len(word),
                f"`@ ` needs a space before `{word}`",
                f"`@ {word} …`",
            )
        elif start.alias is not None:
            begin, end, name = start.alias
            state.error(begin, end, ALIAS_MESSAGE, alias_hint(name))


def _misplaced(state: ScanState, pos: int, start: Start) -> bool:
    """The errors of a statement that follows a header colon or a `;` and may not
    Any after the colon of a `match`, a decorator after either.
    The clauses and compound statements are decided at their own colon
    (``scan_p._header_colon``). Reports whether it found one."""
    follows = state.follows
    if follows is None:
        return False
    if follows == (Tok.HEADER_COLON, "match"):
        word = _WORD.match(state.text, pos)
        end = word.end() if word else pos + 1
        state.error_at(
            pos,
            end,
            "the cases of `match` go on the next lines",
            "end the line after `match …:`",
        )
        return True
    if start.sigil is Tok.DECORATOR_AT and not start.at_keyword:  # `@if`: its own
        state.error_at(
            pos,
            pos + 1,
            "a decorator starts its own line",
            "put it on the line before the definition",
        )
        return True
    return False


def _sigil(state: ScanState, frame: UListFrame | PRegionFrame, start: Start) -> None:
    """The token of an explicit `$ `, `@ ` or `@name` at the statement start."""
    if start.sigil is not None:
        state.emit(start.sigil, state.pos, start.sigil_end, start.mode)
        frame.after = start.sigil
