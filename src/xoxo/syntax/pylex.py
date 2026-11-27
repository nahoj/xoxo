"""Lexing of Python string literals.

The scanner uses this to find where a Python string ends, so that quotes and brackets
inside strings never confuse the modes. The rules are the newest Python's
(PEP 701, PEP 750; an older `ast.parse` then rejects a t-string): f-strings and
t-strings may nest strings, reuse their own quote and hold replacement fields inside
the fields' format specs. They are fixed here, not taken from the running interpreter,
so that the mode of the text after a string never depends on the Python version.

The p prefixes (`p"…"`, `pr"…"`, `pf"…"`) are xonsh's path literals and P's only: they
are not Python's, and a name glued to a quote is a syntax error in Python, so no valid
Python changes its meaning.
"""

import re
from dataclasses import dataclass

# Valid string prefixes, lowercase. Python accepts any letter case.
PREFIXES = frozenset({"r", "b", "u", "f", "t", "rb", "br", "fr", "rf", "tr", "rt"})
# The p prefixes: one lowercase `p` with `r`, `f`, `rf` or `fr` (any letter case, any
# order). Every prefix xonsh takes, and the orders its regex forgets (`prf`, `pfr`).
PATH_PREFIXES = frozenset(
    base[:i] + "p" + base[i:]
    for base in ("", "r", "f", "rf", "fr")
    for i in range(len(base) + 1)
)
# The g prefixes (g-strings, decision 154): `g`, `gp` or `pg`, lowercase. A g-string is
# no Python string: `string_start` does not take them; `glob_start` and the scanner of
# P (`scan_p`) and of words (`scan_u`) read them.
GLOB_PREFIXES = frozenset({"g", "gp", "pg"})
# The same with one `f` or `F` at any place: refused, with a message of their own.
GLOB_FIELD_PREFIXES = frozenset(
    base[:i] + f + base[i:]
    for base in GLOB_PREFIXES
    for f in "fF"
    for i in range(len(base) + 1)
)
_PREFIXES_OR_NONE = PREFIXES | {""}
_FORMATTED = frozenset("ft")

_IDENTIFIER = re.compile(r"[^\W\d]\w*")
_PREFIX_LETTERS = re.compile(r"[A-Za-z]{0,3}")

# The body of a one-line literal up to its closing quote, a newline or the end of the
# text: runs of ordinary characters and backslash pairs (a backslash may precede a
# newline or a quote).
_ONE_LINE_BODY = {
    "'": re.compile(r"[^'\\\n]*(?:\\[\s\S][^'\\\n]*)*"),
    '"': re.compile(r'[^"\\\n]*(?:\\[\s\S][^"\\\n]*)*'),
}
# The body of a triple-quoted literal up to its closing quotes: a single or double
# quote character that does not start the closing triple belongs to the body.
_TRIPLE_BODY = {
    "'": re.compile(r"(?:[^'\\]+|\\[\s\S]|'(?!''))*"),
    '"': re.compile(r'(?:[^"\\]+|\\[\s\S]|"(?!""))*'),
}


@dataclass(frozen=True, slots=True)
class Field:
    """An outermost replacement field ``{…}`` of an f-string or t-string."""

    start: int  # offset of the `{`
    expr_end: int  # end of the expression: where `!conv`, `:spec` or `}` begins
    end: int  # offset just past the `}`; ``len(text)`` when unclosed
    closed: bool


@dataclass(frozen=True, slots=True)
class StringScan:
    """Where a Python string literal ends and what it contains."""

    start: int  # offset of the prefix, or of the opening quote when there is none
    prefix: str  # as written (`rB`, `f`, or empty)
    quote: str  # `'`, `"`, `'''` or `\"\"\"`
    end: int  # just past the closing quote; see ``closed``
    closed: bool  # False: the text ended, or a one-line literal hit a newline
    fields: tuple[Field, ...] = ()  # outermost replacement fields of an f/t-string

    @property
    def body_start(self) -> int:
        """Offset just after the opening quote."""
        return self.start + len(self.prefix) + len(self.quote)

    @property
    def raw(self) -> bool:
        return "r" in self.prefix.lower()

    @property
    def path(self) -> bool:
        """A p-string (`p"…"`, `pf"…"`): its value is a path."""
        return "p" in self.prefix

    @property
    def is_bytes(self) -> bool:
        return "b" in self.prefix.lower()

    @property
    def formatted(self) -> bool:
        """An f-string or t-string: it has replacement fields."""
        return not _FORMATTED.isdisjoint(self.prefix.lower())


def string_start(text: str, pos: int) -> int | None:
    """If a string literal starts at ``pos``, the offset of its opening quote."""
    prefix = _PREFIX_LETTERS.match(text, pos)
    assert prefix is not None  # the pattern matches the empty string
    quote_at = prefix.end()
    if quote_at >= len(text) or text[quote_at] not in "'\"":
        return None
    letters = prefix.group()
    lowered = letters.lower()
    if lowered not in _PREFIXES_OR_NONE and not (
        lowered in PATH_PREFIXES and "P" not in letters
    ):
        return None
    return quote_at


def glob_start(text: str, pos: int) -> int | None:
    """If a g-string starts at ``pos`` (a g prefix, with or without an `f`, glued to a
    quote), the offset of its opening quote."""
    prefix = _PREFIX_LETTERS.match(text, pos)
    assert prefix is not None  # the pattern matches the empty string
    quote_at = prefix.end()
    if quote_at >= len(text) or text[quote_at] not in "'\"":
        return None
    letters = prefix.group()
    if letters in GLOB_PREFIXES or letters in GLOB_FIELD_PREFIXES:
        return quote_at
    return None


def scan_py_string(text: str, pos: int) -> StringScan | None:
    """Lex the string literal that starts at ``pos`` (its prefix or its quote).

    Returns None when no literal starts there. An unclosed literal ends at the end of
    the text, or, for a one-line literal, at the newline that makes it invalid.
    """
    quote_at = string_start(text, pos)
    if quote_at is None:
        return None
    prefix = text[pos:quote_at]
    char = text[quote_at]
    quote = char * 3 if text.startswith(char * 3, quote_at) else char
    body = quote_at + len(quote)
    scan = StringScan(pos, prefix, quote, body, False)
    if scan.formatted:
        end, closed, fields = _scan_formatted_body(text, scan)
        return StringScan(pos, prefix, quote, end, closed, tuple(fields))
    end, closed = _scan_plain_body(text, body, quote)
    return StringScan(pos, prefix, quote, end, closed)


def _body_end(body: re.Pattern[str], text: str, pos: int) -> int:
    match = body.match(text, pos)
    assert match is not None  # every body pattern can match the empty string
    return match.end()


def _scan_plain_body(text: str, pos: int, quote: str) -> tuple[int, bool]:
    """The end of a literal without fields and whether it is closed."""
    char = quote[0]
    if len(quote) == 3:
        end = _body_end(_TRIPLE_BODY[char], text, pos)
        if text.startswith(quote, end):
            return end + 3, True
        return len(text), False
    end = _body_end(_ONE_LINE_BODY[char], text, pos)
    if end < len(text) and text[end] == char:
        return end + 1, True
    # A lone backslash that ends the text escapes nothing yet.
    return (len(text) if end == len(text) - 1 and text[end] == "\\" else end), False


def _scan_formatted_body(text: str, scan: StringScan) -> tuple[int, bool, list[Field]]:
    """Like ``_scan_plain_body`` for an f/t-string, which also finds its fields."""
    quote, one_line = scan.quote, len(scan.quote) == 1
    fields: list[Field] = []
    i, n = scan.body_start, len(text)
    while i < n:
        char = text[i]
        if char == "\\":
            i = _skip_escape(text, i, scan.raw)
        elif text.startswith(quote, i):
            return i + len(quote), True, fields
        elif char == "\n" and one_line:
            return i, False, fields
        elif char == "{" and text.startswith("{{", i):
            i += 2
        elif char == "{":
            field = _scan_field(text, i)
            fields.append(field)
            if not field.closed:
                return n, False, fields
            i = field.end
        else:
            i += 1
    return n, False, fields


def _skip_escape(text: str, i: int, raw: bool) -> int:
    """The offset after the backslash escape at ``i`` in the literal part."""
    after = text[i + 1 : i + 2]
    if after in ("{", "}"):
        return i + 1  # the brace is not escaped: it opens or closes a field
    if after == "N" and not raw and text.startswith("{", i + 2):
        close = text.find("}", i + 3)  # \N{NAME}
        return len(text) if close < 0 else close + 1
    return i + 2


def _scan_field(text: str, start: int) -> Field:
    """Lex the replacement field whose `{` is at ``start``."""
    closers: list[str] = []  # brackets open inside the expression
    i, n = start + 1, len(text)
    while i < n:
        char = text[i]
        if char in "([{":
            closers.append(")]}"["([{".index(char)])
            i += 1
        elif char in ")]}":
            if closers:
                closers.pop()
            elif char == "}":
                return Field(start, i, i + 1, True)
            i += 1
        elif char in "'\"" or char.isalpha() or char == "_":
            after = _skip_name_or_string(text, i)
            if after is None:  # a nested string that the text ends in
                return Field(start, n, n, False)
            i = after
        elif not closers and _ends_expression(text, i):
            end, closed = _skip_spec(text, i)
            return Field(start, i, end, closed)
        else:
            i += 1
    return Field(start, n, n, False)


def _ends_expression(text: str, i: int) -> bool:
    """Whether the `!` or `:` at ``i`` starts a conversion or a format spec."""
    return text[i] == ":" or (text[i] == "!" and text[i + 1 : i + 2] != "=")


def _skip_name_or_string(text: str, i: int) -> int | None:
    """Skip an identifier, or a string literal (with its prefix); None when unclosed."""
    name = _IDENTIFIER.match(text, i)
    after = name.end() if name else i  # at a quote there is no name
    if text[after : after + 1] in ("'", '"'):
        literal = scan_py_string(text, i)
        if literal is not None:
            return literal.end if literal.closed else None
    return after


def _skip_spec(text: str, pos: int) -> tuple[int, bool]:
    """From the `!` or `:` at ``pos``: the offset past the field's `}`, and if found."""
    depth = 0  # nested fields of the format spec
    for i in range(pos, len(text)):
        char = text[i]
        if char == "{":
            depth += 1
        elif char == "}":
            if depth == 0:
                return i + 1, True
            depth -= 1
    return len(text), False
