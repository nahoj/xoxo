"""User-facing error reports (ARCHITECTURE.md §11).

Errors of the source (syntax, expansion, a failed command) name the xoxo source line
and put carets under what failed; any other exception is a Python traceback, whose
carets Python draws from the positions the compiler mapped to the xoxo source.
"""

import os
import sys
import traceback
from collections.abc import Iterator
from dataclasses import dataclass
from types import TracebackType

import xoxo
from xoxo.compiler import source_of
from xoxo.runtime.types import CommandError, ExpansionError
from xoxo.syntax import SourceFile, Span, XoxoSyntaxError
from xoxo.syntax.diagnostics import location_lines

_PACKAGE_DIR = os.path.dirname(os.path.abspath(xoxo.__file__)) + os.sep


@dataclass(frozen=True, slots=True)
class _Where:
    """The place in the xoxo source that an exception passed through last."""

    src: SourceFile
    span: Span
    module_level: bool  # not inside a function or a class


def report(exc: BaseException, *, interactive: bool) -> None:
    """Print ``exc`` to stderr.

    Syntax errors are rendered with their source line and carets. Expansion errors and
    failed commands are one message under the line of the innermost xoxo frame, except
    a failed command at the interactive top level, which is one line. Other exceptions
    are tracebacks without the frames inside the xoxo package.
    """
    if isinstance(exc, XoxoSyntaxError):
        print(exc.render(), file=sys.stderr)
        return
    if isinstance(exc, ExpansionError | CommandError):
        where = _innermost_source_position(exc.__traceback__)
        lines = [f"xoxo: {exc}"]
        one_line = interactive and isinstance(exc, CommandError)
        if where is not None and not (one_line and where.module_level):
            lines = [*location_lines(where.src, where.span), *lines]
        print("\n".join(lines), file=sys.stderr)
        return
    formatted = traceback.TracebackException.from_exception(exc)
    formatted.stack = traceback.StackSummary.from_list(
        [f for f in formatted.stack if not _inside_xoxo(f.filename)]
    )
    print("".join(formatted.format()), end="", file=sys.stderr)


def _inside_xoxo(filename: str) -> bool:
    return os.path.abspath(filename).startswith(_PACKAGE_DIR)


def _entries(tb: TracebackType | None) -> Iterator[TracebackType]:
    while tb is not None:
        yield tb
        tb = tb.tb_next


def _innermost_source_position(tb: TracebackType | None) -> _Where | None:
    """Where the innermost frame that runs xoxo source was when it called on: the
    span of its current instruction (``co_positions``, UTF-8 byte columns), or its
    line when the instruction has no position."""
    found: _Where | None = None
    for entry in _entries(tb):
        frame = entry.tb_frame
        src = source_of(frame.f_code.co_filename)
        if src is None:
            continue
        line, end_line, col, end_col = list(frame.f_code.co_positions())[
            entry.tb_lasti // 2
        ]
        if line is None:
            continue
        start = src.offset_of_utf8(line, 0 if col is None else col)
        stop = start
        if col is not None and end_col is not None and end_line == line:
            stop = src.offset_of_utf8(line, end_col)
        elif col is None:
            stop = start + len(src.line_text(line))
        found = _Where(src, Span(start, stop), frame.f_code.co_name == "<module>")
    return found
