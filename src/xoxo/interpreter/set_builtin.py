"""`set`: `set -o NAME` over `shopt`, `set -x` over xonsh's tracer (decision 160).

The interpreter defines it through ``Backend.define_builtin``
(``interpreter.startup``). ``-o NAME`` is `shopt -s NAME`; ``-x`` is `trace on` for the
xoxo code that runs it.
"""

import sys
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING

from xoxo.compiler import source_of
from xoxo.interpreter.shopt import Shopt, option_names
from xoxo.runtime.backend import Backend

if TYPE_CHECKING:
    from types import FrameType

USAGE = "set: usage: set [-+x] [-+o [optname]]\n"

# `-e` and `-u` do nothing; turning them off cannot be honoured (decision 191).
_CANNOT_DISABLE = {
    "errexit": "a failed command raises unless its result is used (cmd || true)",
    "nounset": "an unset $NAME is always an error (${NAME:-default})",
}
_LETTERS = {"e": "errexit", "u": "nounset"}


def trace_calling_code(backend: Backend, on: bool) -> bool:
    """Turn the tracer on or off for the file of the xoxo code that called `set`: the
    first frame outward whose file is an xoxo source (not a string alias's). False when
    there is none (a Python file, `python -c`)."""
    frame: FrameType | None = sys._getframe(1)
    while frame is not None:
        name = frame.f_code.co_filename
        if source_of(name) is not None and not name.startswith("<alias "):
            backend.trace(name, on)
            return True
        frame = frame.f_back
    return False


class Set:
    """The `set` command: ``trace(on)`` says whether there was code to trace."""

    def __init__(self, shopt: Shopt, trace: Callable[[bool], bool]) -> None:
        self.shopt = shopt
        self.trace = trace

    def __call__(self, args: Sequence[str]) -> tuple[str | None, str | None, int]:
        if not args:
            return None, USAGE, 2
        out: list[str] = []
        err: list[str] = []
        status = 0
        rest = list(args)
        while rest:
            arg = rest.pop(0)
            if len(arg) < 2 or arg[0] not in "-+":
                return self._finish(out, [*err, _invalid(arg), USAGE], 2)
            on = arg[0] == "-"
            for letter in arg[1:]:
                if letter == "x":
                    if not self.trace(on):
                        err.append("set: -x: no xoxo code to trace\n")
                        status = 1
                elif letter in _LETTERS:
                    if not on:
                        refusal = _refusal(f"+{letter}", _LETTERS[letter])
                        return self._finish(out, [*err, refusal], 2)
                elif letter == "o":
                    flag = rest and rest[0][:1] in ("-", "+")
                    named = rest.pop(0) if rest and not flag else None
                    if named in _CANNOT_DISABLE:
                        if not on:
                            refusal = _refusal(f"+o {named}", named)
                            return self._finish(out, [*err, refusal], 2)
                        continue
                    status = max(status, self._option(on, named, out, err))
                else:
                    first = _invalid(f"{arg[0]}{letter}")
                    return self._finish(out, [*err, first, USAGE], 2)
        return self._finish(out, err, status)

    def _option(
        self, on: bool, name: str | None, out: list[str], err: list[str]
    ) -> int:
        """`-o NAME`, `+o NAME` or `-o`, `+o` alone; the status."""
        if name is not None:
            _, errors, status = self.shopt(["-s" if on else "-u", name])
            if errors:
                err.append(errors.replace("shopt:", "set:", 1))
            return status
        if on:
            shown = self.shopt([])[0]
        else:
            shown = "".join(
                f"set {'-' if getattr(self.shopt.target, n) else '+'}o {n}\n"
                for n in option_names()
            )
        out.append(shown or "")
        return 0

    @staticmethod
    def _finish(
        out: list[str], err: list[str], status: int
    ) -> tuple[str | None, str | None, int]:
        return "".join(out) or None, "".join(err) or None, status


def _refusal(option: str, name: str) -> str:
    return f"set: {option}: {name} cannot be disabled: {_CANNOT_DISABLE[name]}\n"


def _invalid(option: str) -> str:
    return f"set: {option}: invalid option\n"
