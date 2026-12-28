"""User-facing error reports.

Errors of the source (syntax, expansion, a failed command) name the xoxo source line
and put carets under what failed; any other exception is a Python traceback, whose
carets Python draws from the positions the compiler mapped to the xoxo source.
"""

import itertools
import os
import re
import sys
import traceback
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from types import TracebackType

import xoxo
from xoxo.compiler import source_of
from xoxo.compiler.bash_forms import COMMAND_HINT, at_name_hint, extglob_hint
from xoxo.runtime.types import CommandError, ExpansionError
from xoxo.syntax import SourceFile, Span, XoxoSyntaxError
from xoxo.syntax.diagnostics import location_lines

_PACKAGE_DIR = os.path.dirname(os.path.abspath(xoxo.__file__)) + os.sep
# The function of a body with statements (``compiler.bodies``).
_BODY_FUNCTION = re.compile(r"__xoxo_b\d+__")
_UNBOUND = re.compile(r"local variable '(\w+)'")


@dataclass(frozen=True, slots=True)
class _Where:
    """The place in the xoxo source that an exception passed through last."""

    src: SourceFile
    span: Span
    module_level: bool  # not inside a function or a class


def report(
    exc: BaseException,
    *,
    interactive: bool,
    is_command: Callable[[str], bool] = lambda name: False,
) -> None:
    """Print ``exc`` to stderr.

    Syntax errors are rendered with their source line and carets. Expansion errors and
    failed commands are one message under the line of the innermost xoxo frame, except
    a failed command at the interactive top level, which prints nothing. Other
    exceptions are tracebacks without the frames inside the xoxo package. A
    ``NameError`` at the prompt on a name for which ``is_command`` holds gets the
    ``$ `` hint (a command typed in a block reads as Python), and an
    ``UnboundLocalError`` in a subshell's body says why the name has no value.
    """
    if isinstance(exc, XoxoSyntaxError):
        print(exc.render(), file=sys.stderr)
        return
    if isinstance(exc, ExpansionError | CommandError):
        where = _innermost_source_position(exc.__traceback__)
        if (
            interactive
            and isinstance(exc, CommandError)
            and where is not None
            and where.module_level
        ):
            return  # the command said what it had to; `$?` holds its `Result`
        lines = [f"xoxo: {exc}"]
        if where is not None:
            lines = [*location_lines(where.src, where.span), *lines]
        print("\n".join(lines), file=sys.stderr)
        return
    formatted = traceback.TracebackException.from_exception(exc)
    formatted.stack = traceback.StackSummary.from_list(
        [f for f in formatted.stack if not _plumbing(f.filename)]
    )
    for entry in formatted.stack:
        if _BODY_FUNCTION.fullmatch(entry.name):
            entry.name = "<lambda>"  # what a body's commands run in
    print("".join(formatted.format()), end="", file=sys.stderr)
    if isinstance(exc, UnboundLocalError) and (name := _unbound_in_subshell(exc)):
        print(
            f"hint: `{name}` has no value yet, in this subshell or around it; "
            f"`${{{name}:-default}}` reads a name that may have none",
            file=sys.stderr,
        )
    if isinstance(exc, NameError) and exc.name:
        where = _innermost_source_position(exc.__traceback__)
        if where is not None:
            line = where.src.line_text(where.src.line_col(where.span.start)[0])
            hint = extglob_hint(line, exc.name) or at_name_hint(line, exc.name)
            if hint:
                print(f"hint: {hint}", file=sys.stderr)
            elif interactive and is_command(exc.name):
                print(f"hint: {COMMAND_HINT}", file=sys.stderr)


def _unbound_in_subshell(exc: UnboundLocalError) -> str | None:
    """The name that ``exc`` says is unbound, when the frame that raised it is a
    subshell's body: the only body that has locals of its own."""
    last = None
    for entry in _entries(exc.__traceback__):
        last = entry.tb_frame.f_code.co_name
    if last is None or not _BODY_FUNCTION.fullmatch(last):
        return None
    found = _UNBOUND.search(str(exc))  # the exception has no `name`
    return None if found is None else found[1]


def _inside_xoxo(filename: str) -> bool:
    return os.path.abspath(filename).startswith(_PACKAGE_DIR)


def _plumbing(filename: str) -> bool:
    """A frame of xoxo, or of xonsh's ``aliases.py`` (it calls a function alias:
    ``run_alias_by_params``, ``FuncAlias.__call__``). Found by its module: a function
    alias has run, so the module is loaded."""
    if _inside_xoxo(filename):
        return True
    module = sys.modules.get("xonsh.aliases")
    aliases_file = getattr(module, "__file__", None)
    return aliases_file is not None and os.path.abspath(filename) == os.path.abspath(
        aliases_file
    )


def _entries(tb: TracebackType | None) -> Iterator[TracebackType]:
    while tb is not None:
        yield tb
        tb = tb.tb_next


def _position(entry: TracebackType) -> tuple[int, int | None, int | None, int | None]:
    """The line, end line, column and end column (UTF-8 bytes) of the instruction
    that ``entry`` was executing; just its line when it has no position, or none was
    recorded (``tb_lasti`` is -1)."""
    lasti = entry.tb_lasti
    if lasti >= 0:
        positions = entry.tb_frame.f_code.co_positions()
        line, end_line, col, end_col = next(
            itertools.islice(positions, lasti // 2, None), (None,) * 4
        )
        if line is not None:
            return line, end_line, col, end_col
    return entry.tb_lineno, None, None, None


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
        line, end_line, col, end_col = _position(entry)
        start = src.offset_of_utf8(line, 0 if col is None else col)
        stop = start
        if col is not None and end_col is not None and end_line == line:
            stop = src.offset_of_utf8(line, end_col)
        elif col is None:
            stop = start + len(src.line_text(line))
        found = _Where(src, Span(start, stop), frame.f_code.co_name == "<module>")
    return found
