"""Aliases on the interpreter's side.

Compiling the text of a string alias and running it in the session's namespace: the
table (``runtime.xonsh_aliases``) calls the hooks of ``AliasHooks`` when a string is
assigned. The builtins `alias` and `unalias` are ``interpreter.builtins.alias``.
"""

import contextlib
from typing import Any, TextIO

from xoxo.compiler import abi, compile_alias
from xoxo.interpreter.errors import report
from xoxo.runtime import Session
from xoxo.runtime.aliases import TextAlias
from xoxo.syntax import SourceFile

__all__ = ["AliasHooks"]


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
        found: dict[str, Any] = {}  # its own: two threads may compile at once
        exec(alias.code, self._session.namespace, found)
        function: Any = found[abi.ALIAS]

        def build(args: list[str]) -> Any:
            return function(args)

        return TextAlias(name, text, alias.kind, build, alias.takes_args, alias.open)

    def report(self, exc: BaseException, file: TextIO) -> None:
        """Report an exception that the runtime caught in its thread, on ``file``."""
        with contextlib.redirect_stderr(file):
            report(exc, interactive=False)
