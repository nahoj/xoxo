"""The xoxo forms inside Python text (ARCHITECTURE.md §7.4).

`$NAME`, `$?`, `$(`, `![`, `!(`, the open form `$ `, the value pipes, `|$ `, and the
operators `&&`, `||`, `&` that end a Python stage of a Unix list. ``scan_p`` calls
these; each returns whether it read the operator at ``pos``, when it may not.
"""

from xoxo.syntax.keywords import OPEN_FORM_AFTER
from xoxo.syntax.scan_state import AFTER_AMPERSAND, NAME, ScanState
from xoxo.syntax.tokens import (
    Mode,
    PFieldFrame,
    PFrame,
    PRegionFrame,
    Tok,
    UListFrame,
)

_LIST_OPERATORS = {"&&": "and", "||": "or"}


# --- `$` and `?` -------------------------------------------------------------------


def dollar(state: ScanState, frame: PFrame, pos: int) -> None:
    """`$NAME`, `$?`, `$(` and the open form `$ L`."""
    text = state.text
    after = text[pos + 1 : pos + 2]
    if name := NAME.match(text, pos + 1):
        state.emit(Tok.VAR, pos, name.end(), Mode.P, name.group())
        state.touch(frame, Tok.VAR)
    elif after == "?":
        state.emit(Tok.STATUS, pos, pos + 2, Mode.P)
        state.touch(frame, Tok.STATUS)
    elif after == "(":
        _open_list(state, frame, pos, Tok.SUBST_OPEN)
    elif state.space_after(pos + 1):
        _open_form(state, frame, pos)
    elif not after:  # the end of a prefix: a name may follow
        state.emit(Tok.VAR, pos, pos + 1, Mode.P, "")
        state.touch(frame, Tok.VAR)
    else:
        state.error(
            pos,
            pos + 1,
            "`$` must be followed by a name, `(`, `?` or a space",
            "write `$NAME`, `$(…)`, `$?` or `$ command`",
        )


def bang(state: ScanState, frame: PFrame, pos: int) -> bool:
    """`![` opens a Result form (closed by `]`) and `!(` a Job form; else the `!` is
    not ours (`!=`)."""
    text = state.text
    if text.startswith("![", pos):
        _open_list(state, frame, pos, Tok.RESULT_OPEN)
    elif text.startswith("!(", pos):
        _open_list(state, frame, pos, Tok.JOB_OPEN)
    else:
        return False
    return True


def _open_list(state: ScanState, frame: PFrame, pos: int, kind: Tok) -> None:
    """`$(`, `![` or `!(`: a U list closed by `)` (`]`). Not yet allowed in f-string
    fields, but scanned all the same, so that completion still sees where it is."""
    if isinstance(frame, PFieldFrame):
        closer = "]" if kind is Tok.RESULT_OPEN else ")"
        state.not_implemented(
            pos, pos + 2, f"`{state.text[pos : pos + 2]}…{closer}` in an f-string"
        )
    else:
        state.emit(kind, pos, pos + 2, Mode.P)
    state.touch(frame, kind)
    state.push(UListFrame(pos, kind))


def _open_form(state: ScanState, frame: PFrame, pos: int) -> None:
    """`$ L` in Python text: legal only where an expression starts (§7)."""
    if not _open_form_legal(frame):
        state.error(
            pos,
            pos + 1,
            "`$ ` is not allowed here",
            "use `![…]` for a Result or `$(…)` for the output",
        )
        return
    state.emit(Tok.OPEN_U, pos, pos + 1, Mode.U)
    frame.after = Tok.OPEN_U
    header = isinstance(frame, PRegionFrame) and frame.in_header
    state.push(UListFrame(pos, Tok.OPEN_U, after=Tok.OPEN_U, in_header=header))


def _open_form_legal(frame: PFrame) -> bool:
    """Not in brackets or an assignment value; at a statement start or after one
    of the words of ``OPEN_FORM_AFTER``."""
    if (
        not isinstance(frame, PRegionFrame)
        or frame.opener is not Tok.STMT_P
        or frame.assign_seen
    ):
        return False
    if frame.after is None:
        return True
    word = frame.after_text
    if word == "in":
        return frame.header == "for"
    return frame.after is Tok.PY and word in OPEN_FORM_AFTER


# --- value pipes -------------------------------------------------------------------


def _value_pipe(state: ScanState, frame: PFrame, pos: int, kind: Tok) -> None:
    state.emit(kind, pos, pos + 2, Mode.P)
    state.touch(frame, kind)


def bar(state: ScanState, frame: PFrame, pos: int) -> bool:
    """`|>`, `|$ ` and `||`; False for a plain `|`."""
    two = state.text[pos : pos + 2]
    if two == "|>":
        _value_pipe(state, frame, pos, Tok.VPIPE)
    elif two == "|$" and state.space_after(pos + 2):
        state.emit(Tok.UPIPE, pos, pos + 2, Mode.P)
        state.touch(frame, Tok.UPIPE)
        header = isinstance(frame, PRegionFrame) and frame.in_header
        state.push(UListFrame(pos, Tok.UPIPE, after=Tok.UPIPE, in_header=header))
    elif two == "||":
        _list_operator(state, frame, pos, two)
    else:
        return False
    return True


def angle(state: ScanState, frame: PFrame, pos: int) -> bool:
    """`<|` is a value pipe; False for Python's `<`."""
    if state.text.startswith("<|", pos):
        _value_pipe(state, frame, pos, Tok.LPIPE)
        return True
    return False


# --- `&&`, `||` and `&` ------------------------------------------------------------


def ampersand(state: ScanState, frame: PFrame, pos: int) -> bool:
    """`&&`, and a `&` that ends the statement; False for a bitwise and."""
    if state.text.startswith("&&", pos):
        _list_operator(state, frame, pos, "&&")
        return True
    if state.bracketed(frame) or state.text.startswith("&=", pos):
        return False
    rest = state.after_ampersand(pos)
    if rest.startswith(AFTER_AMPERSAND) or (
        not rest and state.at_eol(state.line_end(pos))
    ):
        state.pop()  # a `&` with no operand ends the statement (§7)
        return True
    return False


def _list_operator(state: ScanState, frame: PFrame, pos: int, operator: str) -> None:
    """`&&`/`||` end a Python stage of a list; anywhere else they are errors."""
    if not state.bracketed(frame) and _in_list(state, frame):
        state.pop()
        return
    state.error(
        pos,
        pos + 2,
        f"`{operator}` is only valid in a Unix list",
        f"in Python text, use `{_LIST_OPERATORS[operator]}`",
    )


def _in_list(state: ScanState, frame: PFrame) -> bool:
    parent = state.stack[-2]
    return (
        isinstance(frame, PRegionFrame)
        and isinstance(parent, UListFrame)
        and parent.list_ctx
    )


# --- arrows ------------------------------------------------------------------------


def arrow(state: ScanState, pos: int) -> bool:
    """`=>` (arrow lambdas) is not implemented yet."""
    if state.text.startswith("=>", pos):
        state.not_implemented(pos, pos + 2, "arrow lambdas")
        return True
    return False
