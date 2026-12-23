"""The modes the prompt's marks show: of the statement, then at the cursor."""

import pytest

from xoxo.syntax.marks import modes_at
from xoxo.syntax.scan_cache import ScanCache
from xoxo.syntax.tokens import Mode

SHOWN = {Mode.U: "$", Mode.P: "@"}

# (text with `¦` for the cursor, the statement's mode then the cursor's)
TABLE = [
    ("¦", "$$"),
    ("ls ¦", "$$"),
    ("impor¦", "$$"),
    ("import¦", "$$"),
    ("@ ¦", "@@"),
    ("import ¦", "@@"),
    ("x = ¦", "@@"),
    ("print(¦", "@@"),
    ("if True:\n    ¦", "@@"),
    ("if True:\n    $ ¦", "$$"),
    ("echo a \\\n    @(¦", "$@"),
    ("x = $(¦", "$$"),
    ("ls; ¦", "$$"),
    ("import os; ¦", "@@"),
    ("@@\n¦", "@@"),
    ("$(\n    ¦", "$$"),
    ("$(\n  if a:\n     ¦", "@@"),
    ("x = $(ls)¦", "@@"),
    ('echo "a @(b¦', "$@"),
    ("x = (\n    ¦", "@@"),
    ("if True:\n    x = $(¦", "$$"),
    ("if $ grep ¦", "@$"),
    ("¦@ x", "$$"),
    (" ls¦", "$$"),
    ("    ¦", "$$"),
    (" if a:\n     ¦", "@@"),
]


def shown(text: str, cursor: int, cache: ScanCache) -> str:
    return "".join(SHOWN[mode] for mode in modes_at(text, cursor, cache))


@pytest.mark.parametrize(("marked", "expected"), TABLE)
def test_modes(marked: str, expected: str) -> None:
    cursor = marked.index("¦")
    text = marked[:cursor] + marked[cursor + 1 :]
    assert shown(text, cursor, ScanCache()) == expected


def test_resumed_scan() -> None:
    text = (
        "ls; x = 1\n@ y\nif a:\n    $ echo $(\n      b\n    ) @(c)\n    d\n"
        'echo e \\\n  "@(f)"; g\n'
    )
    cache = ScanCache()
    for end in range(len(text) + 1):
        typed = text[:end]
        assert shown(typed, end, cache) == shown(typed, end, ScanCache()), typed
