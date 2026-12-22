"""The text inserted for a candidate in its context.

``insertion(cand, ctx)`` gives the text that replaces the buffer from ``start`` to the
end of the context's span. Quoting follows the quote the user opened; a word without
one gets the shortest form that the scanner reads back as the name:

- no special character: as is;
- one special character: a backslash before it;
- whitespace, several specials, or characters no backslash can express (a newline, a
  backquote): `'…'`; with a `'` in the name too, backslashes, or `"…"` when needed.

Inside a g-string (``CmdArg.glob`` is its closer) the quoting never uses the closer
(`"…"` or backslashes in `g'…'`, `'…'` or backslashes in `g"…"`), and a finished file is
followed by nothing: the g-string is not closed, a space would be a blank in it.

An ancestor path is written bare, its backslashes escaped, with no space.

A finished word is closed and followed by one space; a directory (ending with `/`) and
a word that the provider says goes on (``nospace``) are closed with no space, except in
a quote that the user typed, which stays open. A word with a
substitution (its prefix is source text) is never rewritten: only what follows its last
`/` is replaced. In a brace alternative the head typed before it is never
written again, a file gets no space and a name with a `,` is quoted.
"""

import re
from typing import Literal

from xoxo.completion.contexts import (
    CaptureFlags,
    CmdArg,
    CmdName,
    Context,
    EnvAssignVal,
    EnvVar,
    ExportName,
    GlobQualifiers,
    Nothing,
    Program,
    Py,
    PyStrPath,
    Quote,
    Redir,
    User,
)
from xoxo.completion.results import Candidate
from xoxo.syntax.keywords import STATEMENT_KEYWORDS

# Characters that end or change a word wherever they are.
_SPECIAL = frozenset(" \t'\"\\$;&|<>()*?[]{}")
# Characters that are special only at the start of a word.
_SPECIAL_AT_START = frozenset("~#!")
# What a backslash sets off inside a name of an ancestor path.
_ANCESTOR_SPECIAL = _SPECIAL | _SPECIAL_AT_START | {"@"}
# What no backslash can express: a continuation, and the unimplemented backquote.
_NO_BACKSLASH = frozenset("\n`")
# A name with none of these (and not a keyword) is written as it is: the common case,
# checked first (the commands of `$PATH` go through here, F2).
_PLAIN_CHECK = _SPECIAL | _SPECIAL_AT_START | _NO_BACKSLASH | {"@", "=", ":"}
_QUOTES = re.compile(r"'+")
_ENV_ASSIGN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
# A command name that the scanner would take for the start of a Python statement
# (rule 5 of `syntax.starts`; whitespace, `(` and `;` after the keyword are quoted
# anyway).
_KEYWORD_START = re.compile(f"(?:{'|'.join(sorted(STATEMENT_KEYWORDS))})(?::|\\Z)")
# A word that makes the statement Python when it follows the first word.
_ASSIGNMENT_OPERATOR = re.compile(r"(?:[-+*/%@&|^]|//|\*\*|>>|<<)?=")
# Where a word is: the command name, the word after it, or any other.
Place = Literal["command", "second", "argument"]
_TILDE_PREFIX = re.compile(r"~[^/\s]*/")


def insertion(cand: Candidate, ctx: Context) -> tuple[str, int]:
    """The text to insert for ``cand`` and the buffer offset where it starts."""
    match ctx:
        case CmdName():
            if cand.kind == "keyword" and not ctx.quote:
                return cand.name + " ", ctx.span.start
            return _word(cand, ctx, "command")
        case CmdArg() if cand.kind == "ancestor":
            return _ancestor_word(cand.name), ctx.span.start
        case CmdArg():
            return _word(cand, ctx, "second" if ctx.index == 1 else "argument")
        case Redir() | EnvAssignVal():
            return _word(cand, ctx, "argument")
        case EnvVar(braced=braced, span=span):
            return cand.name + ("}" if braced else ""), span.start
        case User(span=span):
            return cand.name + "/", span.start
        case Program(span=span):
            return cand.name + " ", span.start
        case CaptureFlags(span=span) | GlobQualifiers(span=span):
            return cand.name, span.start
        case Py(span=span) | ExportName(span=span):
            return cand.name, span.start
        case PyStrPath(prefix, quote, span):
            return _python_string(cand, prefix, quote, span.start)
        case Nothing():
            raise ValueError("nothing to insert in a context without candidates")
    raise AssertionError(ctx)


# --- U words -----------------------------------------------------------------------


def _ancestor_word(value: str) -> str:
    r"""An ancestor path (`\my dir\x`) as a bare word: each backslash escaped, and one
    more at the end unless the path ends at the root (`\\x\\/`), so that Enter runs it
    and Tab adds a level."""
    names = value[1:].split("\\")
    word = "".join(
        "\\\\" + "".join("\\" + c if c in _ANCESTOR_SPECIAL else c for c in name)
        for name in names
    )
    return word if names[-1] == "/" else word + "\\\\"


def _word(
    cand: Candidate, ctx: CmdName | CmdArg | Redir | EnvAssignVal, place: Place
) -> tuple[str, int]:
    """A name for the word of ``ctx``, whose typed part is ``ctx.prefix``."""
    prefix, quote, start, raw = ctx.prefix, ctx.quote, ctx.span.start, ctx.raw
    brace = ctx.brace_head if isinstance(ctx, CmdArg) else None
    glob = ctx.glob if isinstance(ctx, CmdArg) else ""
    is_path = cand.kind in ("file", "dir")
    value = ctx.value_start if isinstance(ctx, CmdArg) and is_path else 0
    slash = max(prefix.rfind("/") + 1, value) if is_path else 0  # `--opt=` stays
    name = cand.name + ("/" if cand.kind == "dir" else "")
    # In a brace alternative the text before `base` was typed outside the span: it is
    # never written again (`a/b{c,d` completes `bd…` as `d…`).
    base = brace or 0
    if raw:
        # Source text: keep it up to the last `/` and the quote that is open there.
        begin = max(slash, _opener_end(prefix, quote)) if quote else slash
        name = name[max(0, base - begin) :]
        opener, body = _in_context(
            name,
            quote,
            start_of_word=False,
            place="argument",
            brace=brace,
            glob=glob,
        )
        text = _finish(opener + body, opener, cand, quote, brace, bool(glob))
        return text, start + max(begin, base) - base
    # A value: the whole word is written again, with the directory typed so far.
    full, head = (prefix[base:slash] if slash >= base else "") + name, ""
    if slash < base:
        full = name[base - slash :]
    tilde_at = value if value else 0
    if brace is not None:
        real_tilde = isinstance(ctx, CmdArg) and ctx.home
    else:
        real_tilde = (
            isinstance(ctx, CmdArg) and ctx.value_tilde if value else ctx.word.tilde
        )
    if not quote and real_tilde and tilde_at >= base:
        tilde = _TILDE_PREFIX.match(full, tilde_at - base)
        if tilde:  # a real `~` stays unquoted, after the `--opt=` that precedes it
            cut = tilde_at - base
            head, full = full[:cut] + tilde.group(), full[tilde.end() :]
    opener, body = _in_context(
        full,
        quote,
        start_of_word=not head and not base,
        place=place,
        brace=brace,
        glob=glob,
    )
    text = head + (quote or opener) + body
    return _finish(text, opener, cand, quote, brace, bool(glob)), start


def _finish(
    text: str,
    opener: str,
    cand: Candidate,
    quote: Quote,
    brace: int | None,
    glob: bool = False,
) -> str:
    """Close the quote and add a space after a finished word. A directory, and a word
    that the provider says goes on (``nospace``) or that is in a brace alternative
    (the brace is still open), keep a quote that the user typed open; one that this
    insertion opened is closed, with no space. In a g-string (``glob``) a file is
    followed by no space either."""
    closer = quote or (opener[:1] if opener[:1] in ("'", '"') else "")
    if cand.kind == "dir" or cand.nospace or brace is not None or glob:
        return text if quote else text + closer
    return text + closer + " "


def _in_context(
    name: str,
    quote: Quote,
    *,
    start_of_word: bool,
    place: Place,
    brace: int | None = None,
    glob: str = "",
) -> tuple[str, str]:
    """``name`` as an opener (a quote to open, or empty) and the text after it."""
    if quote in ("'", "'''"):
        # A run of `'` leaves the quote, is written escaped, and enters it again.
        return "", _QUOTES.sub(lambda run: quote + "\\'" * len(run[0]) + quote, name)
    if quote in ('"', '"""'):
        return "", _escape_double(name)
    return _bare(
        name,
        start_of_word=start_of_word,
        place=place,
        brace=brace is not None,
        glob=glob,
    )


def _bare(
    name: str,
    *,
    start_of_word: bool,
    place: Place,
    brace: bool = False,
    glob: str = "",
) -> tuple[str, str]:
    """``name`` in a word with no quote open: ``(opener, text)``, the opener being the
    quote that the text opens (the closer is the same character). In a brace
    alternative a `,` would split it: the name is quoted. ``glob``: the closer of the
    g-string the word is in, which no quote of the result may be."""
    if brace and "," in name:
        if "'" not in name and glob != "'":
            return "'", name
        return '"', _escape_double(name)
    if _PLAIN_CHECK.isdisjoint(name) and name not in STATEMENT_KEYWORDS:
        return "", name
    marks = [
        i
        for i, char in enumerate(name)
        if char in _SPECIAL
        or (char == "@" and name.startswith("(", i + 1))
        or (i == 0 and start_of_word and char in _SPECIAL_AT_START)
        or (char == "~" and i > 0 and name[i - 1] == "=")  # a tilde prefix (59)
        or (i == 0 and place == "command" and char == "@")  # `@ ` and `@name` start P
        or (
            i == 0 and start_of_word and char in "@=" and name[1:2].isidentifier()
        )  # `@x`, `=x`
    ]
    unescapable = (
        any(char in _NO_BACKSLASH for char in name)
        or (start_of_word and place == "command" and bool(_ENV_ASSIGN.match(name)))
        or (start_of_word and place == "command" and bool(_KEYWORD_START.match(name)))
        or (
            start_of_word
            and place == "second"
            and bool(_ASSIGNMENT_OPERATOR.fullmatch(name))
        )
    )
    if not marks and not unescapable:
        return "", name
    if "'" not in name and glob != "'":
        spaced = any(char in " \t" for char in name)
        if unescapable or spaced or len(marks) > 1:
            return "'", name
    if not unescapable or glob == '"':  # (no way out for a `'` and a newline)
        chars = list(name)
        for i in reversed(marks):
            chars.insert(i, "\\")
        return "", "".join(chars)
    return '"', _escape_double(name)


def _escape_double(name: str) -> str:
    """``name`` inside `"…"` or `\"\"\"…\"\"\"`: backslash before `\\ " $` and `@(`."""
    out = re.sub(r'([\\"$])', r"\\\1", name)
    return out.replace("@(", "\\@(")


def _opener_end(raw: str, quote: Quote) -> int:
    """Where the text inside the quote that is open at the end of ``raw`` starts."""
    end = len(raw)
    while (i := raw.rfind(quote, 0, end)) >= 0:
        backslashes = len(raw[:i]) - len(raw[:i].rstrip("\\"))
        if quote[0] == "'" or backslashes % 2 == 0:
            return i + len(quote)
        end = i
    return 0


# --- Python strings ----------------------------------------------------------------


def _python_string(
    cand: Candidate, prefix: str, quote: str, start: int
) -> tuple[str, int]:
    """A path inside a Python literal: only what follows the last `/` is replaced; the
    literal is never closed."""
    name = cand.name + ("/" if cand.kind == "dir" else "")
    return _python_escape(name, quote), start + prefix.rfind("/") + 1


_SHORT_ESCAPES = {"\n": "\\n", "\r": "\\r", "\t": "\\t"}


def _python_escape(name: str, quote: str) -> str:
    out: list[str] = []
    for char in name:
        if char in ("\\", quote):
            out.append("\\" + char)
        elif char in _SHORT_ESCAPES:
            out.append(_SHORT_ESCAPES[char])
        elif char.isprintable():
            out.append(char)
        else:
            code = ord(char)
            width = "x%02x" if code < 0x100 else "u%04x" if code < 0x10000 else "U%08x"
            out.append("\\" + width % code)
    return "".join(out)
