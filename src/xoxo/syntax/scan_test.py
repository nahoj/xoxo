"""Scanning of `[[ … ]]` (decision 165): the words and operators of bash's conditional
expression.

The frame is ``CondFrame``, pushed by ``scan_u`` at a `[[` word of command position and
popped at the word `]]`. Inside:

- `&&`, `||`, `(`, `)`, `<`, `>`, and `!` where an operand may start, are operators
  (``Tok.TEST_OP``), even glued to a word (`a<b`), as bash reads them. Which words are
  `-f`, `==`, `-eq` is not the scanner's concern: they are words, and the lowering
  knows them.
- The other words are Unix words (quotes, `$`, `@(…)`, escapes) with no brace, glob or
  bracket matching: bash expands none in `[[`.
- The word after `=~` is a regular expression, read as bash reads it: the blanks
  inside its parentheses belong to it, `|` is text, and a `$` that starts no name is a
  literal (`^[0-9]+$`).
- A newline continues the line.
"""

from xoxo.syntax.scan_state import NAME, ScanState
from xoxo.syntax.scan_u import emit_u, ends_header, text_run, word_part
from xoxo.syntax.tokens import U_ESCAPABLE, CondFrame, Mode, Tok, UListFrame

_OPERATORS = ("&&", "||")
# What may follow the `]]` that closes: a blank, the end of the line, an operator.
_AFTER_CLOSER = ";&|)<>"
# What cannot be part of a word of the expression, or ends one.
_STRAY = "&|;"
# Operands may start after these tokens: where a `!` is an operator.
_UNARY_AFTER = frozenset({"&&", "||", "(", "!"})
# What starts a part that is not a run of text, inside a regular expression.
_REGEX_QUOTES = "'\"`"


def scan_test(state: ScanState, frame: CondFrame) -> None:
    """Read one token inside `[[ … ]]`."""
    if not (frame.regex and frame.regex_depth):  # blanks in a regex's parentheses stay
        state.skip_blanks()
    if state.pos >= state.n:
        return
    text, pos = state.text, state.pos
    char = text[pos]
    if frame.regex:
        _regex(state, frame, pos)
        return
    boundary = state.space_before(pos)
    if char == "\n":
        state.emit(Tok.CONT, pos, pos + 1, Mode.U)
    elif char == "#" and boundary:
        state.emit(Tok.COMMENT, pos, state.line_end(pos), Mode.U)
    elif text.startswith("]]", pos) and _closes(state, pos, boundary):
        _close(state, frame, pos)
    elif char in "()<>" or text.startswith(_OPERATORS, pos):
        _operator(state, frame, pos, 2 if text.startswith(_OPERATORS, pos) else 1)
    elif char in _STRAY:
        _stray(state, pos)
    elif char == "!" and state.space_after(pos + 1) and _operand_follows(state):
        _operator(state, frame, pos, 1)
    else:
        word_part(state, frame, pos, boundary, brackets=False)
        _is_regex_operator(state, frame)


def _operator(state: ScanState, frame: CondFrame, pos: int, width: int) -> None:
    emit_u(state, frame, Tok.TEST_OP, pos, pos + width, state.text[pos : pos + width])


def _stray(state: ScanState, pos: int) -> None:
    char = state.text[pos]
    state.error(
        pos,
        pos + 1,
        f"`{char}` inside `[[ … ]]`",
        "the expression ends at `]]`; quote the character to use it as text",
    )


def _operand_follows(state: ScanState) -> bool:
    """Whether the last token is one after which an operand starts: `[[`, `&&`, `||`,
    `(` or `!`."""
    for token in reversed(state.tokens):
        if token.kind in (Tok.COMMENT, Tok.CONT):
            continue
        return token.kind is Tok.TEST_OPEN or (
            token.kind is Tok.TEST_OP and token.value in _UNARY_AFTER
        )
    return False


def _closes(state: ScanState, pos: int, boundary: bool) -> bool:
    """Whether the `]]` at ``pos`` is the word that closes: a word of its own (after a
    blank or an operator), followed by a blank, the end of the line, an operator, or the
    colon of the header it ends."""
    if not boundary:
        last = state.tokens[-1]
        if last.kind is not Tok.TEST_OP or last.end != pos:
            return False
    end = pos + 2
    if state.space_after(end):
        return True
    following = state.text[end : end + 1]
    if following and following in _AFTER_CLOSER:
        return True
    parent = state.stack[-2]
    return (
        following == ":"
        and isinstance(parent, UListFrame)
        and parent.in_header
        and ends_header(state, end)
    )


def _close(state: ScanState, frame: CondFrame, pos: int) -> None:
    state.pop()
    state.emit(Tok.TEST_CLOSE, pos, pos + 2, Mode.U)
    parent = state.top
    assert isinstance(parent, UListFrame)  # a `[[` is opened by a U list
    parent.after = Tok.TEST_CLOSE


def _is_regex_operator(state: ScanState, frame: CondFrame) -> None:
    """The word just read is `=~` alone: the next word is a regular expression."""
    last = state.tokens[-1]
    if (
        last.kind is Tok.W_TEXT
        and last.space_before
        and state.text[last.start : last.end] == "=~"
        and state.space_after(last.end)
    ):
        frame.regex = True
        frame.regex_depth = 0
        frame.regex_parts = 0


# --- the right side of `=~` ----------------------------------------------------------


def _regex(state: ScanState, frame: CondFrame, pos: int) -> None:
    """One step of the regular expression after `=~`: a part of its word, or its end.
    It ends at a blank outside parentheses; `|` is text, and so is any character in
    parentheses, blanks and newlines included."""
    text = state.text
    char = text[pos]
    if frame.regex_parts == 0:
        if char == "\n":  # the expression goes on next line
            state.emit(Tok.CONT, pos, pos + 1, Mode.U)
            return
    elif frame.regex_depth == 0 and (char == "\n" or state.space_before(pos)):
        frame.regex = False  # the word ended; the next step reads what follows it
        return
    first = len(state.tokens)
    end = _regex_text_end(state, frame, pos)
    if end > pos:
        text_run(state, frame, pos, end, frame.regex_parts == 0)
    elif char in _STRAY + "<>)" and frame.regex_depth == 0:
        _stray(state, pos)
    else:
        word_part(state, frame, pos, frame.regex_parts == 0, brackets=False)
    if frame.regex_parts and len(state.tokens) > first:
        # a blank inside parentheses does not end the word
        state.tokens[first].space_before = False
    frame.regex_parts += 1


def _regex_text_end(state: ScanState, frame: CondFrame, pos: int) -> int:
    """The end of the run of plain regex text at ``pos``, keeping the depth of
    parentheses in ``frame``."""
    text, n = state.text, state.n
    depth = frame.regex_depth
    i = pos
    while i < n:
        char = text[i]
        if char == "(":
            depth += 1
        elif char == ")":
            if depth == 0:
                break
            depth -= 1
        elif char in " \t\n" or char in "<>&;":
            if depth == 0:
                break
        elif char in _REGEX_QUOTES or _starts_part(state, i):
            break
        i += 1
    frame.regex_depth = depth
    return i


def _starts_part(state: ScanState, pos: int) -> bool:
    """Whether ``pos`` starts a part that is not text: an escape, `@(` or a `$` form.
    Any other `$` is a regex's end anchor."""
    text = state.text
    char = text[pos]
    following = text[pos + 1 : pos + 2]
    if char == "\\":
        return following in ("", "\n") or following in U_ESCAPABLE
    if char == "@":
        return following == "("
    if char == "$":
        return following in ("(", "{", "?") or NAME.match(text, pos + 1) is not None
    return False
