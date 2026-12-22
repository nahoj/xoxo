"""Classification of a statement start as Unix or Python.

``classify_statement`` applies the rules below in order to the text at the first
character of a statement (the `![`/`!(` half of rule 6 comes before the look-aheads). It
is a pure function of the text: the scanner calls it and acts on the answer.
"""

import keyword as _pykeyword
import re
from dataclasses import dataclass

from xoxo.syntax.keywords import HEADER_KEYWORDS, STATEMENT_KEYWORDS
from xoxo.syntax.tokens import Mode, Tok

_WHITESPACE = " \t\n"
_WHITESPACE_CHARS = tuple(_WHITESPACE)  # a tuple: `"" in " \t\n"` would be true
_WORD = re.compile(r"\w+")
# What may follow a statement keyword for it to count. The end of the
# text is checked separately: it counts only for a complete text.
_AFTER_KEYWORD = " \t:(;\n"
_SOFT_HEADERS = frozenset({"match", "case"})  # headers only with a subject
_ASSIGNMENT_OPERATOR = r"(?:[-+*/%@&|^]|//|\*\*|>>|<<)?="
_ASSIGNMENT = re.compile(_ASSIGNMENT_OPERATOR)
# An assignment operator word later on the line, after a target that holds spaces.
_LATER_ASSIGNMENT = re.compile(rf"[ \t]{_ASSIGNMENT_OPERATOR}(?=[ \t]|$)", re.MULTILINE)
_FIRST_WORD_ENDS = " \t\n;|&<>)"
_PLAIN_WORD = re.compile(r"[^ \t\n;|&<>)'\"\\$@]*")

ASSIGNMENT_HINT = "start the statement with `@ ` to write Python here"
# `@` and a dotted name: a decorator, or the start of xonsh's decorator alias.
_DECORATOR_NAME = re.compile(r"[^\W\d]\w*(?:\.[^\W\d]\w*)*")
ALIAS_MESSAGE = "xonsh decorator aliases are not supported"
_PIPE = "convert the output with a value pipe: "
_ALIAS_HINTS = {
    "thread": "run the command alone: capture is fixed by the form (`$(…)`, `![…]`)",
    "unthread": "run the command alone: capture is fixed by the form (`$(…)`, `![…]`)",
    "json": _PIPE + "`cmd |> json.loads`",
    "jsonl": _PIPE + "`cmd |> .splitlines()`, then `json.loads` on each line",
    "yaml": _PIPE + "`cmd |> yaml.safe_load`",
    "toml": _PIPE + "`cmd |> tomllib.loads`",
    "xml": _PIPE + "`cmd |> ElementTree.fromstring`",
    "lines": _PIPE + "`cmd |> .splitlines()`",
    "path": _PIPE + "`cmd |> Path`",
    "paths": _PIPE + "`cmd |> .splitlines()`, then `Path` on each line",
}
_ALIAS_HINT_DEFAULT = _PIPE + "`cmd |> f`"


@dataclass(frozen=True, slots=True)
class Start:
    """How a statement starts. ``sigil`` is the token of an explicit mode switch."""

    mode: Mode
    sigil: Tok | None = None  # OPEN_U, OPEN_P, DECORATOR_AT or FILE_DEFAULT_P
    sigil_end: int = 0  # offset after the sigil
    header: str = ""  # the compound keyword that starts a Python statement
    bad_target_end: int = 0  # > 0: the first word is an invalid assignment target
    alias: tuple[int, int, str] | None = (
        None  # `@name text`: (start, end, name) of text
    )
    at_keyword: str = ""  # `@if …`: the hard keyword typed right after the `@`


def classify_statement(
    text: str,
    pos: int,
    default: Mode,
    *,
    eof_is_eol: bool,
    first_in_file: bool,
    closer: str = "",
) -> Start | None:
    """The classification of the statement that starts at ``pos``.

    ``default`` is the mode of a statement here by the indentation rule.
    ``eof_is_eol`` says whether the end of the text counts as a line end (a prefix
    scanned for completion may continue). ``closer`` is that of the body around the
    statement: it ends a keyword (`( x(); pass)`). Returns None for a ``@@`` that is not
    allowed here: the caller reports it.
    """
    char = text[pos]
    after = text[pos + 1 : pos + 2]
    # Rule 1: `$ ` and `@ `.
    if char in "$@" and (after in _WHITESPACE_CHARS or (not after and eof_is_eol)):
        if char == "$":
            return Start(Mode.U, Tok.OPEN_U, pos + 1)
        if char == "@":  # `@ if a:` is a compound statement with its header
            word = pos + 1
            while word < len(text) and text[word] in " \t":
                word += 1
            keyword = _keyword(text, word, eof_is_eol) if word < len(text) else ""
            header = _header(text, word, keyword)
            return Start(Mode.P, Tok.OPEN_P, pos + 1, header=header)
        return Start(Mode.P, Tok.OPEN_P, pos + 1)
    if char == "@":
        # Rule 2: `@@`; `@@.name` is a decorator that starts with `@.`. Rule 3: a
        # decorator; `@.name` is P without a sigil (`@.env[…] = …`).
        if after == "@":
            if _session_name(text, pos + 2):
                return Start(Mode.P, Tok.DECORATOR_AT, pos + 1)
            return _file_default(text, pos, eof_is_eol, first_in_file)
        if _session_name(text, pos + 1):
            return Start(Mode.P)
        if after.isidentifier():
            typed = _at_keyword(text, pos, eof_is_eol)
            if typed:
                return Start(Mode.P, Tok.DECORATOR_AT, pos + 1, at_keyword=typed)
            return Start(
                Mode.P, Tok.DECORATOR_AT, pos + 1, alias=_alias_text(text, pos)
            )
        if after == "(" and default is Mode.P:
            return Start(Mode.P, Tok.DECORATOR_AT, pos + 1)
    # Rule 6, its `![` and `!(` half: a form that makes a process object (`$[` too).
    if text.startswith(("![", "!(", "$["), pos):
        return Start(Mode.P)
    word_end = _first_word_end(text, pos)
    # Rule 4: assignment (OPEN-1).
    if _is_assignment(text, word_end, eof_is_eol):
        return Start(Mode.P)
    # Rule 5 comes first for `else: x = 1`: a keyword's colon is not a target's.
    keyword = _keyword(text, pos, eof_is_eol, closer)
    if (
        default is Mode.U
        and keyword not in STATEMENT_KEYWORDS
        and not _has_call_paren(text, pos, word_end)  # rule 6 wins: Python reports it
        and (target_end := _bad_target_end(text, pos, word_end, eof_is_eol))
    ):
        return Start(Mode.P, bad_target_end=target_end)
    # Rule 5: statement keywords. Rule 6: a call. Rule 7: the default.
    mode = Mode.P if keyword in STATEMENT_KEYWORDS else default
    if mode is Mode.U and _has_call_paren(text, pos, word_end):
        mode = Mode.P
    return Start(mode, header=_header(text, pos, keyword))


def _session_name(text: str, pos: int) -> bool:
    """Whether the text at ``pos`` is `.name`, what follows the `@` of xoxo's session
    object. The end of the text counts after the dot: while typing a name may follow,
    and in a complete source `@.` is P's syntax error."""
    if not text.startswith(".", pos):
        return False
    following = text[pos + 1 : pos + 2]
    return following.isidentifier() or not following


def _header(text: str, pos: int, keyword: str) -> str:
    """``keyword`` (at ``pos``) if it starts a compound header, else ''. A `match` or a
    `case` needs a subject: `match: int = 1` annotates a name (M10 review)."""
    if keyword not in HEADER_KEYWORDS:
        return ""
    if keyword in _SOFT_HEADERS:
        rest = pos + len(keyword)
        while rest < len(text) and text[rest] in " \t":
            rest += 1
        if text.startswith(":", rest):
            return ""
    return keyword


def _at_keyword(text: str, pos: int, eof_is_eol: bool) -> str:
    """The hard Python keyword that follows the `@` at ``pos`` directly (`@if a:`), or
    ''. `@if` is never a decorator, whatever follows; at the end of a prefix the word
    may still grow (`@iffy`), so it counts only for a complete text."""
    name = _DECORATOR_NAME.match(text, pos + 1)
    assert name is not None
    first = name.group().partition(".")[0]
    if not _pykeyword.iskeyword(first):
        return ""
    if pos + 1 + len(first) == len(text) and not eof_is_eol:
        return ""
    return first


def _alias_text(text: str, pos: int) -> tuple[int, int, str] | None:
    """For `@name text`: where the text after the decorator expression
    (a dotted name, then one balanced `(…)`) starts and ends on its line, and the
    name; None when only a comment or the line end follows it, or no whitespace."""
    name = _DECORATOR_NAME.match(text, pos + 1)
    assert name is not None  # the caller saw an identifier character
    end = name.end()
    if text.startswith("(", end) and (end := _close_paren(text, end)) < 0:
        return None
    start = end
    while start < len(text) and text[start] in " \t":
        start += 1
    if start == end or start >= len(text) or text[start] in "\n#":
        return None
    line_end = text.find("\n", start)
    return start, len(text) if line_end < 0 else line_end, name.group()


def alias_hint(name: str) -> str:
    """The xoxo form of xonsh's decorator alias ``name``."""
    return _ALIAS_HINTS.get(name, _ALIAS_HINT_DEFAULT)


def _close_paren(text: str, start: int) -> int:
    """The offset after the `)` that closes the `(` at ``start`` on its line, or -1."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "\n":
            return -1
        depth += (text[i] == "(") - (text[i] == ")")
        if depth == 0:
            return i + 1
    return -1


def _has_call_paren(text: str, pos: int, word_end: int) -> bool:
    """Whether the first word holds a `(` outside quotes, escapes, `$(…)` and `@(…)`.
    A `(` at the very start is a subshell, which rule 6 does not look at."""
    if text[pos] == "(" or "(" not in text[pos:word_end]:
        return False
    i = pos
    while i < word_end:
        char = text[i]
        if char == "\\":
            i += 2
        elif char in "'\"":
            i = _skip_quoted(text, i)
        elif char in "$@" and text.startswith("(", i + 1):
            i = _skip_parens(text, i + 1)
        elif char == "(":
            return True
        else:
            i += 1
    return False


def _file_default(
    text: str, pos: int, eof_is_eol: bool, first_in_file: bool
) -> Start | None:
    """`@@` alone on a line, as the first statement of a file; else None."""
    end = text.find("\n", pos + 2)
    end = len(text) if end < 0 else end
    rest = text[pos + 2 : end].strip(" \t")
    alone = not rest or rest.startswith("#")
    line_finished = end < len(text) or eof_is_eol
    if first_in_file and alone and line_finished:
        return Start(Mode.P, Tok.FILE_DEFAULT_P, pos + 2)
    return None


def _keyword(text: str, pos: int, eof_is_eol: bool, closer: str = "") -> str:
    """The word at ``pos`` if it is followed by what makes it a keyword, else ''."""
    match = _WORD.match(text, pos)
    if match is None or match.group()[0].isdigit():
        return ""
    end = match.end()
    if end == len(text):
        return match.group() if eof_is_eol else ""
    return match.group() if text[end] in _AFTER_KEYWORD + closer else ""


def _first_word_end(text: str, pos: int) -> int:
    """The end of the first word of a U statement, quotes and escapes respected."""
    plain = _PLAIN_WORD.match(text, pos)
    assert plain is not None  # the pattern matches the empty string
    end = plain.end()
    if text[end : end + 1] not in ("'", '"', "\\", "$", "@"):
        return end  # the common case: a word of ordinary characters
    return _first_word_end_slow(text, end)


def _first_word_end_slow(text: str, pos: int) -> int:
    """Like ``_first_word_end`` for a word with quotes, escapes or `$(`, `@(`."""
    i, n = pos, len(text)
    while i < n and text[i] not in _FIRST_WORD_ENDS:
        char = text[i]
        if char == "\\":
            i += 2
        elif char in "'\"":
            i = _skip_quoted(text, i)
        elif char in "$@" and text.startswith("(", i + 1):
            i = _skip_parens(text, i + 1)
        else:
            i += 1
    return min(i, n)


def _skip_quoted(text: str, start: int) -> int:
    """The end of the quoted string at ``start``, or of its line if it is not closed
    there: the look-ahead stops at the line end (rule 1), and a target of an
    assignment is never a string over two lines."""
    quote = text[start]
    closing = quote * 3 if text.startswith(quote * 3, start) else quote
    i = start + len(closing)
    while i < len(text) and text[i] != "\n":
        if text[i] == "\\" and quote == '"':
            i += 2
        elif text.startswith(closing, i):
            return i + len(closing)
        else:
            i += 1
    return min(i, len(text))


def _skip_parens(text: str, start: int) -> int:
    """The end of the `(…)` at ``start``, or of its line if it is not closed there: like
    quotes, the look-ahead stops at the line end, so that what is before a checkpoint
    depends only on the text before it."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "\n":
            return i
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return i + 1
    return len(text)


def _is_assignment(text: str, word_end: int, eof_is_eol: bool) -> bool:
    """Whether a standalone assignment operator follows the first word."""
    i = word_end
    while i < len(text) and text[i] in " \t":
        i += 1
    if i == word_end:  # `x=5`: no whitespace, the operator is not standalone
        return False
    operator = _ASSIGNMENT.match(text, i)
    if operator is None:
        return False
    end = operator.end()
    if end == len(text):
        return eof_is_eol
    return text[end] in _WHITESPACE


def _bad_target_end(text: str, pos: int, word_end: int, eof_is_eol: bool) -> int:
    """For `a, b = …`, `d[a + b] = …`, `x: int = …` (P2): the end of the target, else 0.

    These need `@ `: the first word ends in `,` or `:`, or opens a `[` it does not
    close, and an assignment operator follows later on the line.
    """
    word = text[pos:word_end]
    open_bracket = word.find("[")
    unbalanced = open_bracket > 0 and word.count("[") > word.count("]")
    if not (word.endswith((",", ":")) or unbalanced):
        return 0
    line_end = text.find("\n", word_end)
    rest = text[word_end : len(text) if line_end < 0 else line_end]
    operator = _LATER_ASSIGNMENT.search(rest)
    if operator is None:
        return 0
    if line_end < 0 and operator.end() == len(rest) and not eof_is_eol:
        return 0  # the operator may still grow: `=` into `==`
    return word_end + operator.start()
