"""Brace expansion, the parsing side (language reference, Expansion).

A word with an unquoted `{` goes to the `bracex` library as one string: unquoted text as
it is (a `\\` doubled, bracex eats an undoubled one), every other part (quoted text,
variables, substitutions) as one private-use character, so that its `{`, `,` and `}` do
not count. When bracex gives something other than the word itself, the word becomes one
``Brace`` part, each alternative a result rebuilt into parts. The runtime generates the
words (``runtime.expand``). Braces stay literal in a ``NAME=value`` prefix and inside
double quotes, as in bash; highlighting sees the word as plain text. Completion reads
the alternative at the cursor itself (``completion.braces``, A§13.10).
"""

from xoxo.syntax.nodes import Brace, Lit, WordPart
from xoxo.syntax.source import Span

_PRIVATE_USE = 0xE000
_PRIVATE_END = 0xF8FF
_LIMIT = 1000


class BraceError(Exception):
    """A word whose braces would give too many words."""

    def __init__(self, span: Span, message: str) -> None:
        super().__init__(message)
        self.span = span
        self.message = message


def has_unquoted_brace(parts: tuple[WordPart, ...] | list[WordPart]) -> bool:
    """Whether some unquoted text of the word holds a `{`: the cheap test that keeps
    words without one from being analysed."""
    return any(isinstance(p, Lit) and not p.quoted and "{" in p.text for p in parts)


def parse_braces(parts: tuple[WordPart, ...], span: Span) -> tuple[WordPart, ...]:
    """The parts of a word (its span is ``span``) with its brace expansion parsed.

    Raises ``BraceError`` past 1000 words."""
    chars: list[str] = []
    for index, part in enumerate(parts):
        if isinstance(part, Lit) and not part.quoted:
            if any(_PRIVATE_USE <= ord(c) <= _PRIVATE_END for c in part.text):
                return parts
            chars.append(part.text.replace("\\", "\\\\"))
        else:
            chars.append(chr(_PRIVATE_USE + index))
    text = "".join(chars)
    import bracex  # lazily: only words with a `{` get here

    try:
        results = bracex.expand(text, limit=_LIMIT)
    except bracex.ExpansionLimitException:
        raise BraceError(
            span, f"brace expansion gives more than {_LIMIT} words"
        ) from None
    if results == [text.replace("\\\\", "\\")]:
        return parts
    return (Brace(span, tuple(_rebuild(r, parts, span) for r in results)),)


def _rebuild(
    result: str, parts: tuple[WordPart, ...], span: Span
) -> tuple[WordPart, ...]:
    """The parts of one result: runs of text are unquoted ``Lit``, each private-use
    character is the part it stands for."""
    out: list[WordPart] = []
    run: list[str] = []
    for char in result:
        if _PRIVATE_USE <= ord(char) <= _PRIVATE_END:
            if run:
                out.append(Lit(span, "".join(run), False, False))
                run.clear()
            out.append(parts[ord(char) - _PRIVATE_USE])
        else:
            run.append(char)
    if run:
        out.append(Lit(span, "".join(run), False, False))
    return tuple(out)
