"""`@name` and `@name(args)` in a Unix word: short forms of `@(name)` and
`@(name(args))`.

``scan_u`` calls ``start`` where the form may begin: the first part of a word or the
part right after a closing quote, not the command name and not inside quotes. The
form is the tokens of `@(…)`: a `PSUBST_OPEN` that is only the `@`, the name (and the
call, scanned by ``scan_p``) as Python tokens, and a zero-width `CLOSE` where the
form ends. ``scan_p`` calls ``end_of_call`` when the call's `)` has been read.
"""

import re

from xoxo.syntax.scan_state import BLANKS, ScanState
from xoxo.syntax.tokens import Mode, PRegionFrame, Tok, UListFrame

_IDENTIFIER = re.compile(r"[^\W\d]\w*")
# One-letter string prefixes: `@f"…"` is not the f-string `f"…"`.
_PREFIXES = frozenset("frbupgFRBUPG")
# What may follow the form: the end of the word, an operator of the list, or a quote
# (more parts of the same word).
_ENDS = frozenset(BLANKS + "\n;|&<>)'\"")
_OPENERS = {"(": ")", "[": "]", "{": "}"}
_CLOSERS = frozenset(")]}")
_QUOTE_CLOSERS = frozenset({Tok.DQ_CLOSE, Tok.W_SQ, Tok.W_TSQ})


def starts_at(state: ScanState, frame: UListFrame, pos: int, boundary: bool) -> bool:
    """Whether the `@` at ``pos`` starts the form: a letter or `_` follows it (or the
    text ends, in a prefix that completion scans), at the start of a word that is not
    the command, or right after a closing quote."""
    text = state.text
    if pos + 1 < state.n:
        nxt = text[pos + 1]
        if not (nxt.isalpha() or nxt == "_"):
            return False
    elif state.eof_is_eol:
        return False
    if boundary:
        return not frame.cmd_pos or frame.redir_pending
    last = state.tokens[-1] if state.tokens else None
    return last is not None and last.kind in _QUOTE_CLOSERS and last.end == pos


def start(state: ScanState, frame: UListFrame, pos: int) -> None:
    """Read the `@` and the name at ``pos``, and the call when `(` follows: the
    tokens, or an error for what cannot follow. The word has begun."""
    text = state.text
    match = _IDENTIFIER.match(text, pos + 1)
    name_end = match.end() if match else pos + 1
    name = match.group() if match else ""
    follow = text[name_end : name_end + 1]
    if follow == "(" or (not follow and not state.eof_is_eol):
        _open(state, frame, pos, name_end, name)
        state.push(PRegionFrame(pos, Tok.PSUBST_OPEN, implicit=True))
    elif not follow or follow in _ENDS:
        if follow in ("'", '"') and name in _PREFIXES:
            state.error(
                pos,
                name_end,
                f"`@{name}` before a quote is not a string prefix",
                f"write `@({name}){follow}…{follow}` for the value, or "
                f"`@({name}{follow}…{follow})` for a Python string",
            )
            return
        _open(state, frame, pos, name_end, name)
        _close(state, frame, name_end)
    else:
        _bad_follow(state, pos, name_end, name)


def end_of_call(state: ScanState, frame: PRegionFrame, pos: int) -> None:
    """The `)` of the call of `@name(…)` was read, ending at ``pos``: the form ends."""
    state.pop()
    parent = state.top
    assert isinstance(parent, UListFrame)  # the form is a part of a word
    _close(state, parent, pos)


def _open(
    state: ScanState, frame: UListFrame, pos: int, name_end: int, name: str
) -> None:
    state.emit(Tok.PSUBST_OPEN, pos, pos + 1, Mode.U)
    frame.after = Tok.PSUBST_OPEN
    if name:
        state.emit(Tok.PY, pos + 1, name_end, Mode.P)


def _close(state: ScanState, frame: UListFrame, pos: int) -> None:
    """The end of the form at ``pos``: a zero-width `CLOSE`; what follows must end the
    word or start a quote."""
    state.emit(Tok.CLOSE, pos, pos, Mode.U)
    follow = state.text[pos : pos + 1]
    if follow and follow not in _ENDS:
        _after_call(state, pos)


def _after_call(state: ScanState, pos: int) -> None:
    """An error for the text glued to the form after a call (`@f(x).y`, `@f(x)(y)`)."""
    end = _junk_end(state.text, pos)
    state.error(
        pos,
        end,
        "text after `@name(…)` is not supported yet",
        "write the whole value in `@(…)`: `@(f(x).y)`, or the text after it "
        "quoted: `@(f(x))'…'`",
    )


def _bad_follow(state: ScanState, pos: int, name_end: int, name: str) -> None:
    """An error for `@name` followed by text that is not a quote or the end of the
    word: bare text, an attribute, a subscript, a call."""
    text = state.text
    end = _junk_end(text, name_end)
    rest = text[name_end:end]
    if rest[:1] in "[":
        state.error(
            pos,
            end,
            f"`@{name}{rest[:1]}…` is not supported yet",
            f"write the whole value in `@(…)`: `@({name}{rest})`",
        )
    elif rest[:1] == "." and rest[1:2].isalpha():
        state.error(
            pos,
            end,
            f"`@{name}.…` is not supported yet",
            f"`@({name}{rest})` for the attribute, `@({name}){rest}` for the text "
            f"after the value, or quote it: `'@{name}{rest}'`",
        )
    else:
        state.error(
            pos,
            end,
            f"text glued to `@{name}`",
            f"`@({name}){rest}` for the value and the text, or quote it: "
            f"`'@{name}{rest}'`",
        )


def _junk_end(text: str, pos: int) -> int:
    """The end of the run of the word that starts at ``pos``, brackets matched, up to
    a blank, an operator of the list, a quote or the closer of a form around it."""
    stack: list[str] = []
    i, n = pos, len(text)
    while i < n:
        char = text[i]
        if char in _OPENERS:
            stack.append(_OPENERS[char])
        elif char in _CLOSERS:
            if not stack or stack[-1] != char:
                break
            stack.pop()
        elif (not stack and char in _ENDS) or char == "\n":
            break
        i += 1
    return i
