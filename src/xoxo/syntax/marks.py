"""The modes of the line and of the text at the cursor, as the prompt shows them."""

from xoxo.syntax.scan_cache import ScanCache
from xoxo.syntax.status import split_margin
from xoxo.syntax.tokens import Mode


def modes_at(text: str, cursor: int, cache: ScanCache) -> tuple[Mode, Mode]:
    """The default mode of the line of ``cursor`` in ``text`` (a continued line is
    part of the line it continues), then the mode of the text at the cursor, both read
    from what is before it."""
    before = text[:cursor]
    if before[:1].isspace():
        # The margin only keeps the input out of the history. The `x` keeps the
        # indentation of a last line that is still empty.
        before = split_margin(before + "x")[1][:-1]
    result = cache.scan(before, stop=len(before))
    return result.line_mode, result.end_mode
