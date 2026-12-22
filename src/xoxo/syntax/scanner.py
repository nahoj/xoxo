"""The pushdown scanner, shared by the compiler and completion.

The scanner reads text left to right with a stack of frames. One handler per frame
kind reads a token at the current position; a frame that meets something it does not
own pops itself, and the frame below handles it. It never raises: unexpected input
becomes an ``ERROR`` token and scanning continues.

The handlers are functions of a ``ScanState`` and their frame, in modules of one
concern each: ``scan_module`` (between statements), ``scan_ops`` and ``scan_u``
(Unix operators, Unix words), ``scan_glob`` (g-strings), ``scan_test`` (``[[ … ]]``),
``scan_p`` and ``scan_pforms`` (Python text, the xoxo forms in it), all on top of
``scan_state``.

Frames (one handler each): ``MODULE`` (the default mode, U, or P after ``@@``; between
statements it is alone on the stack, so ``scan(stop=n)`` always knows the default),
``BODY`` (between the statements of a body: of a subshell, ``$(``, ``![``, etc.:
the module frame again, inside its closer),
``U_LIST`` (a command list: a U statement, ``$ ``, ``!(``; or only a pipeline after
``|$ ``), ``U_DQ`` and ``U_SQ`` (quotes in U), ``U_GLOB`` (the
word of a g-string), ``U_TEST`` (``[[ … ]]``), ``P_REGION`` (Python text: a P
statement, ``@ ``, ``@(``, a value pipe's stage), ``P_BRACKET``, and ``P_STR`` and
``P_FFIELD`` (through ``pylex``, PEP 701). A frame pops at its own ender (a quote,
``)``, a statement end, a ``HEADER_COLON`` in a header) and leaves anything else to the
frame below. Nested one-line blocks add no frame: their binding is the
nesting plan's.

A prefix is not a whole text. With ``stop``, the end of the text is not a line end:
where a rule looks at the next character (``|$`` and a space, ``&`` and the end of the
line, a keyword before the end of the line), an unknown next character keeps the reading
that more typing can still extend (``$`` alone is a variable being typed). Rule 1 of the
language holds: the mode of a character depends only on the text before it, except for
the one bounded look-ahead of the assignment rule in ``starts``. A hypothesis test
checks that the modes of ``scan(t[:n])`` equal those of ``scan(t)`` on ``[0, n)``.

Checkpoints. A line start reached through a ``NEWLINE`` with only
``MODULE`` on the stack is a checkpoint: the whole state there is the offset,
``MODULE.stmt_default``, whether a statement was seen (for ``@@``) and the token and
diagnostic counts, so scanning ``text[k:]`` from it gives the remaining tokens shifted
by ``k`` (``scan_cache``). Not checkpoints: a line start after a backslash-newline,
inside brackets, strings or a continued pipeline. State that crosses a line
(``statement_mode``, ``after_stmt``, ``line_colon``) is reset at a line start for that
reason. ERROR tokens that are found only when a construct ends (``NAME=value`` alone, a
redirection with no target) are appended then, so tokens are in order of emission, not
of position: the parser raises the diagnostic with the smallest start.
"""

from collections.abc import Callable
from typing import Any

from xoxo.syntax.scan_glob import finish_globs, scan_u_glob
from xoxo.syntax.scan_module import scan_body, scan_module
from xoxo.syntax.scan_ops import finish_u, scan_u_list
from xoxo.syntax.scan_p import scan_p, scan_p_str
from xoxo.syntax.scan_state import ScanState
from xoxo.syntax.scan_test import scan_test
from xoxo.syntax.scan_u import scan_u_dq
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import Checkpoint, FrameKind, Mode, ScanResult

# Each handler takes the frame class of its kinds: the table cannot say so in a type.
_HANDLERS: dict[FrameKind, Callable[[ScanState, Any], None]] = {
    FrameKind.MODULE: scan_module,
    FrameKind.BODY: scan_body,
    FrameKind.U_LIST: scan_u_list,
    FrameKind.U_DQ: scan_u_dq,
    FrameKind.U_GLOB: scan_u_glob,
    FrameKind.U_TEST: scan_test,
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
        finish_globs(state)
    return state.result()
