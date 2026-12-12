"""How the REPL shows the value of an expression (decision 201): ``sys.displayhook``.

Python syntax laid out to the terminal's width by rich, and a table for a list of
rows. Rich is imported on the first value, not at start-up (ARCHITECTURE.md, Latency
budgets). Scripts and ``xoxo -c`` never install the hook (``repl.loop`` does).
"""

import builtins
import shutil
import sys
from collections.abc import Mapping
from typing import TYPE_CHECKING

from xoxo.config import config

if TYPE_CHECKING:
    from rich.table import Table

_NOT_SCALAR = (Mapping, list, tuple, set, frozenset)


def _is_scalar(value: object) -> bool:
    return not isinstance(value, _NOT_SCALAR)


def _cell(value: object) -> str:
    return value if isinstance(value, str) else repr(value)


def _is_number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _table_of(value: object) -> "Table | None":
    """The table that shows ``value``, or None when it is no list of rows: at least
    two rows, all mappings with ``str`` keys and scalar values (a header, the keys in
    first-seen order, an empty cell for a missing key), or all lists or tuples of one
    length (at least 2) of scalars (no header)."""
    if not isinstance(value, list | tuple) or len(value) < 2:
        return None
    from rich.box import SIMPLE_HEAD
    from rich.table import Table
    from rich.text import Text

    if all(isinstance(row, Mapping) for row in value):
        rows: list[Mapping[object, object]] = list(value)
        if not all(
            isinstance(k, str) and _is_scalar(v) for row in rows for k, v in row.items()
        ):
            return None
        keys = list(dict.fromkeys(k for row in rows for k in row))
        if not keys:
            return None
        grid = [[row.get(k, "") for k in keys] for row in rows]
        table = Table(box=SIMPLE_HEAD, show_edge=False)
        for name in keys:
            table.add_column(str(name))
    elif all(isinstance(row, list | tuple) for row in value):
        width = len(value[0])
        if width < 2 or any(len(row) != width for row in value):
            return None
        if not all(_is_scalar(v) for row in value for v in row):
            return None
        grid = [list(row) for row in value]
        table = Table(box=SIMPLE_HEAD, show_header=False, show_edge=False)
        for _ in range(width):
            table.add_column()
    else:
        return None
    columns = [list(col) for col in zip(*grid, strict=True)]
    for index, col in enumerate(columns):
        if all(_is_number(v) for v in col):
            table.columns[index].justify = "right"
    for row in grid:
        table.add_row(*(Text(_cell(v)) for v in row))
    return table


def render(value: object, width: int, color: bool) -> str:
    """``value`` as shown at the prompt, in ``width`` columns."""
    import io

    from rich.console import Console
    from rich.pretty import Pretty

    buffer = io.StringIO()
    console = Console(
        file=buffer,
        width=width,
        force_terminal=color,
        color_system="auto" if color else None,
    )
    console.print(_table_of(value) or Pretty(value))
    return buffer.getvalue()


def displayhook(value: object) -> None:
    """Python's display protocol: None shows nothing, else ``_`` is the value."""
    if value is None:
        return
    if not config.pretty:
        sys.__displayhook__(value)
        return
    builtins._ = None  # type: ignore[attr-defined]
    try:
        text = render(value, shutil.get_terminal_size().columns, sys.stdout.isatty())
    except Exception:  # a broken __rich_repr__; a raising __repr__ raises again here
        text = repr(value) + "\n"
    sys.stdout.write(text)
    builtins._ = value  # type: ignore[attr-defined]
