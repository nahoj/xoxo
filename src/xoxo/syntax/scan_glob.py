"""Scanning of g-strings (decision 154): the content of `g"…"` and `g'…'`.

The content is one U word, read by the parts of ``scan_u`` in a ``GlobFrame`` of its
own. What differs from a word: it ends at its closing quote, on its line; a blank or one
of `;|&<>` unquoted is an error (an interim, the PO's question); a `)` is an error; a
quote of the other kind opens a quoted part that must close on the line. Nothing inside
reaches a frame below (``scan_state`` skips the frame when it looks for what a closer
ends): the `}` of `${ echo @(g"}") }` is an unmatched closer.
"""

import re

from xoxo.syntax.scan_ops import ends_command
from xoxo.syntax.scan_state import ScanState
from xoxo.syntax.scan_u import emit_u, word_part
from xoxo.syntax.tokens import (
    FrameKind,
    GlobFrame,
    QuoteFrame,
    Tok,
)

# The characters that end a word, and a blank: the interim error (decision 154).
_ENDS_WORD = re.compile(r"[ \t;|&<>]+")
# A double-quoted part on one line: the text up to its closing quote.
_DQ_ON_LINE = re.compile(r'"(?:[^"\\\n]|\\.)*"')
_BLANK_HINT = "quote or escape it: `g\"'a b'*\"`"


def scan_u_glob(state: ScanState, frame: GlobFrame) -> None:
    """Read one token inside a g-string."""
    text, pos = state.text, state.pos
    char = text[pos]
    if char == frame.closer:
        _close(state, frame, pos)
    elif char == "\n" or (char == "\\" and text.startswith("\n", pos + 1)):
        _unterminated(state, frame)
    elif char in " \t;|&<>":
        run = _ENDS_WORD.match(text, pos)
        assert run is not None
        message = (
            "a blank is not allowed in a g-string yet"
            if char in " \t"
            else f"`{char}` is not allowed in a g-string yet"
        )
        state.error(pos, run.end(), message, _BLANK_HINT)
    elif char == ")":
        state.error(pos, pos + 1, "`)` inside a g-string", "quote or escape it")
    elif char in "'\"":
        _quote(state, frame, pos, char)
    else:
        word_part(state, frame, pos, boundary=False)


def _opener_end(state: ScanState, frame: GlobFrame) -> int:
    """The end of the prefix and quote that opened the g-string."""
    return state.text.index(frame.closer, frame.start) + 1


def _unterminated(state: ScanState, frame: GlobFrame) -> None:
    """The line ends inside the g-string, or a quote in it does not close: an error from
    its opener to the end of the line, which the frame below reads from there."""
    ends_command(state, frame)
    end = state.line_end(state.pos)
    state.error(frame.start, end, "unterminated g-string")
    state.pop()


def _close(state: ScanState, frame: GlobFrame, pos: int) -> None:
    ends_command(state, frame)  # a `[` or `{` still open is an error
    state.pop()
    parent = state.top
    state.emit(Tok.GLOB_CLOSE, pos, pos + 1, state.mode_of(parent))
    state.touch(parent, Tok.PY_STR)  # P reads what follows as after a string


def _quote(state: ScanState, frame: GlobFrame, pos: int, char: str) -> None:
    """A quote that is not the closer: a quoted part, closed on the line. At the end of
    a prefix of the text (completion) it may still close."""
    text = state.text
    if char == "'":
        close = text.find("'", pos + 1, state.line_end(pos))
        found = close >= 0
        end = close + 1 if found else state.n
    else:
        match = _DQ_ON_LINE.match(text, pos)
        found = match is not None
        end = match.end() if match else state.n
    if not found and (state.eof_is_eol or state.line_end(pos) < state.n):
        _unterminated(state, frame)
        return
    if char == "'":
        emit_u(state, frame, Tok.W_SQ, pos, end)
        if not found:
            state.push(QuoteFrame(FrameKind.U_SQ, pos, closer="'"))
    else:
        emit_u(state, frame, Tok.DQ_OPEN, pos, pos + 1)
        state.push(QuoteFrame(FrameKind.U_DQ, pos, closer='"'))
    # the cursor of a `"` part stays after its opener: the quote's frame reads on


def finish_globs(state: ScanState) -> None:
    """At the end of a whole text, a g-string still open is an error at its opener
    (what its frames hold is then no concern)."""
    for frame in state.stack:
        if isinstance(frame, GlobFrame):
            frame.brackets.clear()
            state.error_at(
                frame.start, _opener_end(state, frame), "unterminated g-string"
            )
