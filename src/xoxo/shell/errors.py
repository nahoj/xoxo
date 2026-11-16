"""User-facing error reports (ARCHITECTURE.md §11)."""

import os
import sys
import traceback

import xoxo
from xoxo.syntax import XoxoSyntaxError

_PACKAGE_DIR = os.path.dirname(os.path.abspath(xoxo.__file__)) + os.sep


def report(exc: BaseException) -> None:
    """Print ``exc`` to stderr: syntax errors as rendered, others as a traceback.

    Tracebacks omit the frames inside the xoxo package, so they show the user's code.
    """
    if isinstance(exc, XoxoSyntaxError):
        print(exc.render(), file=sys.stderr)
        return
    formatted = traceback.TracebackException.from_exception(exc)
    formatted.stack = traceback.StackSummary.from_list(
        [
            f
            for f in formatted.stack
            if not os.path.abspath(f.filename).startswith(_PACKAGE_DIR)
        ]
    )
    print("".join(formatted.format()), end="", file=sys.stderr)


def _inside_xoxo(filename: str) -> bool:
    return os.path.abspath(filename).startswith(_PACKAGE_DIR)
