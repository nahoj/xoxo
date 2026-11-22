"""Scanning of Unix text (ARCHITECTURE.md §7.5): words and their parts."""

import re

from xoxo.syntax.keywords import CLAUSE_KEYWORDS, CONTINUATION_WORDS
from xoxo.syntax.pylex import PREFIXES
from xoxo.syntax.scan_state import NAME, ScanState
from xoxo.syntax.tokens import (
    U_ESCAPABLE,
    FrameKind,
    Mode,
    PRegionFrame,
    QuoteFrame,
    Tok,
    UListFrame,
)

# Bare text: any run without a character that starts another kind of part.
_BARE = re.compile(
    r"(?:[^ \t\n'\"\\$@;|&<>()`]|@(?!\()|\\(?![ \t\n'\"\\$@;&|<>()*?\[\]{}~#!]|\Z))+"
)
_ENV_ASSIGN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
# `${NAME}` and `${NAME:-default}`, possibly cut short by the end of the text.
_BRACED = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)?(?:(:-)([^\s}]*)|(:))?(\})?")

# Text in double quotes: no quote, no backslash escape, no substitution.
_DQ_TEXT = {
    '"': re.compile(r'(?:[^"\\$@]|@(?!\()|\\(?![\\"$@\n])|\$(?![A-Za-z_{(?]|\Z))+'),
    '"""': re.compile(
        r'(?:[^"\\$@]|"(?!"")|@(?!\()|\\(?![\\"$@\n])|\$(?![A-Za-z_{(?]|\Z))+'
    ),
}


# The U lists that run to the end of their statement (not `$(…)`, `![…]`, a group).
_STATEMENT_LISTS = frozenset({Tok.STMT_U, Tok.OPEN_U, Tok.UPIPE})
_CLAUSE_WORDS = CLAUSE_KEYWORDS | {"except*"}


def word_boundary(state: ScanState, frame: UListFrame, pos: int) -> bool:
    """Whether a word starts at ``pos``; the word after `NAME=v` is a command."""
    boundary = state.space_before(pos)
    if frame.assigns and boundary and not frame.cmd_pos:
        frame.cmd_pos = True
    return boundary or frame.cmd_pos or frame.redir_pending


def emit_u(
    state: ScanState,
    frame: UListFrame,
    kind: Tok,
    start: int,
    end: int,
    value: str | None = None,
) -> None:
    """Emit a token of the list and remember it as the previous significant one."""
    state.emit(kind, start, end, Mode.U, value)
    frame.after = kind


def ends_header(state: ScanState, colon: int) -> bool:
    """Whether the `:` at ``colon`` is followed by whitespace or the line end."""
    return state.space_after(colon + 1)


def _begin_word(frame: UListFrame) -> None:
    """A word starts: a redirect target, the command name, or an argument."""
    if frame.redir_pending:
        frame.redir_pending = False  # the target is not the command
        return
    if frame.cmd_pos:
        frame.assigns = False
    frame.cmd_pos = False


# --- word parts --------------------------------------------------------------------


def word_part(state: ScanState, frame: UListFrame, pos: int, boundary: bool) -> None:
    """Read one part of a word: text, a quote, a `$` form, an escape, `@(`."""
    char = state.text[pos]
    if char == "'":
        _single_quoted(state, frame, pos)
    elif char == '"':
        _double_quote_open(state, frame, pos)
    elif char == "$":
        _dollar(state, frame, pos, boundary=boundary)
    elif char == "\\" and _escapes(state, pos):
        _escape(state, frame, pos)
    elif char == "(":
        _paren(state, frame, pos)
    elif char == "`":
        _begin_word(frame)
        state.not_implemented(pos, pos + 1, "backquotes")
    elif char == "@" and state.text.startswith("(", pos + 1):
        _begin_word(frame)
        emit_u(state, frame, Tok.PSUBST_OPEN, pos, pos + 2)
        state.push(PRegionFrame(pos, Tok.PSUBST_OPEN))
    elif char == "@" and boundary and state.text.startswith("$(", pos + 1):
        _begin_word(frame)
        state.error_at(
            pos,
            pos + 3,
            "`@$(…)` is xonsh's form",
            "write `@($(cmd).split())` (splitting is not in the language yet)",
        )
        state.pos = pos + 1  # the `$(…)` that follows is read as any capture
    elif char == "!" and boundary and state.text.startswith(("![", "!("), pos):
        _begin_word(frame)
        state.error(
            pos,
            pos + 2,
            "`![…]` and `!(…)` are not words",
            "a Result or a Job is not an argument; use `$(…)` for the output",
        )
    else:
        _bare(state, frame, pos, boundary)


def _bare(state: ScanState, frame: UListFrame, pos: int, boundary: bool) -> None:
    """A run of unquoted text, or the `NAME=` and `!` of a command position."""
    match = _BARE.match(state.text, pos)
    assert match is not None  # the other characters were dispatched before
    end = match.end()
    text = match.group()
    if frame.opener is Tok.RESULT_OPEN:  # a `]` that closes `![` ends the word
        end = pos + _square_run(frame, text)
        text = text[: end - pos]
    if frame.cmd_pos and boundary and not frame.redir_pending:
        if text == "{":
            _begin_word(frame)
            state.not_implemented(pos, end, "`{ …; }` grouping")
            return
        if assign := _ENV_ASSIGN.match(text):
            _env_assign(state, frame, pos, pos + assign.end(), assign.group()[:-1])
            return
        if text == "!" and state.space_after(end):
            emit_u(state, frame, Tok.BANG, pos, end)
            return
    if frame.in_header and text.endswith(":") and ends_header(state, end - 1):
        end -= 1  # the colon that ends the header is not part of the word
        text = text[:-1]
    if end > pos:
        if _python_word(state, frame, pos, end, boundary):
            return
        _text(state, frame, pos, end, boundary)


def _python_word(
    state: ScanState, frame: UListFrame, pos: int, end: int, boundary: bool
) -> bool:
    """An unquoted word of a command that runs to the end of its statement, on a line
    where Python code comes first (after a header colon, in a header, as an operand),
    whose literal start is one of ``CONTINUATION_WORDS`` (`and`, `else:`, `and$(…)`,
    not `android`, `-and`): an error (A§7.3, decision 105). Reports whether it was
    one. ``end`` is the end of the bare text: a quote or a `$` after it does not
    matter, and a header's colon is not part of it."""
    if (
        not boundary
        or not (state.line_colon or frame.after_python)
        or frame.opener not in _STATEMENT_LISTS
    ):
        return False
    word = state.text[pos:end].removesuffix(":")
    if word not in CONTINUATION_WORDS:
        return False
    _begin_word(frame)
    hint = "quote it, or write the command as `![…]`"
    if word in _CLAUSE_WORDS:
        hint += ", or put the clause on the next line"
    state.error(
        pos,
        end,
        f"`{word}` cannot be used unquoted in a `$ ` command that follows Python "
        "code on its line",
        hint,
    )
    return True


def _square_run(frame: UListFrame, text: str) -> int:
    """How much of ``text`` belongs to the word inside `![`: `[` and `]` are counted,
    and a `]` with none open closes the form (A§7.5, `![[ -f x ]]`)."""
    for index, char in enumerate(text):
        if char == "[":
            frame.square += 1
        elif char == "]":
            if frame.square == 0:
                return index
            frame.square -= 1
    return len(text)


def _text(
    state: ScanState, frame: UListFrame, pos: int, end: int, boundary: bool
) -> None:
    word = state.text[pos:end]
    if (
        boundary
        and state.text[end : end + 1] in ("'", '"')
        and word.lower() in PREFIXES
    ):
        _begin_word(frame)
        state.error(
            pos,
            end,
            f"`{word}` before a quote is not a string prefix in a word",
            'use `@(f"…")` for a Python string',
        )
        return
    _begin_word(frame)
    emit_u(state, frame, Tok.W_TEXT, pos, end)


def _env_assign(
    state: ScanState, frame: UListFrame, pos: int, end: int, name: str
) -> None:
    if not frame.assigns:
        frame.assign_start = pos
    frame.assigns = True
    frame.cmd_pos = False
    emit_u(state, frame, Tok.ENV_ASSIGN, pos, end, name)


def _escapes(state: ScanState, pos: int) -> bool:
    """Whether the backslash at ``pos`` is an escape, a continuation or the end."""
    nxt = state.text[pos + 1 : pos + 2]
    return nxt in ("", "\n") or nxt in U_ESCAPABLE


def _escape(state: ScanState, frame: UListFrame, pos: int) -> None:
    """`\\c` for a U-special `c`, or a line continuation."""
    nxt = state.text[pos + 1 : pos + 2]
    if nxt in ("", "\n"):  # a lone backslash may end the text
        state.emit(Tok.CONT, pos, pos + 1 + len(nxt), Mode.U, "\\")
    else:
        _begin_word(frame)
        emit_u(state, frame, Tok.W_ESC, pos, pos + 2, nxt)


def _paren(state: ScanState, frame: UListFrame, pos: int) -> None:
    if frame.cmd_pos and not frame.redir_pending:
        emit_u(state, frame, Tok.GROUP_OPEN, pos, pos + 1)
        frame.cmd_pos = False
        state.push(UListFrame(pos, Tok.GROUP_OPEN))
    else:
        state.error(
            pos,
            pos + 1,
            "`(` inside a word",
            "quote it, or use `$(…)` or `@(…)`",
        )


# --- quotes ------------------------------------------------------------------------


def _single_quoted(state: ScanState, frame: UListFrame, pos: int) -> None:
    """`'…'` and `'''…'''`: a whole literal; an unclosed one leaves a frame."""
    quote = "'''" if state.text.startswith("'''", pos) else "'"
    kind = Tok.W_TSQ if len(quote) == 3 else Tok.W_SQ
    close = state.text.find(quote, pos + len(quote))
    _begin_word(frame)
    if close < 0:
        emit_u(state, frame, kind, pos, state.n)
        state.push(QuoteFrame(FrameKind.U_SQ, pos, closer=quote))
    else:
        emit_u(state, frame, kind, pos, close + len(quote))


def _double_quote_open(state: ScanState, frame: UListFrame, pos: int) -> None:
    quote = '"""' if state.text.startswith('"""', pos) else '"'
    _begin_word(frame)
    emit_u(state, frame, Tok.DQ_OPEN, pos, pos + len(quote))
    state.push(QuoteFrame(FrameKind.U_DQ, pos, closer=quote))


def scan_u_dq(state: ScanState, frame: QuoteFrame) -> None:
    """Read one token inside `"…"` or `\"\"\"…\"\"\"`."""
    text, pos = state.text, state.pos
    char = text[pos]
    if text.startswith(frame.closer, pos):
        state.pop()
        state.emit(Tok.DQ_CLOSE, pos, pos + len(frame.closer), Mode.U)
        parent = state.top
        assert isinstance(parent, UListFrame)  # a quote is opened by a U list
        parent.after = Tok.DQ_CLOSE
    elif char == "\\" and text[pos + 1 : pos + 2] in ("\\", '"', "$", "@", "\n"):
        state.emit(Tok.DQ_ESC, pos, pos + 2, Mode.U, text[pos + 1])
    elif char == "$":
        _dollar(state, None, pos)
    elif char == "@" and text.startswith("(", pos + 1):
        state.emit(Tok.PSUBST_OPEN, pos, pos + 2, Mode.U)
        state.push(PRegionFrame(pos, Tok.PSUBST_OPEN))
    else:
        match = _DQ_TEXT[frame.closer].match(text, pos)
        end = match.end() if match else pos + 1  # a lone `$` or backslash
        state.emit(Tok.DQ_TEXT, pos, end, Mode.U)


# --- `$` ---------------------------------------------------------------------------


def _dollar(
    state: ScanState, frame: UListFrame | None, pos: int, *, boundary: bool = False
) -> None:
    """A `$` form: `$NAME`, `${NAME}`, `${NAME:-x}`, `$?` or `$(`; else an error.

    ``frame`` is None inside quotes: the form belongs to the quote, not to a list.
    ``boundary``: the form starts a word.
    """
    text = state.text
    nxt = text[pos + 1 : pos + 2]
    command_word = frame is not None and frame.cmd_pos and not frame.redir_pending
    if frame is not None:
        _begin_word(frame)
    if nxt == "(":
        _emit_form(state, frame, Tok.SUBST_OPEN, pos, pos + 2)
        state.push(UListFrame(pos, Tok.SUBST_OPEN))
        if text.startswith("(", pos + 2):  # the structure stays balanced: no cascade
            state.error_at(
                pos,
                pos + 3,
                "`$((…))` is bash's arithmetic",
                "arithmetic is Python's: `@(n + 1)`; a group in `$(` needs a "
                "space: `$( (…) )`",
            )
    elif nxt == "?":
        _emit_form(state, frame, Tok.STATUS, pos, pos + 2)
    elif nxt == "{":
        _braced(state, frame, pos)
    elif nxt == "[" and boundary:
        state.error(
            pos,
            pos + 2,
            "`$[…]` is xonsh's form",
            "write the command alone, or `$ cmd` where a value is expected",
        )
    elif (name := NAME.match(text, pos + 1)) and (
        command_word and boundary and text.startswith("=", name.end())
    ):
        state.error(
            pos,
            name.end() + 1,
            "`$NAME=value` before a command is xonsh's form",
            f"write `{name.group()}=value cmd`, without the `$`",
        )
    elif name := NAME.match(text, pos + 1):
        _emit_form(state, frame, Tok.VAR, pos, name.end(), name.group())
    elif not nxt and not state.eof_is_eol:  # `$` is the start of a name being typed
        _emit_form(state, frame, Tok.VAR, pos, pos + 1, "")
    elif frame is None:
        state.emit(Tok.DQ_TEXT, pos, pos + 1, Mode.U)  # a lone `$` is literal
    else:
        state.error(
            pos, pos + 1, "`$` must be followed by a name, `{`, `(` or `?`",
            "write `\\$` or quote it",
        )  # fmt: skip


def _emit_form(
    state: ScanState,
    frame: UListFrame | None,
    kind: Tok,
    start: int,
    end: int,
    value: str | None = None,
) -> None:
    """Emit a `$` form; inside quotes (no list frame) there is no `after` to set."""
    if frame is None:
        state.emit(kind, start, end, Mode.U, value)
    else:
        emit_u(state, frame, kind, start, end, value)


def _braced(state: ScanState, frame: UListFrame | None, pos: int) -> None:
    """`${NAME}` or `${NAME:-default}`; cut short only when the text may go on."""
    match = _BRACED.match(state.text, pos)
    assert match is not None
    name, dash, _default, colon, closing = match.groups()
    end = match.end()
    if closing:
        well_formed = name is not None and not colon
    else:
        well_formed = end == state.n and not state.eof_is_eol  # still being typed
    if well_formed:
        kind = Tok.VAR_DEFAULT if dash or colon else Tok.VAR_BRACED
        _emit_form(state, frame, kind, pos, end, name or "")
    else:
        state.error(
            pos,
            max(end, pos + 2),
            "malformed `${…}`",
            "write `${NAME}` or `${NAME:-default}`; the default has no space",
        )
