"""The only module that imports xonsh.

xonsh is used as a library: its subprocess pipeline, environment, aliases, builtins
and job table. xoxo never uses its parser, its capture modes or its shell.
"""

import builtins
import dataclasses
import itertools
import os
import shlex
import signal
import sys
import threading
from collections.abc import Callable, Iterable, Mapping, MutableMapping, Sequence
from contextlib import AbstractContextManager
from typing import Any, Literal, NoReturn, TextIO

from xonsh.aliases import FuncAlias, make_default_aliases
from xonsh.built_ins import XSH
from xonsh.execer import Execer
from xonsh.procs import jobs as xonsh_jobs
from xonsh.procs import specs as xonsh_specs
from xonsh.procs.executables import is_explicit_path, locate_executable
from xonsh.procs.proxies import ProcProxyThread
from xonsh.procs.specs import run_subproc
from xonsh.tools import XonshError, expand_path, print_color

import xoxo.runtime.subshell as subshell
import xoxo.runtime.variables as variables
from xoxo.runtime.aliases import (
    THREADED,
    FunctionAlias,
    TextAlias,
    Unaliased,
    builtin_alias,
)
from xoxo.runtime.backend import Proc
from xoxo.runtime.convert import report_exit
from xoxo.runtime.definitions import Definition
from xoxo.runtime.jobs import JobRow
from xoxo.runtime.last_result import LastResult
from xoxo.runtime.subshell import NO_OWN_CWD, Fork
from xoxo.runtime.types import Command, Redirect, RedirectError, Result
from xoxo.runtime.xonsh_aliases import (
    STAGE_PREFIX,
    XoxoAliases,
    install_alias_errors,
    install_job_broken_pipe,
    keep_foreign_texts,
    stages,
    take_thread_exit,
)
from xoxo.runtime.xonsh_builtins import (
    Builtins,
    dirstack,
    disown_job,
    job_rows,
    resume_job,
    sync_pwd,
)
from xoxo.runtime.xonsh_env import (  # its import patches xonsh's `Env`
    as_typed,
    bind,
    check_text,
    check_texts,
    detyped_value,
    text_of,
)
from xoxo.runtime.xonsh_jobtable import (
    SILENT,
    THREAD_PROCS,
    add_thread_job,
    close_redirects,
    close_started_redirects,
    ctrl_c_left_the_line_open,
    install_silent_job_print,
    install_terminal_fd,
    install_thread_procs,
    job_mark,
    job_number,
    job_state,
    lazy_specs,
    name_job,
    restore_sigint,
    status,
)
from xoxo.runtime.xonsh_shell import Render, install

_STAGES = itertools.count(1)  # names of the aliases for subshell and group stages


def _stage_function(command: Command) -> Callable[[], int]:
    """The function that xonsh runs for a subshell or group stage: the stage with the
    command's `NAME=value` set meanwhile; the status of the ``Result`` it gives."""
    stage = command.stage
    assert stage is not None

    def run() -> int:
        with XSH.env.swap(command.env):  # this thread's: no variable is written
            value = stage()
        return value.returncode if isinstance(value, Result) else 0

    return run


def _print_trace_line(line: object) -> None:
    """What xonsh's tracer prints a line with: tokens, or a string without colours."""
    print_color(line, file=sys.stderr)


def _install_kernel_shebang() -> None:
    """Let the kernel run a ``#!`` script, as other shells do.

    xonsh reads the ``#!`` line itself and runs the interpreter it finds there, after
    rewriting it (``/usr/bin/env`` dropped, ``/…/venv/bin/python`` turned into the
    ``python`` on ``$PATH``): the process is named after the interpreter, and the
    script may run with another one. A file without ``#!`` keeps xonsh's rule.
    """
    original = xonsh_specs.get_script_subproc_command
    if getattr(original, "xoxo_wrapped", False):
        return

    def get_script_subproc_command(fname: str, args: list[str]) -> list[str] | None:
        command = original(fname, args)  # first: it raises when not executable
        if command is None:
            return None
        with open(fname, "rb") as f:
            return None if f.read(2) == b"#!" else command

    get_script_subproc_command.xoxo_wrapped = True  # type: ignore[attr-defined]
    xonsh_specs.get_script_subproc_command = get_script_subproc_command


# Redirect tuples understood by xonsh, by (fd, mode) and by (fd, target fd) for dups.
_REDIRECTS = {
    (0, "r"): "<",
    (1, "w"): ">",
    (1, "a"): ">>",
    (2, "w"): "2>",
    (2, "a"): "2>>",
}
_DUPS = {(2, 1): "2>&1", (1, 2): "1>&2"}

# Serializes xonsh's commands cache, which is not thread-safe (completion threads).
_COMMANDS_LOCK = threading.Lock()

# Status of a command that could not be started, as in a shell.
_NOT_FOUND = 127


class XonshProc:
    """A started xonsh pipeline."""

    def __init__(
        self, pipeline: Any, command_count: int, job_number: int | None = None
    ) -> None:
        self._pipeline = pipeline
        self._command_count = command_count
        self.job_number = job_number
        self.not_found: int | None = None
        self.not_found_name: str | None = None
        self.stopped = False
        self.lazy = bool(lazy_specs(pipeline))
        # Callable aliases run inside xonsh: a thread has no pid, an unthreadable one
        # gives the shell's own, which is not the job's (`kill` would kill the shell).
        shell = os.getpid()
        self.pids = tuple(
            int(p.pid) for p in pipeline.procs if p and p.pid and p.pid != shell
        )
        self._drain: threading.Thread | None = None

    def drain_in_background(self) -> None:
        """Copy the pipeline's output to the terminal while the job runs. xonsh does it
        in `end()`, which a background job reaches only at `wait`: until then the output
        of a callable alias (a thread of xonsh's, writing to a pipe) is not read."""
        self._drain = threading.Thread(target=self._copy_output, daemon=True)
        self._pipeline.xoxo_drain = self._drain  # `fg` waits for it too
        self._drain.start()

    def _copy_output(self) -> None:
        try:
            for _ in self._pipeline.tee_stdout():
                pass
        except (OSError, ValueError):  # the pipes closed under us (`wait`)
            pass

    def wait(self) -> tuple[int, ...]:
        if self._drain is not None:
            self._drain.join()
        self._pipeline.end()
        for spec in lazy_specs(self._pipeline):
            close_redirects(spec)  # it has run now
        if self._pipeline.proc is None:
            # xonsh started nothing (a command was not found): it aborts the whole
            # pipeline, so every command reports the same status.
            return (_NOT_FOUND,) * self._command_count
        self.stopped = bool(getattr(self._pipeline.proc, "suspended", False))
        return tuple(status(code) for code in self._pipeline.pipestatus)

    @property
    def done(self) -> bool:
        pipeline = self._pipeline
        return bool(
            pipeline.ended or pipeline.proc is None or pipeline.proc.poll() is not None
        )


class _ExitedProc:
    """What ``start`` returns for a pipeline that ended without starting a process: an
    `exit`, or a command that was not found."""

    pids: tuple[int, ...] = ()
    job_number: int | None = None
    done = True
    stopped = False
    lazy = False

    def __init__(
        self,
        *statuses: int,
        not_found: int | None = None,
        not_found_name: str | None = None,
    ) -> None:
        self._statuses = statuses
        self.not_found = not_found
        self.not_found_name = not_found_name

    def wait(self) -> tuple[int, ...]:
        return self._statuses


def _not_found(argv: Sequence[str]) -> bool:
    """Whether xonsh would find nothing to run for ``name``, by its own
    rules: an alias; else `locate_executable`, which looks at the file itself for a
    name with a `/` and in `$PATH` otherwise. A path that exists but cannot be run (a
    directory, no exec bit) is left to xonsh, whose "permission denied" says so."""
    name = argv[0]
    # An `Unaliased` name is no alias: a program, or the builtin the user replaced.
    if not name:
        return False
    if isinstance(name, Unaliased):
        if XSH.aliases.has_builtin(name):
            return False
    elif name in XSH.aliases:
        return False
    if locate_executable(name) is not None:
        return False
    if is_explicit_path(name):
        return not os.path.exists(name)
    return not (XSH.env.get("AUTO_CD") and len(argv) == 1 and os.path.isdir(name))


def _output_is_unread(pipeline: Any) -> bool:
    """Whether the last command of a background pipeline is a callable alias (a thread
    of xonsh's) whose output goes to a pipe that only `end()` reads."""
    return (
        isinstance(pipeline.proc, ProcProxyThread)
        and pipeline.spec.captured_stdout is not None
    )


def _is_thread_job(pipeline: Any) -> bool:
    """Whether a background pipeline runs in threads and xonsh gave it no job."""
    return job_number(pipeline) is None and isinstance(pipeline.proc, ProcProxyThread)


def _redirect(redirect: Redirect) -> tuple[str, ...]:
    if redirect.mode == "dup":
        assert isinstance(redirect.target, int)
        return (_DUPS[(redirect.fd, redirect.target)],)
    return (_REDIRECTS[(redirect.fd, redirect.mode)], str(redirect.target))


def _drop_tracebacks(error: BaseException | None) -> None:
    """Forget where ``error`` and what caused it were raised. The frames hold the
    redirect targets that xonsh opened before one failed: whoever kept the exception
    would keep a capture's pipe open (decision 2)."""
    while error is not None:
        error.__traceback__ = None
        error = error.__cause__ or error.__context__


def _python_exit(code: object = None) -> NoReturn:
    """Python's `exit(code)` and `quit(code)`: raise ``SystemExit(code)``. Not
    Python's own objects, which also close ``sys.stdin``, the shell's."""
    raise SystemExit(code)


class XonshBackend:
    """``Backend`` implemented with xonsh. Load it once per process."""

    def __init__(self, namespace: dict[str, Any]) -> None:
        before = set(vars(builtins))
        self._variables: variables.Variables | None = None
        self._last_result: LastResult | None = None
        self._aliases = XoxoAliases(make_default_aliases())
        self._aliases.set_fork(lambda: Fork(self).run)
        keep_foreign_texts()
        XSH.load(
            ctx=namespace, execer=Execer(filename="<xonsh>"), aliases=self._aliases
        )
        # PROBATIONAL: xonsh's `execx`, `evalx` and `compilex` run a string as xonsh
        # syntax, not xoxo's, and nothing in `src/xoxo` uses them. Removed from
        # `builtins` only: xonsh itself reaches them through `XSH.builtins` (`source`,
        # `timeit`), a separate object. If something breaks for lack of them (a xontrib,
        # a macro), restore: delete this loop.
        for name in ("execx", "evalx", "compilex"):
            if hasattr(builtins, name):
                delattr(builtins, name)
        # xonsh deletes Python's two, which its unload puts back.
        builtins.exit = builtins.quit = _python_exit  # type: ignore[assignment]
        # What xonsh links into `builtins` for its own shell: usable, not offered by
        # completion. `aliases` is the way to define an alias.
        python_names = {"aliases", "exit", "quit"}
        self._builtins = frozenset(set(vars(builtins)) - before - python_names)
        # These two change what a "hiddenobject" pipeline does.
        XSH.env["XONSH_SUBPROC_CMD_RAISE_ERROR"] = False
        XSH.env["XONSH_CAPTURE_ALWAYS"] = False
        # Not interactive until `setup_interactive`: xonsh prints a notice for every
        # background job it starts when it thinks it is.
        XSH.env["XONSH_INTERACTIVE"] = False
        install_silent_job_print()
        install_alias_errors()
        install_job_broken_pipe()
        install_thread_procs(lambda: THREADED.get() is not None)
        _install_kernel_shebang()
        # xoxo's own commands: what it wrote or wrapped in xonsh's alias table
        self._own = Builtins()
        # xoxo's builtins and sources, as ``Ops`` runs one alone (decision 145).
        self._builtin_aliases: dict[str, FunctionAlias] = {}
        self._aliases.mark_system()
        # xonsh's suggestions go with its message, which is replaced.
        XSH.env["SUGGEST_COMMANDS"] = False
        # Setting it by hand also stops xonsh's "For full traceback set …" line.
        XSH.env["XONSH_SHOW_TRACEBACK"] = False

    def set_color_printer(self, render: Render) -> None:
        """Let xonsh print coloured text (``trace``, ``xontrib list``): ``render`` is
        ``xoxo.interpreter.colors.print_tokens``. Without it, xonsh prints a token
        list's ``repr``."""
        install(render)

    def define_source(
        self,
        name: str,
        run: Callable[[Sequence[str]], int],
        *,
        threadable: bool = False,
    ) -> None:
        self._own.define_source(name, run, threadable)
        self._aliases.mark_system(name)
        self._builtin_aliases[name] = FunctionAlias(name, lambda args, _: run(args))

    def define_builtin(
        self,
        name: str,
        run: Callable[[Sequence[str]], tuple[str | None, str | None, int]],
    ) -> None:
        self._own.define_builtin(name, run)
        self._aliases.mark_system(name)
        if (
            name != "command"
        ):  # `start` rewrites `command NAME …`: it stays in the pipeline
            self._builtin_aliases[name] = builtin_alias(name, run)

    def define_trace(self, toggle: Callable[[bool], bool]) -> None:
        self._own.define_trace(toggle)
        self._aliases.mark_system("trace")

    def trace(self, filename: str, on: bool) -> None:
        from xonsh.tracer import TracerType, tracer

        # xonsh's prints to standard output; bash's trace goes to standard error
        TracerType.trace.__kwdefaults__["print_color"] = _print_trace_line
        if on:
            tracer.start(filename)
        else:
            tracer.stop(filename)

    def alias(self, name: str) -> TextAlias | FunctionAlias | None:
        builtin = self._builtin_aliases.get(name)
        if (
            builtin is not None
            and self._aliases.has_builtin(name)
            and not self._aliases.replaced_builtin(name)
        ):
            return builtin
        return self._aliases.view(name)

    def definitions(self, name: str) -> list[Definition]:
        return self._own.definitions(name)

    def alias_entries(self) -> dict[str, TextAlias | str]:
        found: dict[str, TextAlias | str] = {}
        for name in self._aliases.names():
            entry = self._aliases.entry(name)
            if name not in self._own.names and entry is not None:
                found[name] = entry
        return found

    def forked_aliases(self) -> Callable[[], AbstractContextManager[None]]:
        return self._aliases.forked()

    def set_alias(self, name: str, text: str) -> None:
        self._aliases[name] = text

    def remove_alias(self, name: str) -> Literal["removed", "missing", "builtin"]:
        if name in self._own.names:
            return "builtin"
        if self._aliases.entry(name) is None:
            return "missing"
        del self._aliases[name]
        return "removed"

    def set_alias_hooks(
        self,
        compile: Callable[[str, str], TextAlias],
        report: Callable[[BaseException, TextIO], None],
    ) -> None:
        self._aliases.set_hooks(compile, report)

    def start(
        self, commands: Sequence[Command], *, background: bool, line: str = ""
    ) -> Proc:
        # A subshell or group stage runs here, and checks its commands as it starts them
        if children := [c.env.keys() for c in commands if c.stage is None]:
            check_texts(XSH.env, set(children[0]).intersection(*children[1:]))
        staged: list[str] = []
        try:
            return self._start(commands, background, line, staged)
        finally:
            for name in staged:  # xonsh bound the function when it built the specs
                del self._aliases[name]

    def _start(
        self,
        commands: Sequence[Command],
        background: bool,
        line: str,
        staged: list[str],
    ) -> Proc:
        resolved: list[Command] = []
        for index, command in enumerate(commands):
            if command.stage is not None:  # a subshell or a group: a function alias
                name = f"{STAGE_PREFIX}{next(_STAGES)}"
                self._aliases[name] = FuncAlias(name, _stage_function(command))
                staged.append(name)
                resolved.append(dataclasses.replace(command, argv=(name,)))
                continue
            argv, missing = self._own.through_command(command.argv)
            if argv is not command.argv:
                command = dataclasses.replace(command, argv=argv)
            if missing is not None or _not_found(command.argv):
                # xonsh aborts the whole pipeline; so does this. `Ops` says why.
                return _ExitedProc(
                    *[_NOT_FOUND] * len(commands),
                    not_found=index,
                    not_found_name=missing,
                )
            resolved.append(command)
        cmds: list[Any] = []
        envs: list[dict[str, str] | None] = []  # parallel to cmds, `|` included
        for i, command in enumerate(resolved):
            if i:
                cmds.append("|")
                envs.append(None)
            cmds.append([*command.argv, *map(_redirect, command.redirects)])
            envs.append(dict(command.env) or None)
        if background:
            cmds.append("&")
            envs.append(None)
        SILENT.on = background
        waits = not background and THREADED.get() is None  # the main thread waits here
        if waits:
            THREAD_PROCS.reached = THREAD_PROCS.from_now()
        # only the main thread may set a handler, and only there is one set
        main = threading.current_thread() is threading.main_thread()
        sigint = signal.getsignal(signal.SIGINT) if main else None
        pipeline = None
        try:
            with stages(background or len(commands) > 1):
                pipeline = run_subproc(cmds, captured="hiddenobject", envs=envs)
        except XonshError as error:  # a redirect target that cannot be opened
            _drop_tracebacks(error)
            raise RedirectError(str(error).removeprefix("xonsh: ")) from error
        except SystemExit as exit_:  # `exit`: reported through take_exit
            return _ExitedProc(report_exit(exit_))
        else:
            if background:
                close_started_redirects(pipeline)
            if background and _is_thread_job(pipeline):
                shown = (c.shown or shlex.join(c.argv) for c in resolved)
                add_thread_job(pipeline, line or " | ".join(shown))
        finally:
            SILENT.on = False
            if waits:  # not a stage's or a job's thread, whose pipelines run meanwhile
                THREAD_PROCS.reached = None
            if sigint is not None:
                restore_sigint(sigint, pipeline)
        at_prompt = XSH.env.get("XONSH_INTERACTIVE") and not background
        if at_prompt and ctrl_c_left_the_line_open(pipeline):
            print(file=sys.stderr)
        number = job_number(pipeline)  # in the foreground: listed once stopped (^Z)
        if number is not None and line:
            name_job(number, line)
        proc = XonshProc(pipeline, len(commands), number if background else None)
        if background and _output_is_unread(pipeline):
            proc.drain_in_background()
        return proc

    @property
    def env(self) -> MutableMapping[str, object]:
        return XSH.env  # type: ignore[no-any-return]

    def set_global_env(self, name: str, value: object) -> None:
        with variables.unlayered():
            XSH.env[name] = value

    @property
    def global_env(self) -> Mapping[str, object]:
        return XSH.env._d._global  # type: ignore[no-any-return]

    def delete_global_env(self, name: str) -> None:
        with variables.unlayered():
            if name in self.global_env:
                del XSH.env[name]

    def bind_variables(self, session: variables.Variables) -> None:
        self._variables = session
        bind(XSH.env, session)

    @property
    def bound_variables(self) -> variables.Variables | None:
        return self._variables

    def bind_last_result(self, last_result: LastResult) -> None:
        self._last_result = last_result

    @property
    def bound_last_result(self) -> LastResult | None:
        return self._last_result

    def override_env(
        self, values: Mapping[str, object]
    ) -> AbstractContextManager[object]:
        return XSH.env.swap(dict(values))  # type: ignore[no-any-return]

    def check_env(self, name: str, value: object) -> None:
        check_text(XSH.env, name, value)

    def env_typed(self, name: str, value: object) -> object:
        self.check_env(name, value)
        return as_typed(XSH.env, name, value)

    def env_str(self, name: str) -> str | None:
        value = detyped_value(XSH.env, name)
        return None if value is None else str(value)

    def env_text(self, name: str, value: object) -> str | None:
        text = text_of(XSH.env, name, value)
        return None if text is None else str(text)

    def env_value(self, name: str) -> object:
        if not (name in XSH.env._d or self.env_overridden(name)):
            raise KeyError(name)
        return XSH.env[name]

    def env_overridden(self, name: str) -> bool:
        env = XSH.env
        return name in env._d._local or any(name in o for o in env._overlay_stack)

    def env_strings(self) -> dict[str, str]:
        return {str(k): str(v) for k, v in XSH.env.detype().items()}

    def expand_path(self, text: str) -> str:
        return expand_path(text)  # type: ignore[no-any-return]

    @property
    def dirstack(self) -> list[str]:
        return dirstack()

    def chdir(self, path: str) -> None:
        if not subshell.own_cwd():
            raise OSError(NO_OWN_CWD)
        previous = os.getcwd()
        os.chdir(path)
        XSH.env["OLDPWD"] = previous
        XSH.env["PWD"] = os.getcwd()

    def in_job(self) -> bool:
        return THREAD_PROCS.in_job()

    def sync_pwd(self) -> None:
        sync_pwd()

    def job_mark(self, number: int) -> str:
        return job_mark(number)

    def jobs(self) -> list[JobRow]:
        return job_rows()

    def resume(self, number: int, foreground: bool) -> int:
        return resume_job(number, foreground)

    def disown(self, number: int) -> int | None:
        return disown_job(number)

    def hangup_jobs(self) -> None:
        xonsh_jobs.hup_all_jobs()

    def fire_event(self, name: str, **kwargs: object) -> None:
        getattr(XSH.builtins.events, name).fire(**kwargs)

    def stopped_jobs(self) -> int:
        jobs = xonsh_jobs.get_jobs().values()
        return sum(job_state(job) == "Stopped" for job in jobs)

    def take_exit(self) -> int | None:
        if threading.current_thread() is not threading.main_thread():
            if (status := take_thread_exit()) is not None:
                return status
            if THREADED.get() is not None:  # the process's `exit` is not a stage's
                return None
        status = XSH.exit
        XSH.exit = None
        return None if status is None else int(status)

    def setup_interactive(self) -> None:
        from xonsh.main import _setup_controlling_terminal
        from xonsh.procs.jobs import ignore_sigtstp

        _setup_controlling_terminal()
        install_terminal_fd()
        ignore_sigtstp()
        XSH.env["XONSH_INTERACTIVE"] = True

    def runtime_builtins(self) -> frozenset[str]:
        return self._builtins

    def command_names(self) -> Mapping[str, Literal["alias", "executable"]]:
        # `update_cache` records the new `$PATH` before it builds the new dict: a
        # second caller meanwhile would get the old one, possibly empty.
        with _COMMANDS_LOCK:
            names: dict[str, Literal["alias", "executable"]] = dict.fromkeys(
                XSH.commands_cache.all_commands, "executable"
            )
        names.update(dict.fromkeys(XSH.aliases, "alias"))
        return names

    def program_names(self) -> Iterable[str]:
        with _COMMANDS_LOCK:  # as in `command_names`
            commands = XSH.commands_cache.all_commands
        # an entry is `(path, flag)`; `flag is True`: an alias with no program
        return [name for name, (_, flag) in commands.items() if flag is not True]

    def env_doc(self, name: str) -> str | None:
        return XSH.env.get_docs(name).doc or None
