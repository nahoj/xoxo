"""jedi's queries over a file shadow, for the language server (decisions 167-169).

jedi comes from ``completion.providers.jedi.submit`` and runs on its worker, never
imported here. Each query waits up to ``config.completion_timeout`` and answers nothing
after it; an exception from jedi is logged and answers nothing. The caller maps the
answer back to the xoxo text through the shadow.
"""

import ast
import logging
from collections.abc import Callable
from concurrent.futures import TimeoutError
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from xoxo.compiler.file_shadow import FileShadow, is_internal
from xoxo.completion.providers import jedi as worker
from xoxo.config import config
from xoxo.syntax.source import Span

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Here:
    """A name of the document itself, as a span of its xoxo text."""

    span: Span


@dataclass(frozen=True, slots=True)
class There:
    """A name of another file, as jedi gives it: ``line`` from 1, ``column`` and
    ``length`` in code points."""

    path: str
    line: int
    column: int
    length: int


def hover(shadow: FileShadow, offset: int, path: str | None) -> str | None:
    """Markdown for the Python name at a source offset: a code block with its
    signature (a function or class), `module NAME`, or `WORD: TYPE`, then its
    docstring. None where there is no Python name, or jedi does not know it."""
    at = _name_at(shadow, offset)
    if at is None:
        return None
    text = shadow.text
    word = _word_at(text, at)
    line, column = _line_column(text, at)

    def job(jedi: Any, environment: Any) -> str | None:
        script = jedi.Script(text, path=path, environment=environment)
        names = script.infer(line, column) or script.goto(line, column)
        return _markdown(names[0], word) if names else None

    return _ask(job)


def definition(shadow: FileShadow, offset: int, path: str | None) -> list[Here | There]:
    """Where the Python name at a source offset is defined: in the document (`Here`)
    or in another file (`There`); a builtin with no file is left out, and so is a name
    in the shadow's preamble."""
    at = _name_at(shadow, offset)
    if at is None:
        return []
    text = shadow.text
    line, column = _line_column(text, at)

    def job(jedi: Any, environment: Any) -> list[Here | There]:
        script = jedi.Script(text, path=path, environment=environment)
        found: list[Here | There] = []
        for name in script.goto(line, column, follow_imports=True):
            place = _place(name, shadow, path)
            if place is not None and place not in found:
                found.append(place)
        return found

    return _ask(job) or []


def references(
    shadow: FileShadow, offset: int, path: str | None, include_declaration: bool
) -> list[Span]:
    """The uses in this file of the Python name at a source offset, in order; its
    declarations too when ``include_declaration``."""
    at = _name_at(shadow, offset)
    if at is None:
        return []
    text = shadow.text
    line, column = _line_column(text, at)

    def job(jedi: Any, environment: Any) -> list[Span]:
        script = jedi.Script(text, path=path, environment=environment)
        names = script.get_references(
            line, column, scope="file", include_builtins=False
        )
        found: list[Span] = []
        for name in names:
            if name.is_definition() and not include_declaration:
                continue
            place = _place(name, shadow, path)
            if isinstance(place, Here) and place.span not in found:
                found.append(place.span)
        return sorted(found, key=lambda span: span.start)

    return _ask(job) or []


def rename_spans(shadow: FileShadow, offset: int, path: str | None) -> list[Span] | str:
    """The source spans to rewrite to rename the Python name at a source offset (all
    of its definitions and uses in this file, in order), or the reason why not (decision
    178): no name, defined in another file or a builtin, bound by an import, a use whose
    source text is not the name, or no answer from jedi."""
    at = _name_at(shadow, offset)
    if at is None:
        return "no Python name here"
    text = shadow.text
    line, column = _line_column(text, at)
    word = _word_at(text, at)
    imports = _import_ranges(shadow)

    def job(jedi: Any, environment: Any) -> list[Span] | str:
        script = jedi.Script(text, path=path, environment=environment)
        defined = script.goto(line, column, follow_imports=False)
        if not defined:
            return f"`{word}` is not defined here"
        names = script.get_references(
            line, column, scope="file", include_builtins=False
        )
        for name in names:
            at = (name.line or 0, name.column or 0)
            if any(start <= at < end for start, end in imports):
                return f"`{word}` comes from an import"
        for name in defined:
            if not _is_this_file(name.module_path, name, path):
                return f"`{word}` is defined in another file"
        found: list[Span] = []
        for name in names:
            place = _place(name, shadow, path)
            if not isinstance(place, Here) or (
                shadow.source[place.span.start : place.span.end] != word
            ):
                return f"a use of `{word}` is not plain text here"
            if place.span not in found:
                found.append(place.span)
        return sorted(found, key=lambda span: span.start)

    answer = _ask(job)
    return "jedi gave no answer" if answer is None else answer


def _import_ranges(
    shadow: FileShadow,
) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    """The (line, column) ranges of the import statements of a shadow, columns in code
    points as jedi's (``ast`` counts UTF-8 bytes)."""
    tree = shadow.tree
    if tree is None:
        return []
    lines = shadow.text.split("\n")

    def point(line: int, byte_column: int) -> tuple[int, int]:
        head = lines[line - 1].encode()[:byte_column]
        return line, len(head.decode(errors="ignore"))

    return [
        (
            point(node.lineno, node.col_offset),
            point(node.end_lineno or node.lineno, node.end_col_offset or 0),
        )
        for node in ast.walk(tree)
        if isinstance(node, ast.Import | ast.ImportFrom)
    ]


@dataclass(frozen=True, slots=True)
class Signature:
    """One signature of a call: its ``label`` (`greet(name: str, n=1)`), the text of
    each parameter (a substring of the label, else its name), its docstring, and the
    index of the parameter being typed (None when the cursor is on none)."""

    label: str
    parameters: tuple[str, ...]
    documentation: str
    active: int | None


def signature(shadow: FileShadow, offset: int, path: str | None) -> list[Signature]:
    """The signatures of the call that holds a source offset (several for an overloaded
    function), the first one active; [] outside a call, or when jedi does not know the
    callee."""
    at = _to_shadow(shadow, offset)
    if at is None:
        return []
    text = shadow.text
    line, column = _line_column(text, at)

    def job(jedi: Any, environment: Any) -> list[Signature]:
        script = jedi.Script(text, path=path, environment=environment)
        found = []
        for item in script.get_signatures(line, column):
            label = item.to_string()
            parameters = tuple(
                (p.to_string() if p.to_string() in label else p.name)
                for p in item.params
            )
            found.append(
                Signature(label, parameters, item.docstring(raw=True), item.index)
            )
        return found

    return _ask(job) or []


def _place(name: Any, shadow: FileShadow, path: str | None) -> Here | There | None:
    """One of jedi's names as a place: None for a builtin with no file, a name of the
    preamble, or a name that jedi cannot place."""
    module = name.module_path
    if _is_this_file(module, name, path):
        if name.line is None or name.column is None:
            return None
        start = _offset(shadow.text, name.line, name.column)
        span = shadow.span_to_source(start, start + len(name.name))
        return Here(span) if span is not None else None
    if module is None:
        return None
    if name.line is None or name.column is None:
        return There(str(module), 1, 0, 0)
    return There(str(module), name.line, name.column, len(name.name))


def _is_this_file(module: Path | None, name: Any, path: str | None) -> bool:
    if path is None:
        return module is None and not name.in_builtin_module()
    return module is not None and Path(module) == Path(path)


def _ask[T](job: Callable[[Any, Any], T]) -> T | None:
    """The job's answer from the worker; None when it is off, late or failed."""
    future = worker.submit(job)
    if future is None:
        return None
    try:
        return future.result(timeout=config.completion_timeout)
    except TimeoutError:
        return None
    except Exception:  # jedi's own failure: logged, never raised into the protocol
        log.warning("jedi failed", exc_info=True)
        return None


def _markdown(name: Any, word: str) -> str:
    """What the hover shows for one of jedi's names. Not ``get_type_hint()``: it raises
    in jedi 0.20 (`os.path.join`)."""
    match name.type:
        case "function" | "class":
            keyword = "def" if name.type == "function" else "class"
            signatures = name.get_signatures()
            head = (
                f"{keyword} {signatures[0].to_string()}"
                if signatures
                else f"{keyword} {name.name}"
            )
        case "module":
            head = f"module {name.name}"
        case _:
            head = f"{word}: {name.name}"
    doc = name.docstring(raw=True)
    block = f"```python\n{head}\n```"
    return f"{block}\n\n{doc}" if doc else block


def _to_shadow(shadow: FileShadow, offset: int) -> int | None:
    """``shadow.to_shadow(offset)``; at the end of copied text (`@(name¦)`, the end of
    the file), just after its last character in the shadow."""
    at = shadow.to_shadow(offset)
    if at is None and offset > 0:
        before = shadow.to_shadow(offset - 1)
        at = None if before is None else before + 1
    return at


def _name_at(shadow: FileShadow, offset: int) -> int | None:
    """``_to_shadow``, where a name of the file stands: None where there is no word, or
    the word is one of the shadow's own (`x = ¦$(ls)` lands on a placeholder)."""
    at = _to_shadow(shadow, offset)
    if at is None:
        return None
    word = _word_at(shadow.text, at)
    return None if not word or is_internal(word) else at


def _is_word(char: str) -> bool:
    return char.isalnum() or char == "_"


def _word_at(text: str, at: int) -> str:
    """The identifier characters around an offset (empty when there are none)."""
    start = at
    while start > 0 and _is_word(text[start - 1]):
        start -= 1
    end = at
    while end < len(text) and _is_word(text[end]):
        end += 1
    return text[start:end]


def _line_column(text: str, at: int) -> tuple[int, int]:
    """jedi's position of an offset: line from 1, column in characters."""
    return text.count("\n", 0, at) + 1, at - (text.rfind("\n", 0, at) + 1)


def _offset(text: str, line: int, column: int) -> int:
    """The offset of jedi's position (line from 1, column in characters)."""
    start = 0
    for _ in range(line - 1):
        start = text.index("\n", start) + 1
    return start + column
