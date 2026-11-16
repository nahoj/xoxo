"""The pushdown scanner (ARCHITECTURE.md §7), shared by the compiler and completion.

The scanner reads text left to right with a stack of frames. One handler per frame
kind reads a token at the current position; a frame that meets something it does not
own pops itself, and the frame below handles it. It never raises: unexpected input
becomes an ``ERROR`` token and scanning continues.

The handlers are functions of a ``ScanState`` and their frame, in modules of one
concern each: ``scan_module`` (between statements), ``scan_ops`` and ``scan_u``
(Unix operators, Unix words), ``scan_p`` and ``scan_pforms`` (Python text, the xoxo
forms in it), all on top of ``scan_state``.
"""

from collections.abc import Callable
from typing import Any

from xoxo.syntax.scan_module import scan_module
from xoxo.syntax.scan_ops import finish_u, scan_u_list
from xoxo.syntax.scan_p import scan_p, scan_p_str
from xoxo.syntax.scan_state import ScanState
from xoxo.syntax.scan_u import scan_u_dq
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import Checkpoint, FrameKind, Mode, ScanResult

# Each handler takes the frame class of its kinds: the table cannot say so in a type.
_HANDLERS: dict[FrameKind, Callable[[ScanState, Any], None]] = {
    FrameKind.MODULE: scan_module,
    FrameKind.U_LIST: scan_u_list,
    FrameKind.U_DQ: scan_u_dq,
    FrameKind.P_STR: scan_p_str,
    FrameKind.P_REGION: scan_p,
    FrameKind.P_BRACKET: scan_p,
    FrameKind.P_FFIELD: scan_p,
}


def scan(
    src: SourceFile,
    *,
    default: Mode = Mode.U,
    stop: int | None = None,
    resume: tuple[ScanResult, Checkpoint] | None = None,
) -> ScanResult:
    """Scan ``src`` into tokens and open frames.

    With ``stop=n`` only the first ``n`` characters are scanned, as a prefix that may
    continue (what completion needs): where the rules look at what follows a word, the
    end of the text is not taken as a line end. The result's stack is the open frames
    at that point, with the ``MODULE`` frame always at the bottom.

    ``resume`` is an earlier result and one of its checkpoints, at or before the first
    character where ``src`` differs from the text of that result: the scan starts
    there and gives the result of a whole scan (``default`` is then the earlier one).
    """
    text = src.text if stop is None else src.text[:stop]
    complete = stop is None
    if resume is None:
        state = ScanState(text, default, complete=complete)
    else:
        state = ScanState.resumed(text, *resume, complete=complete)
    stack, n = state.stack, state.n
    while state.pos < n:
        frame = stack[-1]
        _HANDLERS[frame.kind](state, frame)
    if state.eof_is_eol:
        finish_u(state)
    return state.result()
