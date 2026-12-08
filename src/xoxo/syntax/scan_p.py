"""Scanning of Python text.

P text is opaque to xoxo: names, numbers and operators become ``PY`` tokens, and the
scanner only tracks what decides where a P region ends: strings, brackets, newlines,
`;` and the colon of a compound header.
"""

import re
from typing import Literal

from xoxo.syntax import scan_atname, scan_pforms
from xoxo.syntax.keywords import CLAUSE_KEYWORDS
from xoxo.syntax.pylex import StringScan, glob_start, scan_py_string, string_start
from xoxo.syntax.scan_state import BLANKS, ScanState
from xoxo.syntax.tokens import (
    Frame,
    GlobFrame,
    Mode,
    PBracketFrame,
    PFieldFrame,
    PFrame,
    PRegionFrame,
    PStringFrame,
    Tok,
    UListFrame,
)

_IDENTIFIER = re.compile(r"[^\W\d]\w*")
_NUMBER = re.compile(
    r"0[xXoObB][\da-fA-F_]+"
    r"|(?:\d[\d_]*\.?[\d_]*|\.\d[\d_]*)(?:[eE][+-]?\d+)?[jJ]?"
)
_OPERATOR = re.compile(
    r"\*\*=|//=|>>=|<<=|\.\.\.|->|:=|==|!=|<=|>=|\*\*|//|<<|>>|[-+*/%&|^@]=|."
)
_ASSIGNMENT_OPERATORS = frozenset(
    {"=", "+=", "-=", "*=", "/=", "//=", "%=", "**=", "@=", "&=", "|=", "^=", ">>=",
     "<<=", ":="}
)  # fmt: skip
_FORM = re.compile(
    r"\$|!\[|!\(|@\.|(?<!\w)(?:[rRfF]{0,2}p[rRfF]{0,2}|[fF]?g[fF]?p?[fF]?|[fF]?p[fF]?g[fF]?)[\"']"
)  # the start of a xoxo form (a p-string, a g-string) inside an f-string field
_CLOSERS = {"(": ")", "[": "]", "{": "}"}
# Previous tokens after which a line ends without ending the P statement. (A line
# that ends in `|$ ` continues in the Unix pipeline that it starts.)
_CONTINUES_LINE = frozenset({Tok.VPIPE, Tok.LPIPE})


def _in_header(frame: Frame) -> bool:
    """Whether a U list or P region sits in a compound header."""
    return isinstance(frame, UListFrame | PRegionFrame) and frame.in_header


def scan_p(state: ScanState, frame: PFrame) -> None:
    """Read one token of P text for the innermost ``P_REGION``, bracket or field."""
    state.skip_blanks()
    pos = state.pos
    if pos >= state.n:
        return
    if isinstance(frame, PFieldFrame) and pos >= frame.replacement.expr_end:
        state.pop()  # the rest of the field belongs to the string's next piece
        return
    char = state.text[pos]
    if char.isalpha() or char == "_":
        _name(state, frame, pos)
    elif char in "'\"":
        _string(state, frame, pos)
    elif char.isdigit():
        _token(state, frame, Tok.PY, pos, _NUMBER.match(state.text, pos))
    elif char == "\n":
        _newline(state, frame, pos)
    elif char in "([{":
        _open(state, frame, pos, char)
    elif char in ")]}":
        _close(state, frame, pos, char)
    elif char == "#":
        state.emit(Tok.COMMENT, pos, state.line_end(pos), Mode.P)
    elif char == ";" and not state.bracketed(frame):
        state.pop()  # ends the statement; the frame below consumes it
    elif char == "$":
        scan_pforms.dollar(state, frame, pos)
    elif char == "@" and scan_pforms.session(state, frame, pos):
        return
    elif char == "\\" and state.text.startswith("\n", pos + 1):
        state.emit(Tok.CONT, pos, pos + 2, Mode.P, "\\")
    elif char == ":" and _header_colon(state, frame, pos):
        return
    else:
        _operator(state, frame, pos, char)


# --- tokens ------------------------------------------------------------------------


def _token(
    state: ScanState, frame: PFrame, kind: Tok, pos: int, match: re.Match[str] | None
) -> None:
    assert match is not None
    state.emit(kind, pos, match.end(), Mode.P)
    state.touch(frame, kind, match.group())


def _name(state: ScanState, frame: PFrame, pos: int) -> None:
    match = _IDENTIFIER.match(state.text, pos)
    assert match is not None
    if (quote_at := glob_start(state.text, pos)) is not None:  # `g"…"`
        _glob_string(state, frame, pos, quote_at)
        return
    if string_start(state.text, pos) is not None:  # a string prefix: `rb"…"`
        _string(state, frame, pos)
        return
    word = match.group()
    if isinstance(frame, PRegionFrame):
        if word == "lambda":
            frame.lambdas += 1
        elif frame.header == "async" and frame.after_text == "async":
            frame.header = word  # `async for`, `async with`, `async def`
        elif state.line_colon and _starts_clause(state, frame, word, match.end()):
            _end_statement_at_clause(state)
            return
    _token(state, frame, Tok.PY, pos, match)


def _starts_clause(state: ScanState, frame: PRegionFrame, word: str, end: int) -> bool:
    """Whether the name ``word`` (ending at ``end``) is a clause that follows the
    statement ``frame`` on a line that has had a header colon:
    in the statement's own text, not before its header's colon, and, for `else`, with
    its colon (`x if c else y` is an expression). The look-ahead stays on the line."""
    if (
        word not in CLAUSE_KEYWORDS
        or frame.in_header
        or frame.opener is not Tok.STMT_P
        or len(state.stack) != 2
        or frame.after is None
    ):
        return False
    if word != "else":
        return True
    text, n = state.text, state.n
    while end < n and text[end] in BLANKS:
        end += 1
    return end < n and text[end] == ":"


def _end_statement_at_clause(state: ScanState) -> None:
    """End the statement before the clause word at the position, with no separator:
    the module frame starts a statement there (the nesting plan binds it)."""
    state.pop()
    state.after_stmt = (Tok.STMT_P, "")


def _operator(state: ScanState, frame: PFrame, pos: int, char: str) -> None:
    """An operator: a xoxo form if it is one, else a ``PY`` token."""
    if (
        (char == "!" and scan_pforms.bang(state, frame, pos))
        or (char == "|" and scan_pforms.bar(state, frame, pos))
        or (char == "<" and scan_pforms.angle(state, frame, pos))
        or (char == "&" and scan_pforms.ampersand(state, frame, pos))
        or scan_pforms.arrow(state, pos)
    ):
        return
    match = _OPERATOR.match(state.text, pos)
    assert match is not None
    if match.group() in _ASSIGNMENT_OPERATORS and isinstance(frame, PRegionFrame):
        frame.assign_seen = True
    _token(state, frame, Tok.PY, pos, match)


def _newline(state: ScanState, frame: PFrame, pos: int) -> None:
    if state.bracketed(frame) or frame.after in _CONTINUES_LINE:
        state.emit(Tok.CONT, pos, pos + 1, Mode.P)
    else:
        state.pop()  # ends the statement; the frame below consumes it


def _header_colon(state: ScanState, frame: PFrame, pos: int) -> bool:
    """The colon that ends a compound header; the text after it is a statement."""
    if state.text.startswith(":=", pos):
        return False
    if not isinstance(frame, PRegionFrame) or state.bracketed(frame):
        return False
    if frame.lambdas:  # the colon of a lambda
        frame.lambdas -= 1
        state.touch(frame, Tok.PY, ":")
        state.emit(Tok.PY, pos, pos + 1, Mode.P)
        return True
    if not frame.in_header:
        return False
    if frame.opener is Tok.STMT_P:
        state.emit(Tok.HEADER_COLON, pos, pos + 1, Mode.P)
        state.pop()
        state.line_default = Mode.P
        state.line_colon = True
        _misplaced_header(state, frame)
        state.after_stmt = (Tok.HEADER_COLON, frame.header)
    else:  # inside a form of the header: the colon ends all of them
        state.pop()
        while _in_header(state.top) and state.top.opener is not Tok.STMT_P:
            state.pop()
    return True


def _misplaced_header(state: ScanState, frame: PRegionFrame) -> None:
    """A header that follows a colon or a `;` on its line (M9): a
    clause or a `case` starts its own line, a compound statement does not follow a
    `;`. Decided here, at the colon: `case(x)` and `match(y)` are calls without one.
    The span is the keyword."""
    follows = state.follows
    if (
        follows is None
        or follows == (Tok.HEADER_COLON, "match")
        or follows[0] is Tok.STMT_P  # a clause after a statement
    ):
        return  # the statements after a `match` colon have their own error
    word = frame.header
    start = frame.start
    if state.text.startswith("@", start):  # `@ if a:`: the span is the keyword's
        start += 1
        while state.text[start] in " \t":
            start += 1
    first = _IDENTIFIER.match(state.text, start)
    end = first.end() if first else start + 1  # `async def`: the span is `async`
    if word in CLAUSE_KEYWORDS:
        state.error_at(
            start,
            end,
            f"`{word}` starts its own line",
            "put it at the start of the next line, at the indentation of its header"
            if follows[0] is Tok.HEADER_COLON
            else "drop the `;`, or start a new line",
        )
    elif word == "case":
        state.error_at(
            start,
            end,
            "`case` starts its own line",
            "put it at the start of the next line, in the block of its `match`",
        )
    elif follows[0] is Tok.SEMI:
        state.error_at(
            start,
            end,
            "a compound statement cannot follow `;`",
            "start it on its own line",
        )


def _ends_stage_at_square(state: ScanState, frame: PFrame) -> bool:
    """Whether the `]` ends the Python stage of the `![` that holds it (`![a && @ x]`):
    the stage is not inside a bracket of its own."""
    return not state.bracketed(frame) and state.bracket_closes_below()


def _ends_stage_at_brace(state: ScanState, frame: PFrame, pos: int) -> bool:
    """Whether the `}` ends the Python stage of the `{ L }` or `${ L }` that holds it
    (`{ ls |> f }`): it is outside a bracket of the stage."""
    return not state.bracketed(frame) and state.brace_closes_below()


# --- brackets ----------------------------------------------------------------------


def _open(state: ScanState, frame: PFrame, pos: int, char: str) -> None:
    state.emit(Tok.PY_OPEN, pos, pos + 1, Mode.P)
    state.touch(frame, Tok.PY_OPEN, char)
    state.push(PBracketFrame(pos, Tok.PY_OPEN, closer=_CLOSERS[char]))


def _close(state: ScanState, frame: PFrame, pos: int, char: str) -> None:
    if frame.opener is Tok.PSUBST_OPEN and char == ")":  # the end of `@(…)`
        state.pop()
        state.emit(Tok.CLOSE, pos, pos + 1, state.mode_of(state.top))
    elif (
        (char == ")" and not state.bracketed(frame) and state.paren_closes_below())
        or (char == "]" and _ends_stage_at_square(state, frame))
        or (char == "}" and _ends_stage_at_brace(state, frame, pos))
    ):
        state.pop()  # a Python stage ends at the `)`, `]` or `}` of the form around it
    elif isinstance(frame, PBracketFrame) and char == frame.closer:
        state.emit(Tok.PY_CLOSE, pos, pos + 1, Mode.P)
        state.pop()
        state.touch(state.top, Tok.PY_CLOSE, char)
        if char == ")" and isinstance(top := state.top, PRegionFrame) and top.implicit:
            scan_atname.end_of_call(state, top, pos + 1)  # `@name(…)` ends here
    elif isinstance(frame, PBracketFrame):
        state.error(pos, pos + 1, f"unexpected `{char}`", f"expected `{frame.closer}`")
    else:
        state.error(pos, pos + 1, f"unmatched `{char}`")


# --- strings -----------------------------------------------------------------------


def _string(state: ScanState, frame: PFrame, pos: int) -> None:
    """A string literal: one PY_STR token, or frames when it holds xoxo forms. A
    p-string is a ``PATH_OPEN`` (its prefix), the literal from its quote, and a
    zero-width ``PATH_CLOSE`` where it ends."""
    literal = scan_py_string(state.text, pos)
    assert literal is not None
    if not literal.closed and literal.end < state.n:  # a newline ends a one-line string
        state.error(pos, literal.end, "unterminated string literal")
        return
    if literal.path and frame.after is not Tok.PY_STR and frame.after_text == ".":
        # `os.p"x"`: an attribute name cannot be a form (as `os.$HOME`)
        state.error(pos, literal.end, "a xoxo form cannot be used here")
        return
    joined = _joined_to_path(state, frame, pos, literal)
    if joined == "g":
        state.error(pos, literal.end, *_JOINED_GLOB)
        return
    if joined:
        state.error(
            pos,
            literal.end,
            "a p-string cannot be joined to another string",
            "write one p-string, or join paths with `/`",
        )
        return
    text = state.text
    start = pos
    if literal.path:
        start = literal.body_start - len(literal.quote)  # the literal from its quote
        state.emit(Tok.PATH_OPEN, pos, start, Mode.P, literal.prefix.replace("p", ""))
    has_forms = any(_FORM.search(text, f.start, f.end) for f in literal.fields)
    if literal.fields and (has_forms or not literal.closed):
        state.push(PStringFrame(pos, string=literal))
        return
    state.emit(Tok.PY_STR, start, literal.end, Mode.P)
    if literal.closed and literal.path:
        state.emit(Tok.PATH_CLOSE, literal.end, literal.end, Mode.P)
    state.touch(frame, Tok.PY_STR)
    if not literal.closed:  # the text ends inside it
        state.push(PStringFrame(pos, string=literal))


_JOINED_GLOB = (
    "a g-string cannot be joined to another string",
    "join lists with `+`",
)


def _glob_string(state: ScanState, frame: PFrame, pos: int, quote_at: int) -> None:
    """A g-string (decision 154): its prefix and quote are a ``GLOB_OPEN``, its word a
    ``GlobFrame``. The refused forms (an `f`, triple quotes, after a `.`, joined to a
    string) are errors; except for the triple quotes, the string is scanned all the
    same, so that no error follows from the one."""
    text = state.text
    prefix = text[pos:quote_at]
    quote = text[quote_at]
    if text.startswith(quote * 3, quote_at):
        literal = scan_py_string(text, quote_at)
        assert literal is not None
        state.error(
            pos,
            literal.end,
            "a g-string has one quote, not three",
            f"write `g{quote}…{quote}`",
        )
        return
    if "f" in prefix.lower():
        state.error_at(
            pos,
            quote_at,
            "a g-string has no replacement fields",
            'put a Python value in with `@(…)`: `g"@(d)/*.py"`',
        )
    elif frame.after is not Tok.PY_STR and frame.after_text == ".":
        # `os.g"x"`: an attribute name cannot be a form (as `os.$HOME`)
        state.error_at(pos, quote_at + 1, "a xoxo form cannot be used here")
    elif _joined_to_path(state, frame, pos, None):
        state.error_at(pos, quote_at + 1, *_JOINED_GLOB)
    state.emit(Tok.GLOB_OPEN, pos, quote_at + 1, Mode.P, "p" if "p" in prefix else "")
    state.push(GlobFrame(pos, Tok.GLOB_OPEN, closer=quote, cmd_pos=False))


def _joined_to_path(
    state: ScanState, frame: PFrame, pos: int, literal: StringScan | None
) -> Literal["g", "p", ""]:
    """Whether the string at ``pos`` (a g-string when ``literal`` is None) follows
    another string literal on the same line, with only blanks between them, and one of
    the two is a p-string or a g-string: which of the two kinds, else empty."""
    if frame.after is not Tok.PY_STR or not state.tokens:
        return ""
    before = state.tokens[-1]
    if before.kind not in (Tok.PY_STR, Tok.PATH_CLOSE, Tok.GLOB_CLOSE):
        return ""
    if state.text[before.end : pos].strip(BLANKS):
        return ""
    if literal is None or before.kind is Tok.GLOB_CLOSE:
        return "g"
    return "p" if literal.path or before.kind is Tok.PATH_CLOSE else ""


def scan_p_str(state: ScanState, frame: PStringFrame) -> None:
    """One piece of an f-string: its text up to the next field, or to its end."""
    literal = frame.string
    pos = state.pos
    if frame.next_field < len(literal.fields):
        replacement = literal.fields[frame.next_field]
        frame.next_field += 1
        state.emit(Tok.PY_STR, pos, replacement.start + 1, Mode.P)
        state.push(PFieldFrame(replacement.start, replacement=replacement))
        return
    state.emit(Tok.PY_STR, pos, literal.end, Mode.P)
    if literal.closed:
        state.pop()
        if literal.path:
            state.emit(Tok.PATH_CLOSE, literal.end, literal.end, Mode.P)
        state.touch(state.top, Tok.PY_STR)
