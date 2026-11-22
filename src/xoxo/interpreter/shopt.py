"""`shopt`: the boolean fields of ``config`` by name, with bash's flags (decision 117).

The interpreter defines it through ``Backend.define_builtin``
(``interpreter.startup``): the runtime does not import ``config``. `shopt -s NAME` is
``config.NAME = True``.
"""

from collections.abc import Sequence
from dataclasses import fields

from xoxo.config import Config, config

USAGE = "shopt: usage: shopt [-pqsu] [optname ...]\n"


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
                    return None, f"shopt: -{letter}: invalid option\n{USAGE}", 2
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
