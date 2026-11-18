"""The only module that imports xonsh (ARCHITECTURE.md §10.6).

xonsh is used as a library: its subprocess pipeline, environment, aliases, builtins
and job table. xoxo never uses its parser, its capture modes or its shell.
"""

import os
import signal
import threading
from collections.abc import Mapping, MutableMapping, Sequence
from typing import Any, Literal

from xonsh.built_ins import XSH
from xonsh.dirstack import DIRSTACK
from xonsh.execer import Execer
from xonsh.procs import jobs as xonsh_jobs
from xonsh.procs.executables import is_explicit_path, locate_executable
from xonsh.procs.specs import run_subproc
from xonsh.tools import XonshError

from xoxo.runtime.backend import Proc
from xoxo.runtime.types import Command, Redirect, RedirectError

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
# Status of a stopped (^Z) command, as in bash.
_STOPPED = 128 + signal.SIGTSTP


# xonsh prints a `repr` of the job dict for every background start (`add_job`) when it
# is interactive. It cannot be made non-interactive for the start: that also skips the
# process group and terminal handling that `jobs`, `fg` and ^C rely on. So xonsh's
# `print_one_job` is wrapped once and silent while `start` runs a background pipeline.
_SILENT = threading.local()


def _install_silent_job_print() -> None:
    original = xonsh_jobs.print_one_job
    if getattr(original, "xoxo_wrapped", False):
        return

    def print_one_job(*args: Any, **kwargs: Any) -> None:
        if not getattr(_SILENT, "on", False):
            original(*args, **kwargs)

    print_one_job.xoxo_wrapped = True  # type: ignore[attr-defined]
    xonsh_jobs.print_one_job = print_one_job


def _status(code: int | None) -> int:
    """xonsh gives -n for a command killed by signal n; shells report 128+n."""
    if code is None:
        return _STOPPED
    return 128 - code if code < 0 else code


class XonshProc:
    """A started xonsh pipeline."""

    def __init__(
        self, pipeline: Any, command_count: int, job_number: int | None = None
    ) -> None:
        self._pipeline = pipeline
        self._command_count = command_count
        self.job_number = job_number
        self.not_found: int | None = None
        # Callable aliases run as threads inside xonsh and have no pid.
        self.pids = tuple(int(p.pid) for p in pipeline.procs if p and p.pid)

    def wait(self) -> tuple[int, ...]:
        self._pipeline.end()
        if self._pipeline.proc is None:
            # xonsh started nothing (a command was not found): it aborts the whole
            # pipeline, so every command reports the same status.
            return (_NOT_FOUND,) * self._command_count
        return tuple(_status(code) for code in self._pipeline.pipestatus)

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

    def __init__(self, *statuses: int, not_found: int | None = None) -> None:
        self._statuses = statuses
        self.not_found = not_found

    def wait(self) -> tuple[int, ...]:
        return self._statuses


def _not_found(argv: Sequence[str]) -> bool:
    """Whether xonsh would find nothing to run for ``name`` (decision 70), by its own
    rules: an alias; else `locate_executable`, which looks at the file itself for a
    name with a `/` and in `$PATH` otherwise. A path that exists but cannot be run (a
    directory, no exec bit) is left to xonsh, whose "permission denied" says so."""
    name = argv[0]
    if not name or name in XSH.aliases:
        return False
    if locate_executable(name) is not None:
        return False
    if is_explicit_path(name):
        return not os.path.exists(name)
    return not (XSH.env.get("AUTO_CD") and len(argv) == 1 and os.path.isdir(name))


def _job_number(pipeline: Any) -> int | None:
    """The number xonsh gave the job of ``pipeline`` (None: it has no process)."""
    for number, job in xonsh_jobs.get_jobs().items():
        if job["pipeline"] is pipeline:
            return int(number)
    return None


def _redirect(redirect: Redirect) -> tuple[str, ...]:
    if redirect.mode == "dup":
        assert isinstance(redirect.target, int)
        return (_DUPS[(redirect.fd, redirect.target)],)
    return (_REDIRECTS[(redirect.fd, redirect.mode)], str(redirect.target))


class XonshBackend:
    """``Backend`` implemented with xonsh. Load it once per process."""

    def __init__(self, namespace: dict[str, Any]) -> None:
        XSH.load(ctx=namespace, execer=Execer(filename="<xonsh>"))
        # These two change what a "hiddenobject" pipeline does.
        XSH.env["XONSH_SUBPROC_CMD_RAISE_ERROR"] = False
        XSH.env["XONSH_CAPTURE_ALWAYS"] = False
        # Not interactive until `setup_interactive`: xonsh prints a notice for every
        # background job it starts when it thinks it is.
        XSH.env["XONSH_INTERACTIVE"] = False
        # xonsh's decorator aliases (`@thread`, `@json`, …) are not part of xoxo
        # (decisions 58, 64): not run, not offered as command names.
        for name in [n for n in XSH.aliases if str(n).startswith("@")]:
            del XSH.aliases[name]
        # xonsh's `history` only says that its backend is not ready (decision 72):
        # xoxo has none, and the not-found line points to prompt_toolkit's.
        XSH.aliases.pop("history", None)
        # `source` stays xonsh's until xoxo has its own (decision 56): `source-xonsh`
        # is the name that keeps meaning "a xonsh file".
        XSH.aliases["source-xonsh"] = XSH.aliases["source"]
        _install_silent_job_print()
        # xonsh's suggestions go with its message, which is replaced (decision 70).
        XSH.env["SUGGEST_COMMANDS"] = False
        # Setting it by hand also stops xonsh's "For full traceback set …" line.
        XSH.env["XONSH_SHOW_TRACEBACK"] = False

    def start(self, commands: Sequence[Command], *, background: bool) -> Proc:
        for index, command in enumerate(commands):
            if _not_found(command.argv):
                # xonsh aborts the whole pipeline; so does this. `Ops` says why.
                return _ExitedProc(*[_NOT_FOUND] * len(commands), not_found=index)
        cmds: list[Any] = []
        envs: list[dict[str, str] | None] = []  # parallel to cmds, `|` included
        for i, command in enumerate(commands):
            if i:
                cmds.append("|")
                envs.append(None)
            cmds.append([*command.argv, *map(_redirect, command.redirects)])
            envs.append(dict(command.env) or None)
        if background:
            cmds.append("&")
            envs.append(None)
        _SILENT.on = background
        try:
            pipeline = run_subproc(cmds, captured="hiddenobject", envs=envs)
        except XonshError as error:  # a redirect target that cannot be opened
            raise RedirectError(str(error).removeprefix("xonsh: ")) from error
        except SystemExit as exit_:  # `exit`: reported through take_exit
            code = exit_.code
            return _ExitedProc(code if isinstance(code, int) else int(bool(code)))
        finally:
            _SILENT.on = False
        number = _job_number(pipeline) if background else None
        return XonshProc(pipeline, len(commands), number)

    @property
    def env(self) -> MutableMapping[str, object]:
        return XSH.env  # type: ignore[no-any-return]

    def env_str(self, name: str) -> str | None:
        value = XSH.env.get_detyped(name)
        return None if value is None else str(value)

    @property
    def dirstack(self) -> list[str]:
        return DIRSTACK  # type: ignore[no-any-return]

    def chdir(self, path: str) -> None:
        previous = os.getcwd()
        os.chdir(path)
        XSH.env["OLDPWD"] = previous
        XSH.env["PWD"] = os.getcwd()

    def job_mark(self, number: int) -> str:
        # xonsh's `format_job_string("posix")` rule over its task queue. A job that
        # ended may already be gone from the queue (xonsh clears the dead ones when it
        # starts the next job): it then counts as the most recent one, which is what a
        # lone `p &` is.
        jobs = xonsh_jobs.get_jobs()
        order = [
            t
            for t in xonsh_jobs.get_tasks()
            if t == number or ((job := jobs.get(t)) and job["obj"].poll() is None)
        ]
        if number not in order:
            order.insert(0, number)
        if order[0] == number:
            return "+"
        return "-" if order[1] == number else " "

    def hangup_jobs(self) -> None:
        xonsh_jobs.hup_all_jobs()

    def stopped_jobs(self) -> int:
        # xonsh says "stopped" once its job loop saw the stop, "suspended" before that
        stopped = ("stopped", "suspended")
        return sum(
            1 for job in xonsh_jobs.get_jobs().values() if job["status"] in stopped
        )

    def take_exit(self) -> int | None:
        status = XSH.exit
        XSH.exit = None
        return None if status is None else int(status)

    def setup_interactive(self) -> None:
        from xonsh.main import _setup_controlling_terminal
        from xonsh.procs.jobs import ignore_sigtstp

        _setup_controlling_terminal()
        ignore_sigtstp()
        XSH.env["XONSH_INTERACTIVE"] = True

    def command_names(self) -> Mapping[str, Literal["alias", "executable"]]:
        # `update_cache` records the new `$PATH` before it builds the new dict: a
        # second caller meanwhile would get the old one, possibly empty (A§10.6).
        with _COMMANDS_LOCK:
            names: dict[str, Literal["alias", "executable"]] = dict.fromkeys(
                XSH.commands_cache.all_commands, "executable"
            )
        names.update(dict.fromkeys(XSH.aliases, "alias"))
        return names

    def env_doc(self, name: str) -> str | None:
        return XSH.env.get_docs(name).doc or None
