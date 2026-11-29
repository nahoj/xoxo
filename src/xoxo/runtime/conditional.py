"""`[[ … ]]` as a command that runs in bash (decision 165).

The compiler gives the text of the expression with a placeholder for each operand
(`${1}`, or `"${1}"` when the word was all quoted) and the operands as parts of words.
Here each operand becomes one string, and the expression is run by

    bash --norc --noprofile -c '[[ … ]]' bash OPERAND…

so that bash sees values and never the user's text. An operand of `-eq` and the like
that is not an integer is an error here: bash would evaluate it as arithmetic, which
can run a command (`a[$(cmd)]`).
"""

import re
import shlex
from collections.abc import Callable, Sequence

from xoxo.runtime.expand import ExpandEnv, Part, expand_operand
from xoxo.runtime.types import Command, ExpansionError, Redirect

__all__ = ["command"]

_INTEGER = re.compile(r"[ \t]*[+-]?[0-9]+[ \t]*")
_PLACEHOLDER = re.compile(r'"?\$\{(\d+)\}"?')
# What makes a character of a quoted part special where bash reads a pattern (after
# `==`, `!=`, `=`; extended patterns included) or an extended regular expression.
_PATTERN_SPECIAL = re.compile(r"[^\w]")
_REGEX_SPECIAL = re.compile(r"[\\^$.\[\]|()*+?{}]")
_ESCAPES: dict[str, Callable[[str], str] | None] = {
    "plain": None,
    "pattern": lambda text: _PATTERN_SPECIAL.sub(r"\\\g<0>", text),
    "regex": lambda text: _REGEX_SPECIAL.sub(r"\\\g<0>", text),
}


def command(
    env: ExpandEnv,
    script: str,
    operands: Sequence[Sequence[Part]],
    ints: Sequence[int],
    redirects: Sequence[list[Redirect]],
) -> Command:
    """The command that runs ``script`` in bash. Each operand is ``(context, part…)``
    (``context`` says whether it is a plain word, a `pattern` or a `regex`); ``ints``
    are the numbers (from 1) of the operands that must be integers."""
    values = [
        expand_operand(operand[1:], env, _ESCAPES[str(operand[0])])
        for operand in operands
    ]
    for number in ints:
        if _INTEGER.fullmatch(values[number - 1]) is None:
            raise ExpansionError(
                f"`[[ … ]]`: {values[number - 1]!r} is not an integer"
                " (arithmetic is Python's: `@(…)`)"
            )
    argv = ("command", "bash", "--norc", "--noprofile", "-c", script, "bash", *values)
    flat = tuple(r for group in redirects for r in group)
    # An empty `BASH_ENV`: a non-interactive bash would source that file at each test.
    return Command(argv, flat, {"BASH_ENV": ""}, _shown(script, values))


def _shown(script: str, values: Sequence[str]) -> str:
    """The expression as a message names it: the operands in place of the
    placeholders."""
    return _PLACEHOLDER.sub(lambda m: shlex.quote(values[int(m[1]) - 1]), script)
