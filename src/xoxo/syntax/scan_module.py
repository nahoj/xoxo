"""Scanning between statements: lines, indentation and statement starts, at the top
level (the ``MODULE`` frame) and in the body of a subshell, a group or a form
(``BODY``)."""

import re

from xoxo.syntax.nesting import indent_width
from xoxo.syntax.scan_ops import FLAGS_AFTER_BAR, stray_paren
from xoxo.syntax.scan_state import ScanState
from xoxo.syntax.starts import (
    ALIAS_MESSAGE,
    ASSIGNMENT_HINT,
    Start,
    alias_hint,
    classify_statement,
)
from xoxo.syntax.tokens import (
    BODY_CLOSERS,
    BodyFrame,
    Mode,
    ModuleFrame,
    PRegionFrame,
    Tok,
    UListFrame,
)

_WORD = re.compile(r"\w+")
_SEPARATORS = frozenset("\n;&#")


def scan_module(state: ScanState, frame: ModuleFrame) -> None:
    """Read between statements: indentation, line ends, `;`, `&`, a statement start."""
    text = state.text
    # After a header colon or a `;`, a backslash-newline is no line start.
    if _at_line_start(state) and not (state.after_stmt and _continued(state)):
        _line_start(state, frame.stmt_default)
    state.skip_blanks()
    pos = state.pos
    if pos >= state.n:
        return
    char = text[pos]
    if char in _SEPARATORS:
        _separator(state, char, pos, frame.stmt_default)
        if char == "\n":
            state.checkpoint(frame)
    elif char == "\\" and state.after_stmt and text.startswith("\n", pos + 1):
        # A backslash-newline after a colon or a `;` is skipped before the statement
        # is classified (T9.2): what follows is the statement.
        state.emit(Tok.CONT, pos, pos + 2, state.line_default, "\\")
    elif char == ")":
        state.error(pos, pos + 1, "unexpected `)`")
    else:
        first, state.first_statement = state.first_statement, False
        start = _classify(state, pos, state.line_default, first_in_file=first)
        if start is not None:
            _statement(state, pos, start)
            if start.sigil is Tok.FILE_DEFAULT_P:
                frame.stmt_default = Mode.P


def scan_body(state: ScanState, frame: BodyFrame) -> None:
    """Read between the statements of a body, up to its closer."""
    text = state.text
    if _at_line_start(state) and not _continued(state):
        _body_line(state, frame)
    state.skip_blanks()
    pos = state.pos
    if pos >= state.n:
        return
    char = text[pos]
    assert frame.opener is not None
    closer = BODY_CLOSERS[frame.opener]
    if char == closer:
        _close_body(state, frame, pos)
    elif char == "\n":
        follows = state.after_stmt
        if frame.base is None and follows and follows[0] is Tok.HEADER_COLON:
            # The opener's line opens a block: its first statement gives the base.
            frame.base = frame.column
        _separator(state, char, pos, Mode.U)
    elif char in _SEPARATORS:
        _separator(state, char, pos, Mode.U)
    elif char == "\\" and text.startswith("\n", pos + 1):
        state.emit(Tok.CONT, pos, pos + 2, state.line_default, "\\")
    elif char == ")":
        stray_paren(state, pos, frame.opener)
    elif flags := FLAGS_AFTER_BAR.match(text, pos):
        # `|-e` on a line of its own: no statement, the form's flags.
        state.emit(Tok.CAPTURE_FLAGS, pos, flags.end(), Mode.U, flags.group(1))
    else:
        if frame.column is None:
            frame.column = _column(text, pos)
        start = _classify(state, pos, state.line_default, closer=closer)
        if start is not None:
            _statement(state, pos, start)


def _at_line_start(state: ScanState) -> bool:
    return state.pos == 0 or state.text[state.pos - 1] == "\n"


def _continued(state: ScanState) -> bool:
    """Whether the position follows a backslash-newline that this frame skipped."""
    last = state.tokens[-1] if state.tokens else None
    return last is not None and last.kind is Tok.CONT and last.end == state.pos


def _new_line(state: ScanState, default: Mode) -> None:
    state.line_default = state.line_mode = state.statement_mode = default
    state.after_stmt = None
    state.line_colon = False


def _line_start(state: ScanState, default: Mode) -> None:
    """Read the indentation of a line of the module: an indented line is Python by
    default."""
    text, start = state.text, state.pos
    _new_line(state, default)
    state.skip_blanks()
    if state.pos == start:
        return
    if state.pos >= state.n or text[state.pos] not in "\n#":
        state.line_default = state.line_mode = state.statement_mode = Mode.P
        if state.pos < state.n:
            state.emit(Tok.INDENT, start, state.pos, Mode.P, state.pos - start)


def _body_line(state: ScanState, frame: BodyFrame) -> None:
    """Read the indentation of a line of a body: at the base it is U by default,
    deeper it is in a block, Python by default. Left of the base only the closer may
    stand (and the capture flags, which are the form's)."""
    text, start = state.text, state.pos
    state.skip_blanks()
    pos = state.pos
    width = indent_width(text[start:pos])
    ignored = pos < state.n and text[pos] in "\n#"
    assert frame.opener is not None
    # the line of a statement: not blank, a comment, the closer's or the flags'
    statement = not (
        ignored
        or pos >= state.n
        or text[pos] == BODY_CLOSERS[frame.opener]
        or FLAGS_AFTER_BAR.match(text, pos)
    )
    left = False
    if statement:
        if frame.base is None:
            frame.base = width
        left = width < frame.base
    frame.at_base = ignored or frame.base is None or width <= frame.base
    _new_line(state, Mode.U if frame.at_base else Mode.P)
    if statement and pos > start:
        state.emit(Tok.INDENT, start, pos, state.line_default, pos - start)
    if left:
        word = _WORD.match(text, pos)
        state.error_at(
            pos,
            word.end() if word else pos + 1,
            "this line is left of the first line of the body",
            f"the body's lines start at column {frame.base}; a block's go past it",
        )


def _column(text: str, pos: int) -> int:
    return indent_width(text[text.rfind("\n", 0, pos) + 1 : pos])


def _close_body(state: ScanState, frame: BodyFrame, pos: int) -> None:
    """The closer of the body: its `CLOSE` token carries the base, for the nesting
    plan."""
    if frame.opener is Tok.SUBSHELL_OPEN:
        _subshell_ends(state, frame, pos)
    state.close_body(frame)
    state.emit(Tok.CLOSE, pos, pos + 1, state.mode_of(state.top), frame.base)


def _subshell_ends(state: ScanState, frame: BodyFrame, pos: int) -> None:
    """The `)` at ``pos`` ends the subshell. A subshell whose first command is a
    subshell that ended right before this `)` is `((…))`, which bash reads as
    arithmetic when it starts a command: an error; any other `((` is nested
    subshells."""
    if frame.inner_end == pos:
        state.error_at(
            frame.start,
            pos + 1,
            "`((…))` is bash's arithmetic",
            "write arithmetic as `@(n + 1)`; a subshell in a subshell needs "
            "a space: `( (…) )`",
        )
    # Below the subshell, the statement it is in, then the body around.
    outer = state.stack[-3] if len(state.stack) > 2 else None
    if (
        isinstance(outer, BodyFrame)
        and outer.opener is Tok.SUBSHELL_OPEN
        and frame.start == outer.start + 1
    ):
        outer.inner_end = pos + 1


def _separator(state: ScanState, char: str, pos: int, default: Mode) -> None:
    """A newline, `;`, `&` or comment between statements; ``default`` is the mode of
    a statement on the next line."""
    if char == "\n":
        state.emit(Tok.NEWLINE, pos, pos + 1, state.line_default)
        _new_line(state, default)
    elif char == ";":
        state.emit(Tok.SEMI, pos, pos + 1, state.line_default)
        state.line_default = state.statement_mode
        state.after_stmt = (Tok.SEMI, "")
    elif char == "&":
        state.emit(Tok.AMP, pos, pos + 1, state.line_default)
        state.line_default = state.statement_mode  # as after `;`
        state.after_stmt = (Tok.AMP, "")
    else:
        state.emit(Tok.COMMENT, pos, state.line_end(pos), state.line_default)


def _classify(
    state: ScanState,
    pos: int,
    default: Mode,
    *,
    first_in_file: bool = False,
    closer: str = "",
) -> Start | None:
    """How the statement at ``pos`` starts; None for a `@@` that may not stand there,
    reported."""
    start = classify_statement(
        state.text,
        pos,
        default,
        eof_is_eol=state.eof_is_eol,
        first_in_file=first_in_file,
        closer=closer,
    )
    if start is None:
        state.error(
            pos,
            pos + 2,
            "`@@` must be alone on the first statement line of a file",
            "write `@ ` before a Python statement",
        )
    return start


def _statement(state: ScanState, pos: int, start: Start) -> None:
    """Mark the statement at ``pos`` and push its frame."""
    state.follows, state.after_stmt = state.after_stmt, None
    if _carries_over(state, start):
        state.statement_mode = start.mode
    if start.sigil is Tok.FILE_DEFAULT_P:
        state.emit(Tok.FILE_DEFAULT_P, pos, start.sigil_end, Mode.P)
    elif start.mode is Mode.U:
        state.emit(Tok.STMT_U, pos, pos, Mode.U)
        u_frame = UListFrame(pos, Tok.STMT_U)
        state.push(u_frame)
        _sigil(state, u_frame, start)
        _misplaced(state, pos, start)
        _declare(state, u_frame, start)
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
        else:
            _declare(state, p_frame, start)


def _declare(state: ScanState, frame: UListFrame | PRegionFrame, start: Start) -> None:
    """The token of the `export` or `local -x` that starts the statement, or its
    error."""
    declaration = start.declaration
    if declaration is None:
        return
    if declaration.refused is None:
        state.emit(
            Tok.EXPORT, declaration.start, declaration.end, start.mode, declaration.how
        )
    else:
        end, message, hint = declaration.refused
        state.error(declaration.start, end, message, hint)
    frame.after = Tok.EXPORT
    if isinstance(frame, UListFrame):
        frame.exporting = True
        frame.cmd_pos = False


def _carries_over(state: ScanState, start: Start) -> bool:
    """Whether a `;` or `&` after this statement keeps its mode. In a body, on a line
    at the base with no header colon before, Python without `@ ` ends at its `;`
    (decision 208)."""
    frame = state.top
    strict = isinstance(frame, BodyFrame) and frame.at_base and not state.line_colon
    return not strict or start.mode is Mode.U or start.sigil is Tok.OPEN_P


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
