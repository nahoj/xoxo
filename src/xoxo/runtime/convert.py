"""Conversions between Python values, arguments, text and stdin.

The rules are the language reference's, Conversions.

Functions of values, pure but ``report_exit``, which also prints; the expansion
(``expand``), ``Ops`` and whatever ends on a ``SystemExit`` use them.
"""

import json
import os
import sys
from collections.abc import Iterable, Mapping
from typing import TextIO

from xoxo.runtime.types import ExpansionError

_SCALARS = (str, bytes, os.PathLike, int, float)


def _describe(value: object) -> str:
    return "None" if value is None else type(value).__name__


def _is_scalar(value: object) -> bool:
    """Whether ``to_scalar`` has a row for it (a `bool` has none, though an `int`)."""
    return isinstance(value, _SCALARS) and not isinstance(value, bool)


def to_scalar(value: object) -> str:
    """One argument from a `str`, path, `bytes`, `int` or `float` (language
    reference, Conversions).

    This is the conversion inside `"…"`, where a list is an error.
    """
    if isinstance(value, str):
        return value
    if isinstance(value, bytes | os.PathLike):
        return os.fsdecode(value)
    if isinstance(value, int | float) and not isinstance(value, bool):
        return str(value)
    raise ExpansionError(f"cannot use a {_describe(value)} as an argument")


def to_args(value: object) -> list[str]:
    """The arguments a value stands for: one for a scalar, one per element of another
    iterable, none for an empty one (language reference, Conversions)."""
    if _is_scalar(value):
        return [to_scalar(value)]
    if isinstance(value, Iterable):
        return [to_scalar(item) for item in value]
    raise ExpansionError(f"cannot use a {_describe(value)} as an argument")


def strip_text(text: str) -> str:
    """Captured text as a value: without its trailing newlines (language reference,
    Conversions)."""
    return text.rstrip("\n")


def exit_status(leaving: SystemExit) -> int:
    """The status that a ``SystemExit`` stands for, as the process would exit."""
    code = leaving.code
    if isinstance(code, int):
        return code
    return 0 if code is None else 1


def report_exit(leaving: SystemExit, stderr: TextIO | None = None) -> int:
    """``exit_status`` of a ``SystemExit`` that ends something here; as Python, a code
    that is neither None nor an `int` is a message, printed on ``stderr`` (default:
    ``sys.stderr``)."""
    code = leaving.code
    if code is not None and not isinstance(code, int):
        print(code, file=stderr or sys.stderr)
    return exit_status(leaving)


def to_stdin_bytes(value: object) -> bytes:
    """The bytes a value feeds to a command's stdin (language reference,
    Conversions). A dict, and an element that is a dict, list or tuple, is a line of
    JSON (decision 202)."""
    if isinstance(value, str):
        data = _encode(value)
        return data if not data or data.endswith(b"\n") else data + b"\n"
    if isinstance(value, bytes):
        return value
    if isinstance(value, Mapping):
        return _json_line(value)
    if isinstance(value, Iterable):
        return b"".join(_line(item) for item in value)
    return to_stdin_bytes(str(value))


def _json_line(value: object) -> bytes:
    """``value`` as one line of JSON (what `str` would show is no tool's input)."""
    return _encode(json.dumps(value, ensure_ascii=False, default=str)) + b"\n"


def _encode(text: str) -> bytes:
    return text.encode("utf-8", "surrogateescape")


def _line(item: object) -> bytes:
    """An element of an iterable value: one line."""
    if isinstance(item, str):
        return _encode(item) + b"\n"
    if isinstance(item, bytes):
        return item + b"\n"
    if isinstance(item, Mapping | list | tuple):
        return _json_line(item)
    return _encode(str(item)) + b"\n"
