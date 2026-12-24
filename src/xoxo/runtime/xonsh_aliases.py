"""xonsh's alias table, as xoxo keeps it.

Reserved to the backend. ``XoxoAliases`` is given to ``XSH.load(aliases=…)``, so
that `aliases`, `XSH.aliases` and the files that xonsh sources write through one object.
A subshell has a copy of the table (``XoxoAliases.forked``), which that object reads
and writes while the subshell runs (decision 210).
A string is compiled as xoxo U when it is set; xoxo resolves text aliases itself
(``runtime.aliases.resolve``), so xonsh never sees one in a command it starts.
"""

import fcntl
import functools
import io
import os
import re
import shlex
import stat
import sys
import threading
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import AbstractContextManager, contextmanager
from contextvars import ContextVar
from typing import Any, TextIO

import xonsh.foreign_shells as foreign_shells
import xonsh.procs.proxies as proxies
import xonsh.tools as xonsh_tools
from xonsh.aliases import Aliases, FuncAlias, run_alias_by_params
from xonsh.built_ins import XSH
from xonsh.procs.proxies import parse_proxy_return

from xoxo.runtime.aliases import (
    RUNNING,
    THREADED,
    FunctionAlias,
    TextAlias,
    Threaded,
    Unaliased,
    word_alias,
)
from xoxo.runtime.convert import report_exit
from xoxo.runtime.subshell import OWN_DIRSTACK
from xoxo.runtime.types import CommandError
from xoxo.runtime.xonsh_jobtable import THREAD_PROCS

__all__ = [
    "STAGE_PREFIX",
    "ForeignWords",
    "XoxoAliases",
    "install_alias_errors",
    "install_shared_redirects",
    "keep_foreign_texts",
    "stages",
    "take_thread_exit",
]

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

# The builtins that write the table or the directory, read the directory stack, or
# start commands (`help` runs `man`): as a stage or with `&`, each runs in a subshell of
# its own, as a user's function alias does there.
_SUBSHELL_BUILTINS = frozenset(
    {"alias", "unalias", "help", "cd", "pushd", "popd", "dirs"}
)

# The entries that the backend adds for the subshells and groups of one pipeline, for
# the time it takes to build it: no part of a subshell's copy.
STAGE_PREFIX = "__xoxo_stage_"

# The table of the running subshell: the ``XoxoAliases`` it is a copy of, its entries
# and their docs.
_TABLE: ContextVar[tuple[object, dict[str, Any], dict[str, str]] | None] = ContextVar(
    "xoxo_aliases", default=None
)

# Whether the pipeline being built has stages or ends in `&` (``stages``).
_STAGED: ContextVar[bool] = ContextVar("xoxo_staged", default=False)


@contextmanager
def stages(staged: bool) -> Iterator[None]:
    """While the body builds a pipeline: whether its commands are stages or a job."""
    token = _STAGED.set(staged)
    try:
        yield
    finally:
        _STAGED.reset(token)


# Status of a stage that ^C ended, as of a command (128 + SIGINT).
_INTERRUPTED = 130

CompileHook = Callable[[str, str], TextAlias]
ReportHook = Callable[[BaseException, TextIO], None]
# A new subshell for a thread that is about to be started: gives what runs a body in it
# (``subshell.Fork.run``). Called on the thread that starts the pipeline.
ForkHook = Callable[[], Callable[[Callable[[], Any]], Any]]


class ForeignWords(list[str]):
    """A list alias that `source-bash` (any `source-foreign`) read from the shell's
    `alias` output, with that ``text``: xoxo compiles the text instead (bash's
    `$EDITOR`, `~`, `|` and `&&` mean what they mean in xoxo), the words if it
    cannot."""

    def __init__(self, words: list[str], text: str) -> None:
        super().__init__(words)
        self.text = text


_xonsh_parse_aliases = foreign_shells.parse_aliases


def _parse_aliases(s: str, *args: Any, **kwargs: Any) -> dict[str, Any]:
    """xonsh's ``parse_aliases``, each list it makes a ``ForeignWords`` with the text it
    split (its own reading of the `alias` lines, repeated here)."""
    aliases: dict[str, Any] = _xonsh_parse_aliases(s, *args, **kwargs)
    found = foreign_shells.ALIAS_RE.search(s)
    if found is None:
        return aliases
    for line in found.group(1).replace("\\\n", " ").splitlines():
        if not line.startswith("alias ") or "=" not in line:
            continue
        key, value = line[6:].split("=", 1)
        value = value.replace("'\\''", "'")
        if len(value) >= 2 and value[0] == "'" and value[-1] == "'":
            value = value[1:-1]
        words = aliases.get(key)
        if type(words) is list:
            aliases[key] = ForeignWords(words, value)
    return aliases


def keep_foreign_texts() -> None:
    """Make `source-foreign` keep the text of the aliases it splits into words (once
    per process; ``foreign_shell_data`` reads the module's name when it runs)."""
    foreign_shells.parse_aliases = _parse_aliases


class _ThreadStdin:
    """``sys.stdin`` while a thread has a standard input of its own (a stage, or a
    redirection inside one), as xonsh's dispatchers are ``sys.stdout``: that thread's
    stream for it, the process's own for any other. It takes the place of the
    process's stream when the first stream is registered and gives it back with the
    last one."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._streams: dict[int, Any] = {}  # by thread ident
        self._process: Any = None

    def own(self) -> Any:
        """The stream of the calling thread."""
        return self._streams.get(threading.get_ident(), self._process)

    def register(self, stream: Any) -> Callable[[], None]:
        """Make ``stream`` the calling thread's standard input. Gives the undo."""
        ident = threading.get_ident()
        with self._lock:
            if not self._streams and sys.stdin is not self:
                self._process = sys.stdin
                sys.stdin = self
            previous = self._streams.get(ident)
            self._streams[ident] = stream

        def undo() -> None:
            with self._lock:
                if previous is None:
                    del self._streams[ident]
                else:
                    self._streams[ident] = previous
                if not self._streams and sys.stdin is self:
                    sys.stdin = self._process

        return undo

    def __getattr__(self, name: str) -> Any:
        return getattr(self.own(), name)

    # What Python looks up on the type, not through ``__getattr__``.
    def __iter__(self) -> Any:
        return iter(self.own())

    def __next__(self) -> Any:
        return next(self.own())

    def __enter__(self) -> Any:
        return self.own().__enter__()

    def __exit__(self, *exc: Any) -> Any:
        return self.own().__exit__(*exc)


_STDIN = _ThreadStdin()

# The status that `exit` gave in a stage's or a job's thread, by thread: xonsh's
# ``XSH.exit`` is the process's, and `( exit 3 ) &` could end the shell through it.
_EXIT = threading.local()


_EXITS = ("exit", "quit", "EOF")  # xonsh's names for the one builtin


def take_thread_exit() -> int | None:
    """The status of an `exit` run by the calling thread's subshell, once."""
    status: int | None = _EXIT.__dict__.pop("status", None)
    return status


def _exit_into(taken: dict[str, Any]) -> FuncAlias:
    """xonsh's `exit` for one thread's subshell, whose ``_EXIT`` is ``taken``: xonsh
    runs it in a thread of its own."""

    def exit(args: Sequence[str]) -> int:
        try:
            status = int(args[0]) if args else 0
        except ValueError:
            status = 1
        taken["status"] = status
        return status  # the command's own too: what `$?` shows after it

    return FuncAlias("exit", exit)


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
        # the thread's own stream, which the function may hand to another thread
        stdin = _STDIN.own() if sys.stdin is _STDIN else sys.stdin
        overlay: dict[str, object] = {}  # its `env`, as under xonsh's proxies
        try:
            with XSH.env.swap(overlay=overlay):
                returned = run_alias_by_params(
                    func,
                    {
                        "args": list(args),
                        "stdin": stdin if stdin_redirected else None,
                        "stdout": sys.stdout,
                        "stderr": sys.stderr,
                        "spec": None,
                        "stack": None,
                        "alias_name": getattr(func, "__alias_name__", name),
                        "called_alias_name": name,
                        "env": overlay,
                    },
                )
        except SystemExit as leaving:  # `exit(…)`, argparse's `--help`: ends the
            # command only, as under xonsh's proxies (the command `exit` sets XSH.exit)
            return report_exit(leaving)
        status: int = parse_proxy_return(returned, sys.stdout, sys.stderr)
        return status

    return call


def _stage_fds(stdin: Any, stdout: Any, stderr: Any) -> dict[int, int]:
    """The descriptors that stand for 0, 1 and 2 in the stage: those of its streams
    that are not the process's own."""
    fds: dict[int, int] = {}
    for fd, stream in enumerate((stdin, stdout, stderr)):
        if stream is None:
            continue
        try:
            n = stream.fileno()
        except (OSError, ValueError, AttributeError, io.UnsupportedOperation):
            continue
        if n == fd:
            continue
        if fd > 0 and stat.S_ISREG(os.fstat(n).st_mode):
            # The commands open it again in append mode (`/dev/fd/N`): without the
            # flag the function's own writes would overwrite theirs (`f 2> log | cat`).
            fcntl.fcntl(n, fcntl.F_SETFL, fcntl.fcntl(n, fcntl.F_GETFL) | os.O_APPEND)
        fds[fd] = n
    return fds


def _point(fd: int, n: int) -> Callable[[], None]:
    """``Threaded.point``: this thread's ``sys.stdin`` (fd 0), ``sys.stdout`` (fd 1)
    or ``sys.stderr`` (fd 2) through its dispatcher, on descriptor ``n``. Gives the
    undo."""
    env = XSH.env
    stream = io.TextIOWrapper(
        open(n, "rb" if fd == 0 else "wb", closefd=False),  # noqa: SIM115 (``undo``)
        encoding=env.get("XONSH_ENCODING"),
        errors=env.get("XONSH_ENCODING_ERRORS"),
    )
    if fd == 0:
        unregister = _STDIN.register(stream)

        def undo_input() -> None:
            unregister()
            stream.close()

        return undo_input
    dispatcher = proxies.STDOUT_DISPATCHER if fd == 1 else proxies.STDERR_DISPATCHER
    ident = threading.get_ident()
    previous = dispatcher.registry.get(ident)
    dispatcher.register(stream)

    def undo() -> None:
        stream.flush()
        stream.close()
        if previous is None:
            dispatcher.deregister()
        else:
            dispatcher.registry[ident] = previous

    return undo


class _Guarded(FuncAlias):  # type: ignore[misc]
    """A user's function alias, or a subshell or group stage, as xonsh's thread runs
    it: in a subshell of its own (``fork``). An exception is reported on the stage's
    stderr in xoxo's words (``report``), not by xonsh's `Exception in thread {…}` line,
    and is the status 1 (a ``CommandError``'s own status). ^C ends it silently with
    status 130 (``ThreadProcs``)."""

    def __init__(
        self, alias: FuncAlias, report: "ReportHook | None", fork: ForkHook
    ) -> None:
        super().__init__(alias.name, alias.func)
        self._report = report
        # Both made for each pipeline, by the thread that starts it, before the stage's.
        self._shell = fork()
        self._order = THREAD_PROCS.order()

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
        return self._shell(
            lambda: self._call(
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
        )

    def _call(
        self,
        args: Any,
        stdin: Any,
        stdout: Any,
        stderr: Any,
        spec: Any,
        stack: Any,
        decorators: Any,
        alias_name: Any,
        called_alias_name: Any,
        env: Any,
    ) -> Any:
        # Say which alias runs, so that its own name inside it is no alias (as on the
        # main thread).
        token = RUNNING.set(RUNNING.get() | {self.name})
        fds = _stage_fds(stdin, stdout, stderr)
        unregister = _STDIN.register(stdin) if 0 in fds else None
        threaded = THREADED.set(Threaded(self.name, fds, _point))
        # a job's: its own, below what ^C reaches from a foreground pipeline
        background = getattr(spec, "background", False)
        order = -abs(self._order) if background else self._order
        try:
            with THREAD_PROCS.interruptible(order):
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
                except SystemExit as leaving:  # xonsh's proxy would print nothing
                    return report_exit(leaving, stderr)
                except Exception as exc:
                    if self._report is None:
                        raise
                    self._report(exc, stderr or sys.stderr)
                    if isinstance(exc, CommandError):
                        return exc.result.returncode
                    return 1
        except KeyboardInterrupt:
            if threading.current_thread() is threading.main_thread():
                raise
            return _INTERRUPTED
        finally:
            THREADED.reset(threaded)
            RUNNING.reset(token)
            if unregister is not None:
                unregister()


def _with_table(
    alias: FuncAlias, table: tuple[object, dict[str, Any], dict[str, str]]
) -> FuncAlias:
    """A builtin as xonsh's thread runs it from a subshell: the thread's context is
    empty, so it would read and write the shell's table and directory stack."""
    func = alias.func
    dirstack = OWN_DIRSTACK.get()

    @functools.wraps(func)  # xonsh reads the signature and the thread attributes
    def run(*args: Any, **kwargs: Any) -> Any:
        token = _TABLE.set(table)
        own = OWN_DIRSTACK.set(dirstack)
        try:
            return func(*args, **kwargs)
        finally:
            OWN_DIRSTACK.reset(own)
            _TABLE.reset(token)

    return FuncAlias(alias.name, run)


class XoxoAliases(Aliases):  # type: ignore[misc]
    """xonsh's ``Aliases`` where a ``str`` is compiled by xoxo."""

    _compile: CompileHook | None = None
    _report: ReportHook | None = None
    _fork: ForkHook | None = None
    # The entries xoxo and xonsh installed (builtins, xonsh's own functions): by
    # name, the object that was stored. A function alias that is another object is
    # the user's.
    _system: dict[str, Any]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._system = {}

    # Where ``Aliases`` keeps its entries and their docs (`test_xonsh_compat`): the
    # running subshell's copy of this object's, else its own.

    @property
    def _raw(self) -> dict[str, Any]:
        table = _TABLE.get()
        return table[1] if table is not None and table[0] is self else self._own_raw

    @_raw.setter
    def _raw(self, entries: dict[str, Any]) -> None:
        self._own_raw = entries

    @property
    def _docs(self) -> dict[str, str]:
        table = _TABLE.get()
        return table[2] if table is not None and table[0] is self else self._own_docs

    @_docs.setter
    def _docs(self, docs: dict[str, str]) -> None:
        self._own_docs = docs

    def forked(self) -> Callable[[], AbstractContextManager[None]]:
        """Copy the table as it is now; gives what makes the copy the running table."""
        entries = {
            name: value
            for name, value in self._raw.copy().items()
            if not str(name).startswith(STAGE_PREFIX)
        }
        table = (self, entries, self._docs.copy())

        @contextmanager
        def running() -> Iterator[None]:
            token = _TABLE.set(table)
            try:
                yield
            finally:
                _TABLE.reset(token)

        return running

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

    def raw(self, name: str) -> Any:
        """The object stored under ``name`` (None when there is none)."""
        return self._raw.get(name)

    def set_hooks(self, compile: CompileHook, report: ReportHook) -> None:
        """How a string alias is compiled and how an exception in xonsh's thread is
        reported (set before the rc file runs)."""
        self._compile = compile
        self._report = report

    def set_fork(self, fork: ForkHook) -> None:
        """How the thread of a function alias or a stage gets its subshell."""
        self._fork = fork

    def __setitem__(self, key: str, val: Any) -> None:
        if isinstance(val, ForeignWords) and self._compile is not None:
            super().__setitem__(key, self._foreign(key, val))
            return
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

    def _foreign(self, key: str, words: ForeignWords) -> TextAlias | ForeignWords:
        """The text alias of a foreign shell's alias: its text, or `$ ` and its text
        (the shell reads commands only: `pass show`, `import …` are programs there);
        else its words, and a line that says why."""
        assert self._compile is not None
        error: Exception | None = None
        for text in (words.text, f"$ {words.text}"):
            # The hook raises xoxo's syntax error, which ``runtime`` cannot import.
            try:
                return self._compile(key, text)
            except Exception as exc:
                error = error or exc
        print(f"xoxo: alias {key}: {error}; kept as words", file=sys.stderr)
        return words

    def _in_thread(self, name: str, item: Any) -> Any:
        """``item`` of the lookup of ``name`` as xonsh runs it: a builtin that it may
        run in a thread gets the subshell that it needs there."""
        if not isinstance(item, FuncAlias) or self._system.get(name) is not item:
            return item
        if name in _SUBSHELL_BUILTINS and _STAGED.get() and self._fork is not None:
            return _Guarded(item, self._report, self._fork)
        table = _TABLE.get()
        if table is None or table[0] is not self:
            return item
        return _with_table(item, table)

    def get(self, key: Any, default: Any = None, decorators: Any = None) -> Any:
        """xonsh's lookup, except that a name xoxo marked ``Unaliased`` is no alias and
        a text alias reached from xonsh's own code gets a runner that says it cannot."""
        name = key[0] if isinstance(key, list) else key
        if (
            name in _EXITS
            and THREADED.get() is not None
            and threading.current_thread() is not threading.main_thread()
            and self._system.get(str(name)) is self._raw.get(str(name))
        ):
            rest = key[1:] if isinstance(key, list) else []
            return [_exit_into(_EXIT.__dict__), *rest]
        if isinstance(name, Unaliased):
            if self.replaced_builtin(name):
                rest = key[1:] if isinstance(key, list) else []
                builtin = self.eval_alias(
                    self._system[str(name)],
                    seen_tokens={name},
                    decorators=decorators,
                    acc_args=rest,
                )
                builtin[0] = self._in_thread(str(name), builtin[0])
                return builtin
            if not self.has_builtin(name):
                return default
        raw = self._raw.get(name)
        if isinstance(raw, TextAlias):
            rest = key[1:] if isinstance(key, list) else []
            return [_from_xonsh(str(name), raw), *rest]
        found = super().get(key, default, decorators)
        function = self._users_function(name)
        if function is not None and self._fork is not None and found:
            guarded = _Guarded(function, self._report, self._fork)
            return [guarded if item is function else item for item in found]
        if found:  # in place: the list may carry the `env` of a `return_command`
            found[0] = self._in_thread(str(name), found[0])
        return found

    def view(self, name: str) -> TextAlias | FunctionAlias | None:
        """What ``name`` is for xoxo: a text alias (a list alias as one with literal
        words), a ``FunctionAlias`` for a function that the user set or one of
        ``MAIN_THREAD_BUILTINS``, or None (no alias, another builtin, any other
        callable)."""
        raw: Any = self._raw.get(name)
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
        result._fork = self._fork
        result._system = self._system
        result._raw = self._raw.copy()
        result._docs = self._docs.copy()
        for key in dict(other):
            result[key] = other[key]
        if isinstance(other, Aliases):
            result._docs.update(other._docs)
        return result


_EXCEPTION_IN = re.compile(r"Exception in (?:thread )?")


def install_alias_errors() -> None:
    """Make a failed xonsh alias print one line (once per process).

    xonsh's ``ProcProxy`` reports an alias that raised with the repr of its internals
    (`Exception in {'cls': 'ProcProxy', 'name': None, 'func': …}`) and the exception's
    last line, and xoxo reports the failure itself after. ``get_proc_proxy_name`` gives
    the alias name instead, and ``print_exception`` (which ``proxies`` reads off
    ``xonsh.tools`` at each call) prints `xoxo: NAME: Type: message` for that message,
    unless ``$XONSH_DEBUG`` is on (then both are xonsh's own)."""
    if getattr(proxies.get_proc_proxy_name, "xoxo_wrapped", False):
        return
    original_name = proxies.get_proc_proxy_name
    original_print = xonsh_tools.print_exception

    def get_proc_proxy_name(cls: Any) -> str:
        if XSH.env.get("XONSH_DEBUG"):
            return str(original_name(cls))
        env = getattr(cls, "env", None)
        name = (env.get("__ALIAS_NAME") if env else None) or getattr(cls, "name", None)
        return str(name) if name else str(original_name(cls))

    def print_exception(
        msg: Any = None, exc_info: Any = None, source_msg: Any = None
    ) -> None:
        found = _EXCEPTION_IN.match(source_msg) if isinstance(source_msg, str) else None
        exc = (exc_info or sys.exc_info())[1]
        if found is None or exc is None or XSH.env.get("XONSH_DEBUG"):
            original_print(msg, exc_info, source_msg)
            return
        name = source_msg[found.end() :]
        print(f"xoxo: {name}: {type(exc).__name__}: {exc}", file=sys.stderr)

    get_proc_proxy_name.xoxo_wrapped = True  # type: ignore[attr-defined]
    proxies.get_proc_proxy_name = get_proc_proxy_name
    xonsh_tools.print_exception = print_exception


def install_shared_redirects() -> None:
    """Make the threads of xonsh's function aliases share ``sys.stdout`` and
    ``sys.stderr`` safely (once per process).

    ``ProcProxyThread.run`` enters ``xonsh.tools.redirect_stdout(STDOUT_DISPATCHER)``
    in each thread. Each entry saves the current ``sys.stdout`` and its exit restores
    it: with two stages, the second one saves the dispatcher itself, and when the
    first (entered first) ends, ``sys.stdout`` is the process's again while the second
    still runs: its ``print`` goes to the terminal instead of its pipe. Here the
    first of the threads in the dispatcher saves, the last restores.

    The thread then closes its ``sp_stdout`` and ``sp_stderr`` unless they are
    ``sys.stdout`` or ``sys.stderr``. A stage whose stderr is not piped takes the
    ``sys.stderr`` of the moment: the process's own or, while another stage runs, the
    dispatcher (whose ``close`` closes the process's own). Either may no longer be
    ``sys.stderr`` when the stage ends, so neither is ever closed (T49)."""
    if getattr(xonsh_tools.redirect_stdout, "xoxo_wrapped", False):
        return

    def shared(base: type) -> type:
        class Shared(base):  # type: ignore[misc]
            xoxo_wrapped = True
            _lock = threading.Lock()
            _users = 0
            _saved: Any = None

            def __enter__(self) -> Any:
                if not isinstance(self._new_target, proxies.FileThreadDispatcher):
                    return super().__enter__()
                with Shared._lock:
                    if Shared._users == 0:
                        Shared._saved = getattr(sys, self._stream)
                        setattr(sys, self._stream, self._new_target)
                    Shared._users += 1
                return self._new_target

            def __exit__(self, *exc: Any) -> None:
                if not isinstance(self._new_target, proxies.FileThreadDispatcher):
                    super().__exit__(*exc)
                    return
                with Shared._lock:
                    Shared._users -= 1
                    if Shared._users == 0:
                        setattr(sys, self._stream, Shared._saved)
                        Shared._saved = None

        return Shared

    close = proxies.safe_fdclose

    def safe_fdclose(handle: Any, cache: Any = None) -> None:
        dispatchers = (proxies.STDOUT_DISPATCHER, proxies.STDERR_DISPATCHER)
        if all(handle is not d and handle is not d.default for d in dispatchers):
            close(handle, cache)

    proxies.safe_fdclose = safe_fdclose
    xonsh_tools.redirect_stdout = shared(xonsh_tools.redirect_stdout)
    xonsh_tools.redirect_stderr = shared(xonsh_tools.redirect_stderr)
