"""Xonsh's builtins that xoxo keeps or wraps (decision 115): `cd`, `pushd`, `popd`,
`dirs`, `source-xonsh`, `exit`, … They are entries of xonsh's alias table;
the language never sees them (decision 150), `$ cmd` runs them like any command.

Also here: what the `Backend` does on xonsh's job table (``job_rows``, ``resume_job``,
``disown_job``), for the builtins `jobs`, `fg`, `bg` and `disown`, which xoxo writes
in ``interpreter.builtins`` with the rest of its own (`command`, `alias`, …). The full
list is `docs/builtin_unix_commands.md`.

To keep or wrap one: register it in ``Builtins.__init__`` before the snapshot of
``names`` and give it a row in `docs/language/differences_from_xonsh.toml`. The pure
parts go in a module with no xonsh (``runtime.jobs``, ``runtime.command_builtin``).
Reserved to the backend.
"""

import contextlib
import functools
import inspect
import os
import sys
import threading
from collections.abc import Callable, Iterator, Sequence
from typing import Any

import xonsh.dirstack as xonsh_dirstack
from xonsh.built_ins import XSH
from xonsh.procs import jobs as xonsh_jobs
from xonsh.procs.executables import locate_executable
from xonsh.tools import unthreadable

import xoxo.runtime.ancestor_path as ancestor_path
import xoxo.runtime.command_builtin as command_builtin
import xoxo.runtime.subshell as subshell
from xoxo.runtime.definitions import Definition, files_on
from xoxo.runtime.jobs import JobRow
from xoxo.runtime.xonsh_jobtable import (
    SILENT,
    THREAD_PROCS,
    job_command,
    job_mark,
    job_state,
    live_jobs,
    status,
    wait_for_threads,
)

__all__ = ["REMOVED_ALIASES", "Builtins"]

# xonsh aliases that xoxo removes from the table (docs/builtin_unix_commands.md).
REMOVED_ALIASES = ("completer", "source-cmd", "timeit", "xonfig", "xreset", "xxonsh")


def _locate(name: str) -> str | None:
    path = locate_executable(name)
    return None if path is None else str(path)


# --- the job table ---------------------------------------------------------------


def job_rows() -> list[JobRow]:
    """The jobs that have not ended, the current one first (``Backend.jobs``)."""
    with xonsh_jobs.use_main_jobs():
        table = xonsh_jobs.get_jobs()
        rows = []
        for number in live_jobs():
            job = table[number]
            state = job_state(job)
            tail = " &" if job["bg"] and state == "Running" else ""
            command = job_command(job) + tail
            thread = not job["pids"]  # ``add_thread_job``
            rows.append(JobRow(number, job_mark(number), state, command, thread))
    return rows


def _wait_for_thread_job(number: int, pipeline: Any) -> int:
    """`fg` on a job that is threads, which xonsh's `resume_job` cannot take."""
    tasks = xonsh_jobs.get_tasks()
    tasks.remove(number)
    tasks.appendleft(number)  # the current job
    if (left := wait_for_threads(pipeline)) is not None:
        return left
    drain = getattr(pipeline, "xoxo_drain", None)
    if drain is not None:
        drain.join()
    return status(pipeline.pipestatus[-1])


def _continue_in_background(number: int, job: dict[str, Any]) -> None:
    """`bg`. Not xonsh's `resume_job`, which gives the job the terminal and ends its
    pipeline."""
    tasks = xonsh_jobs.get_tasks()
    tasks.remove(number)
    tasks.appendleft(number)  # the current job
    pipeline = job["pipeline"]
    for proc in pipeline.procs:
        proc.suspended = False
        proc.signal = None
    pipeline.suspended = False
    job["bg"] = True
    xonsh_jobs._continue(job)


def resume_job(number: int, foreground: bool) -> int:
    """``Backend.resume``. `fg` of processes is xonsh's `resume_job` with its own job
    print silenced. A job that is threads runs already: only the foreground means
    something."""
    with xonsh_jobs.use_main_jobs():
        job = xonsh_jobs.get_jobs()[number]
        if not job["pids"]:  # ``add_thread_job``
            if not foreground:
                return 0
            return _wait_for_thread_job(number, job["pipeline"])
        if not foreground:
            _continue_in_background(number, job)
            return 0
        SILENT.on = True
        reached = THREAD_PROCS.reached
        THREAD_PROCS.reached = THREAD_PROCS.job(job["pipeline"])  # ^C reaches it
        try:
            failure = xonsh_jobs.resume_job([str(number)], "fg")
        finally:
            SILENT.on = False
            THREAD_PROCS.reached = reached
        if failure is not None:  # xonsh's own refusal: not expected for a live job
            print(failure[1], end="", file=sys.stderr)
            return 1
    statuses = tuple(status(code) for code in job["pipeline"].pipestatus)
    return statuses[-1] if statuses else 0


def disown_job(number: int) -> int | None:
    """``Backend.disown``."""
    with xonsh_jobs.use_main_jobs():
        job = xonsh_jobs.get_jobs().pop(number)
        xonsh_jobs.get_tasks().remove(number)
    if not job["pids"]:  # ``add_thread_job``
        return None
    # no group of its own when the shell is not interactive: it is in xoxo's
    return job["pgrp"] or os.getpgrp()


# --- $PWD ------------------------------------------------------------------------


def sync_pwd() -> None:
    """`$PWD` names the real directory again after a bare `os.chdir`: when it is not an
    absolute path of the same directory as ``os.getcwd()``, it becomes that. Otherwise
    it is left as it is (it keeps its symlinks). `$OLDPWD` stays; no `on_chdir`."""
    env = XSH.env
    pwd = str(env.get("PWD", ""))
    try:
        cwd = os.getcwd()
    except OSError:  # the directory was removed: bash keeps `$PWD`
        return
    try:
        if os.path.isabs(pwd) and os.path.samefile(pwd, cwd):
            return
    except OSError:
        pass
    env["PWD"] = cwd


# --- the directory stack ---------------------------------------------------------

# Xonsh's builtins use the module's global `DIRSTACK`, and rebind it (`dirs -c`): the
# one of a stage's or job's thread is put there while they run.
_DIRSTACK_LOCK = threading.Lock()
# `.shell`, on the thread that has the lock: the shell's stack.
_HOLDER = threading.local()


def _take_dirstack() -> None:
    _DIRSTACK_LOCK.acquire()
    _HOLDER.shell = xonsh_dirstack.DIRSTACK
    own = subshell.OWN_DIRSTACK.get()
    if own is not None:
        xonsh_dirstack.DIRSTACK = own


def _give_dirstack() -> None:
    if not hasattr(_HOLDER, "shell"):  # ^C while waiting to take it again
        return
    own = subshell.OWN_DIRSTACK.get()
    if own is not None:
        own[:] = xonsh_dirstack.DIRSTACK  # it may have been rebound
        xonsh_dirstack.DIRSTACK = _HOLDER.shell
    del _HOLDER.shell
    _DIRSTACK_LOCK.release()


@contextlib.contextmanager
def own_dirstack() -> Iterator[None]:
    """Run the body, a directory builtin of xonsh's, on the caller's stack."""
    _take_dirstack()
    try:
        yield
    finally:
        _give_dirstack()


def _install_unlocked_chdir() -> None:
    """Let go of the stack while xonsh changes the directory: it runs the `on_chdir`
    handlers there, which may call `cd`, or wait for a stage or a job that does."""
    original = xonsh_dirstack._change_working_directory
    if getattr(original, "xoxo_wrapped", False):
        return

    @functools.wraps(original)
    def change(*args: Any, **kwargs: Any) -> Any:
        if not hasattr(_HOLDER, "shell"):  # not called by a builtin
            return original(*args, **kwargs)
        _give_dirstack()
        try:
            return original(*args, **kwargs)
        finally:
            _take_dirstack()

    change.xoxo_wrapped = True  # type: ignore[attr-defined]
    xonsh_dirstack._change_working_directory = change


def dirstack() -> list[str]:
    """The caller's directory stack, to be changed in place."""
    own = subshell.OWN_DIRSTACK.get()
    if own is not None:
        return own
    with _DIRSTACK_LOCK:  # no thread's is in its place
        return xonsh_dirstack.DIRSTACK  # type: ignore[no-any-return]


# --- cd --------------------------------------------------------------------------


def synced(function: Any) -> Any:
    """``function`` (a directory alias of xonsh's) run after `sync_pwd`, on the
    caller's directory stack."""

    @functools.wraps(function)
    def run(args: list[str], *rest: Any, **kwargs: Any) -> Any:
        sync_pwd()
        with own_dirstack():
            return function(args, *rest, **kwargs)

    return run


def _refusal(name: str) -> tuple[str, str, int]:
    """What `cd`, `pushd` and `popd` give in a thread that has no directory of its
    own."""
    hint = f"hint: {subshell.NO_OWN_CWD_HINT}"
    return "", f"{name}: {subshell.NO_OWN_CWD}\n{hint}\n", 1


def in_own_cwd(name: str, function: Any) -> Any:
    """``function`` (`pushd` or `popd`) where the thread may change directory."""

    @functools.wraps(function)
    def run(args: list[str], *rest: Any, **kwargs: Any) -> Any:
        if not subshell.own_cwd():
            return _refusal(name)
        return function(args, *rest, **kwargs)

    return run


def wrap_cd(xonsh_cd: Any) -> Any:
    """xonsh's `cd` with bash's two differences on `cd -`: it prints the
    new directory, and before any `cd` (`$OLDPWD` unset, empty or `.`, xonsh's start
    value) it says `cd: OLDPWD not set` with status 1. An ancestor path (`\\src\\me`) is
    lowered to `../..` first, or is an error with status 1. Everything
    else, messages and statuses, is xonsh's."""

    def cd(args: list[str], stdin: Any = None) -> Any:
        if not subshell.own_cwd():
            return _refusal("cd")
        dash = list(args) == ["-"] and not os.path.isdir("-")
        if dash and str(XSH.env.get("OLDPWD", "")) in ("", "."):
            return "", "cd: OLDPWD not set\n", 1
        sync_pwd()
        # decision 183's hook: the ancestor paths
        pwd = str(XSH.env["PWD"])
        try:
            args = [
                a if os.path.isdir(a) else ancestor_path.lower(a, pwd) for a in args
            ]
        except ancestor_path.AncestorError as error:
            return "", f"cd: {error}\n", 1
        with own_dirstack():
            result = xonsh_cd(args, stdin)
        if dash and result[2] == 0:
            return f"{XSH.env['PWD']}\n", result[1], 0
        return result

    return cd


# --- trace -----------------------------------------------------------------------

# `trace on` and `trace off` as xonsh's parser spells them, without a file
_TRACE_ON = frozenset({"on", "start", "add"})
_TRACE_OFF = frozenset({"off", "stop", "del", "rm"})


def wrap_trace(xonsh_trace: Any, toggle: Callable[[bool], bool]) -> Any:
    """xonsh's `trace`, but `trace on` and `trace off` alone go to ``toggle``: xonsh
    looks for a file to trace, which the prompt and `-c` have not."""

    @functools.wraps(xonsh_trace)
    def trace(args: list[str], **kwargs: Any) -> Any:
        if len(args) == 1 and args[0] in _TRACE_ON | _TRACE_OFF:
            if toggle(args[0] in _TRACE_ON):
                return None
            return None, f"trace: {args[0]}: no xoxo code to trace\n", 1
        return xonsh_trace(args, **kwargs)

    return unthreadable(trace)


# --- definitions (help) ----------------------------------------------------------


def _unwrap(alias: Any) -> Any:
    """The function under xonsh's wrappers (`FuncAlias.func`, `partial.func`,
    `__wrapped__`)."""
    while True:
        if isinstance(alias, functools.partial) or (
            hasattr(alias, "func") and not hasattr(alias, "parser")
        ):
            alias = alias.func
        elif hasattr(alias, "__wrapped__"):
            alias = inspect.unwrap(alias)
        else:
            return alias


def _builtin_doc(alias: Any) -> str | None:
    """A builtin's parser help, else its function's docstring; never the docstring of
    a class (`ArgParserAlias`'s: the object is not a function)."""
    target = _unwrap(alias)
    parser = getattr(target, "parser", None)
    if parser is not None:
        return str(parser.format_help())
    if inspect.isfunction(target) or inspect.ismethod(target):
        return inspect.getdoc(target)
    return None


def _function_definition(alias: Any) -> Definition:
    target = _unwrap(alias)
    code = getattr(target, "__code__", None)
    detail = ""
    if code is not None:
        detail = (
            f"{inspect.getsourcefile(target) or code.co_filename}:{code.co_firstlineno}"
        )
    doc = inspect.getdoc(target) if inspect.isroutine(target) else None
    return Definition("function", detail, doc)


# --- the table -------------------------------------------------------------------


class Builtins:
    """Installs xoxo's builtins in xonsh's alias table, once, and answers for `command`.

    ``names`` is the set of builtins `command NAME` runs as themselves: the aliases that
    are functions when the installation ends (xonsh's own `exit`, `which`, … included).
    """

    def __init__(self) -> None:
        # xonsh's decorator aliases (`@thread`, `@json`, …) are not part of xoxo
        # (decision 58): not run, not offered as command names.
        for name in [n for n in XSH.aliases if str(n).startswith("@")]:
            del XSH.aliases[name]
        # xonsh's `history` only says that its backend is not ready:
        # xoxo has none, and the not-found line points to prompt_toolkit's.
        XSH.aliases.pop("history", None)
        # xonsh's own shell tools: they break the session (`xreset` empties the
        # namespace, and with it xoxo's handle), configure or describe xonsh, or take
        # xonsh's syntax. The not-found line says so (`runtime.notfound`).
        for name in REMOVED_ALIASES:
            XSH.aliases.pop(name, None)
        # `source` is xoxo's (`define_source`): `source-xonsh` is the name
        # that keeps meaning "a xonsh file".
        XSH.aliases["source-xonsh"] = XSH.aliases["source"]
        _install_unlocked_chdir()
        XSH.aliases["cd"] = wrap_cd(XSH.aliases["cd"])
        for name in ("pushd", "popd", "dirs"):
            XSH.aliases[name] = synced(XSH.aliases[name])
        for name in ("pushd", "popd"):
            XSH.aliases[name] = in_own_cwd(name, XSH.aliases[name])
        self.names = frozenset(
            str(name) for name, value in XSH.aliases.items() if callable(value)
        )

    def define_source(
        self, name: str, run: Callable[[Sequence[str]], int], threadable: bool
    ) -> None:
        """`NAME ARGS…` calls ``run(ARGS)`` and takes its status, on the main thread
        unless ``threadable``; NAME joins ``names``."""

        def source(args: Sequence[str], stdin: Any = None) -> tuple[Any, ...]:
            return None, None, run(list(args))

        XSH.aliases[name] = source if threadable else unthreadable(source)
        self.names = self.names | {name}

    def define_builtin(
        self,
        name: str,
        run: Callable[[Sequence[str]], tuple[str | None, str | None, int]],
    ) -> None:
        """`NAME ARGS…` returns ``run(ARGS)``; NAME joins ``names``."""

        def builtin(
            args: Sequence[str], stdin: Any = None
        ) -> tuple[str | None, str | None, int]:
            return run(list(args))

        XSH.aliases[name] = builtin
        self.names = self.names | {name}

    def define_trace(self, toggle: Callable[[bool], bool]) -> None:
        """Wrap xonsh's `trace` with ``wrap_trace``."""
        XSH.aliases["trace"] = wrap_trace(XSH.aliases["trace"], toggle)

    def definitions(self, name: str) -> list[Definition]:
        """The table's entry for ``name`` (if any), then the files of `$PATH`."""
        found: list[Definition] = []
        raw = XSH.aliases.raw(name)
        if raw is not None:
            if isinstance(raw, str | list | tuple):
                text = raw if isinstance(raw, str) else " ".join(map(str, raw))
                found.append(Definition("alias", text))
            elif not callable(raw):
                found.append(Definition("alias", str(raw)))
            elif name in self.names and not XSH.aliases.replaced_builtin(name):
                found.append(Definition("builtin", name, _builtin_doc(raw)))
            else:
                found.append(_function_definition(raw))
        path = XSH.env.get("PATH", [])
        dirs = (
            path.split(os.pathsep) if isinstance(path, str) else [str(d) for d in path]
        )
        found.extend(Definition("file", f) for f in files_on(name, dirs))
        return found

    def through_command(
        self, argv: tuple[str, ...]
    ) -> tuple[tuple[str, ...], str | None]:
        """``command_builtin.through`` over xonsh's lookups."""
        return command_builtin.through(argv, self.names, _locate)
