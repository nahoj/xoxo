"""The pushdown scanner (ARCHITECTURE.md §7), shared by the compiler and completion.

The scanner reads text left to right with a stack of frames. One handler per frame
kind reads a token at the current position; a frame that meets something it does not
own pops itself, and the frame below handles it. It never raises: unexpected input
becomes an ``ERROR`` token and scanning continues.

The handlers live in five modules, one per concern: ``scan_module`` (between
statements), ``scan_ops`` and ``scan_u`` (Unix operators, Unix words), ``scan_p``
(Python text), all on top of ``scan_state``.
"""

from typing import TYPE_CHECKING, Any

from xoxo.syntax.scan_module import ModuleScanner
from xoxo.syntax.scan_ops import UOperatorScanner
from xoxo.syntax.scan_p import PScanner
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import FrameKind, Mode, ScanResult

if TYPE_CHECKING:
    from collections.abc import Callable


def scan(
    src: SourceFile, *, default: Mode = Mode.U, stop: int | None = None
) -> ScanResult:
    """Scan ``src`` into tokens and open frames.

    With ``stop=n`` only the first ``n`` characters are scanned, as a prefix that may
    continue (what completion needs): where the rules look at what follows a word, the
    end of the text is not taken as a line end. The result's stack is the open frames
    at that point, with the ``MODULE`` frame always at the bottom.
    """
    text = src.text if stop is None else src.text[:stop]
    return _Scanner(text, default, complete=stop is None).run()


class _Scanner(ModuleScanner, UOperatorScanner, PScanner):
    def run(self) -> ScanResult:
        handlers: dict[FrameKind, Callable[[Any], None]] = {  # each takes its own frame
            FrameKind.MODULE: self.scan_module,
            FrameKind.U_LIST: self.scan_u_list,
            FrameKind.U_DQ: self.scan_u_dq,
            FrameKind.P_STR: self.scan_p_str,
            FrameKind.P_REGION: self.scan_p,
            FrameKind.P_BRACKET: self.scan_p,
            FrameKind.P_FFIELD: self.scan_p,
        }
        stack, n = self.stack, self.n
        while self.pos < n:
            frame = stack[-1]
            handlers[frame.kind](frame)
        if self.eof_is_eol:
            self.finish_u()
        return self.result()
