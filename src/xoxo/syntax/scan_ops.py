"""Scanning of Unix operators, redirections and line ends.

The ``U_LIST`` frame handler: it reads operators itself and leaves the parts of words
to ``scan_u``.
"""

import re

from xoxo.syntax.scan_state import AFTER_AMPERSAND, VALUE_PIPES, ScanState
from xoxo.syntax.scan_u import (
    emit_u,
    ends_header,
    process_substitution,
    word_boundary,
    word_part,
)
from xoxo.syntax.tokens import (
    BRACE_OPENERS,
    SQUARE_OPENERS,
    FrameKind,
    Mode,
    PRegionFrame,
    Tok,
    UListFrame,
)

# Redirections that start with a digit: only at the start of a word.
_FD_REDIRECT = re.compile(r"2>&1|1>&2|2>>|2>")
# The flag word after a `|`: `-` and letters, then a word end (decision 158).
_FLAGS_AFTER_BAR = re.compile(r"\|[ \t]*-([A-Za-z]+)(?=[\s;|&<>)\]}]|$)")
_ANY_REDIRECT = ("&>>", "&>", "<<<", "<", ">&2", ">>", ">")

# Previous tokens after which a newline continues the list (language reference, Lines).
_CONTINUES_LINE = frozenset({Tok.PIPE, Tok.PIPE_AMP, Tok.AND_AND, Tok.OR_OR, Tok.UPIPE})
_ENV_ONLY_HINT = "use `$NAME = …` to set an environment variable"
# xonsh's named redirections: `e> f`, `o>>f`, `err>out`, `a>&o`.
_STREAM_NAMES = {
    "e": "err", "err": "err", "o": "out", "out": "out", "a": "all", "all": "all",
}  # fmt: skip
_NAMED_TARGET = re.compile(r"(e|err|o|out|a|all)(?![^\s;|&<>)])")
# Bash's spelling of `NAME>` and `NAME>>`, and of a stream merged into another.
_BASH_SINGLE = {"err": "2>", "out": ">", "all": "&>"}
_BASH_MERGE = {("err", "out"): "2>&1", ("out", "err"): "1>&2"}


def scan_u_list(state: ScanState, frame: UListFrame) -> None:
    """Read one token of Unix text: an operator or a part of a word."""
    state.skip_blanks()
    if state.pos >= state.n:
        return
    text, pos = state.text, state.pos
    char = text[pos]
    boundary = word_boundary(state, frame, pos)
    if char == "\n":
        _newline(state, frame, pos)
    elif char == ";":
        ends_command(state, frame)
        _semicolon(state, frame, pos)
    elif char == "#" and boundary:
        state.emit(Tok.COMMENT, pos, state.line_end(pos), Mode.U)
    elif char == "|":
        _bar(state, frame, pos)
    elif char == "&":
        _ampersand(state, frame, pos)
    elif char in "<>":
        _angle(state, frame, pos)
    elif char == ")":
        ends_command(state, frame)
        _close(state, frame, pos)
    elif char in "]}" and state.closes_form(frame, char):
        ends_command(state, frame)
        state.pop()
        if frame.delimited:
            state.emit(Tok.CLOSE, pos, pos + 1, state.mode_of(state.top))
        # else the closer ends a pipeline inside the form; the frame below reads it
    elif char == ":" and frame.in_header and ends_header(state, pos):
        ends_command(state, frame)
        state.pop()  # the colon ends the header: the Python frame below reads it
    elif char in "12" and boundary and (fd_redirect := _FD_REDIRECT.match(text, pos)):
        _redirect_op(state, frame, pos, fd_redirect.group())
    elif char == "@" and _open_p(state, frame, pos):
        return
    else:
        word_part(state, frame, pos, boundary)


def finish_u(state: ScanState) -> None:
    """At the end of a complete text, the open statements end."""
    for frame in reversed(state.stack):
        if (
            isinstance(frame, UListFrame)
            and not frame.delimited
            and frame.kind is not FrameKind.U_GLOB  # `scan_glob.finish_globs`
        ):
            ends_command(state, frame, at_end=True)


# --- ends of commands and lists ----------------------------------------------------


def ends_command(state: ScanState, frame: UListFrame, *, at_end: bool = False) -> None:
    """A command ends: a pending redirection has no target; `NAME=v` alone is bad; a
    `[` or `{` still open is an error at its opener. At the end of the text the open
    brackets stay: the input may go on (the parser reports them)."""
    if frame.brackets and not at_end:
        for char, start, command_word in frame.brackets:
            hint = (
                "a group is `{ cmd; … }`, with a space after the `{`"
                if command_word
                else f"close it, or quote or escape it: `\\{char}`"
            )
            state.error_at(start, start + 1, f"unclosed `{char}`", hint)
        frame.brackets.clear()
    if frame.redir_pending:
        frame.redir_pending = False
        _untargeted_redirect(state)
    if frame.assigns:
        frame.assigns = False
        state.error_at(
            frame.assign_start,
            state.tokens[-1].end,
            "`NAME=value` alone does nothing",
            _ENV_ONLY_HINT,
        )


def _untargeted_redirect(state: ScanState) -> None:
    """The redirection just read got no target: an error, overlapping it."""
    tokens = state.tokens
    index = len(tokens) - 1
    while tokens[index].kind in (Tok.COMMENT, Tok.CONT):
        index -= 1
    token = tokens[index]
    if token.kind is Tok.REDIR:
        state.error_at(token.start, token.end, f"`{token.value}` needs a target")


def _newline(state: ScanState, frame: UListFrame, pos: int) -> None:
    if frame.after in _CONTINUES_LINE or frame.brackets:  # brackets: 2026-11-22
        state.emit(Tok.CONT, pos, pos + 1, Mode.U)
    elif not frame.delimited:
        ends_command(state, frame)
        state.pop()  # ends the statement; the frame below consumes it
    elif frame.cmd_pos:
        state.emit(Tok.CONT, pos, pos + 1, Mode.U)  # nothing to separate
    else:
        ends_command(state, frame)
        state.emit(Tok.SEMI, pos, pos + 1, Mode.U)  # a newline is a `;` here (G1)
        frame.cmd_pos = True
        frame.after = Tok.SEMI


def _semicolon(state: ScanState, frame: UListFrame, pos: int) -> None:
    if frame.delimited:
        emit_u(state, frame, Tok.SEMI, pos, pos + 1)
        frame.cmd_pos = True
    else:
        state.pop()


def _close(state: ScanState, frame: UListFrame, pos: int) -> None:
    """A `)`: it closes `$(`, `!(` and a group; `![` has its own closer, `]`, and
    `{ L }` and `${ L }` theirs, `}`."""
    if frame.paren_closed:
        _group_ends(state, frame, pos)
        state.pop()
        state.emit(Tok.CLOSE, pos, pos + 1, state.mode_of(state.top))
        return
    owner = frame.opener if frame.delimited else state.form_below()
    if owner in SQUARE_OPENERS:  # `f(![a )])`: not the `)` of `f(`
        form = "![…]" if owner is Tok.RESULT_OPEN else "$[…]"
        state.error(pos, pos + 1, "unexpected `)`", f"`{form}` ends at `]`")
    elif owner in BRACE_OPENERS:  # not the `$(` around: `$( { a ) }`
        state.error(pos, pos + 1, "unexpected `)`", "`{ … }` and `${ … }` end at `}`")
    elif state.paren_closes_below():
        state.pop()  # the `)` belongs to a form below
    else:
        state.error(pos, pos + 1, "unexpected `)`")


def _group_ends(state: ScanState, frame: UListFrame, pos: int) -> None:
    """The `)` at ``pos`` ends ``frame``. A group whose first command is a group that
    ended right before this `)` is `((…))`, which bash reads as arithmetic when it
    starts a command: an error (decision 166); any other `((` is nested groups."""
    if frame.opener is not Tok.GROUP_OPEN:
        return
    if frame.inner_end == pos:
        state.error_at(
            frame.start,
            pos + 1,
            "`((…))` is bash's arithmetic",
            "write arithmetic as `@(n + 1)`; a group in a group needs a "
            "space: `( (…) )`",
        )
    parent = state.stack[-2]
    if (
        isinstance(parent, UListFrame)
        and parent.opener is Tok.GROUP_OPEN
        and frame.start == parent.start + 1
    ):
        parent.inner_end = pos + 1


# --- operators ---------------------------------------------------------------------


def _bar(state: ScanState, frame: UListFrame, pos: int) -> None:
    """`|`, `|&`, `||`, `|>`, `|$ ` (the last only before whitespace) and the capture
    flags `|-e`."""
    two = state.text[pos : pos + 2]
    if two == "||":
        _list_operator(state, frame, pos, Tok.OR_OR, 2)
    elif two == "|>":
        _value_pipe(state, frame, pos, "|>")
    elif two == "|$" and state.space_after(pos + 2):
        _value_pipe(state, frame, pos, "|$ ")
    elif two == "|&":
        _pipe(state, frame, pos, Tok.PIPE_AMP, 2)
    elif (flags := _FLAGS_AFTER_BAR.match(state.text, pos)) is not None:
        _flags_word(state, frame, pos, flags)
    else:
        _pipe(state, frame, pos, Tok.PIPE, 1)


def _flags_word(
    state: ScanState, frame: UListFrame, pos: int, flags: re.Match[str]
) -> None:
    """`|-oe`: one token from the `|` to the last letter, for any list: the parser says
    where it may stand. After `|$ ` the pipeline ends first, so the token comes in the
    list of the form around it (unless a Python region is around)."""
    ends_command(state, frame)
    if frame.pipeline_only and isinstance(state.stack[-2], UListFrame):
        state.pop()  # the frame below reads the `|`
        return
    emit_u(state, frame, Tok.CAPTURE_FLAGS, pos, flags.end(), flags.group(1))
    frame.cmd_pos = True


def _pipe(state: ScanState, frame: UListFrame, pos: int, kind: Tok, width: int) -> None:
    ends_command(state, frame)
    emit_u(state, frame, kind, pos, pos + width)
    frame.cmd_pos = True


def _list_operator(
    state: ScanState, frame: UListFrame, pos: int, kind: Tok, width: int
) -> None:
    """`&&` and `||`: they end a pipeline that was only a right-hand side."""
    ends_command(state, frame)
    if frame.pipeline_only:
        state.pop()
        return
    emit_u(state, frame, kind, pos, pos + width)
    frame.cmd_pos = True


def _value_pipe(state: ScanState, frame: UListFrame, pos: int, operator: str) -> None:
    """`|>`, `<|` (a Python stage follows) and `|$ ` (a pipeline follows)."""
    ends_command(state, frame)
    if frame.pipeline_only:
        state.pop()  # value pipes are left associative: the pipeline ends here
        return
    if operator == "|$ ":
        emit_u(state, frame, Tok.UPIPE, pos, pos + 2)
        state.push(
            UListFrame(
                pos,
                Tok.UPIPE,
                after=Tok.UPIPE,
                in_header=frame.in_header,
                after_python=frame.after_python,
            )
        )
    else:
        kind = VALUE_PIPES[operator]
        emit_u(state, frame, kind, pos, pos + 2)
        state.push(PRegionFrame(pos, kind, after=kind, in_header=frame.in_header))


def _ampersand(state: ScanState, frame: UListFrame, pos: int) -> None:
    text = state.text
    if text.startswith("&&", pos):
        _list_operator(state, frame, pos, Tok.AND_AND, 2)
    elif text.startswith(("&>>", "&>"), pos):
        _angle(state, frame, pos)
    else:
        rest = state.after_ampersand(pos)
        ends = (
            (*AFTER_AMPERSAND, "]")
            if frame.opener in SQUARE_OPENERS
            else (*AFTER_AMPERSAND, "}")
            if frame.opener in BRACE_OPENERS
            else AFTER_AMPERSAND
        )
        # Text after `&` ends the statement as at `;`, except in a form (decision 33).
        inside_form = frame.delimited or state.form_below() is not None
        text_follows = bool(rest) and not rest.startswith(ends)
        if frame.redir_pending and text_follows:
            # `make 2> &1`: the operator's own message, with the hint
            frame.redir_pending = False
            token = state.tokens[-1]
            state.error_at(
                token.start,
                token.end,
                f"`{token.value}` needs a target",
                "`2>&1` is written without spaces",
            )
        bad = inside_form and text_follows
        ends_command(state, frame)
        if bad:
            state.error(pos, pos + 1, "`&` must end the command", "`&&` joins commands")
        elif frame.delimited:
            emit_u(state, frame, Tok.AMP, pos, pos + 1)
        else:
            state.pop()  # ends the statement; the frame below reads the `&`


# --- redirections ------------------------------------------------------------------


def _angle(state: ScanState, frame: UListFrame, pos: int) -> None:
    text = state.text
    if text.startswith("<|", pos):
        _value_pipe(state, frame, pos, "<|")
    elif text.startswith("<<(", pos):
        state.error_at(
            pos, pos + 3, "`<<(` is not a form", "write `< <(…)`, with a space"
        )
        state.pos = pos + 1  # the `<(` that follows is read as any substitution
    elif text.startswith("<(", pos):
        process_substitution(state, frame, pos)
    elif text.startswith(">(", pos):
        state.not_implemented(pos, pos + 2, "process substitution `>(…)`")
    elif text[pos] == ">" and _named_redirect(state, frame, pos):
        return
    else:
        for op in _ANY_REDIRECT:
            if text.startswith(op, pos):
                _redirect_op(state, frame, pos, op)
                return


def _named_redirect(state: ScanState, frame: UListFrame, pos: int) -> bool:
    """`e>`, `out>>`, `e>o`, `err>&out`: the word before the `>` is exactly a stream
    name. One ERROR over the word and what the bash spelling needs of
    what follows; the hint says the bash form."""
    last = state.tokens[-1] if state.tokens else None
    if last is None or last.kind is not Tok.W_TEXT or last.end != pos:
        return False
    if not last.space_before or frame.redir_pending:
        return False
    first = _STREAM_NAMES.get(state.text[last.start : last.end])
    if first is None:
        return False
    append = state.text.startswith(">>", pos)
    amp = state.text.startswith(">&", pos)
    end = pos + (2 if append or amp else 1)
    target = _NAMED_TARGET.match(state.text, end) if not append else None
    second = _STREAM_NAMES[target.group()] if target else None
    if amp and second is None:
        return False  # `e>&2`: a dup of a descriptor, not a stream name
    if second is not None and (first, second) in _BASH_MERGE:
        assert target is not None
        hint = f"write `{_BASH_MERGE[first, second]}`"
        end = target.end()
    else:
        hint = f"write `{_BASH_SINGLE[first]}{'>' if append else ''}`"
        if append and first == "out":
            hint = "write `>>`"
    written = state.text[last.start : end]
    state.error_at(last.start, end, f"`{written}` is xonsh's form", hint)
    state.pos = end
    return True


def _redirect_op(state: ScanState, frame: UListFrame, pos: int, op: str) -> None:
    if frame.redir_pending:  # a redirection right after one that has no target
        _untargeted_redirect(state)
        frame.redir_pending = False
    emit_u(state, frame, Tok.REDIR, pos, pos + len(op), op)
    if not op.endswith(("&1", "&2")):  # `2>&1`, `1>&2`, `>&2` have no target
        frame.redir_pending = True


def _open_p(state: ScanState, frame: UListFrame, pos: int) -> bool:
    """`@ ` after `&&` or `||`: a Python operand."""
    if frame.after in (Tok.AND_AND, Tok.OR_OR) and state.space_after(pos + 1):
        emit_u(state, frame, Tok.OPEN_P, pos, pos + 1)
        state.push(
            PRegionFrame(pos, Tok.OPEN_P, after=Tok.OPEN_P, in_header=frame.in_header)
        )
        return True
    return False
