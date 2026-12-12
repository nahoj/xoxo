"""The builtin `command`: `-v` and `-V`, from ``Backend.definitions`` (decision 115).

`command NAME ARGS…` never gets here: the backend rewrites it before it starts
(``command_builtin.through``). The rules and bash's words: ``runtime.command_builtin``.
"""

from collections.abc import Sequence

from xoxo.runtime import command_builtin
from xoxo.runtime.backend import Backend
from xoxo.runtime.definitions import Definition

__all__ = ["command_builtin_run", "kind_of"]

Run = tuple[str | None, str | None, int]  # standard output, standard error, status


def kind_of(
    name: str, definitions: Sequence[Definition]
) -> command_builtin.Kind | None:
    """How a name runs, from what ``Backend.definitions`` found: its first entry. A
    function the user defined is a builtin (bash has no word for it)."""
    if not definitions:
        return None
    first = definitions[0]
    if first.kind == "alias":
        return "alias", first.detail
    if first.kind == "file":
        return "file", first.detail
    return "builtin", name


def command_builtin_run(backend: Backend, args: Sequence[str]) -> Run:
    def kind(name: str) -> command_builtin.Kind | None:
        return kind_of(name, backend.definitions(name))

    return command_builtin.answer(args, kind)
