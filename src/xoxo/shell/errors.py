"""User-facing error reports (ARCHITECTURE.md §11)."""

import os
import sys
import traceback

import xoxo
from xoxo.runtime.types import ExpansionError
from xoxo.syntax import XoxoSyntaxError

_PACKAGE_DIR = os.path.dirname(os.path.abspath(xoxo.__file__)) + os.sep


def report(exc: BaseException) -> None:
    """Print ``exc`` to stderr: syntax errors as rendered, expansion errors as one
    line, others as a traceback.

    Tracebacks omit the frames inside the xoxo package, so they show the user's code.
    """
    if isinstance(exc, XoxoSyntaxError):
        print(exc.render(), file=sys.stderr)
        return
    if isinstance(exc, ExpansionError):  # carets come with M5 (A§11)
        print(f"xoxo: {exc}", file=sys.stderr)
        return
    formatted = traceback.TracebackException.from_exception(exc)
    formatted.stack = traceback.StackSummary.from_list(
        [f for f in formatted.stack if not _inside_xoxo(f.filename)]
    )
    print("".join(formatted.format()), end="", file=sys.stderr)


def _inside_xoxo(filename: str) -> bool:
    return os.path.abspath(filename).startswith(_PACKAGE_DIR)
