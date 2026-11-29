"""Python's `SyntaxWarning`s of a check, collected per thread (decision 173).

``warnings.catch_warnings`` swaps module globals, so two checks that overlap in the
language server's thread pool can leave the swap in place. ``install()`` instead puts
one ``showwarning`` in place, once: a thread that is ``collecting()`` keeps its
`SyntaxWarning`s in a list of its own; anything else goes to the previous function.
The filters are not changed. Standard library only.
"""

import threading
import warnings
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, TextIO

__all__ = ["Caught", "active", "collecting", "install", "installed"]

# A collected warning: message, filename, line.
Caught = tuple[str, str, int]

_local = threading.local()
_previous: Any = warnings.showwarning


def _collector() -> list[Caught] | None:
    collector: list[Caught] | None = getattr(_local, "collector", None)
    return collector


def _show(
    message: Warning | str,
    category: type[Warning],
    filename: str,
    lineno: int,
    file: TextIO | None = None,
    line: str | None = None,
) -> None:
    collector = _collector()
    if collector is not None and issubclass(category, SyntaxWarning):
        collector.append((str(message), filename, lineno))
        return
    _previous(message, category, filename, lineno, file, line)


def install() -> None:
    """Put the collecting ``showwarning`` in place. Idempotent; call it before the
    threads that collect start (a ``catch_warnings`` block that ends undoes it, and a
    later call puts it back)."""
    global _previous
    if not installed():
        _previous = warnings.showwarning
        warnings.showwarning = _show


def installed() -> bool:
    """Whether ``install()`` is in effect."""
    return warnings.showwarning is _show


def active() -> bool:
    """Whether the calling thread is collecting."""
    return _collector() is not None


@contextmanager
def collecting() -> Iterator[list[Caught]]:
    """The calling thread's `SyntaxWarning`s that reach ``showwarning`` in the block
    (those its filters let through), in a new list; the previous list, if any, is put
    back at the end (nesting works)."""
    outer = _collector()
    caught: list[Caught] = []
    _local.collector = caught
    try:
        yield caught
    finally:
        _local.collector = outer
