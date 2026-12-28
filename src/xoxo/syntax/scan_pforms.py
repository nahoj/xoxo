"""The xoxo forms inside Python text.

`$NAME`, `$?`, `$(`, `![`, `!(`, the open form `$ `, the value pipes, `|$ `, `=>`, and
the operators `&&`, `||`, `&` that end a Python stage of a Unix list. ``scan_p`` calls
these; each returns whether it read the operator at ``pos``, when it may not.
"""

import keyword

from xoxo.syntax.keywords import OPEN_FORM_AFTER
from xoxo.syntax.scan_state import AFTER_AMPERSAND, NAME, ScanState
from xoxo.syntax.tokens import (
    SQUARE_OPENERS,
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
    """`$NAME`, `$?`, `$(`, `$[`, `${ ` and the open form `$ L`."""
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
    elif after == "{" and text[pos + 2 : pos + 3] in (" ", "\t", "\n"):
        _open_list(state, frame, pos, Tok.CSUBST_OPEN)
    elif after == "[":
        _open_list(state, frame, pos, Tok.UNCAPTURED_OPEN)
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
            "write `$NAME`, `$(…)`, `${ … }`, `$?` or `$ command`",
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
    """`$(`, `${ `, `![` or `$[`: a body; `!(`: a U list. Not yet allowed in f-string
    fields, but scanned all the same, so that completion still sees where it is."""
    if isinstance(frame, PFieldFrame):
        closer = (
            " }" if kind is Tok.CSUBST_OPEN else "]" if kind in SQUARE_OPENERS else ")"
        )
        opener = state.text[pos : pos + 2] + (" " if kind is Tok.CSUBST_OPEN else "")
        state.not_implemented(pos, pos + 2, f"`{opener}…{closer}` in an f-string")
    else:
        state.emit(kind, pos, pos + 2, Mode.P)
    state.touch(frame, kind)
    if kind is Tok.JOB_OPEN:
        state.push(UListFrame(pos, kind))
    else:
        state.open_body(pos, kind)


def _open_form(state: ScanState, frame: PFrame, pos: int) -> None:
    """`$ L` in Python text: legal only where an expression starts (language
    reference, Where things end)."""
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
    state.push(
        UListFrame(
            pos,
            Tok.OPEN_U,
            after=Tok.OPEN_U,
            in_header=header,
            after_python=frame.after is not None,
        )
    )


def _open_form_legal(frame: PFrame) -> bool:
    """Not in brackets or an assignment value; at a statement start or after one
    of the words of ``OPEN_FORM_AFTER``."""
    if (
        not isinstance(frame, PRegionFrame)
        or frame.opener is not Tok.STMT_P
        or frame.assign_seen
        or frame.arrow  # as in a `lambda`'s body
    ):
        return False
    if frame.after is None:
        return True
    word = frame.after_text
    if word == "in":
        return frame.header == "for"
    return frame.after is Tok.PY and word in OPEN_FORM_AFTER


# --- `@.` ------------------------------------------------------------------------

# The tokens after which a Python operand starts, besides an operator or a keyword.
_OPERAND_FOLLOWS = frozenset(
    {Tok.OPEN_P, Tok.DECORATOR_AT, Tok.PY_OPEN, Tok.VPIPE, Tok.LPIPE, Tok.ARROW}
)
_VALUE_WORDS = frozenset({"True", "False", "None"})
# Soft keywords after which an operand starts (`match @.x:`); not
# `keyword.issoftkeyword`, which has `_` and `type` (`_ @.5` is a matmul).
_SOFT_OPENERS = frozenset({"match", "case"})


def session(state: ScanState, frame: PFrame, pos: int) -> bool:
    """The `@` of `@.name`, xoxo's session object, where a Python operand starts; False
    for a matmul (`a @.5`, which Python reads as `a @ 0.5`) or any other `@`. A `@.`
    that ends the text counts: a name may follow it (completion)."""
    text = state.text
    if not text.startswith("@.", pos) or not operand_follows(
        frame.after, frame.after_text
    ):
        return False
    following = text[pos + 2 : pos + 3]
    if following and not (following.isalpha() or following == "_"):
        return False
    state.emit(Tok.SESSION, pos, pos + 1, Mode.P)
    state.touch(frame, Tok.SESSION)
    return True


def operand_follows(after: Tok | None, word: str) -> bool:
    """Whether the token before, in Python text (its kind, and its text when it is a
    keyword or an operator), leaves room for an operand: the start of the region or of
    a bracket, an operator or a keyword such as `return`."""
    if after is None or after in _OPERAND_FOLLOWS:
        return True
    if after is not Tok.PY:
        return False  # an operand ends there: a name, a string, a bracket, a form
    if word.isidentifier():
        if word in _SOFT_OPENERS:
            return True
        return keyword.iskeyword(word) and word not in _VALUE_WORDS
    return word != "..." and not word[:1].isdigit() and not word.startswith(".")


# --- value pipes -------------------------------------------------------------------


def _value_pipe(state: ScanState, frame: PFrame, pos: int, kind: Tok) -> None:
    state.emit(kind, pos, pos + 2, Mode.P)
    state.touch(frame, kind)
    _leave_arrow(frame)


def _leave_arrow(frame: PFrame) -> None:
    """A value pipe ends the body of a lambda that is a stage."""
    if isinstance(frame, PRegionFrame):
        frame.arrow = False


def bar(state: ScanState, frame: PFrame, pos: int) -> bool:
    """`|>`, `|$ ` and `||`; False for a plain `|`."""
    two = state.text[pos : pos + 2]
    if two == "|>":
        _value_pipe(state, frame, pos, Tok.VPIPE)
    elif two == "|$" and state.space_after(pos + 2):
        state.emit(Tok.UPIPE, pos, pos + 2, Mode.P)
        state.touch(frame, Tok.UPIPE)
        _leave_arrow(frame)
        header = isinstance(frame, PRegionFrame) and frame.in_header
        state.push(
            UListFrame(
                pos, Tok.UPIPE, after=Tok.UPIPE, in_header=header, after_python=True
            )
        )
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
        state.pop()  # a `&` with no operand ends the statement (Where things end)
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


def arrow(state: ScanState, frame: PFrame, pos: int) -> bool:
    """`=>`, of an arrow lambda."""
    if not state.text.startswith("=>", pos):
        return False
    state.emit(Tok.ARROW, pos, pos + 2, Mode.P)
    state.touch(frame, Tok.ARROW)
    if isinstance(frame, PRegionFrame):
        frame.arrow = True
    return True
