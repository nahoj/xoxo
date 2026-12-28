"""Highlighting classes: tokens to styled spans.

A pure function of the scan. Everything is read from the token kinds, their mode and
whether whitespace precedes them; the scanner already decided where words end, so
nothing here re-reads the text except to tell the kind of a Python chunk (a keyword, a
number, a name).
"""

import builtins
import keyword
from bisect import bisect_left, bisect_right
from dataclasses import dataclass

from xoxo.syntax.tokens import BODY_OPENERS, Mode, ScanResult, Tok, Token

__all__ = ["Styled", "spans"]


@dataclass(frozen=True, slots=True)
class Styled:
    """``text[start:end]`` has the class ``cls``: a dotted name whose first part is the
    mode (`u.command`, `p.keyword`), or one that both modes share (`sigil`, `form`,
    `pipe`, `comment`, `error`)."""

    start: int
    end: int
    cls: str


# Tokens that make up the text of a U word, and the class of each.
_WORD_CLASS = {
    Tok.W_TEXT: "u.word",
    Tok.W_ESC: "u.escape",
    Tok.GLOB_QUAL: "u.escape",
    Tok.DQ_ESC: "u.escape",
    Tok.W_SQ: "u.string",
    Tok.W_TSQ: "u.string",
    Tok.DQ_OPEN: "u.string",
    Tok.DQ_TEXT: "u.string",
    Tok.DQ_CLOSE: "u.string",
    Tok.VAR: "u.variable",
    Tok.VAR_BRACED: "u.variable",
    Tok.VAR_DEFAULT: "u.variable",
    Tok.STATUS: "u.variable",
}
# The parts of a word that start it, and the inner ones that only continue it.
_STARTS_WORD = frozenset(
    {Tok.W_TEXT, Tok.W_ESC, Tok.W_SQ, Tok.W_TSQ, Tok.DQ_OPEN, Tok.VAR}
    | {Tok.VAR_BRACED, Tok.VAR_DEFAULT, Tok.STATUS}
)
_INSIDE_QUOTES = frozenset({Tok.DQ_TEXT, Tok.DQ_ESC, Tok.DQ_CLOSE})
_FORMS = frozenset(
    {Tok.SUBST_OPEN, Tok.PSUBST_OPEN, Tok.RESULT_OPEN, Tok.JOB_OPEN, Tok.CAPTURE_FLAGS}
    | {Tok.CSUBST_OPEN, Tok.UNCAPTURED_OPEN, Tok.PROC_OPEN}
)
_COMPOUNDS = frozenset({Tok.SUBSHELL_OPEN, Tok.BRACE_OPEN})
# After these a command name may follow.
_COMMAND_NEXT = frozenset(
    {
        Tok.PIPE,
        Tok.PIPE_AMP,
        Tok.AND_AND,
        Tok.OR_OR,
        Tok.SEMI,
        Tok.AMP,
        Tok.BANG,
        Tok.UPIPE,
        Tok.OPEN_U,
        Tok.STMT_U,
    }
)
_OPERATOR_CLASS = {
    Tok.PIPE: "u.operator",
    Tok.PIPE_AMP: "u.operator",
    Tok.AND_AND: "u.operator",
    Tok.OR_OR: "u.operator",
    Tok.SEMI: "u.operator",
    Tok.AMP: "u.operator",
    Tok.BANG: "u.operator",
    Tok.SUBSHELL_OPEN: "u.operator",
    Tok.BRACE_OPEN: "u.operator",
    Tok.TEST_OPEN: "u.operator",
    Tok.TEST_CLOSE: "u.operator",
    Tok.TEST_OP: "u.operator",
    Tok.REDIR: "u.redirect",
    Tok.ENV_ASSIGN: "u.assign",
    Tok.OPEN_U: "sigil",
    Tok.OPEN_P: "sigil",
    Tok.EXPORT: "p.keyword",
    Tok.DECORATOR_AT: "sigil",
    Tok.FILE_DEFAULT_P: "sigil",
    Tok.SESSION: "p.name",
    Tok.VPIPE: "pipe",
    Tok.LPIPE: "pipe",
    Tok.UPIPE: "pipe",
    Tok.ARROW: "p.operator",
    Tok.COMMENT: "comment",
    Tok.PY_STR: "p.string",
    Tok.PATH_OPEN: "p.string",
    Tok.GLOB_OPEN: "p.string",
    Tok.GLOB_CLOSE: "p.string",
    Tok.PY_OPEN: "p.operator",
    Tok.PY_CLOSE: "p.operator",
    Tok.HEADER_COLON: "p.operator",
    Tok.ERROR: "error",
}

_SOFT_KEYWORDS = frozenset({"match", "case", "type"})
_BUILTIN_VALUES = frozenset({"True", "False", "None"})
_DECLARED = "\1"  # as `_PythonState.previous`: the next chunk is an exported name
_BUILTINS = frozenset(dir(builtins))
# What may follow a soft keyword that is really a name (`match = 3`, `match.x`).
_NOT_AFTER_SOFT = frozenset(
    {"=", "=>", ".", ",", ":", ")", "]", "}", ";", "+=", "-=", "*=", "/=", "|=", "&="}
)


class _List:
    """The state of one U list while the tokens are read."""

    __slots__ = (
        "assigns", "body", "cmd_pos", "compound", "declaring", "in_word", "redir",
        "word",
    )  # fmt: skip

    def __init__(self, *, compound: bool = False, body: bool = False) -> None:
        self.compound = compound  # opened by a subshell's `(` or a group's `{`
        self.body = body  # holds statements, each with a list of its own
        self.cmd_pos = True  # the next word is a command name
        self.in_word = False  # the previous token was part of a word
        self.redir = False  # the next word is a redirection target
        self.word = "arg"  # the word being read: command, arg, name or target
        self.declaring = False  # after `export` or `local -x`: words are names
        # The starts of the `NAME=` of the command whose name has not come.
        self.assigns: list[int] = []


def _glob_list() -> _List:
    """The list of a g-string's content: one word, an argument."""
    top = _List()
    top.cmd_pos = False
    return top


def _python_class(token: Token, text: str, previous: str, soft: bool) -> str:
    """The class of a Python chunk: from its text, the one thing that is not a token
    kind (the scanner does not split keywords from names)."""
    word = text[token.start : token.end]
    if previous == _DECLARED:  # `export X = v`
        return "p.variable"
    if word in _BUILTIN_VALUES:
        return "p.builtin"
    if previous == ".":
        return "p.name"
    if word in _SOFT_KEYWORDS:
        return "p.keyword" if soft else "p.name"
    if keyword.iskeyword(word):
        return "p.keyword"
    if word in _BUILTINS:
        return "p.builtin"
    first = word[:1]
    if first.isdigit() or (first == "." and word[1:2].isdigit()):
        return "p.number"
    if first.isidentifier():
        return "p.name"
    return "p.operator"


def _soft_keyword_starts(tokens: list[Token], i: int, text: str) -> bool:
    """Whether the `match`, `case` or `type` at ``tokens[i]``, first of its statement,
    is a keyword: a compound header with a colon for the first two, a name after it
    for `type`; `match = 3`, `type(x)` and `match.x` are names."""
    word = text[tokens[i].start : tokens[i].end]
    j = i + 1
    nxt = tokens[j] if j < len(tokens) else None
    if nxt is None or nxt.kind in (Tok.NEWLINE, Tok.STMT_P, Tok.STMT_U, Tok.COMMENT):
        return False
    after = text[nxt.start : nxt.end]
    if after in _NOT_AFTER_SOFT:
        return False
    if word == "type":
        return nxt.kind is Tok.PY and after.isidentifier()
    while j < len(tokens) and tokens[j].kind not in (Tok.STMT_P, Tok.STMT_U):
        if tokens[j].kind is Tok.HEADER_COLON:
            return True
        j += 1
    return False


def _checkpoint_bounds(
    result: ScanResult, start: int, stop: int
) -> tuple[int, int, int, int]:
    """The checkpoint (a line start between statements, where the reading state is the
    initial one) at or before ``start`` and the first one at or after ``stop``, so that
    whole statements are read (the scanner reports some errors after the fact, over text
    that came before): as (first token, end token, first offset, end offset). Past the
    ends: token 0 and offset 0; the token count and the end of the last token."""
    checkpoints = result.checkpoints
    tokens = result.tokens
    first = bisect_right(checkpoints, start, key=lambda c: c.offset) - 1
    last = bisect_left(checkpoints, stop, key=lambda c: c.offset)
    low = checkpoints[first] if first >= 0 else None
    high = checkpoints[last] if last < len(checkpoints) else None
    return (
        low.tokens if low else 0,
        high.tokens if high else len(tokens),
        low.offset if low else 0,
        high.offset if high else (tokens[-1].end if tokens else 0),
    )


def window(result: ScanResult, start: int, end: int) -> tuple[int, int]:
    """The text offsets ``(a, b)`` of the statements around ``start:end``: the
    checkpoint at or before ``start`` and the first at or after ``end`` (0, and the end
    of the last token, past the ends). Lines of one statement give the same window, so
    a caller can read the spans of ``(a, b)`` once for all of them."""
    _, _, a, b = _checkpoint_bounds(result, start, end)
    return a, b


def _token_range(result: ScanResult, start: int, stop: int) -> range:
    """The tokens to read for the text ``start:stop`` (see ``_checkpoint_bounds``)."""
    first, last, _, _ = _checkpoint_bounds(result, start, stop)
    return range(first, last)


def spans(
    text: str, result: ScanResult, start: int = 0, end: int | None = None
) -> list[Styled]:
    """The styled spans of ``text``, in order, not overlapping, from its scan. Text that
    no span covers is plain. Zero-width tokens give none; an ``ERROR`` token wins over
    what it overlaps.

    With ``start`` and ``end``, only the spans that touch ``text[start:end]``: the
    reading begins at the last checkpoint before ``start``, so the cost is that of the
    statements around the window, not of the buffer (the lexer asks for one line at a
    time, F8)."""
    tokens = result.tokens
    stop = len(text) if end is None else end
    out: list[Styled] = []
    errors: list[tuple[int, int]] = []
    stack = [_List()]
    py = _PythonState()
    prefixes: set[int] = set()  # the starts of the `NAME=` that a command follows
    for i in _token_range(result, start, stop):
        token = tokens[i]
        kind = token.kind
        if kind in (Tok.STMT_U, Tok.STMT_P):
            _new_statement(stack)
            py = _PythonState(statement_start=kind is Tok.STMT_P)
            continue
        if kind is Tok.PY:
            soft = py.statement_start and _soft_keyword_starts(tokens, i, text)
            cls: str | None = _python_class(token, text, py.previous, soft)
            py = _PythonState(previous=text[token.start : token.end])
        elif kind is Tok.CLOSE:
            cls = _close(stack)
        elif kind is Tok.GLOB_OPEN:
            # A g-string's content is an argument word: never a command name.
            stack.append(_glob_list())
            cls = "p.string"
        elif kind is Tok.GLOB_CLOSE:
            if len(stack) > 1:
                stack.pop()
            cls = "p.string"
        elif kind in _FORMS or kind in _COMPOUNDS:
            top = stack[-1]
            cls = _open_form(stack, token)
            _command_named(top, prefixes)
        elif kind in _WORD_CLASS or kind in _INSIDE_QUOTES:
            cls = _word_part(stack[-1], token)
            _command_named(stack[-1], prefixes)
        else:
            cls = _OPERATOR_CLASS.get(kind)
            _after_operator(stack[-1], kind)
            if kind is Tok.ENV_ASSIGN:
                stack[-1].assigns.append(token.start)
            if (
                kind is Tok.OPEN_P
            ):  # `@ match x:` as `match x:` (language reference, Statements)
                py = _PythonState(statement_start=py.statement_start)
            elif kind is Tok.DECORATOR_AT:
                py = _PythonState()
            elif kind is Tok.EXPORT:
                py = _PythonState(previous=_DECLARED)
            elif token.mode is Mode.P:
                py = _PythonState(previous="\0")  # not a name, not the start
        if cls is None or token.start == token.end:
            continue
        # A `;` in Python text is a Python operator: the mode of the token decides.
        if cls[:2] in ("u.", "p.") and cls[0] != token.mode.name.lower():
            cls = f"{token.mode.name.lower()}.{cls[2:]}"
        if kind is Tok.ERROR:
            # Also one outside the window: it may cut a span that crosses lines (a
            # string that starts under it, as after `match x:`).
            errors.append((token.start, token.end))
        elif token.end > start and token.start < stop:
            out.append(Styled(token.start, token.end, cls))
    out = _lone_assigns(out, prefixes)
    return [s for s in _with_errors(out, errors) if s.end > start and s.start < stop]


def _command_named(top: _List, prefixes: set[int]) -> None:
    """If the word just read is the command's name, the `NAME=` before it are its
    prefixes."""
    if top.assigns and not top.cmd_pos and top.word == "command":
        prefixes.update(top.assigns)
        top.assigns.clear()


def _lone_assigns(out: list[Styled], prefixes: set[int]) -> list[Styled]:
    """``out`` where a `NAME=` that no command follows, an assignment (decision 209),
    is the name as a variable and `=` as an operator."""
    result: list[Styled] = []
    for span in out:
        if span.cls != "u.assign" or span.start in prefixes:
            result.append(span)
            continue
        sign = span.end - 1
        result.append(Styled(span.start, sign, "u.variable"))
        result.append(Styled(sign, span.end, "u.operator"))
    return result


def _new_statement(stack: list[_List]) -> None:
    """A statement starts: of the module, or of the innermost body, whose own forms
    are kept."""
    while len(stack) > 1 and not stack[-1].body:
        stack.pop()
    stack[-1] = _List(compound=stack[-1].compound, body=stack[-1].body)


@dataclass(slots=True)
class _PythonState:
    previous: str = ""  # the text of the previous Python chunk, `.` makes a name
    statement_start: bool = False  # the next chunk is the first of its statement


def _open_form(stack: list[_List], token: Token) -> str:
    """`$(`, `${`, `![`, `$[`, `!(`, `@(`, the flags after them, and the `(` or `{`
    of a subshell or a group: a form starts (or continues) a word in the list it is
    in; all but the flags also open a list."""
    kind = token.kind
    top = stack[-1]
    if kind is Tok.CAPTURE_FLAGS:
        return "form"
    compound = kind in _COMPOUNDS
    if compound:
        top.cmd_pos = False  # it stands where a command would
        top.in_word = False
    else:
        _start_or_continue_word(top, token)
    stack.append(_List(compound=compound, body=kind in BODY_OPENERS))
    return "u.operator" if compound else "form"


def _close(stack: list[_List]) -> str:
    """`)`, `]` or `}`: it closes the innermost form; the word it was part of goes
    on."""
    if len(stack) == 1:
        return "u.operator"  # an unbalanced closer; the scanner reports it
    return "u.operator" if stack.pop().compound else "form"


def _start_or_continue_word(top: _List, token: Token) -> None:
    if not top.in_word or token.space_before:
        top.word = _next_word_kind(top)
    top.in_word = True


def _word_part(top: _List, token: Token) -> str:
    """The class of a piece of a word: the command class wins for every part of a
    command's first word (but for escapes, which keep theirs)."""
    kind = token.kind
    if token.mode is Mode.P:  # `$NAME` and `$?` in Python text are values, not words
        return "p.variable"
    if kind not in _INSIDE_QUOTES:
        _start_or_continue_word(top, token)
    cls = _WORD_CLASS[kind]
    if top.word == "command" and cls != "u.escape":
        return "u.command"
    if top.word == "name" and kind is Tok.W_TEXT:
        return "u.variable"
    return cls


def _next_word_kind(top: _List) -> str:
    """What the word that starts now is: a redirection's target, the command's name,
    or an argument (the value of a `NAME=` prefix is one too)."""
    if top.redir:
        top.redir = False
        return "target"
    if top.cmd_pos:
        top.cmd_pos = False
        return "command"
    return "name" if top.declaring else "arg"


def _after_operator(top: _List, kind: Tok) -> None:
    top.in_word = False
    if kind in _COMMAND_NEXT:
        top.cmd_pos = True
        top.redir = False
        top.declaring = False
        top.assigns.clear()
    elif kind is Tok.EXPORT:
        top.cmd_pos = False
        top.declaring = True
    elif kind is Tok.REDIR:
        top.redir = True
    elif kind is Tok.TEST_OPEN:  # the words of `[[ … ]]` are operands, not commands
        top.cmd_pos = False
    elif kind is Tok.ENV_ASSIGN:  # the next part is its value, in the same word
        top.in_word = True
        top.word = "arg"


def _with_errors(out: list[Styled], errors: list[tuple[int, int]]) -> list[Styled]:
    """``out`` with each error range as an ``error`` span and the parts of earlier
    spans under it cut away."""
    if not errors:
        return out
    merged: list[tuple[int, int]] = []
    for start, end in sorted(errors):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    result: list[Styled] = [Styled(s, e, "error") for s, e in merged]
    for span in out:
        start = span.start
        for err_start, err_end in merged:
            if err_end <= start or err_start >= span.end:
                continue
            if err_start > start:
                result.append(Styled(start, err_start, span.cls))
            start = max(start, err_end)
        if start < span.end:
            result.append(Styled(start, span.end, span.cls))
    result.sort(key=lambda s: s.start)
    return result
