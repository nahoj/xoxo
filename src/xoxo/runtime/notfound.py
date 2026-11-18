"""The line printed for a command that was not found (decision 73), with its hint.

Standard library only; the backend decides *that* a command is not found, this module
only says it (ARCHITECTURE.md §10.5).
"""

from collections.abc import Mapping

_HINTS = {
    "export": (
        'set a variable with `$NAME = "value"`, or `NAME=value cmd` for one command'
    ),
    "unset": "`del $NAME`",
    "alias": '`aliases["name"] = "cmd args"`',
    "history": "the history is prompt_toolkit's: Up, and ^R to search",
    "type": "`which NAME` says what a name runs",
}


def _hint(name: str, namespace: Mapping[str, object]) -> str | None:
    if name.isidentifier() and name in namespace:
        return f"`{name}` is a Python name: `@ {name}` for its value"
    return _HINTS.get(name)


def not_found_message(name: str, namespace: Mapping[str, object]) -> str:
    """`xoxo: NAME: command not found`, then at most one `hint: …` line; both end in a
    newline. ``namespace`` is only tested for keys, never called or read."""
    message = f"xoxo: {name}: command not found\n"
    hint = _hint(name, namespace)
    return message if hint is None else f"{message}hint: {hint}\n"
