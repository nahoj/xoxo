"""The only module that imports xonsh (ARCHITECTURE.md §10.6).

xonsh is used as a library: its subprocess pipeline, environment, aliases, builtins
and job table. xoxo never uses its parser, its capture modes or its shell.
"""

import builtins
import functools
import os
import shlex
import signal
import threading
from collections.abc import Callable, Mapping, MutableMapping, Sequence
from typing import Any, Literal

from xonsh.built_ins import XSH
from xonsh.dirstack import DIRSTACK
from xonsh.execer import Execer
from xonsh.procs import jobs as xonsh_jobs
from xonsh.procs.executables import is_explicit_path, locate_executable
from xonsh.procs.specs import run_subproc
from xonsh.tools import XonshError, unthreadable

from xoxo.runtime.backend import Proc
from xoxo.runtime.jobs import JobError, job_line, resolve_job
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


# xonsh reaps the last process of a pipeline twice: the main thread's
# `proc_untraced_waitpid` (a raw `os.waitpid`, then `proc.returncode = ...`) and the
# `PrevProcCloser` thread's `proc.poll()`. When the main thread reaps first, the poll
# gets ECHILD and CPython's `Popen` sets `returncode = 0`, so under load a failed last
# command read as success (400 runs of a 3-command pipeline with 12 busy loops: 10
# wrong). Holding the `Popen`'s own lock across the waitpid and the assignment makes it
# one step: a concurrent `poll()` (non-blocking acquire) returns None and tries again.
def _install_locked_waitpid() -> None:
    original = xonsh_jobs.proc_untraced_waitpid
    if getattr(original, "xoxo_wrapped", False):
        return

    @functools.wraps(original)
    def proc_untraced_waitpid(
        proc: Any,
        hang: bool,
        task: Any = None,
        raise_child_process_error: bool = False,
    ) -> Any:
        lock = getattr(proc, "_waitpid_lock", None)
        if lock is None:
            return original(proc, hang, task, raise_child_process_error)
        with lock:
            return original(proc, hang, task, raise_child_process_error)

    proc_untraced_waitpid.xoxo_wrapped = True  # type: ignore[attr-defined]
    xonsh_jobs.proc_untraced_waitpid = proc_untraced_waitpid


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


def _live_jobs() -> list[int]:
    """The numbers of the jobs that have not ended, the current one first."""
    jobs = xonsh_jobs.get_jobs()
    return [t for t in xonsh_jobs.get_tasks() if (job := jobs.get(t)) and _alive(job)]


def _alive(job: Mapping[str, Any]) -> bool:
    obj = job.get("obj")
    return obj is not None and obj.poll() is None


def _job_mark(number: int) -> str:
    """`+` for the current job, `-` for the previous one, else a space: xonsh's
    `format_job_string("posix")` rule over its task queue. A job that ended may
    already be gone from the queue (xonsh clears the dead ones when it starts the next
    job): it then counts as the most recent one, which is what a lone `p &` is."""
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


def _job_command(job: Mapping[str, Any]) -> str:
    """The job's command line as the shell would show it, without the `&`."""
    words: list[str] = []
    for item in job["cmds"]:
        if item == "&":
            continue
        if isinstance(item, list):
            words.extend(
                " ".join(w) if isinstance(w, tuple) else shlex.quote(str(w))
                for w in item
            )
        else:
            words.append(str(item))
    return " ".join(words)


def _job_state(job: Mapping[str, Any]) -> str:
    # xonsh says "stopped" once its job loop saw the stop, "suspended" before that
    if job["status"] in ("stopped", "suspended"):
        return "Stopped"
    return "Running"


def _jobs_alias(args: Sequence[str], stdin: Any = None) -> tuple[str, None, int]:
    """bash's `jobs`: one line per job that has not ended, oldest first."""
    with xonsh_jobs.use_main_jobs():
        table = xonsh_jobs.get_jobs()
        lines = []
        for number in sorted(_live_jobs()):
            job = table[number]
            state = _job_state(job)
            mark = _job_mark(number)
            tail = " &" if job["bg"] and state == "Running" else ""
            lines.append(job_line(number, mark, state, _job_command(job) + tail))
    return "".join(f"{line}\n" for line in lines), None, 0


def _resume(wording: Literal["fg", "bg"], args: Sequence[str]) -> tuple[Any, ...]:
    """Shared by `fg` and `bg`: the job to act on, bash's messages, and the call of
    xonsh's `resume_job` with its own job print silenced."""
    try:
        number = resolve_job(wording, list(args), _live_jobs())
    except JobError as error:
        return None, f"{error}\n", 1
    job = xonsh_jobs.get_jobs()[number]
    command = _job_command(job)
    if wording == "fg":
        print(command, flush=True)
    else:
        mark = _job_mark(number)
        print(f"[{number}]{mark} {command} &", flush=True)
    _SILENT.on = True
    try:
        failure = xonsh_jobs.resume_job([str(number)], wording)
    finally:
        _SILENT.on = False
    if failure is not None:  # xonsh's own refusal: not expected after resolve_job
        return None, failure[1] or None, 1
    if wording == "bg":
        job["bg"] = True
        xonsh_jobs._continue(job)
        return None, None, 0
    statuses = tuple(_status(code) for code in job["pipeline"].pipestatus)
    return None, None, statuses[-1] if statuses else 0


@unthreadable  # type: ignore[untyped-decorator]
def _fg_alias(args: Sequence[str], stdin: Any = None) -> tuple[Any, ...]:
    """bash's `fg`: runs on the main thread, which owns the terminal."""
    return _resume("fg", args)


def _bg_alias(args: Sequence[str], stdin: Any = None) -> tuple[Any, ...]:
    with xonsh_jobs.use_main_jobs():
        return _resume("bg", args)


def _wrap_cd(xonsh_cd: Any) -> Any:
    """xonsh's `cd` with bash's two differences on `cd -` (decision 75): it prints the
    new directory, and before any `cd` (`$OLDPWD` unset, empty or `.`, xonsh's start
    value) it says `cd: OLDPWD not set` with status 1. Everything else, messages and
    statuses, is xonsh's."""

    def cd(args: list[str], stdin: Any = None) -> Any:
        dash = list(args) == ["-"] and not os.path.isdir("-")
        if dash and str(XSH.env.get("OLDPWD", "")) in ("", "."):
            return "", "cd: OLDPWD not set\n", 1
        result = xonsh_cd(args, stdin)
        if dash and result[2] == 0:
            return f"{XSH.env['PWD']}\n", result[1], 0
        return result

    return cd


def _redirect(redirect: Redirect) -> tuple[str, ...]:
    if redirect.mode == "dup":
        assert isinstance(redirect.target, int)
        return (_DUPS[(redirect.fd, redirect.target)],)
    return (_REDIRECTS[(redirect.fd, redirect.mode)], str(redirect.target))


class XonshBackend:
    """``Backend`` implemented with xonsh. Load it once per process."""

    def __init__(self, namespace: dict[str, Any]) -> None:
        before = set(vars(builtins))
        XSH.load(ctx=namespace, execer=Execer(filename="<xonsh>"))
        # What xonsh links into `builtins` for its own shell: usable, not offered by
        # completion. `aliases` is the way to define an alias (decision 73).
        self._builtins = frozenset(set(vars(builtins)) - before - {"aliases"})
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
        # `source` is xoxo's (`define_source`, decision 100): `source-xonsh` is the name
        # that keeps meaning "a xonsh file".
        XSH.aliases["source-xonsh"] = XSH.aliases["source"]
        _install_silent_job_print()
        _install_locked_waitpid()
        # bash's words for the job table (decision 74); fg and bg keep xonsh's
        # threading attributes (`fg` is unthreadable: it takes the terminal).
        XSH.aliases["cd"] = _wrap_cd(XSH.aliases["cd"])
        XSH.aliases["jobs"] = _jobs_alias
        XSH.aliases["fg"] = _fg_alias
        XSH.aliases["bg"] = _bg_alias
        # xonsh's suggestions go with its message, which is replaced (decision 70).
        XSH.env["SUGGEST_COMMANDS"] = False
        # Setting it by hand also stops xonsh's "For full traceback set …" line.
        XSH.env["XONSH_SHOW_TRACEBACK"] = False

    def define_source(self, run: Callable[[Sequence[str]], int]) -> None:
        @unthreadable  # type: ignore[untyped-decorator]
        def source(args: Sequence[str], stdin: Any = None) -> tuple[Any, ...]:
            return None, None, run(list(args))

        XSH.aliases["source"] = source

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

    def env_strings(self) -> dict[str, str]:
        return {str(k): str(v) for k, v in XSH.env.detype().items()}

    @property
    def dirstack(self) -> list[str]:
        return DIRSTACK  # type: ignore[no-any-return]

    def chdir(self, path: str) -> None:
        previous = os.getcwd()
        os.chdir(path)
        XSH.env["OLDPWD"] = previous
        XSH.env["PWD"] = os.getcwd()

    def job_mark(self, number: int) -> str:
        return _job_mark(number)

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

    def runtime_builtins(self) -> frozenset[str]:
        return self._builtins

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
