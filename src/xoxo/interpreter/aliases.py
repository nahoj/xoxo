"""Aliases on the interpreter's side.

Compiling the text of a string alias and running it in the session's namespace: the
table (``runtime.xonsh_aliases``) calls the hooks of ``AliasHooks`` when a string is
assigned. The builtins `alias` and `unalias` (decision 136) are written over the
backend's table, so that `alias NAME=TEXT` is `aliases[NAME] = TEXT`.
"""

import contextlib
from collections.abc import Sequence
from typing import Any, TextIO

from xoxo.compiler import abi, compile_alias
from xoxo.interpreter.errors import report
from xoxo.runtime import Session
from xoxo.runtime.aliases import TextAlias, quoted
from xoxo.runtime.backend import Backend
from xoxo.syntax import SourceFile, XoxoSyntaxError

__all__ = ["AliasHooks", "alias_builtin", "unalias_builtin"]

Run = tuple[str | None, str | None, int]  # standard output, standard error, status

ALIAS_USAGE = "alias: usage: alias [-p] [name[=value] ... ]\n"
UNALIAS_USAGE = "unalias: usage: unalias name [name ...]\n"


def _valid_name(name: str) -> bool:
    """An alias name is any file name (so that an alias differs as little as possible
    from a command): not empty, no `/` (a word with one is a path), no NUL. A name that
    holds `=` is written in the builtin as `NAME=TEXT` cut at the first `=`, so not
    here."""
    return bool(name) and "/" not in name and "\0" not in name


class AliasHooks:
    """What the alias table asks of the shell: ``compile`` and ``report``."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def compile(self, name: str, text: str) -> TextAlias:
        """The alias ``name`` with the text ``text``; raises ``XoxoSyntaxError`` (named
        `<alias NAME>`) for a text that cannot be one.

        The module runs once in the session's namespace and its function is kept, so
        that `@(x)` in the text reads the top level's `x` when the alias is used.
        """
        alias = compile_alias(SourceFile(f"<alias {name}>", text))
        scope = self._session.namespace
        exec(alias.code, scope)
        function: Any = scope.pop(abi.ALIAS)

        def build(args: list[str]) -> Any:
            return function(args)

        return TextAlias(name, text, alias.kind, build, alias.takes_args, alias.open)

    def report(self, exc: BaseException, file: TextIO) -> None:
        """Report an exception that the runtime caught in its thread, on ``file``."""
        with contextlib.redirect_stderr(file):
            report(exc, interactive=False)


def alias_builtin(backend: Backend, args: Sequence[str]) -> Run:
    """`alias [-p] [NAME[=TEXT] …]` (language reference, Aliases; decision 136):
    definitions, a listing, a lookup; the status is 1 when an argument failed, the
    others are still done."""
    operands = list(args)
    while operands and operands[0].startswith("-") and operands[0] != "-":
        option = operands.pop(0)
        if option == "--":
            break
        if bad := next((c for c in option[1:] if c != "p"), None):
            return None, f"alias: -{bad}: invalid option\n{ALIAS_USAGE}", 2
    if not operands:
        entries = backend.alias_entries()
        lines = [_definition(n, entries[n]) for n in sorted(entries)]
        return "".join(f"{line}\n" for line in lines) or None, None, 0
    out: list[str] = []
    err: list[str] = []
    for operand in operands:
        name, equals, text = operand.partition("=")
        if not equals:
            entry = backend.alias_entries().get(name)
            if entry is None:
                err.append(f"alias: {name}: not found\n")
            else:
                out.append(_definition(name, entry) + "\n")
        elif not _valid_name(name):
            err.append(f"alias: {name}: invalid alias name\n")
        else:
            try:
                backend.set_alias(name, text)
            except XoxoSyntaxError as error:
                err.append(error.render() + "\n")
    return "".join(out) or None, "".join(err) or None, 1 if err else 0


def unalias_builtin(backend: Backend, args: Sequence[str]) -> Run:
    """`unalias NAME…`: remove each; a name that is unknown or a builtin is reported,
    the others are still removed. `-a` and other options are status 2."""
    operands = list(args)
    if operands and operands[0] == "--":
        operands.pop(0)
    elif operands and operands[0].startswith("-") and operands[0] != "-":
        return None, f"unalias: {operands[0]}: invalid option\n{UNALIAS_USAGE}", 2
    if not operands:
        return None, UNALIAS_USAGE, 2
    err: list[str] = []
    for name in operands:
        match backend.remove_alias(name):
            case "missing":
                err.append(f"unalias: {name}: not found\n")
            case "builtin":
                err.append(f"unalias: {name}: a builtin\n")
    return None, "".join(err) or None, 1 if err else 0


def _definition(name: str, entry: TextAlias | str) -> str:
    """The line that defines the alias ``name`` (valid input of `source-xoxo`), or a
    comment line for an alias that is not a text."""
    if not isinstance(entry, TextAlias):
        return f"# {name}: {entry}"
    option = "-- " if name.startswith("-") else ""
    return f"alias {option}{name}={quoted(entry.text)}"
