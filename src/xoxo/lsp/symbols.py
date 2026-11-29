"""The outline of a xoxo file, for the language server (decision 171).

From the Python AST of a file shadow, not jedi: functions, classes (their methods and
nested classes) and the names assigned at module and class level, through the
statements that hold them (`if`, `for`, `while`, `with`, `try`, `match`). Not imports,
a function's locals, nor the placeholders of the shadow. Spans are xoxo spans.
"""

import ast
import re
from collections.abc import Iterator
from dataclasses import dataclass, replace
from typing import Literal

from xoxo.compiler.file_shadow import FileShadow, changed
from xoxo.syntax.source import Span

Kind = Literal["function", "method", "class", "variable"]

_HEADER = re.compile(r"(?:async\s+)?(?:def|class)\s+(\w+)")


@dataclass(frozen=True, slots=True)
class Symbol:
    """A named thing of the file: ``span`` is all of it (a function from its first
    decorator), ``name_span`` its name."""

    name: str
    kind: Kind
    span: Span
    name_span: Span
    children: tuple["Symbol", ...] = ()


def symbols(shadow: FileShadow, text: str | None = None) -> list[Symbol]:
    """The outline of ``shadow``, in source order; [] when Python does not parse it.
    With ``text``, a later text of the file: the symbols are moved to it, those whose
    name was touched by the change dropped (their children stay, one level up)."""
    tree = shadow.tree
    if tree is None:
        return []
    found = _Outline(shadow).scope(tree.body, "module")
    if text is None or text == shadow.source:
        return found
    start, old_end, new_end = changed(shadow.source, text)
    return _moved(found, start, old_end, new_end - old_end)


class _Outline:
    def __init__(self, shadow: FileShadow) -> None:
        self._shadow = shadow
        self._text = shadow.text
        self._lines = [0]
        self._lines.extend(i + 1 for i, c in enumerate(shadow.text) if c == "\n")

    def scope(
        self, body: list[ast.stmt], scope: Literal["module", "class", "function"]
    ) -> list[Symbol]:
        found: list[Symbol] = []
        seen: set[str] = set()
        for stmt in _statements(body):
            match stmt:
                case ast.FunctionDef() | ast.AsyncFunctionDef() | ast.ClassDef():
                    symbol = self._definition(stmt, scope)
                    if symbol is not None and symbol.name not in seen:
                        seen.add(symbol.name)
                        found.append(symbol)
                case ast.Assign() | ast.AnnAssign() | ast.AugAssign() if (
                    scope != "function"
                ):
                    for name in _targets(stmt):
                        symbol = self._variable(name, stmt)
                        if symbol is not None and symbol.name not in seen:
                            seen.add(symbol.name)
                            found.append(symbol)
        return found

    def _offset(self, line: int, column: int) -> int:
        """The offset in the shadow of an AST position (UTF-8 byte column)."""
        start = self._lines[line - 1]
        if self._text.isascii():
            return start + column
        end = self._text.find("\n", start)
        row = self._text[start : len(self._text) if end < 0 else end]
        return start + len(row.encode()[:column].decode(errors="ignore"))

    def _start(self, node: ast.AST) -> int:
        return self._offset(node.lineno, node.col_offset)  # type: ignore[attr-defined]

    def _end(self, node: ast.AST) -> int:
        return self._offset(node.end_lineno, node.end_col_offset)  # type: ignore[attr-defined]

    def _definition(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef,
        scope: str,
    ) -> Symbol | None:
        if _is_internal(node.name):
            return None
        start = self._start(node)
        header = _HEADER.match(self._text, start)
        if header is None:
            return None
        first = start
        if node.decorator_list:
            first = self._text.rfind("@", 0, self._start(node.decorator_list[0]))
        span = self._shadow.span_to_source(first, self._end(node))
        name = self._shadow.span_to_source(header.start(1), header.end(1))
        if span is None or name is None:
            return None
        if isinstance(node, ast.ClassDef):
            kind: Kind = "class"
            children = self.scope(node.body, "class")
        else:
            kind = "method" if scope == "class" else "function"
            children = self.scope(node.body, "function")
        return Symbol(node.name, kind, _around(span, name), name, tuple(children))

    def _variable(self, target: ast.Name, stmt: ast.stmt) -> Symbol | None:
        if _is_internal(target.id):
            return None
        span = self._shadow.span_to_source(self._start(stmt), self._end(stmt))
        name = self._shadow.span_to_source(self._start(target), self._end(target))
        if span is None or name is None:
            return None
        return Symbol(target.id, "variable", _around(span, name), name)


def _is_internal(name: str) -> bool:
    return name.startswith(("__xh", "__xoxo"))


def _around(span: Span, name: Span) -> Span:
    """``span``, widened to hold ``name`` (a position map can round a piece)."""
    return Span(min(span.start, name.start), max(span.end, name.end))


def _statements(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    """The statements of ``body`` and of the compound statements in it, in source
    order; not what a `def` or a `class` holds."""
    for stmt in body:
        yield stmt
        match stmt:
            case ast.If() | ast.For() | ast.AsyncFor() | ast.While():
                yield from _statements(stmt.body)
                yield from _statements(stmt.orelse)
            case ast.With() | ast.AsyncWith():
                yield from _statements(stmt.body)
            case ast.Try() | ast.TryStar():
                yield from _statements(stmt.body)
                for handler in stmt.handlers:
                    yield from _statements(handler.body)
                yield from _statements(stmt.orelse)
                yield from _statements(stmt.finalbody)
            case ast.Match():
                for case in stmt.cases:
                    yield from _statements(case.body)


def _targets(stmt: ast.Assign | ast.AnnAssign | ast.AugAssign) -> Iterator[ast.Name]:
    """The names an assignment binds, in order."""
    targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
    for target in targets:
        yield from _names(target)


def _names(target: ast.expr) -> Iterator[ast.Name]:
    match target:
        case ast.Name():
            yield target
        case ast.Tuple() | ast.List():
            for element in target.elts:
                yield from _names(element)
        case ast.Starred():
            yield from _names(target.value)


def _moved(found: list[Symbol], start: int, old_end: int, delta: int) -> list[Symbol]:
    """``found`` after the text between ``start`` and ``old_end`` was replaced by one
    ``delta`` longer: a symbol whose name touches the change is dropped, its children
    kept; what the change lies inside of grows or shrinks."""

    def move(offset: int, *, end: bool) -> int:
        if offset >= old_end:
            return offset + delta
        if offset <= start:
            return offset
        return old_end + delta if end else start

    out: list[Symbol] = []
    for symbol in found:
        children = _moved(list(symbol.children), start, old_end, delta)
        name = symbol.name_span
        if name.start <= old_end and name.end >= start:
            out.extend(children)
            continue
        span = Span(move(symbol.span.start, end=False), move(symbol.span.end, end=True))
        out.append(
            replace(
                symbol,
                span=span,
                name_span=Span(move(name.start, end=False), move(name.end, end=True)),
                children=tuple(children),
            )
        )
    return out
