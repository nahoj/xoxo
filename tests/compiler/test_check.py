"""``compiler.check``: the error ``compile_xoxo`` raises, with nothing registered (A§21)."""

import linecache

import pytest

from xoxo.compiler import check, source_of
from xoxo.syntax import SourceFile

ROWS = [
    ("ls\n", None, None),
    ("ls >", "`>` needs a target", None),
    ("for f in *; do echo $f; done\n", "bash's `for … do … done` is not xoxo", None),
    ("x = 1\nreturn 1\n", None, "return"),
    ("for i in range(2): echo hi\n", None, "$ "),
]
IDS = ["valid", "redirect", "bash for", "top-level return", "command in a block"]


@pytest.mark.parametrize(("text", "message", "needle"), ROWS, ids=IDS)
def test_check(text: str, message: str | None, needle: str | None) -> None:
    error = check(SourceFile("check-probe.xo", text))
    if message is None and needle is None:
        assert error is None
        return
    assert error is not None
    diagnostic = error.diagnostic
    if message is not None:
        assert diagnostic.message == message
    if needle is not None:
        assert needle in diagnostic.message + (diagnostic.hint or "")
    if text.startswith("x = 1"):
        assert text[: diagnostic.span.start].count("\n") == 1  # its own line


def test_check_registers_nothing() -> None:
    name = "check-registers-nothing.xo"
    check(SourceFile(name, "ls\n"))
    check(SourceFile(name, "ls >"))
    assert name not in linecache.cache
    assert source_of(name) is None
