"""xonsh's alias table, as xoxo keeps it (ARCHITECTURE.md §10.8).

Reserved to the backend. ``XoxoAliases`` is given to ``XSH.load(aliases=…)``, so
that `aliases`, `XSH.aliases` and the files that xonsh sources write through one object.
A string is compiled as xoxo U when it is set; xoxo resolves text aliases itself
(``runtime.aliases.resolve``), so xonsh never sees one in a command it starts.
"""

import shlex
from collections.abc import Callable, Mapping, Sequence
from typing import Any, TextIO

from xonsh.aliases import Aliases

from xoxo.runtime.aliases import FunctionAlias, TextAlias, Unaliased, word_alias

__all__ = ["XoxoAliases"]

CompileHook = Callable[[str, str], TextAlias]
ReportHook = Callable[[BaseException, TextIO], None]


def _from_xonsh(name: str, alias: TextAlias) -> Callable[..., Any]:
    """What xonsh runs when its own code reaches a text alias (a `.xsh` file sourced
    with `source-xonsh` that runs `ll`): it cannot run it yet, and says so."""

    def run(args: Sequence[str], stdin: Any = None) -> tuple[None, str, int]:
        message = f"xoxo: {name}: an alias of xoxo cannot be run from xonsh code yet\n"
        return None, message, 1

    return run


class XoxoAliases(Aliases):  # type: ignore[misc]
    """xonsh's ``Aliases`` where a ``str`` is compiled by xoxo."""

    _compile: CompileHook | None = None
    _report: ReportHook | None = None

    def set_hooks(self, compile: CompileHook, report: ReportHook) -> None:
        """How a string alias is compiled and how an exception in xonsh's thread is
        reported (set before the rc file runs)."""
        self._compile = compile
        self._report = report

    def __setitem__(self, key: str, val: Any) -> None:
        wrapper = val if isinstance(val, dict) and "alias" in val else None
        text = val["alias"] if wrapper is not None else val
        if isinstance(text, str):
            if self._compile is None:
                raise TypeError(
                    f"alias {key!r}: a string alias needs xoxo's compiler (not set yet)"
                )
            compiled = self._compile(key, text)
            val = {**wrapper, "alias": compiled} if wrapper is not None else compiled
        super().__setitem__(key, val)

    def get(self, key: Any, default: Any = None, decorators: Any = None) -> Any:
        """xonsh's lookup, except that a name xoxo marked ``Unaliased`` is no alias and
        a text alias reached from xonsh's own code gets a runner that says it cannot."""
        name = key[0] if isinstance(key, list) else key
        if isinstance(name, Unaliased):
            return default
        raw = self._raw.get(name)
        if isinstance(raw, TextAlias):
            rest = key[1:] if isinstance(key, list) else []
            return [_from_xonsh(str(name), raw), *rest]
        return super().get(key, default, decorators)

    def view(self, name: str) -> TextAlias | FunctionAlias | None:
        """What ``name`` is for xoxo: a text alias (a list alias as one with literal
        words), or None (no alias, a builtin, any other callable)."""
        raw = self._raw.get(name)
        if isinstance(raw, TextAlias):
            return raw
        if (
            isinstance(raw, list | tuple)
            and raw
            and all(isinstance(w, str) for w in raw)
        ):
            return word_alias(name, raw, shlex.join(raw))
        return None

    def names(self) -> list[str]:
        """The names in the table (xonsh's decorator entries `@…` left out)."""
        return [str(n) for n in self._raw if not str(n).startswith("@")]

    def entry(self, name: str) -> TextAlias | str | None:
        """What ``name`` is, for `alias`: the text alias (a list alias as a command
        alias with literal words), or words that say what any other entry is; None
        for a name with no entry."""
        if name not in self._raw:
            return None
        view = self.view(name)
        if isinstance(view, TextAlias):
            return view
        return "a Python function" if callable(self._raw[name]) else "a xonsh alias"

    def _common_or(self, other: Mapping[str, Any]) -> "XoxoAliases":
        merged = super()._common_or(other)
        result = type(self)()
        result._compile, result._report = self._compile, self._report
        result._raw = merged._raw
        result._docs = merged._docs
        return result
