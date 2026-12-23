"""Scanning of Unix text: words and their parts."""

import re

from xoxo.syntax import scan_atname
from xoxo.syntax.keywords import CLAUSE_KEYWORDS, CONTINUATION_WORDS
from xoxo.syntax.nodes import POSIX_CLASS
from xoxo.syntax.pylex import (
    GLOB_FIELD_PREFIXES,
    GLOB_PREFIXES,
    PATH_PREFIXES,
    PREFIXES,
)
from xoxo.syntax.scan_state import NAME, ScanState
from xoxo.syntax.tokens import (
    PAREN_OPENERS,
    CondFrame,
    FrameKind,
    GlobFrame,
    Mode,
    PRegionFrame,
    QuoteFrame,
    Tok,
    UListFrame,
    u_escapes,
)

# Bare text: any run without a character that starts another kind of part.
_BARE = re.compile(
    r"(?:[^ \t\n'\"\\$@;|&<>()`]|@(?!\()|\\(?=[A-Za-z0-9]|[^\x00-\x7f]))+"
)
# The same without brackets: most bare text, which has nothing to match (2026-11-22).
_PLAIN = re.compile(
    r"(?:[^ \t\n'\"\\$@;|&<>()`[\]{}]|@(?!\()"
    r"|\\(?=[A-Za-z0-9]|[^\x00-\x7f]))*"
)
_ENV_ASSIGN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
# A glob class as bash and wcmatch read it: `!` or `^` after the `[`,
# `]` right after it a member, `[:alpha:]` and the other POSIX classes members: its
# content is no bracket, and may hold `(`, `)`, `{`, `}`, `[` (2026-11-22). No blank,
# quote, escape, substitution, operator of a word or `/`.
_GLOB_CLASS = re.compile(
    rf"\[[!^]?+\]?+(?:{POSIX_CLASS}|[^\s'\"\\;|&<>$`\]/@]|@(?!\())*+\]"
)
# What ends a word without being blank: its list's operators and the `)` of a form.
_WORD_ENDERS = frozenset(";|&<>)")
_BRACKET_CHARS = frozenset("[]{}")
_OPENER_OF = {"]": "[", "}": "{"}
_CLOSER_OF = {"[": "]", "{": "}"}
# `${NAME}` and `${NAME:-default}`, possibly cut short by the end of the text.
_BRACED = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)?(?:(:-)([^\s}]*)|(:))?(\})?")

# Text in double quotes: no quote, no backslash escape, no substitution.
_DQ_TEXT = {
    '"': re.compile(r'(?:[^"\\$@]|@(?!\()|\\(?![\\"$@\n])|\$(?![A-Za-z_{(?]|\Z))+'),
    '"""': re.compile(
        r'(?:[^"\\$@]|"(?!"")|@(?!\()|\\(?![\\"$@\n])|\$(?![A-Za-z_{(?]|\Z))+'
    ),
}


# The U lists that run to the end of their statement (not `$(…)`, `![…]`, a subshell).
_STATEMENT_LISTS = frozenset({Tok.STMT_U, Tok.OPEN_U, Tok.UPIPE})
_CLAUSE_WORDS = CLAUSE_KEYWORDS | {"except*"}

# Start, end, message and hint of an error, for ``ScanState.error_at``.
type _Error = tuple[int, int, str, str]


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


def end_assigns(state: ScanState, frame: UListFrame, *, effectless: bool) -> None:
    """A command made of `NAME=value` items only ends. It assigns them (decision 209),
    which has no effect in a pipeline, after `!`, with `&` or a redirection, or in
    `!(…)`; and `x==3` is a comparison typed without blanks."""
    frame.assigns = False
    if effectless or frame.effectless or frame.opener in (Tok.JOB_OPEN, Tok.UPIPE):
        state.error_at(
            frame.assign_start,
            _code_end(state),
            "`NAME=value` alone has no effect here",
        )
    elif frame.comparison >= 0:
        _comparison_error(state, frame.comparison)


def _code_end(state: ScanState) -> int:
    """The end of the last token that is not a comment nor a line continuation."""
    tokens = state.tokens
    index = len(tokens) - 1
    while tokens[index].kind in (Tok.COMMENT, Tok.CONT):
        index -= 1
    return tokens[index].end


def _comparison_error(state: ScanState, start: int) -> None:
    """The error of the word `NAME==…` at ``start``, a command of its own."""
    tokens = state.tokens
    index = len(tokens) - 1
    while tokens[index].start != start or tokens[index].kind is not Tok.ENV_ASSIGN:
        index -= 1
    end, depth = tokens[index].end, 0
    for token in tokens[index + 1 :]:
        if not depth and token.space_before:
            break
        depth += (token.kind in PAREN_OPENERS) - (token.kind is Tok.CLOSE)
        end = token.end
    name, _, value = state.text[start:end].partition("==")
    state.error_at(
        start,
        end,
        f"`{name}=={value}` is no comparison here",
        f"`@ {name} == {value}`",
    )


def word_part(
    state: ScanState,
    frame: UListFrame,
    pos: int,
    boundary: bool,
    *,
    brackets: bool = True,
) -> None:
    """Read one part of a word: text, a quote, a `$` form, an escape, `@(`. With
    ``brackets`` off, the `[`, `]`, `{` and `}` of its text are not matched, as in
    `[[ … ]]`."""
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
    elif char == "=" and boundary and state.text.startswith("=(", pos):
        _zsh_temp_file(state, frame, pos)
    elif char == "`":
        _begin_word(frame)
        state.not_implemented(pos, pos + 1, "backquotes")
    elif char == "@" and state.text.startswith("(", pos + 1):
        _begin_word(frame)
        emit_u(state, frame, Tok.PSUBST_OPEN, pos, pos + 2)
        state.push(PRegionFrame(pos, Tok.PSUBST_OPEN))
    elif char == "@" and scan_atname.starts_at(state, frame, pos, boundary):
        _begin_word(frame)
        scan_atname.start(state, frame, pos)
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
    elif brackets:
        _bare(state, frame, pos, boundary)
    else:
        bare_run(state, frame, pos, boundary)


def _bare(state: ScanState, frame: UListFrame, pos: int, boundary: bool) -> None:
    """A run of unquoted text, or the `NAME=` and `!` of a command position."""
    source = state.text
    plain = _PLAIN.match(source, pos)
    assert plain is not None  # it may be empty
    end = plain.end()
    command_word = frame.cmd_pos and boundary and not frame.redir_pending
    if source[end : end + 1] in _BRACKET_CHARS:  # the rare text that holds a bracket
        match = _BARE.match(source, pos)
        assert match is not None  # the other characters were dispatched before
        end = match.end()
        text = match.group()
        if command_word and text == "{" and state.space_after(end):
            _brace_group(state, frame, pos)
            return
        if command_word and text == "[[" and state.space_after(end):
            _cond_open(state, frame, pos)
            return
        end, ambiguous = _brackets(state, frame, pos, end, command_word)
        if end == pos:  # a `]` or `}` that closes nothing open
            _begin_word(frame)
            _bad_closer(state, frame, pos)
            return
        _bare_text(state, frame, pos, end, command_word, boundary)
        for error in ambiguous:  # after the token of their text, which starts first
            state.error_at(*error)
        return
    _bare_text(state, frame, pos, end, command_word, boundary)


def _bare_text(
    state: ScanState,
    frame: UListFrame,
    pos: int,
    end: int,
    command_word: bool,
    boundary: bool,
) -> None:
    """The tokens of the unquoted text from ``pos`` to ``end``."""
    text = state.text[pos:end]
    if frame.exporting and boundary and (assign := _ENV_ASSIGN.match(text)):
        _begin_word(frame)  # `export A=1 B=2`: each word may be a `NAME=word`
        emit_u(state, frame, Tok.ENV_ASSIGN, pos, pos + assign.end(), assign[0][:-1])
        return
    if command_word:
        if assign := _ENV_ASSIGN.match(text):
            _env_assign(state, frame, pos, pos + assign.end(), assign.group()[:-1])
            return
        if text == "!" and state.space_after(end):
            emit_u(state, frame, Tok.BANG, pos, end)
            frame.effectless = True
            return
    if frame.in_header and text.endswith(":") and ends_header(state, end - 1):
        end -= 1  # the colon that ends the header is not part of the word
        text = text[:-1]
    if end > pos:
        if _python_word(state, frame, pos, end, boundary):
            return
        text_run(state, frame, pos, end, boundary)


def _python_word(
    state: ScanState, frame: UListFrame, pos: int, end: int, boundary: bool
) -> bool:
    """An unquoted word of a command that runs to the end of its statement, on a line
    where Python code comes first (after a header colon, in a header, as an operand),
    whose literal start is one of ``CONTINUATION_WORDS`` (`and`, `else:`, `and$(…)`,
    not `android`, `-and`): an error. Reports whether it was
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


def _brackets(
    state: ScanState, frame: UListFrame, pos: int, end: int, command_word: bool
) -> tuple[int, list[_Error]]:
    """The end of the bare text that starts at ``pos`` (``end`` as `_BARE` read it),
    with its `[`, `]`, `{` and `}` matched on ``frame.brackets`` (2026-11-22). A glob
    class (`[ch]`, `[]a]`, `[(]`) is read whole and its content is no bracket; the
    text may then go on after it. The text stops before a closer that matches nothing
    open: one that ends the form, or an error (``_bad_closer``). Also the errors of its
    glob classes, for ``error_at``."""
    text = state.text
    errors: list[_Error] = []
    i = pos
    while i < end:
        char = text[i]
        if char == "[" and (glob_class := _GLOB_CLASS.match(text, i)):
            if error := _ambiguous_class(state, frame, i, glob_class.end()):
                errors.append(error)
            i = glob_class.end()
            if (more := _BARE.match(text, i)) is not None:
                end = max(end, more.end())
            end = max(end, i)
            continue
        if char in "[{":
            frame.brackets.append((char, i, command_word and i == pos and char == "{"))
        elif char in "]}":
            if not frame.brackets or frame.brackets[-1][0] != _OPENER_OF[char]:
                return i, errors
            frame.brackets.pop()
        i += 1
    return end, errors


def _ambiguous_class(
    state: ScanState, frame: UListFrame, start: int, end: int
) -> _Error | None:
    """The error of a glob class whose first member is `]` (`[]a]`, `[!]a]`) where a
    `]` could also close something (`![…]`, a `[` open): which one the user meant is
    not known."""
    text = state.text
    first = start + 2 if text.startswith(("[!", "[^"), start) else start + 1
    if text[first] != "]":
        return None
    open_square = any(char == "[" for char, _, _ in frame.brackets)
    if not open_square and not state.closes_form(frame, "]"):
        return None
    opener = "$[" if state.form_of(frame) is Tok.UNCAPTURED_OPEN else "!["
    hint = (
        f"write the command in a group: `{opener}{{ ls []a] }}]`"
        if not open_square
        else "a `]` there could also close the `[` before it"
    )
    message = "a glob class that starts with `]` is ambiguous here"
    return start, end, message, hint


def _bad_closer(state: ScanState, frame: UListFrame, pos: int) -> None:
    """A `]` or `}` that closes no bracket of the command and no form."""
    char = state.text[pos]
    if frame.brackets:
        opener = frame.brackets[-1][0]
        hint = f"expected `{_CLOSER_OF[opener]}` for the `{opener}` before it"
        state.error(pos, pos + 1, f"unexpected `{char}`", hint)
        frame.brackets.clear()  # what is open is no longer known: no second error
    else:
        hint = f"quote it or escape it: `\\{char}`"
        state.error(pos, pos + 1, f"unmatched `{char}`", hint)


def _prefix_hint(starts_line: bool, path: bool, glob: bool, word: str) -> str:
    """The hint for a string prefix glued to a quote in a word: both readings, the
    Python string and the text ``word`` followed by a quoted string."""
    if glob:
        first = (
            "start the line with `@ ` for a glob"
            if starts_line
            else "a word is a glob already: write it without `g` and the quotes"
        )
    elif path:
        first = (
            "start the line with `@ ` for a path"
            if starts_line
            else 'use `@(p"…")` for a path'
        )
    else:
        first = 'use `@(f"…")` for a Python string'
    return f"""{first}, or for the text, quote the letters: `'{word}'"…"`"""


def text_run(
    state: ScanState, frame: UListFrame, pos: int, end: int, boundary: bool
) -> None:
    """``text[pos:end]`` as a W_TEXT part, unless it is a string prefix glued to a
    quote."""
    word = state.text[pos:end]
    if boundary and state.text[end : end + 1] in ("'", '"'):
        lowered = word.lower()
        path = lowered in PATH_PREFIXES and "P" not in word
        glob = word in GLOB_PREFIXES or word in GLOB_FIELD_PREFIXES
        if path or glob or lowered in PREFIXES:
            starts_line = (
                frame.cmd_pos
                and frame.after is None
                and not frame.assigns
                and state.form_of(frame) is None
            )
            _begin_word(frame)
            state.error(
                pos,
                end,
                f"`{word}` before a quote is not a string prefix in a word",
                _prefix_hint(starts_line, path, glob, word),
            )
            return
    _begin_word(frame)
    emit_u(state, frame, Tok.W_TEXT, pos, end)


def _env_assign(
    state: ScanState, frame: UListFrame, pos: int, end: int, name: str
) -> None:
    if not frame.assigns:
        frame.assign_start = pos
        frame.comparison = -1
    if frame.comparison < 0 and state.text.startswith("=", end):
        frame.comparison = pos
    frame.assigns = True
    frame.cmd_pos = False
    emit_u(state, frame, Tok.ENV_ASSIGN, pos, end, name)


def _escapes(state: ScanState, pos: int) -> bool:
    """Whether the backslash at ``pos`` is an escape, a continuation or the end."""
    nxt = state.text[pos + 1 : pos + 2]
    return nxt == "" or u_escapes(nxt)


def _escape(state: ScanState, frame: UListFrame, pos: int) -> None:
    """`\\c` for an ASCII `c` but a letter or digit, or a line continuation."""
    nxt = state.text[pos + 1 : pos + 2]
    if nxt in ("", "\n"):  # a lone backslash may end the text
        state.emit(Tok.CONT, pos, pos + 1 + len(nxt), Mode.U, "\\")
    else:
        _begin_word(frame)
        emit_u(state, frame, Tok.W_ESC, pos, pos + 2, nxt)


def _brace_group(state: ScanState, frame: UListFrame, pos: int) -> None:
    """`{ L }` at command position: a group run in the current context, closed by the
    `}` that matches it (2026-11-22). The `{` is followed by whitespace, as in bash."""
    if frame.assigns:  # `x=1 { cmd; }`: no prefix of a group
        end_assigns(state, frame, effectless=True)
    emit_u(state, frame, Tok.BRACE_OPEN, pos, pos + 1)
    frame.cmd_pos = False
    state.open_body(pos, Tok.BRACE_OPEN)


def _cond_open(state: ScanState, frame: UListFrame, pos: int) -> None:
    """`[[ ` at command position: bash's conditional expression (decision 165), read by
    ``scan_test`` up to the word `]]`."""
    _begin_word(frame)
    emit_u(state, frame, Tok.TEST_OPEN, pos, pos + 2)
    state.push(CondFrame(pos, Tok.TEST_OPEN, cmd_pos=False, after=Tok.TEST_OPEN))


def bare_run(state: ScanState, frame: UListFrame, pos: int, boundary: bool) -> None:
    """The run of unquoted text at ``pos`` as one word part, with no bracket matching:
    what `[[ … ]]` reads (its `[`, `]`, `{` and `}` are text). ``pos`` holds a
    character that starts bare text, not another kind of part."""
    match = _BARE.match(state.text, pos)
    assert match is not None
    text_run(state, frame, pos, match.end(), boundary)


# Glob qualifiers: `(…)` glued to the end of a word, with no blank, quote or `$`.
_QUALIFIERS = re.compile(r"\(([^()\s'\"\\$;&<>`]+)\)")
_QUAL_LETTERS = frozenset("NnD./@*F^-")
_QUAL_HINT = (
    "the glob qualifiers are `N D . / @ * F n ^ -`; to keep the parentheses, "
    "quote them or use `$(…)` or `@(…)`"
)


# Tokens that a `(N)` right after them does not qualify: it would be the whole word.
_NO_QUALIFIERS_AFTER = frozenset({Tok.GLOB_OPEN, Tok.REDIR, Tok.ENV_ASSIGN})


def _paren(state: ScanState, frame: UListFrame, pos: int) -> None:
    if frame.cmd_pos and not frame.redir_pending:
        if frame.assigns:  # `x=1 (cmd)`: no prefix of a subshell
            end_assigns(state, frame, effectless=True)
        emit_u(state, frame, Tok.SUBSHELL_OPEN, pos, pos + 1)
        frame.cmd_pos = False
        state.open_body(pos, Tok.SUBSHELL_OPEN)
    elif not _qualifiers(state, frame, pos):
        state.error(
            pos,
            pos + 1,
            "`(` inside a word",
            "quote it, or use `$(…)` or `@(…)`",
        )


def _qualifiers(state: ScanState, frame: UListFrame, pos: int) -> bool:
    """`(N.)` glued to the end of a word: glob qualifiers, as in zsh. One token whose
    value is the text between the parentheses; an error when it holds anything but
    the supported qualifiers. Reports whether it was one (``pos`` is at its `(`)."""
    last = state.tokens[-1] if state.tokens else None
    if state.space_before(pos) or last is None or last.kind in _NO_QUALIFIERS_AFTER:
        return False
    match = _QUALIFIERS.match(state.text, pos)
    if match is None:
        return False
    end = match.end()
    if isinstance(frame, GlobFrame):
        ends = state.text.startswith(frame.closer, end)
    else:
        ends = (
            end >= state.n or state.space_after(end) or state.text[end] in _WORD_ENDERS
        )
    if not ends:
        return False
    content = match.group(1)
    if "|" in content:
        state.error(
            pos,
            end,
            "`(a|b)` in a word: not implemented yet",
            "for alternatives, use braces: `*.{py,md}`",
        )
    elif bad := next((c for c in content if c not in _QUAL_LETTERS), None):
        state.error(
            pos,
            end,
            f"`{bad}` is not a glob qualifier",
            _QUAL_HINT,
        )
    else:
        emit_u(state, frame, Tok.GLOB_QUAL, pos, end, content)
    return True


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


def _zsh_temp_file(state: ScanState, frame: UListFrame, pos: int) -> None:
    """`=(` at the start of a word: zsh's temp-file substitution (decision 200), an
    error; the body it opens is kept so that its `)` closes it and no error cascades."""
    _begin_word(frame)
    state.error(
        pos,
        pos + 2,
        "`=(…)` is zsh's temp-file substitution",
        "write `<(…)`: it is a temp file already",
    )
    state.open_body(pos, Tok.PROC_OPEN)


def process_substitution(state: ScanState, frame: UListFrame, pos: int) -> None:
    """`<(`: a part of a word (`cat <(ls)`, `--file=<(ls)`), opening a body that the
    `)` closes, as `$(` does (decision 197)."""
    _begin_word(frame)
    emit_u(state, frame, Tok.PROC_OPEN, pos, pos + 2)
    state.open_body(pos, Tok.PROC_OPEN)


# --- `$` ---------------------------------------------------------------------------


def _dollar(
    state: ScanState, frame: UListFrame | None, pos: int, *, boundary: bool = False
) -> None:
    """A `$` form: `$NAME`, `${NAME}`, `${NAME:-x}`, `$?`, `$(` or `${ `; else an
    error.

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
        state.open_body(pos, Tok.SUBST_OPEN)
        if text.startswith("(", pos + 2):  # the structure stays balanced: no cascade
            state.error_at(
                pos,
                pos + 3,
                "`$((…))` is bash's arithmetic",
                "write arithmetic as `@(n + 1)`; a subshell in `$(` needs a "
                "space: `$( (…) )`",
            )
    elif nxt == "?":
        _emit_form(state, frame, Tok.STATUS, pos, pos + 2)
    elif nxt == "{" and text[pos + 2 : pos + 3] in (" ", "\t", "\n"):
        _emit_form(state, frame, Tok.CSUBST_OPEN, pos, pos + 2)
        state.open_body(pos, Tok.CSUBST_OPEN)
    elif nxt == "{":
        _braced(state, frame, pos)
    elif nxt == "[" and boundary:
        state.error(
            pos,
            pos + 2,
            "`$[…]` is not a word",
            "a Result is not an argument; run it as a statement, or `$(…)` for "
            "the output",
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
        if frame is not None and not closing:  # its `}` further on is no new error
            frame.brackets.append(("{", pos + 1, False))
