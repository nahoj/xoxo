"""The line printed for a command that was not found, with its hint.

Standard library only; the backend decides *that* a command is not found, this module
only says it (ARCHITECTURE.md §10.5).
"""

import ast
import re
from collections.abc import Mapping

_HINTS = {
    "export": (
        'set a variable with `$NAME = "value"`, or `NAME=value cmd` for one command'
    ),
    "unset": "`del $NAME`",
    "alias": '`aliases["name"] = "cmd args"`',
    "history": "the history is prompt_toolkit's: Up, and ^R to search",
    "type": "`which NAME` says what a name runs",
    "until": "`while not $ cmd: …`",
    "function": "`def name(): $ cmd`",
    "[[": "`test -f x` or `[ -f x ]`",
    "local": "a variable is Python's: `a = 1`; `$NAME = …` for the environment",
    "declare": "a variable is Python's: `a = 1`; `$NAME = …` for the environment",
    "typeset": "a variable is Python's: `a = 1`; `$NAME = …` for the environment",
    "select": "no `select`: print the choices, then `input()`",
    "set": "a script already stops at a failed command (SPEC §9.2)",
}

# xonsh names that xoxo removed (docs/differences_from_xonsh.toml, "xonsh builtins
# removed"): the `Builtins` alias table, and `XonshBackend` for the Python names.
_REMOVED = (
    "completer",
    "compilex",
    "evalx",
    "execx",
    "source-cmd",
    "timeit",
    "xonfig",
    "xreset",
    "xxonsh",
)
_HINTS.update(dict.fromkeys(_REMOVED, "this xonsh builtin is not available in xoxo"))

# A name worth parsing as arithmetic has one of these; `/` is never one (a path).
_OPERATORS = frozenset("+-*%()")
_ARITHMETIC_NODES = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.Name,
    ast.Load,
    ast.operator,
    ast.unaryop,
)
_SUBSCRIPT = re.compile(r"([A-Za-z_]\w*)[\[.]")


def _is_arithmetic(name: str) -> bool:
    """``1+2``, ``2*(3+4)``: Python reads it as operators over numbers and names, with
    a number somewhere (so ``docker-compose`` and ``git-lfs`` are not)."""
    if "/" in name or not _OPERATORS.intersection(name):
        return False
    try:
        tree = ast.parse(name, mode="eval")
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return False
    numbers = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            numbers = True
        elif not isinstance(node, _ARITHMETIC_NODES):
            return False
    return numbers


def _hint(name: str, namespace: Mapping[str, object]) -> str | None:
    if name.isidentifier() and name in namespace:
        return f"`{name}` is a Python name: `@ {name}` for its value"
    known = _HINTS.get(name)
    if known is not None:
        return known
    if _is_arithmetic(name):
        return f"arithmetic is Python's: `@({name})`"
    match = _SUBSCRIPT.match(name)
    if match and match[1] in namespace:
        return f"`{match[1]}` is a Python name: `@ ` before the line for its value"
    return None


def not_found_message(name: str, namespace: Mapping[str, object]) -> str:
    """`xoxo: NAME: command not found`, then at most one `hint: …` line; both end in a
    newline. ``namespace`` is only tested for keys, never called or read."""
    message = f"xoxo: {name}: command not found\n"
    hint = _hint(name, namespace)
    return message if hint is None else f"{message}hint: {hint}\n"
