"""`shopt` and `set`: the boolean fields of ``config`` by name, with bash's flags, and
`set` over them: `set -o NAME` is `shopt -s NAME`, `set -x` is `trace on` for the xoxo
code that runs it (which `trace on` alone is too).

Defined through ``Backend.define_builtin`` (``interpreter.builtins``): the runtime does
not import ``config``.
"""

import sys
from collections.abc import Callable, Sequence
from dataclasses import fields
from typing import TYPE_CHECKING

from xoxo.compiler import source_of
from xoxo.config import Config, config
from xoxo.interpreter import line_trace
from xoxo.runtime.backend import Backend

if TYPE_CHECKING:
    from types import FrameType

SHOPT_USAGE = "shopt: usage: shopt [-pqsu] [optname ...]\n"


def option_names() -> list[str]:
    """The boolean fields of ``Config``, in their order."""
    return [f.name for f in fields(Config) if f.type is bool]


class Shopt:
    """The `shopt` command over ``target``."""

    def __init__(self, target: Config = config) -> None:
        self.target = target

    def __call__(self, args: Sequence[str]) -> tuple[str | None, str | None, int]:
        flags: set[str] = set()
        rest = list(args)
        while rest and rest[0].startswith("-") and len(rest[0]) > 1:
            arg = rest.pop(0)
            if arg == "--":
                break
            for letter in arg[1:]:
                if letter not in "pqsu":
                    return None, f"shopt: -{letter}: invalid option\n{SHOPT_USAGE}", 2
                flags.add(letter)
        if {"s", "u"} <= flags:
            message = "shopt: cannot set and unset shell options simultaneously\n"
            return None, message, 1
        known = option_names()
        errors: list[str] = []
        valid = []
        for name in rest:
            if name in known:
                valid.append(name)
            else:
                errors.append(f"shopt: {name}: invalid shell option name\n")
        status = 1 if errors else 0
        lines: list[str] = []
        setting = "s" in flags or "u" in flags
        if setting and rest:
            for name in valid:
                setattr(self.target, name, "s" in flags)
        elif setting:  # `-s` or `-u` alone: the options that are on, or off
            wanted = "s" in flags
            lines = [
                self._line(n, flags) for n in known if getattr(self.target, n) is wanted
            ]
        else:
            shown = valid if rest else known
            lines = [self._line(n, flags) for n in shown]
            if rest and not all(getattr(self.target, n) for n in valid):
                status = 1
        out = "" if "q" in flags else "".join(lines)
        return out or None, "".join(errors) or None, status

    def _line(self, name: str, flags: set[str]) -> str:
        on = bool(getattr(self.target, name))
        if "p" in flags:
            return f"shopt {'-s' if on else '-u'} {name}\n"
        return f"{name:<15}\t{'on' if on else 'off'}\n"


SET_USAGE = "set: usage: set [-+x] [-+o [optname]]\n"

# `-e` and `-u` do nothing; turning them off cannot be honoured.
_CANNOT_DISABLE = {
    "errexit": "a failed command raises unless its result is used (cmd || true)",
    "nounset": "an unset $NAME is always an error (${NAME:-default})",
}
_LETTERS = {"e": "errexit", "u": "nounset"}


def trace_calling_code(backend: Backend, on: bool) -> bool:
    """Turn tracing on or off for the xoxo code that called `set` or `trace`: that of
    the first frame outward whose file is an xoxo source (not a string alias's). For a
    file it is xonsh's tracer on that file, else ``line_trace``. False when there is no
    such frame (a Python file, `python -c`)."""
    frame: FrameType | None = sys._getframe(1)
    while frame is not None:
        name = frame.f_code.co_filename
        if source_of(name) is not None and not name.startswith("<alias "):
            if name.startswith("<"):  # no file: `<xoxo-1>`, `<string>`, …
                line_trace.switch(on)
            else:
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
            return None, SET_USAGE, 2
        out: list[str] = []
        err: list[str] = []
        status = 0
        rest = list(args)
        while rest:
            arg = rest.pop(0)
            if len(arg) < 2 or arg[0] not in "-+":
                return self._finish(out, [*err, _invalid(arg), SET_USAGE], 2)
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
                    return self._finish(out, [*err, first, SET_USAGE], 2)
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
