"""The commands xoxo defines itself, in one place (decision 115).

A xoxo builtin is an entry of xonsh's alias table that xoxo wrote or wrapped. They are
runtime, not syntax (decision 150): the language never sees them, `$ cmd` runs them
like any command.

See the full list in `docs/builtin_unix_commands.md`

To add one: write its function here, register it in ``Builtins.__init__`` before the
snapshot of ``names``, list it above, and give it a row in
`docs/differences_from_xonsh.toml`. The pure parts of a builtin go in a module with no
xonsh (``runtime.jobs``, ``runtime.command_builtin``); this module is the glue.
Reserved to the backend. A builtin that needs the shell's state (the compiler, `config`,
the session) is written in ``interpreter.builtins`` and given by the shell through
``define_source`` or ``define_builtin``.
"""

import functools
import inspect
import os
from collections.abc import Callable, Sequence
from typing import Any, Literal

from xonsh.built_ins import XSH
from xonsh.procs import jobs as xonsh_jobs
from xonsh.procs.executables import locate_executable
from xonsh.tools import unthreadable

import xoxo.runtime.ancestor_path as ancestor_path
import xoxo.runtime.command_builtin as command_builtin
from xoxo.runtime.definitions import Definition, files_on
from xoxo.runtime.jobs import JobError, job_line, resolve_job
from xoxo.runtime.xonsh_jobtable import (
    SILENT,
    job_command,
    job_mark,
    job_state,
    live_jobs,
    status,
)

__all__ = ["REMOVED_ALIASES", "Builtins"]

# xonsh aliases that xoxo removes from the table (docs/builtin_unix_commands.md).
REMOVED_ALIASES = ("completer", "source-cmd", "timeit", "xonfig", "xreset", "xxonsh")


def _locate(name: str) -> str | None:
    path = locate_executable(name)
    return None if path is None else str(path)


# --- jobs, fg, bg ----------------------------------------------------------------


def _jobs_alias(args: Sequence[str], stdin: Any = None) -> tuple[str, None, int]:
    """bash's `jobs`: one line per job that has not ended, oldest first."""
    with xonsh_jobs.use_main_jobs():
        table = xonsh_jobs.get_jobs()
        lines = []
        for number in sorted(live_jobs()):
            job = table[number]
            state = job_state(job)
            mark = job_mark(number)
            tail = " &" if job["bg"] and state == "Running" else ""
            lines.append(job_line(number, mark, state, job_command(job) + tail))
    return "".join(f"{line}\n" for line in lines), None, 0


def _resume(wording: Literal["fg", "bg"], args: Sequence[str]) -> tuple[Any, ...]:
    """Shared by `fg` and `bg`: the job to act on, bash's messages, and the call of
    xonsh's `resume_job` with its own job print silenced."""
    try:
        number = resolve_job(wording, list(args), live_jobs())
    except JobError as error:
        return None, f"{error}\n", 1
    job = xonsh_jobs.get_jobs()[number]
    command = job_command(job)
    if wording == "fg":
        print(command, flush=True)
    else:
        mark = job_mark(number)
        print(f"[{number}]{mark} {command} &", flush=True)
    SILENT.on = True
    try:
        failure = xonsh_jobs.resume_job([str(number)], wording)
    finally:
        SILENT.on = False
    if failure is not None:  # xonsh's own refusal: not expected after resolve_job
        return None, failure[1] or None, 1
    if wording == "bg":
        job["bg"] = True
        xonsh_jobs._continue(job)
        return None, None, 0
    statuses = tuple(status(code) for code in job["pipeline"].pipestatus)
    return None, None, statuses[-1] if statuses else 0


@unthreadable  # type: ignore[untyped-decorator]
def _fg_alias(args: Sequence[str], stdin: Any = None) -> tuple[Any, ...]:
    """bash's `fg`: runs on the main thread, which owns the terminal."""
    return _resume("fg", args)


def _bg_alias(args: Sequence[str], stdin: Any = None) -> tuple[Any, ...]:
    with xonsh_jobs.use_main_jobs():
        return _resume("bg", args)


# --- cd --------------------------------------------------------------------------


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


def synced(function: Any) -> Any:
    """``function`` (a directory alias of xonsh's) run after `sync_pwd`."""

    @functools.wraps(function)
    def run(args: list[str], *rest: Any, **kwargs: Any) -> Any:
        sync_pwd()
        return function(args, *rest, **kwargs)

    return run


def wrap_cd(xonsh_cd: Any) -> Any:
    """xonsh's `cd` with bash's two differences on `cd -`: it prints the
    new directory, and before any `cd` (`$OLDPWD` unset, empty or `.`, xonsh's start
    value) it says `cd: OLDPWD not set` with status 1. An ancestor path (`\\src\\me`,
    decision 180) is lowered to `../..` first, or is an error with status 1. Everything
    else, messages and statuses, is xonsh's."""

    def cd(args: list[str], stdin: Any = None) -> Any:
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
        result = xonsh_cd(args, stdin)
        if dash and result[2] == 0:
            return f"{XSH.env['PWD']}\n", result[1], 0
        return result

    return cd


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
        # bash's words for the job table; fg and bg keep xonsh's
        # threading attributes (`fg` is unthreadable: it takes the terminal).
        XSH.aliases["cd"] = wrap_cd(XSH.aliases["cd"])
        for name in ("pushd", "popd", "dirs"):
            XSH.aliases[name] = synced(XSH.aliases[name])
        XSH.aliases["jobs"] = _jobs_alias
        XSH.aliases["fg"] = _fg_alias
        XSH.aliases["bg"] = _bg_alias
        XSH.aliases["command"] = self._command
        self.names = frozenset(
            str(name) for name, value in XSH.aliases.items() if callable(value)
        )

    def define_source(self, name: str, run: Callable[[Sequence[str]], int]) -> None:
        """`NAME ARGS…` calls ``run(ARGS)`` and takes its status; NAME joins
        ``names``."""

        @unthreadable  # type: ignore[untyped-decorator]
        def source(args: Sequence[str], stdin: Any = None) -> tuple[Any, ...]:
            return None, None, run(list(args))

        XSH.aliases[name] = source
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

    def _command(
        self, args: Sequence[str], stdin: Any = None
    ) -> tuple[str | None, str | None, int]:
        return command_builtin.answer(args, self._kind)

    def _kind(self, name: str) -> command_builtin.Kind | None:
        return command_builtin.kind_of(name, self.names, XSH.aliases, _locate)
