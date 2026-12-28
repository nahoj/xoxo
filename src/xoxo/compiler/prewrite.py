"""A ``PRegion`` as Python text, for ``ast.parse``.

Text pieces are copied; each hole is replaced by a placeholder name, `__xh{n}__`, with
`n` from a counter that one compilation shares between its regions. A name that starts
with `__xh` is therefore reserved. An `expr` region is wrapped in parentheses, so that
the newlines and blanks that are legal inside `@(…)` stay legal. The ``PosMap`` records
where every piece came from. Nothing is parsed here.

The rewriting, by piece:

- a ``Hole``: the placeholder name;
- ``|>`` as ``| __xoxo_vp__ |``, ``<|`` as ``| __xoxo_lp__ |``, ``|$ `` and its hole as
  ``| __xoxo_up__ | __xh{n}__``;
- a function side that starts with ``.name`` after a value pipe: ``__xoxo_dot__.name``;
- a P bracket whose contents hold a value pipe at depth 0: ``__xoxo_paren__(``, so the
  AST keeps the grouping (unwrapped in lowering);
- a newline continued by a trailing value pipe: a space;
- arrow lambdas: ``LambdaHead`` as ``lambda ``, ``LambdaColon`` as ``: `` or, when
  implicit, ``lambda _=None: ``, ``WrapOpen`` and ``WrapClose`` as parentheses;
- ``Nest(span, indent)``: a newline and ``indent``; ``Reindent(span, indent)``:
  ``indent``;
- ``Session(span)``, the ``@`` of ``@.``: ``abi.SESSION``;
- ``PathOpen(span, prefix)``, the prefix of a p-string: ``__xoxo__.path(`` and the
  prefix without its `p`; ``PathClose(span)`` (zero width): ``)``;
- a blank after a ``Hole`` when the next text starts with a letter, a digit or ``_``
  (`$(echo a)if x else y`), zero-width in the ``PosMap``;
- ``@ `` at a statement start and a leading ``@@`` are dropped, not blanked (blanking
  would indent the statement).

Every piece records a segment in the ``PosMap``; ``ast.parse`` then runs in ``exec``
mode (``eval`` for an ``expr`` region), a ``SyntaxError`` is mapped back and has its
sentinel names stripped, and each node's position is mapped (UTF-8 byte columns) before
the holes are substituted. A placeholder is replaced where it is a ``Name``; an
``EnvRef`` takes the name's context (a load, store or ``del`` target), every other hole
is load-only (``$? = 1`` is an error at the hole); a placeholder left anywhere else (a
keyword argument, a parameter, an attribute or import name, a ``match`` capture) is "a
xoxo form cannot be used here". Because value pipes are written as ``|``, Python's own
precedence gives the grouping: ``x |> len > 3`` is a comparison of the chain with 3.
Python reads a nested line as written out, so its indentation errors are about columns
the user typed."""

import re
from collections.abc import Iterator
from dataclasses import dataclass

from xoxo.compiler import abi
from xoxo.compiler.posmap import PosMap
from xoxo.syntax.nodes import (
    Assigns,
    EnvAssign,
    EnvRef,
    Exports,
    Guard,
    Hole,
    LambdaColon,
    LambdaHead,
    Nest,
    PathClose,
    PathOpen,
    Pipe,
    PRegion,
    Reindent,
    Session,
    Text,
    UList,
    UPipeline,
    WrapClose,
    WrapOpen,
    lone_assigns,
    regions_in,
)
from xoxo.syntax.source import Span

PLACEHOLDER = "__xh{}__"
PLACEHOLDER_RE = re.compile(r"__xh\d+__")  # the same names, to find them in text


@dataclass(frozen=True, slots=True)
class Rewritten:
    """The text to parse, the hole behind each placeholder, and the position map;
    ``called`` names the placeholders written as calls (``nested`` only)."""

    text: str
    holes: dict[str, Hole]
    posmap: PosMap
    called: frozenset[str] = frozenset()


def rewrite(
    region: PRegion, names: Iterator[int], *, nested: bool = False
) -> Rewritten:
    """``region`` as Python text; ``names`` gives the number of each placeholder.

    With ``nested``, a hole that holds regions (the code of `@(…)`, a list's operands)
    is written as a call of its placeholder with those regions, rewritten the same way,
    as its arguments: ``NAME(`` stands for the source up to the first region, `, ` for
    what lies between two, `)` for the rest. Every hole, the inner ones too, is in
    ``Rewritten.holes``. For a language server: the result is not what the lowering
    parses.

    Python does not allow the statements of a body (of a subshell, a group or a form)
    in a call.
    A hole that holds some, and is all that its line has left, is written as its bare
    placeholder followed by lines of its indentation: the body's statements, and the
    other regions in parentheses, in source order. Where lines cannot be added (after
    a header's colon, in a bracket, before more of an expression), its bodies are left
    out."""
    writer = _Writer(names, nested)
    writer.region(region)
    text = "".join(writer.parts)
    return Rewritten(text, writer.holes, writer.posmap, frozenset(writer.called))


class _Writer:
    """The text, holes and position map of one rewriting, which nested regions share."""

    def __init__(self, names: Iterator[int], nested: bool) -> None:
        self.names = names
        self.nested = nested
        self.posmap = PosMap()
        self.holes: dict[str, Hole] = {}
        self.parts: list[str] = []
        self.called: set[str] = set()
        self.indent = ""  # of the lines of the body being written (``nested``)

    def region(self, region: PRegion) -> None:
        posmap, parts = self.posmap, self.parts
        wrapped = region.kind == "expr"
        if wrapped:
            _emit(posmap, parts, "(", Span(region.span.start, region.span.start))
        previous: Pipe | None = None  # the piece before, when it is a `|>`
        hole_end: int | None = None  # where the piece before ends, when it is a hole
        for index, piece in enumerate(region.pieces):
            match piece:
                case Text():
                    if hole_end is not None and _glued(piece.text):
                        _emit(posmap, parts, " ", Span(hole_end, hole_end))
                    self.text(piece, after_pipe=previous is not None)
                case Pipe(op=op, span=span):
                    sentinel = abi.PIPE_SENTINELS[op]
                    tail = " " if op == "|$" else ""
                    _emit(posmap, parts, f"| {sentinel} |{tail}", span)
                case Session(span=span):
                    _emit(posmap, parts, abi.SESSION, span)
                case PathOpen(span=span, prefix=prefix):
                    _emit(posmap, parts, f"{abi.OPS}.{abi.PATH}({prefix}", span)
                case PathClose(span=span):
                    _emit(posmap, parts, ")", span)
                case Guard(span=span):
                    _emit(posmap, parts, f"{abi.PAREN}(", span)
                case LambdaHead(span=span):
                    _emit(posmap, parts, _apart(parts, "lambda "), span)
                case LambdaColon(span=span, implicit=implicit):
                    # the blank: `=>=` must not become `:=`
                    head = _apart(parts, "lambda _=None: ") if implicit else ": "
                    _emit(posmap, parts, head, span)
                case WrapOpen(span=span):
                    _emit(posmap, parts, "(", span)
                case WrapClose(span=span):
                    _emit(posmap, parts, ")", span)
                case Nest(span=span, indent=indent):
                    _emit(posmap, parts, "\n" + self.indent + indent, span)
                case Reindent(span=span, indent=indent):
                    _emit(posmap, parts, indent, span)
                case Hole():
                    lines = not wrapped and self._ends_line(region, index)
                    self.hole(piece, lines=lines)
            previous = piece if isinstance(piece, Pipe) and piece.op == "|>" else None
            hole_end = piece.span.end if isinstance(piece, Hole) else None
        if wrapped:
            _emit(posmap, parts, ")", Span(region.span.end, region.span.end))

    def text(self, piece: Text, *, after_pipe: bool) -> None:
        if not self.indent:
            _text(self.posmap, self.parts, piece, after_pipe=after_pipe)
            return
        start = piece.span.start
        for line in piece.text.splitlines(keepends=True):
            stretch = Text(Span(start, start + len(line)), line)
            _text(self.posmap, self.parts, stretch, after_pipe=after_pipe)
            after_pipe = False
            start += len(line)
            if line.endswith("\n"):
                _emit(self.posmap, self.parts, self.indent, Span(start, start))

    def hole(self, hole: Hole, *, lines: bool) -> None:
        """``lines``: lines of their own can follow the placeholder."""
        if self.nested:
            match hole.node:
                case EnvRef(name=name, how="export" | "local"):  # `X = v`, as typed
                    self.posmap.copy(hole.span.end - len(name), name)
                    self.parts.append(name)
                    return
                case Exports() as exports:
                    self._exports(exports, " = ", "; ", lines=lines)
                    return
                case UList() as ulist if (found := lone_assigns(ulist)) is not None:
                    self._assigns(found, " = ", "; ", lines=lines)
                    return
                case UPipeline(elements=(Assigns() as found,)):
                    self._assigns(found, " := ", ", ", lines=lines)
                    return
                case UPipeline(elements=(Exports() as exports,)):
                    self._exports(exports, " := ", ", ", lines=lines)
                    return
        name = PLACEHOLDER.format(next(self.names))
        self.holes[name] = hole
        inner = regions_in(hole.node) if self.nested else []
        if inner and _holds_body(hole.node):
            if lines:
                self._statements(name, hole)
                return
            inner = [r for r in inner if not _is_or_holds_body(r)]
        if not inner:
            _emit(self.posmap, self.parts, name, hole.span)
            return
        self.called.add(name)
        _emit(
            self.posmap,
            self.parts,
            f"{name}(",
            Span(hole.span.start, inner[0].span.start),
        )
        for before, region in zip([None, *inner], inner, strict=False):
            if before is not None:
                _emit(
                    self.posmap,
                    self.parts,
                    ", ",
                    Span(before.span.end, region.span.start),
                )
            self.region(region)
        _emit(self.posmap, self.parts, ")", Span(inner[-1].span.end, hole.span.end))

    def _assigns(self, node: Assigns, sign: str, joint: str, *, lines: bool) -> None:
        """`NAME=word` items as Python that binds a `str`: `x = ""`, or a placeholder
        for a value that holds code. ``sign`` binds: `:=` in an operand."""
        end = node.span.start
        for item in node.items:
            if item is not node.items[0]:
                _emit(self.posmap, self.parts, joint, Span(end, item.span.start))
            self.posmap.copy(item.span.start, item.name)
            self.parts.append(item.name)
            name_end = item.span.start + len(item.name)
            value = item.value.span
            _emit(self.posmap, self.parts, sign, Span(name_end, value.start))
            if regions_in(item.value):
                last = item is node.items[-1]
                self.hole(Hole(value, item), lines=lines and last)
            else:
                _emit(self.posmap, self.parts, '""', value)
            end = item.span.end

    def _exports(self, node: Exports, sign: str, joint: str, *, lines: bool) -> None:
        """`export …` and `local -x …` as Python that binds or reads the names:
        `X = ""`, or `X` alone; ``sign`` and ``joint`` as for ``_assigns``."""
        end = node.span.start
        for index, item in enumerate(node.items):
            if index:
                _emit(self.posmap, self.parts, joint, Span(end, item.span.start))
            if item.value is None:
                self.posmap.copy(item.span.start, item.name)
                self.parts.append(item.name)
            else:
                assign = EnvAssign(item.span, item.name, item.value)
                last = index == len(node.items) - 1
                self._assigns(
                    Assigns(item.span, (assign,)), sign, "", lines=lines and last
                )
            end = item.span.end

    def _line(self) -> str:
        """What is written of the current line. Read from the end: joining all the
        parts for each hole made a long file quadratic."""
        found: list[str] = []
        for part in reversed(self.parts):
            found.append(part.rpartition("\n")[2])
            if "\n" in part:
                break
        return "".join(reversed(found))

    def _ends_line(self, region: PRegion, index: int) -> bool:
        """Whether nothing of the statement follows the hole ``region.pieces[index]``
        and the line before it opens no bracket or block."""
        if not self.nested:
            return False
        line = self._line()
        brackets = sum(map(line.count, "([{")) - sum(map(line.count, ")]}"))
        match region.pieces[index + 1 : index + 3]:
            case []:
                rest = ""
            case [Text(text=text), *more]:
                rest = text.lstrip(" \t")
                if not rest and more:
                    return False
            case _:
                return False
        if rest and not rest.startswith(("\n", ";", "#")):
            return False
        closes = rest.startswith("\n") and rest.lstrip()[:1] in tuple(")]},.")
        return ":" not in line and brackets == 0 and not closes

    def _statements(self, name: str, hole: Hole) -> None:
        """The hole as its placeholder and the lines of what it holds."""
        line = self._line()
        indent = line[: len(line) - len(line.lstrip(" \t"))]
        units = list(_units(hole.node))
        _emit(
            self.posmap,
            self.parts,
            name,
            Span(hole.span.start, units[0].span.start),
        )
        end = units[0].span.start
        outer = self.indent
        self.indent = indent
        for unit in units:
            _emit(self.posmap, self.parts, "\n" + indent, Span(end, unit.span.start))
            self.region(unit)
            end = unit.span.end
        self.indent = outer
        # a statement, so that a `;` or a clause may follow whatever the last line is
        _emit(self.posmap, self.parts, f"\n{indent}0", Span(end, hole.span.end))


def _is_or_holds_body(region: PRegion) -> bool:
    """Whether the region is a body's, or a hole of it holds one."""
    return region.kind == "module" or any(
        isinstance(piece, Hole) and _holds_body(piece.node) for piece in region.pieces
    )


def _holds_body(node: object) -> bool:
    """Whether ``node``, a hole's, holds the statements of a body."""
    return any(_is_or_holds_body(region) for region in regions_in(node))


def _units(node: object) -> Iterator[PRegion]:
    """The regions under ``node`` in source order, those that hold a body replaced by
    what their holes hold."""
    for region in regions_in(node):
        if region.kind == "module" or not _is_or_holds_body(region):
            yield region
            continue
        for piece in region.pieces:
            if isinstance(piece, Hole):
                yield from _units(piece.node)


def _text(posmap: PosMap, parts: list[str], piece: Text, *, after_pipe: bool) -> None:
    """A text piece, copied. After a `|>`, a function side that starts with `.name`
    gets the value in front of the dot (`.5` is a float, not an attribute)."""
    text = piece.text
    blanks = len(text) - len(text.lstrip(" \t"))
    dotted = text[blanks : blanks + 2]
    if after_pipe and len(dotted) == 2 and dotted[0] == "." and _starts_name(dotted[1]):
        dot = piece.span.start + blanks
        posmap.copy(piece.span.start, text[:blanks])
        parts.append(text[:blanks])
        _emit(posmap, parts, abi.DOTTED, Span(dot, dot))
        posmap.copy(dot, text[blanks:])
        parts.append(text[blanks:])
        return
    posmap.copy(piece.span.start, text)
    parts.append(text)


def _glued(text: str) -> bool:
    """Whether ``text``, right after a hole, would join the placeholder's name
    (`$(echo a)if x else y`): a keyword needs a blank in front."""
    return text[:1] == "_" or text[:1].isalnum()


def _apart(parts: list[str], word: str) -> str:
    """``word``, with a blank in front if what is written ends in a word
    (`return(x) => x`)."""
    last = next((part[-1] for part in reversed(parts) if part), "")
    return f" {word}" if last == "_" or last.isalnum() else word


def _starts_name(char: str) -> bool:
    return char == "_" or char.isalpha()


def _emit(posmap: PosMap, parts: list[str], text: str, stands_for: Span) -> None:
    posmap.replace(stands_for, text)
    parts.append(text)
