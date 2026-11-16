"""Resumable scans for completion (ARCHITECTURE.md §7.1, decision 44).

Between two keystrokes only the end of the buffer usually changes. ``ScanCache`` keeps
the last result and, for the next text, continues from the last checkpoint that comes
before the first changed character, so the cost is that of the edited statement, not
of the buffer. The cache only saves time: its results equal those of ``scan``.
"""

from bisect import bisect_right

from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import Checkpoint, ScanResult


class ScanCache:
    """``scan`` of the last text, reused for the next one."""

    def __init__(self) -> None:
        # One snapshot, replaced whole: a completion thread may overlap the next call.
        self._last: tuple[str, ScanResult] | None = None

    def scan(self, text: str, *, stop: int | None = None) -> ScanResult:
        """The result of ``scan(SourceFile(…, text), stop=stop)``."""
        scanned = text if stop is None else text[:stop]
        src = SourceFile("<cache>", text)
        last = self._last
        resume = None
        if last is not None:
            before, result = last
            # A checkpoint depends only on the text before it, so it holds for the new
            # text when that part is unchanged. (The tokens after the last one of a
            # prefix scan do not match a whole scan: they are not copied.)
            changed = _first_difference(before, scanned)
            index = bisect_right(result.checkpoints, changed, key=_offset) - 1
            if index >= 0:
                resume = (result, result.checkpoints[index])
        result = scan(src, stop=stop, resume=resume)
        self._last = (scanned, result)
        return result


def _offset(checkpoint: Checkpoint) -> int:
    return checkpoint.offset


def _first_difference(a: str, b: str) -> int:
    """The length of the longest common prefix of ``a`` and ``b``."""
    low, high = 0, min(len(a), len(b))
    if a[:high] == b[:high]:
        return high
    while low < high:  # a[:low] == b[:low], a[:high] != b[:high]
        middle = (low + high + 1) // 2
        if a[:middle] == b[:middle]:
            low = middle
        else:
            high = middle - 1
    return low
