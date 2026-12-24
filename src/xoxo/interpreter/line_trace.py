"""xoxo's own tracer, for the sources that are not files: `<xoxo-N>` of the prompt,
`<string>` of `-c`, `<stdin>`. xonsh's tracer follows files by their path, so it does
not serve them. On or off for all of them at once.

It prints `NAME:LINE:text` as xonsh's does, but to standard error as bash does (the
`sys.stderr` of the thread that runs the line), once when the same line comes twice in a
row. Built on ``sys.monitoring``: the lines and calls of any other code cost one event
each.

``sys.monitoring`` has no line event for a body on the line where its code starts (a
subshell of one line per statement is a lambda, `def f(): …`), so the start of such a
code is traced too, as ``sys.settrace`` would.
"""

import dis
import linecache
import sys
from types import CodeType

from xoxo.compiler import is_compiled

__all__ = ["switch"]

_TOOL = 4  # of ``sys.monitoring``: neither a debugger's, coverage's nor a profiler's


class _Tracer:
    def __init__(self) -> None:
        self.last: tuple[str, int] | None = None

    def line(self, code: CodeType, number: int) -> object:
        if not _is_traced(code):
            return sys.monitoring.DISABLE
        where = (code.co_filename, number)
        if where != self.last:
            self.last = where
            text = linecache.getline(*where).rstrip()
            print(f"{code.co_filename}:{number}:{text}", file=sys.stderr, flush=True)
        return None

    def start(self, code: CodeType, offset: int) -> object:
        if not _is_traced(code):
            return sys.monitoring.DISABLE
        if _body_on_first_line(code):
            self.line(code, code.co_firstlineno)
        return None


def _is_traced(code: CodeType) -> bool:
    """Whether ``code`` is of an xoxo source that is not a file (a prompt function of
    rc.xo runs at each prompt). The name does not say enough: `dataclasses` names its
    own code `<string>` too."""
    return code.co_filename.startswith("<") and is_compiled(code)


def _body_on_first_line(code: CodeType) -> bool:
    """Whether what runs first in ``code`` is on its first line."""
    instructions = dis.get_instructions(code)
    for instruction in instructions:
        if instruction.opname == "RESUME":
            break
    first = next(instructions, None)
    if first is None or first.positions is None:
        return False
    return first.positions.lineno == code.co_firstlineno


_tracer = _Tracer()


def switch(on: bool) -> None:
    """Print each line of xoxo code that runs from here on, in every thread, or stop."""
    monitoring = sys.monitoring
    events = monitoring.events
    if monitoring.get_tool(_TOOL) is None:
        if not on:
            return
        monitoring.use_tool_id(_TOOL, "xoxo")
        monitoring.register_callback(_TOOL, events.LINE, _tracer.line)
        monitoring.register_callback(_TOOL, events.PY_START, _tracer.start)
    if on:
        monitoring.set_events(_TOOL, events.LINE | events.PY_START)
        monitoring.restart_events()  # the lines that were disabled before
    else:
        monitoring.set_events(_TOOL, events.NO_EVENTS)
