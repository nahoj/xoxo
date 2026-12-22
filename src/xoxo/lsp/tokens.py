"""Semantic tokens: the legend, the map from
the highlighter's classes to token types, and LSP's delta encoding."""

from xoxo.lsp.positions import Encoding, to_position, units
from xoxo.syntax.highlight import Styled
from xoxo.syntax.source import SourceFile

TOKEN_TYPES = (
    "function",
    "keyword",
    "string",
    "regexp",
    "number",
    "property",
    "operator",
    "macro",
    "comment",
)
TOKEN_MODIFIERS = ("defaultLibrary",)

# class of `syntax.highlight` -> (token type, modifiers)
CLASSES: dict[str, tuple[str, tuple[str, ...]]] = {
    "u.command": ("function", ()),
    "p.builtin": ("function", ("defaultLibrary",)),
    "p.keyword": ("keyword", ()),
    "u.keyword": ("keyword", ()),
    "sigil": ("keyword", ()),
    "form": ("macro", ()),
    "u.string": ("string", ()),
    "p.string": ("string", ()),
    "u.escape": ("regexp", ()),
    "p.number": ("number", ()),
    "comment": ("comment", ()),
    "u.variable": ("property", ()),
    "p.variable": ("property", ()),
    "u.assign": ("property", ()),
    "p.name.environment": ("property", ()),  # a name that the file does not bind
    "u.operator": ("operator", ()),
    "p.operator": ("operator", ()),
    "u.redirect": ("operator", ()),
    "pipe": ("operator", ()),
}

# Classes with no token: the editor's default text (errors are diagnostics).
UNMAPPED = frozenset({"u.word", "p.name", "error"})

_TYPE_INDEX = {name: i for i, name in enumerate(TOKEN_TYPES)}
_MODIFIER_BIT = {name: 1 << i for i, name in enumerate(TOKEN_MODIFIERS)}
# class -> (type index, modifier bits), the last two integers of a token
_ENTRIES = {
    cls: (_TYPE_INDEX[kind], sum(_MODIFIER_BIT[m] for m in modifiers))
    for cls, (kind, modifiers) in CLASSES.items()
}


def marked(styled: list[Styled], environment: set[tuple[int, int]]) -> list[Styled]:
    """``styled`` with the Python names at the offsets of ``environment`` as
    `p.name.environment`."""
    if not environment:
        return styled
    return [
        Styled(span.start, span.end, "p.name.environment")
        if span.cls == "p.name" and (span.start, span.end) in environment
        else span
        for span in styled
    ]


def encode(src: SourceFile, styled: list[Styled], enc: Encoding) -> list[int]:
    """The ``data`` of a ``SemanticTokens``: five integers per token (line and start
    relative to the previous token, length, type index, modifier bits). A span that
    crosses lines is split at the line ends; a class that is not in ``CLASSES``, a
    zero-length piece and an empty line give nothing."""
    data: list[int] = []
    # In ASCII text, and in UTF-32, a unit is a character: no slicing, no re-encoding.
    plain = enc is Encoding.UTF32 or src.text.isascii()
    previous_line = previous_start = 0
    for span in sorted(styled, key=_order):
        entry = _ENTRIES.get(span.cls)
        if entry is None:
            continue
        for start, end in _line_pieces(src, span.start, span.end):
            if plain:
                line, col = src.line_col(start)
                line -= 1
                length = end - start
            else:
                line, col = to_position(src, start, enc)
                length = units(src.text[start:end], enc)
            delta_line = line - previous_line
            delta_start = col - (previous_start if delta_line == 0 else 0)
            data += [delta_line, delta_start, length, *entry]
            previous_line, previous_start = line, col
    return data


def _order(span: Styled) -> tuple[int, int]:
    return span.start, span.end


def _line_pieces(src: SourceFile, start: int, end: int) -> list[tuple[int, int]]:
    """``start:end`` cut at the line ends (the ``\\n`` itself belongs to no piece),
    without the empty pieces."""
    text = src.text
    pieces: list[tuple[int, int]] = []
    while start < end:
        newline = text.find("\n", start, end)
        stop = end if newline < 0 else newline
        if stop > start:
            pieces.append((start, stop))
        start = stop + 1
    return pieces
