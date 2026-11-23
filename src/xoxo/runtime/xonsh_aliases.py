"""xonsh's alias table, as xoxo keeps it (ARCHITECTURE.md §10.8).

Reserved to the backend. ``XoxoAliases`` is given to ``XSH.load(aliases=…)``, so
that `aliases`, `XSH.aliases` and the files that xonsh sources write through one object.
A string is compiled as xoxo U when it is set; xoxo resolves text aliases itself
(``runtime.aliases.resolve``), so xonsh never sees one in a command it starts.
"""

import shlex
import sys
from collections.abc import Callable, Mapping, Sequence
from typing import Any, TextIO

from xonsh.aliases import Aliases, FuncAlias, run_alias_by_params
from xonsh.procs.proxies import parse_proxy_return

from xoxo.runtime.aliases import (
    RUNNING,
    FunctionAlias,
    TextAlias,
    Unaliased,
    word_alias,
)
from xoxo.runtime.types import CommandError

__all__ = ["XoxoAliases"]

# xonsh's builtins that ``view`` gives as a ``FunctionAlias``, so that alone they run
# on the main thread without xonsh's pipeline (decision 145). Each reads neither
# ``spec`` nor ``stack`` and needs no terminal (`test_xonsh_compat`); an allowlist, so
# that a builtin a new xonsh adds is not run so unchecked.
MAIN_THREAD_BUILTINS = frozenset(
    {
        "cd", "pushd", "popd", "dirs", "jobs", "which", "showcmd",
        "source-bash", "source-zsh", "source-sh", "source-foreign",
    }
)  # fmt: skip

CompileHook = Callable[[str, str], TextAlias]
ReportHook = Callable[[BaseException, TextIO], None]


def _from_xonsh(name: str, alias: TextAlias) -> Callable[..., Any]:
    """What xonsh runs when its own code reaches a text alias (a `.xsh` file sourced
    with `source-xonsh` that runs `ll`): it cannot run it yet, and says so."""

    def run(args: Sequence[str], stdin: Any = None) -> tuple[None, str, int]:
        message = f"xoxo: {name}: an alias of xoxo cannot be run from xonsh code yet\n"
        return None, message, 1

    return run


def _caller(
    name: str, alias: Callable[..., Any]
) -> Callable[[Sequence[str], bool], int]:
    """``FunctionAlias.call`` for a function in the table: xonsh's own way to call it
    (``run_alias_by_params``, which fills the parameters it declares by name) and to
    read what it returns (``parse_proxy_return``), in the calling thread. ``spec`` and
    ``stack`` are None: there is no pipeline spec for a function that runs alone."""

    func = alias.func if isinstance(alias, FuncAlias) else alias

    def call(args: Sequence[str], stdin_redirected: bool) -> int:
        returned = run_alias_by_params(
            func,
            {
                "args": list(args),
                "stdin": sys.stdin if stdin_redirected else None,
                "stdout": sys.stdout,
                "stderr": sys.stderr,
                "spec": None,
                "stack": None,
                "alias_name": getattr(func, "__alias_name__", name),
                "called_alias_name": name,
                "env": {},
            },
        )
        status: int = parse_proxy_return(returned, sys.stdout, sys.stderr)
        return status

    return call


class _Guarded(FuncAlias):  # type: ignore[misc]
    """A user's function alias as xonsh's thread runs it: an exception is reported
    on the stage's stderr in xoxo's words (``report``), not by xonsh's `Exception in
    thread {…}` line, and is the status 1 (a ``CommandError``'s own status)."""

    def __init__(self, alias: FuncAlias, report: "ReportHook") -> None:
        super().__init__(alias.name, alias.func)
        self._report = report

    # The parameters are xonsh's own (it passes the ones the signature names).
    def __call__(
        self,
        args: Any = None,
        stdin: Any = None,
        stdout: Any = None,
        stderr: Any = None,
        spec: Any = None,
        stack: Any = None,
        decorators: Any = None,
        alias_name: Any = None,
        called_alias_name: Any = None,
        env: Any = None,
    ) -> Any:
        # This thread starts with no running alias: say which one runs, so that its own
        # name inside it is no alias (as on the main thread).
        token = RUNNING.set(RUNNING.get() | {self.name})
        try:
            return super().__call__(
                args,
                stdin,
                stdout,
                stderr,
                spec,
                stack,
                decorators,
                alias_name,
                called_alias_name,
                env,
            )
        except Exception as exc:
            self._report(exc, stderr or sys.stderr)
            return exc.result.returncode if isinstance(exc, CommandError) else 1
        finally:
            RUNNING.reset(token)


class XoxoAliases(Aliases):  # type: ignore[misc]
    """xonsh's ``Aliases`` where a ``str`` is compiled by xoxo."""

    _compile: CompileHook | None = None
    _report: ReportHook | None = None
    # The entries xoxo and xonsh installed (builtins, xonsh's own functions): by
    # name, the object that was stored. A function alias that is another object is
    # the user's.
    _system: dict[str, Any]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._system = {}

    def mark_system(self, name: str | None = None) -> None:
        """Say that the entry ``name`` (every entry now in the table when None) is not
        the user's: its function stays in xonsh's path, whoever calls it."""
        names = list(self._raw) if name is None else [name]
        for each in names:
            if each in self._raw:
                self._system[str(each)] = self._raw[each]

    def _users_function(self, name: Any) -> FuncAlias | None:
        raw = self._raw.get(name)
        if (
            isinstance(raw, FuncAlias)
            and getattr(raw, "return_what", "result") == "result"
            and self._system.get(str(name)) is not raw
        ):
            return raw
        return None

    def has_builtin(self, name: str) -> bool:
        """Whether ``name`` is a builtin (a callable that xoxo or xonsh installed), the
        user's or not: the entry still exists."""
        return callable(self._system.get(str(name))) and name in self._raw

    def replaced_builtin(self, name: str) -> bool:
        """Whether ``name`` is a builtin that the user's entry now replaces."""
        return self.has_builtin(name) and self._raw[name] is not self._system[str(name)]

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
            if self.replaced_builtin(name):
                rest = key[1:] if isinstance(key, list) else []
                return self.eval_alias(
                    self._system[str(name)],
                    seen_tokens={name},
                    decorators=decorators,
                    acc_args=rest,
                )
            if not self.has_builtin(name):
                return default
        raw = self._raw.get(name)
        if isinstance(raw, TextAlias):
            rest = key[1:] if isinstance(key, list) else []
            return [_from_xonsh(str(name), raw), *rest]
        found = super().get(key, default, decorators)
        function = self._users_function(name)
        if function is not None and self._report is not None and found:
            guarded = _Guarded(function, self._report)
            return [guarded if item is function else item for item in found]
        return found

    def view(self, name: str) -> TextAlias | FunctionAlias | None:
        """What ``name`` is for xoxo: a text alias (a list alias as one with literal
        words), a ``FunctionAlias`` for a function that the user set or one of
        ``MAIN_THREAD_BUILTINS``, or None (no alias, another builtin, any other
        callable)."""
        raw = self._raw.get(name)
        function = self._users_function(name)
        if function is not None:
            return FunctionAlias(name, _caller(name, function))
        builtin = self._system.get(name)
        if name in MAIN_THREAD_BUILTINS and builtin is not None and builtin is raw:
            return FunctionAlias(name, _caller(name, builtin))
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
        # xonsh's `_common_or` builds `Aliases(merged)`, whose `__setitem__` reads a
        # new string with xonsh's lexer: here the entries of `self` are copied (already
        # compiled) and each entry of `other` goes through xoxo's `__setitem__`. The
        # docs follow xonsh's rule: a key that `other` sets surrenders its old doc
        # unless `other` supplies one.
        result = type(self)()
        result._compile, result._report = self._compile, self._report
        result._system = self._system
        result._raw = self._raw.copy()
        result._docs = self._docs.copy()
        for key in dict(other):
            result[key] = other[key]
        if isinstance(other, Aliases):
            result._docs.update(other._docs)
        return result
