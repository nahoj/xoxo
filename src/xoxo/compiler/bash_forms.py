"""What a bash user types out of habit: one message and one hint.

``explain`` runs on an error path only, after parsing or lowering raised: it reads the
source line that holds the error and, when a statement of it (also one inside a body,
`( … )` etc.) has the shape of a bash form, returns an error at the same span with the
form's message and hint. It also reads the next non-blank line (bash's `do`/`then` on
its own line) and the lines above (a `case` whose pattern line holds the error, and the
brackets still open). Anything else comes back unchanged, so a line
that is not a bash form keeps its report. It never changes what compiles. Standard
library and ``syntax`` only.
"""

import ast
import re
from collections.abc import Callable, Iterator
from typing import NamedTuple

from xoxo.syntax import Diagnostic, SourceFile, Span, XoxoSyntaxError
from xoxo.syntax.keywords import HEADER_KEYWORDS, STATEMENT_KEYWORDS

__all__ = ["COMMAND_HINT", "explain", "extglob_hint"]

# The hint of the effect rule, and of a command in a block that is not Python.
COMMAND_HINT = "prefix with `$ ` to run it as a command"

# What a recogniser returns: (message, hint) and, when the bash word is not at the
# error's own span, the span of that word as (start, end) offsets in the source.
Found = tuple[str, str | None, tuple[int, int] | None]

# A statement recogniser: (the error's line, where the statement starts, the next
# non-blank line stripped).
Recogniser = Callable[[str, int, str], Found | None]

_NAME = r"[A-Za-z_]\w*"
_OPEN, _CLOSE = "([{", ")]}"


def explain(error: XoxoSyntaxError) -> XoxoSyntaxError:
    """``error`` with the message and hint of the bash form its line looks like, else
    ``error`` itself."""
    src, span = error.src, error.diagnostic.span
    if not 0 <= span.start <= len(src.text):
        return error
    line_no, col = src.line_col(span.start)
    line = src.line_text(line_no)
    line_start = span.start - col
    found = (
        _anchored(line, col)
        or _statement(src, line_no, col)
        or _case_pattern_line(src, line_no)
    )
    if found is None:
        return _command_in_block(error, src, line_no, line, col)
    message, hint, where = found
    new = Span(line_start + where[0], line_start + where[1]) if where else span
    return XoxoSyntaxError(Diagnostic(new, message, hint), src)


def _command_in_block(
    error: XoxoSyntaxError, src: SourceFile, line_no: int, line: str, col: int
) -> XoxoSyntaxError:
    """``error`` with the `$ ` hint when its line looks like a command written in
    Python mode (`for i in range(2): echo hi`), else ``error``. Python's message and
    the span stay."""
    diagnostic = error.diagnostic
    if not diagnostic.message.startswith("invalid syntax"):
        return error
    if not _statement_start_line(src, line_no):
        return error
    for start in _command_starts(src, line_no, col):
        if _command_like(line, start, col) or _subshell_like(line, start):
            return XoxoSyntaxError(
                Diagnostic(diagnostic.span, diagnostic.message, COMMAND_HINT), src
            )
    return error


def _statement_start_line(src: SourceFile, line_no: int) -> bool:
    """The line begins a statement: no bracket is open before it and the previous line
    does not end with a backslash."""
    before = src.line_text(line_no - 1) if line_no > 1 else ""
    if before.rstrip(" \t").endswith("\\"):
        return False
    return _open_brackets(src, line_no) == 0


def _open_brackets(src: SourceFile, line_no: int) -> int:
    """How many brackets are open before line ``line_no``, outside quotes and
    comments."""
    before = "\n".join(src.line_text(n) for n in range(1, line_no))
    quote = ""
    depth = 0
    i = 0
    while i < len(before):
        char = before[i]
        if quote:
            if char == "\\" and quote == '"':
                i += 1
            elif char == quote:
                quote = ""
        elif char in "'\"":
            quote = char
        elif char == "\\":
            i += 1
        elif char == "#" and (i == 0 or before[i - 1] in " \t\n"):
            i = before.find("\n", i)  # a comment: its brackets open nothing
            if i < 0:
                break
        elif char in _OPEN:
            depth += 1
        elif char in _CLOSE:
            depth = max(depth - 1, 0)
        i += 1
    return depth


def _command_starts(src: SourceFile, line_no: int, col: int) -> list[int]:
    """Where a statement may start on line ``line_no`` at or before ``col``, also in a
    body: ``_spans``, and the word after a `: ` of a statement whose first word is a
    compound header or clause word."""
    line = src.line_text(line_no)
    starts = []
    for first, end in _spans(src, line_no, col):
        starts.append(first)
        head = re.compile(r"\w+").match(line, first)
        if head and head[0] in HEADER_KEYWORDS:
            for i, char in _top_level(line[first:end]):
                if char == ":" and line[first + i + 1 : first + i + 2] == " ":
                    after = _word_at(line, first + i + 1)
                    if after <= col and after < end:
                        starts.append(after)
    return starts


_COMMAND_WORD = re.compile(r"[\w./~+-]+")
_PATH_START = ("./", "../", "~/", "/")


_COMMAND_AND_WORD = re.compile(
    r"\s*[\w./~+-]+\s+(?!(?:and|as|for|if|in|is|not|or)\b)(?:-{0,2}\w|[./~$])"
)


def _subshell_like(line: str, start: int) -> bool:
    """A subshell or a group at ``start``, first on a line of a block or after a
    header's colon, where Python reads it: it holds a `;`, or a command and a word."""
    before = line[:start]
    if not before or (before.strip() and not before.rstrip().endswith(":")):
        return False
    for opener, closer, _ in _bodies(line)[0]:
        if opener == start:
            inner = line[opener + 1 : closer]
            return (
                any(char == ";" for _, char in _top_level(inner))
                or _COMMAND_AND_WORD.match(inner) is not None
            )
    return False


def _command_like(line: str, start: int, col: int) -> bool:
    """A command-like word at ``start`` followed by shell words up to ``col``."""
    word = _COMMAND_WORD.match(line, start)
    if not word or word[0] in STATEMENT_KEYWORDS:
        return False
    if col == start:
        return word[0].startswith(_PATH_START)
    end = word.end()
    if col < end or line[end : end + 1] not in (" ", "\t"):
        return False
    return re.fullmatch(r"[\w./~+\s-]*", line[end:col]) is not None


# ---------------------------------------------------------------- source scanning


def _top_level(text: str) -> Iterator[tuple[int, str]]:
    """(index, char) of every character outside quotes and brackets."""
    quote = ""
    depth = 0
    i = 0
    while i < len(text):
        char = text[i]
        if quote:
            if char == "\\" and quote == '"':
                i += 1
            elif char == quote:
                quote = ""
        elif char in "'\"":
            quote = char
        elif char == "\\":
            i += 1
        elif char in _OPEN:
            depth += 1
        elif char in _CLOSE:
            depth = max(depth - 1, 0)
        elif depth == 0:
            yield i, char
        i += 1


def _starts(line: str, col: int) -> list[int]:
    """Where a statement may start on ``line`` at or before ``col``, latest first: the
    first word and the word after each top-level ``;``."""
    starts = [len(line) - len(line.lstrip())]
    for i, char in _top_level(line):
        if char == ";":
            after = i + 1
            while after < len(line) and line[after] == " ":
                after += 1
            starts.append(after)
    return [s for s in reversed(starts) if s <= col]


class _Bracket(NamedTuple):
    """An open bracket of a line: where it is, its closer, and where the statements of
    the body it opens start (None: it opens no body)."""

    opener: int
    closer: str
    starts: list[int] | None


def _opens_body(line: str, i: int, outer: _Bracket | None) -> bool:
    """Whether the bracket at ``line[i]`` opens a body: `$(`, `<(`, `![`, `${ ` etc.,
    or `(` and `{ ` where a command may start."""
    char, previous, following = line[i], line[i - 1 : i], line[i + 1 : i + 2]
    if char == "{" and following not in ("", " ", "\t"):
        return False
    if previous and previous in {"(": "$<!", "[": "$!", "{": "$"}[char]:
        return True
    before = line[:i].rstrip()
    if char == "[":
        return False
    if before.endswith(("(", "{")):
        return outer is not None and outer.starts is not None
    return not before or before.endswith((";", "|", "&", "!", ":"))


def _bodies(line: str) -> tuple[list[tuple[int, int, list[int]]], list[int]]:
    """The bodies opened on ``line``, as (opener, closer or the line's end, statement
    starts), and where the line closes brackets that it did not open. The `)` of a
    `case` pattern in a body closes nothing."""
    bodies: list[tuple[int, int, list[int]]] = []
    strays: list[int] = []
    stack: list[_Bracket] = []
    quote = ""
    i = 0
    while i < len(line):
        char = line[i]
        if quote:
            if char == "\\" and quote == '"':
                i += 1
            elif char == quote:
                quote = ""
        elif char in "'\"":
            quote = char
        elif char == "\\":
            i += 1
        elif char in _OPEN:
            body = _opens_body(line, i, stack[-1] if stack else None)
            starts = [_word_at(line, i + 1)] if body else None
            stack.append(_Bracket(i, _CLOSE[_OPEN.index(char)], starts))
        elif char in _CLOSE:
            if not stack:
                strays.append(i)
            elif stack[-1].closer == char and not (
                char == ")" and _ends_case_pattern(line, stack[-1], i)
            ):
                opened = stack.pop()
                if opened.starts is not None:
                    bodies.append((opened.opener, i, opened.starts))
        elif char == ";" and stack and stack[-1].starts is not None:
            stack[-1].starts.append(_word_at(line, i + 1))
        i += 1
    bodies += [(b.opener, len(line), b.starts) for b in stack if b.starts is not None]
    return bodies, strays


def _ends_case_pattern(line: str, bracket: _Bracket, i: int) -> bool:
    """The `)` at ``line[i]`` is a pattern's: since a statement start of the body of
    ``bracket``, a ``case WORD in`` has no ``esac`` yet."""
    return any(
        _CASE_HEAD.match(line, start, i) and not _ESAC.search(line, start, i)
        for start in bracket.starts or ()
    )


def _word_at(line: str, i: int) -> int:
    """The first non-blank at or after ``i``."""
    return len(line) - len(line[i:].lstrip())


def _spans(src: SourceFile, line_no: int, col: int) -> list[tuple[int, int]]:
    """(start, end) of the statements of line ``line_no`` that may hold ``col``, latest
    first: those of the line itself (``_starts``) and those of the bodies open at
    ``col``, which end at the body's closer. So do the line's own when a body opened
    above closes on it."""
    line = src.line_text(line_no)
    bodies, strays = _bodies(line)
    if strays and not _open_brackets(src, line_no):
        strays = []
    found: dict[int, int] = {}
    for start in _starts(line, col):
        # not a `case`, whose patterns have a `)`
        cut = not line.startswith("case ", start)
        closers = (c for c in strays if cut and c >= start)
        found[start] = next(closers, len(line))
    for opener, closer, starts in bodies:
        if opener < col <= closer:
            found.update((start, closer) for start in starts if start <= col)
    return sorted(found.items(), reverse=True)


def _split_at(text: str, keyword: str) -> tuple[str, str] | None:
    """``text`` cut at the first top-level ``; KEYWORD`` into (before, after the
    keyword), or None. A python header's own colon before it means Python wrote it."""
    for i, char in _top_level(text):
        if char == ";":
            match = re.match(rf";\s*{keyword}\b", text[i:])
            if match:
                before = text[:i].strip()
                if _header_colon(before):
                    return None
                return before, text[i + match.end() :]
    return None


def _header_colon(text: str) -> bool:
    """A top-level ``:`` followed by a blank or the end: a Python header, not bash."""
    return any(
        char == ":" and (i + 1 == len(text) or text[i + 1] == " ")
        for i, char in _top_level(text)
    )


def _next_line(src: SourceFile, line_no: int) -> str:
    """The next non-blank line after ``line_no``, stripped; empty when there is none."""
    for number in range(line_no + 1, src.line_count + 1):
        text = src.line_text(number).strip()
        if text:
            return text
    return ""


def _opens(next_line: str, keyword: str) -> re.Match[str] | None:
    """``next_line`` is ``do``/``then`` alone or followed by a blank or ``;``."""
    return re.match(rf"{keyword}(?=$|[\s;])", next_line)


def _first_command(text: str) -> str:
    """The text up to the first top-level ``;`` or ``}``, stripped."""
    for i, char in _top_level(text):
        if char in ";}":
            return text[:i].strip()
    return text.strip()


# ---------------------------------------------------------------- recognisers


def _anchored(line: str, col: int) -> Found | None:
    """The forms that sit at the error's own position."""
    rest = line[col:]
    if rest.startswith("`") and (col == 0 or not line[col - 1].isalnum()):
        end = line.find("`", col + 1)
        if end > col + 1:
            return (
                "backquotes are reserved: command substitution is `$(…)`",
                f"$({line[col + 1 : end].strip()})",
                None,
            )
    if rest.startswith("<<") and not rest.startswith("<<<"):
        match = re.match(rf"<<-?\s*(?:{_NAME}|'[^']*'|\"[^\"]*\")", rest)
        if match:
            before = line[:col].strip()
            command = f"{before} " if before else ""
            return (
                "there are no heredocs",
                f'{command}<<< """…"""  (a triple-quoted string may span lines)',
                (col, col + match.end()),
            )
    match = re.match(rf"\$\{{#({_NAME})\}}", rest)
    if match:
        return (
            "`${#NAME}` is bash's length",
            f"@(len(${match[1]}))",
            (col, col + match.end()),
        )
    return None


def _statement(src: SourceFile, line_no: int, col: int) -> Found | None:
    line, next_line = src.line_text(line_no), _next_line(src, line_no)
    for start, end in _spans(src, line_no, col):
        # what a body's closer ends goes on on no other line
        after = next_line if end == len(line) else ""
        for recogniser in _STATEMENT_FORMS:
            found = recogniser(line[:end].rstrip(), start, after)
            if found:
                return found
    return None


_QUOTED = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"")


def _bracket(text: str, opening: str, closing: str) -> str | None:
    """What is inside ``text`` when it is one `opening … closing` bracket alone (not
    `[ a ] and [ b ]`), else None."""
    if (
        text.startswith(opening + " ")
        and text.endswith(" " + closing)
        and next(_top_level(text), None) is None
    ):
        return text[len(opening) : -len(closing)].strip()
    return None


def _condition(text: str) -> str:
    """The command a bash condition stands for, as it follows the keyword in a hint:
    `$ test …` for `[ … ]` (the `[` program is `test`), else `$ ` and the text, a
    `[[ … ]]` being a command of xoxo (decision 165)."""
    inner = _bracket(text, "[", "]")
    return "$ " + text if inner is None else f"$ test {inner}"


def _bash_condition(text: str) -> bool:
    """``text`` is a `[ … ]` or `[[ … ]]` condition: bash's shape."""
    return _bracket(text, "[", "]") is not None or (
        _bracket(text, "[[", "]]") is not None
    )


_BRACE_WORD = re.compile(r"\{[^{}\s]*(?:\.\.|,)[^{}\s]*\}")
_INT_RANGE = re.compile(r"\{(-?\d+)\.\.(-?\d+)\}")


def _brace_list(rest: str) -> bool:
    """``rest`` is one word with an unquoted brace expansion (`{1..3}`, `{a,b}`)."""
    unquoted = _QUOTED.sub("x", rest)
    return len(rest.split()) == 1 and _BRACE_WORD.search(unquoted) is not None


def _items(rest: str) -> str:
    """The list of a `for` in a hint: `range(A, B + 1)` for exactly `{A..B}` with
    integers `A <= B`, else `…`."""
    match = _INT_RANGE.fullmatch(rest.strip())
    if match and int(match[1]) <= int(match[2]):
        return f"range({int(match[1])}, {int(match[2]) + 1})"  # `{01..3}`: not `01`
    return "…"


def _bash_rest(rest: str, next_line: str) -> bool:
    """``rest`` of a `for … in`/`while` header that is the last line of the source and
    has no colon: bash's shape (two or more words, an unquoted `*` or `?`, or one brace
    word) and not Python's (it does not parse as an expression, a brace word apart: a
    colon is missing either way)."""
    rest = rest.strip()
    if next_line or _header_colon(rest):
        return False
    if _brace_list(rest):
        return True
    try:
        ast.parse(rest, mode="eval")
    except SyntaxError:
        pass
    else:
        return False
    return len(rest.split()) >= 2 or any(c in "*?" for _, c in _top_level(rest))


def _for(line: str, start: int, next_line: str) -> Found | None:
    match = re.match(rf"for\s+({_NAME})\s+in\b(.*)", line[start:])
    if not match:
        return None
    cut = _split_at(match[2], "do")
    items = match[2]
    if cut is not None:
        items = cut[0]
        body = _first_command(cut[1])
    elif not _header_colon(match[2]) and (opens := _opens(next_line, "do")):
        body = _first_command(next_line[opens.end() :].lstrip("; "))
    elif _bash_rest(match[2], next_line):
        body = ""
    else:
        return None
    name = match[1]
    body = re.sub(rf"\$\{{{name}\}}|\${name}\b", f"@({name})", body)
    return (
        "bash's `for … do … done` is not xoxo",
        f"for {name} in {_items(items)}: $ {body or '…'}",
        None,
    )


def _for_arithmetic(line: str, start: int, next_line: str) -> Found | None:
    """``for (( i=0; i<3; i++ )); do``: bash's counting loop."""
    match = re.match(r"for\s*(\(\(.*)", line[start:])
    if not match:
        return None
    cut = _split_at(match[1], "do")
    if cut is None and (
        _header_colon(match[1])
        or not _opens(next_line, "do")
        or next(_top_level(match[1].strip()), None) is not None
    ):
        return None
    head = match[1] if cut is None else cut[0]
    name = re.match(r"\(\(\s*(\w+)\s*=(?!=)", head)
    return (
        "bash's `for … do … done` is not xoxo",
        f"for {name[1] if name else 'i'} in range(…): …",
        None,
    )


def _while(line: str, start: int, next_line: str) -> Found | None:
    match = re.match(r"while\s+(.*)", line[start:])
    if not match:
        return None
    cut = _split_at(match[1], "do")
    if cut is not None:
        condition = cut[0]
    elif (
        not _header_colon(match[1])
        and (_opens(next_line, "do") or _bash_condition(match[1].strip()))
    ) or _bash_rest(match[1], next_line):
        condition = match[1].strip()
    else:
        return None
    if not condition:
        return None
    return (
        "bash's `while … do … done` is not xoxo",
        f"while {_condition(condition)}: …",
        None,
    )


def _if(line: str, start: int, next_line: str) -> Found | None:
    match = re.match(r"(if|elif)\s+(.*)", line[start:])
    if not match:
        return None
    cut = _split_at(match[2], "then")
    if cut is not None:
        condition = cut[0]
    elif not _header_colon(match[2]) and (
        _opens(next_line, "then") or _bash_condition(match[2].strip())
    ):
        condition = match[2].strip()
    else:
        return None
    if not condition:
        return None
    return (
        "bash's `if … then … fi` is not xoxo",
        f"{match[1]} {_condition(condition)}: …",
        None,
    )


_CASE_WORD = r"[\w.*?-]+"
_CASE_PATTERN = rf"\(?\s*({_CASE_WORD})\s*\)"
_CASE_HEAD = re.compile(r"case\s+(\S+)\s+in\b(.*)")
_ESAC = re.compile(r"\besac\b")
_CASE_LOOKBACK = 50


def _case_found(word: str, label: str) -> Found:
    word = re.sub(r"^[\"']?\$\{?(\w+)\}?[\"']?$", r"\1", word)
    return (
        "bash's `case … esac` is not xoxo",
        f'`match {word}:` then `case "{label}": …` on the next lines',
        None,
    )


def _case(line: str, start: int, next_line: str) -> Found | None:
    match = _CASE_HEAD.match(line[start:])
    if not match:
        return None
    pattern = re.match(r"\s*" + _CASE_PATTERN, match[2])
    return _case_found(match[1], pattern[1] if pattern else "…")


def _case_pattern_line(src: SourceFile, line_no: int) -> Found | None:
    """The error is on a pattern line of a multi-line ``case``: a pattern, and a
    ``case WORD in`` line above with no ``esac`` between."""
    pattern = re.match(_CASE_PATTERN, src.line_text(line_no).strip())
    if not pattern:
        return None
    for number in range(line_no - 1, max(line_no - 1 - _CASE_LOOKBACK, 0), -1):
        text = src.line_text(number).strip()
        if text == "esac":
            return None
        head = _CASE_HEAD.match(text)
        if head:
            return _case_found(head[1], pattern[1])
    return None


def _function(line: str, start: int, next_line: str) -> Found | None:
    match = re.match(
        rf"(?:function\s+({_NAME})\s*(?:\(\s*\))?|({_NAME})\s*\(\s*\))\s*\{{(.*)",
        line[start:],
    )
    if not match:
        return None
    name = match[1] or match[2]
    body = _first_command(match[3])
    return (
        "bash's function definition is not xoxo",
        f"def {name}(): $ {body or '…'}",
        None,
    )


def _type(line: str, start: int, next_line: str) -> Found | None:
    segment = _first_command(line[start:])
    match = re.match(r"type\s+(.+)", segment)
    if not match or "=" in match[1]:
        return None
    words = [w for w in match[1].split() if not w.startswith("-")]
    name = words[0] if words else "NAME"
    return (
        "`type` starts a Python type alias, not bash's lookup",
        f"`which {name}` says what a name runs",
        (start, start + 4),
    )


_STATEMENT_FORMS: tuple[Recogniser, ...] = (
    _for,
    _for_arithmetic,
    _while,
    _if,
    _case,
    _function,
    _type,
)


# ------------------------------------------------------ a form that fails at run time

# `*.@(py|md)`: valid Python (`py | md`), so the failure is a NameError, not a
# compile error, and `explain` never sees it.
_EXTGLOB = re.compile(rf"@\(\s*({_NAME}(?:\s*\|\s*{_NAME})+)\s*\)")


def extglob_hint(line: str, name: str) -> str | None:
    """The hint for a NameError on ``name`` raised by a source ``line`` that holds an
    extended glob (`*.@(py|md)`: a glob character and `@(a|b)` in one word), else None.
    Pure: it reads the text only."""
    for match in _EXTGLOB.finditer(line):
        if name not in re.split(r"\s*\|\s*", match[1]):
            continue
        # the word around the match: blanks inside the parentheses do not end it
        start = max(line.rfind(blank, 0, match.start()) for blank in " \t") + 1
        ends = [i for blank in " \t" if (i := line.find(blank, match.end())) >= 0]
        word = (
            line[start : match.start()]
            + line[match.end() : min(ends, default=len(line))]
        )
        if re.search(r"[*?\[]", word):
            return (
                "xoxo has no extended globs, and `@(…)` is Python: use braces "
                "(`*.{py,md}`), one glob per pattern, or `Path.glob`"
            )
    return None


def at_name_hint(line: str, name: str) -> str | None:
    """The hint for a NameError on ``name`` raised by a source ``line`` that holds the
    word `@name` or `@name(…)` (the value of a Python name), else None: the user
    may have meant the text. Pure: it reads the text only."""
    if re.search(rf"(?:^|[\s'\"]){re.escape('@' + name)}(?!\w)", line) is None:
        return None
    return f"`@{name}` is the value of `{name}`; for the text, quote it: `'@{name}'`"
