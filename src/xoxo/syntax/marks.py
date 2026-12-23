"""The modes of the statement and of the text at the cursor, as the prompt shows
them."""

from xoxo.syntax.scan_cache import ScanCache
from xoxo.syntax.status import split_margin
from xoxo.syntax.tokens import BodyFrame, Mode, ModuleFrame, ScanResult, Tok


def modes_at(text: str, cursor: int, cache: ScanCache) -> tuple[Mode, Mode]:
    """The mode of the statement at ``cursor`` in ``text``, then that of the text at
    the cursor, both read from what is before it."""
    before = text[:cursor]
    if before[:1].isspace():
        # The margin only keeps the input out of the history. The `x` keeps the
        # indentation of a last line that is still empty.
        before = split_margin(before + "x")[1][:-1]
    result = cache.scan(before, stop=len(before))
    return _statement_mode(result), result.end_mode


def _statement_mode(result: ScanResult) -> Mode:
    """The mode of the innermost statement still open; between statements, that of one
    that would start there."""
    for frame in reversed(result.stack):
        if isinstance(frame, (ModuleFrame, BodyFrame)):
            break
        if frame.opener is Tok.STMT_U:
            return Mode.U
        if frame.opener is Tok.STMT_P:
            return Mode.P
    return result.next_default
