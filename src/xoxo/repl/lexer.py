"""Highlighting in the prompt.

``XoxoLexer`` is a prompt_toolkit ``Lexer`` over ``syntax.highlight``: it scans the
buffer once through the scan cache that completion shares, and builds the fragments of
a line only when prompt_toolkit asks for that line. It imports nothing from
``completion``, so the first prompt stays as fast as F5 says. It reads
``config.highlight`` at each render, so `shopt -u highlight` applies at once. Given a
snapshot of the command names (``known``), it marks a command that is not in it; given
``variables``, a Python name that neither Python nor the buffer defines.
"""

from bisect import bisect_right
from collections.abc import Callable, Hashable, Mapping

from prompt_toolkit.document import Document
from prompt_toolkit.formatted_text import StyleAndTextTuples
from prompt_toolkit.lexers import Lexer
from prompt_toolkit.styles import Style

from xoxo.config import config
from xoxo.syntax.bound_names import BoundNames
from xoxo.syntax.highlight import Styled, spans, window
from xoxo.syntax.scan_cache import ScanCache

# The default colors: ANSI names only (the terminal's theme applies), no backgrounds.
# The command and the keyword stand out; plain words and Python names stay plain.
DEFAULT_STYLE: dict[str, str] = {
    "u.command": "bold ansigreen",
    "u.command.unknown": "bold ansired",  # over u.command's: only the color changes
    "u.word": "",
    "u.string": "ansiyellow",
    "u.escape": "ansiyellow",
    "u.variable": "ansicyan",
    "u.operator": "ansiblue",
    "u.redirect": "ansiblue",
    "u.assign": "ansicyan",
    "u.keyword": "bold ansimagenta",  # `export X`, `local -x X`
    "p.keyword": "bold ansimagenta",
    "p.builtin": "ansicyan",
    "p.number": "ansimagenta",
    "p.string": "ansiyellow",
    "p.operator": "",
    "p.name": "",
    # a name that nothing defines; `p.name.environment` is `p.variable`'s (make_style)
    "p.name.unknown": "underline",
    "p.variable": "ansicyan",
    "sigil": "bold ansimagenta",
    "form": "ansicyan",
    "pipe": "bold ansiblue",
    "comment": "italic ansibrightblack",
    "error": "ansired underline",
}


def make_style(overrides: Mapping[str, str] | None = None) -> Style:
    """The default style, updated by ``overrides``: class names (`u.command`) to
    prompt_toolkit style strings. A name may carry the `xoxo.` prefix.

    Unless it is given, `p.name.environment`, a name read from a variable that is set,
    has the style of `$NAME` (`p.variable`)."""
    rules = dict(DEFAULT_STYLE)
    for name, value in (overrides or {}).items():
        rules[name.removeprefix("xoxo.")] = value
    rules.setdefault("p.name.environment", rules["p.variable"])
    return Style.from_dict({f"xoxo.{name}": value for name, value in rules.items()})


def fragment_style(cls: str) -> str:
    """`class:xoxo.u class:xoxo.u.command`: the mode (so that one rule can tint all
    of Python), then the class."""
    mode, dot, _ = cls.partition(".")
    if dot:
        return f"class:xoxo.{mode} class:xoxo.{cls}"
    return f"class:xoxo.{cls}"


# A command word with one of these is not a plain name (a path, a quote, an expansion):
# it is not checked.
_NOT_PLAIN = frozenset("/\\'\"$@~*?[]{}=")
# The classes of the pieces of a word: a span that touches one is part of a longer word.
_WORD_PARTS = frozenset({"u.command", "u.word", "u.string", "u.escape", "u.variable"})


def mark_unknown(text: str, found: list[Styled], known: frozenset[str]) -> list[Styled]:
    """``found`` with the command names that are not in ``known`` as
    `u.command.unknown`. Only a plain word is checked: one `u.command` span that no
    other piece of a word touches, with none of ``_NOT_PLAIN``."""
    out = list(found)
    for i, span in enumerate(found):
        name = text[span.start : span.end]
        if span.cls != "u.command" or name in known or _NOT_PLAIN.intersection(name):
            continue
        before = found[i - 1] if i else None
        after = found[i + 1] if i + 1 < len(found) else None
        if (before and before.end == span.start and before.cls in _WORD_PARTS) or (
            after and after.start == span.end and after.cls in _WORD_PARTS
        ):
            continue
        out[i] = Styled(span.start, span.end, "u.command.unknown")
    return out


def mark_names(
    text: str,
    found: list[Styled],
    variable: Callable[[str], bool | None],
    bound: Callable[[str], bool],
) -> list[Styled]:
    """``found`` with the names that are read from the environment as
    `p.name.environment`, and those that nothing defines as `p.name.unknown`.
    ``variable``: whether a variable of that name is set, or None for a name that Python
    finds; ``bound``: whether the buffer binds it."""
    out = list(found)
    for i, span in enumerate(found):
        if span.cls != "p.name":
            continue
        name = text[span.start : span.end]
        if not name.isidentifier() or name == "_" or _is_attribute(text, span.start):
            continue
        is_set = variable(name)
        if is_set is None or bound(name):
            continue
        cls = "p.name.environment" if is_set else "p.name.unknown"
        out[i] = Styled(span.start, span.end, cls)
    return out


def _is_attribute(text: str, start: int) -> bool:
    """Whether a `.` comes before the name at ``start``, blanks aside."""
    i = start - 1
    while i >= 0 and text[i] in " \t\n\\":
        i -= 1
    return i >= 0 and text[i] == "."


class XoxoLexer(Lexer):
    """Colors the buffer by its scan: no runtime state, no parser.

    ``known`` gives the current snapshot of the command names, or None while there is
    none (no command is marked then). ``variables`` is ``mark_names``'s ``variable``
    (None: no name is marked), and ``turn`` changes when its answers may have: after
    each input."""

    def __init__(
        self,
        cache: ScanCache,
        known: Callable[[], frozenset[str] | None] = lambda: None,
        variables: Callable[[str], bool | None] | None = None,
        turn: Callable[[], int] = lambda: 0,
    ) -> None:
        self._cache = cache
        self._known = known
        self._variables = variables
        self._turn = turn
        self._bound_names = BoundNames()
        # The snapshot last seen and how many were: ptk caches the fragments by text
        # and ``invalidation_hash``, so a new snapshot must change the hash (the
        # object is kept, so that its ``id`` cannot be reused meanwhile).
        self._snapshot: frozenset[str] | None = None
        self._generation = 0

    def _current(self) -> frozenset[str] | None:
        snapshot = self._known()
        if snapshot is not self._snapshot:
            self._snapshot = snapshot
            self._generation += 1
        return snapshot

    def lex_document(self, document: Document) -> Callable[[int], StyleAndTextTuples]:
        if not config.highlight:  # the plain lines, as prompt_toolkit's SimpleLexer
            plain = document.lines
            return lambda n: [("", plain[n])] if 0 <= n < len(plain) else []
        text = document.text
        snapshot = self._current()
        result = self._cache.scan(text)
        lines = document.lines
        offsets = [0]
        for line in lines:
            offsets.append(offsets[-1] + len(line) + 1)

        # The spans of each window of statements, read once for all its lines (a long
        # literal is one statement). Local to this call: ptk caches the result per
        # document.
        read: dict[tuple[int, int], list[Styled]] = {}
        # The names the buffer binds, read once, and only if one is not defined.
        binds: list[frozenset[str]] = []

        def bound(name: str) -> bool:
            if not binds:
                binds.append(self._bound_names.names(text, result))
            return name in binds[0]

        def get_line(number: int) -> StyleAndTextTuples:
            if not 0 <= number < len(lines):
                return []
            begin = offsets[number]
            end = begin + len(lines[number])
            # Only the statements around this line are read (F8): ptk asks for the
            # visible lines, not for the whole buffer.
            key = window(result, begin, end)
            if key not in read:
                found = spans(text, result, *key)
                if snapshot is not None:
                    found = mark_unknown(text, found, snapshot)
                if self._variables is not None:
                    found = mark_names(text, found, self._variables, bound)
                read[key] = found
            return _fragments(text, read[key], begin, end)

        return get_line

    def invalidation_hash(self) -> Hashable:
        # ptk caches the fragments by text and this hash: a change of
        # `config.highlight` recolors the line already typed.
        self._current()
        return (id(self), config.highlight, self._generation, self._turn())


def _fragments(
    text: str, found: list[Styled], begin: int, end: int
) -> StyleAndTextTuples:
    """The fragments of the line ``text[begin:end]``: the spans that touch it, clipped
    to it, with the plain text between them."""
    out: StyleAndTextTuples = []
    position = begin
    # the spans are in order and do not overlap: skip those that end before the line
    for span in found[bisect_right(found, begin, key=lambda s: s.end) :]:
        if span.start >= end:
            break
        start, stop = max(span.start, position), min(span.end, end)
        if stop <= start:
            continue
        if start > position:
            out.append(("", text[position:start]))
        out.append((fragment_style(span.cls), text[start:stop]))
        position = stop
    if position < end:
        out.append(("", text[position:end]))
    return out
