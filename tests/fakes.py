"""Test doubles."""

import os
import re
from collections.abc import (
    Callable,
    Iterable,
    Iterator,
    Mapping,
    MutableMapping,
    Sequence,
)
from contextlib import AbstractContextManager, contextmanager, nullcontext
from pathlib import Path
from typing import TYPE_CHECKING, Literal, TextIO

from xoxo.runtime.aliases import FunctionAlias, TextAlias, builtin_alias
from xoxo.runtime.definitions import Definition
from xoxo.runtime.jobs import JobRow
from xoxo.runtime.last_result import LastResult
from xoxo.runtime.types import Command, Redirect
from xoxo.runtime.variables import COUNT, Variables

if TYPE_CHECKING:
    from xoxo.runtime.session import Session


def namespace_for(session: "Session", **names: object) -> dict[str, object]:
    """A namespace for compiled code that is not ``session``'s own."""
    return {"__xoxo__": session.ops, COUNT: 0, **names}


class FakeProc:
    def __init__(
        self, statuses: tuple[int, ...], job_number: int | None = None
    ) -> None:
        self.pids = tuple(range(1000, 1000 + len(statuses)))
        self.job_number = job_number
        self.finished = True  # tests set False for a job that is still running
        self.not_found: int | None = None
        self.not_found_name: str | None = None
        self.stopped = False
        self.lazy = False
        self._statuses = statuses

    def wait(self) -> tuple[int, ...]:
        return self._statuses

    @property
    def done(self) -> bool:
        return self.finished


class FakeBackend:
    """Records the commands it starts and returns scripted statuses.

    ``statuses`` is a queue of per-command status tuples, one per started pipeline;
    when it is empty every command succeeds. ``stdout`` and ``stderr`` are queues of
    what each pipeline writes: stdout to the `>` or `>>` target of its last command (to
    the current fd 1 when it has none: the swapped one inside `$(…)`), stderr once to each `2>` or `2>>` target
    (to the current fd 2 when there is none). ``stdin_seen`` records what the first
    command's `<` file held when the pipeline started.
    """

    def __init__(
        self,
        statuses: Sequence[tuple[int, ...]] = (),
        *,
        stdout: Sequence[bytes] = (),
        stderr: Sequence[bytes] = (),
    ) -> None:
        self.statuses = list(statuses)
        self.bound_variables: Variables | None = None
        self.bound_last_result: LastResult | None = None
        self.stdout = list(stdout)
        self.stderr = list(stderr)
        self.stdin_seen: list[bytes | None] = []
        self.started: list[tuple[Command, ...]] = []
        self.background: list[bool] = []
        self.events: list[str] = []
        self.fired: list[tuple[str, dict[str, object]]] = []
        self.env: MutableMapping[str, object] = {}
        self.sync_pwd_calls = 0
        self.env_docs: dict[str, str] = {}
        self.commands: dict[str, Literal["alias", "executable"]] = {}
        self.aliased_programs: set[str] = set()
        """Names that are an alias in ``commands`` and a program too."""
        self.dirstack: list[str] = []
        self.exit_status: int | None = None
        self.interactive = False
        self.procs: list[FakeProc] = []
        self.marks: dict[int, str] = {}
        self.stopped = 0
        self.job_rows: list[JobRow] = []
        """What `jobs()` answers: the current job first."""
        self.resumed: list[tuple[int, bool]] = []
        self.resume_status = 0
        self.disowned: list[int] = []
        self.disown_group: int | None = 4321
        """What `disown` answers for a job that is not threads."""
        self.missing: set[str] = set()
        """Command names that are "not found": nothing starts, every status is 127."""
        self.defined: dict[str, list[Definition]] = {}
        """What `definitions(name)` answers."""
        self.aliases: dict[str, TextAlias | FunctionAlias] = {}
        """What `alias(name)` answers: the tests' own alias table."""
        self.alias_hooks: (
            tuple[
                Callable[[str, str], TextAlias],
                Callable[[BaseException, TextIO], None],
            ]
            | None
        ) = None
        self._jobs = 0
        self.source_runners: dict[str, Callable[[Sequence[str]], int]] = {}
        self.color_printer: Callable[..., None] | None = None
        self.builtins: dict[
            str, Callable[[Sequence[str]], tuple[str | None, str | None, int]]
        ] = {}
        self.traces: list[tuple[str, bool]] = []

    def set_color_printer(self, render: Callable[..., None]) -> None:
        self.color_printer = render

    def define_source(
        self,
        name: str,
        run: Callable[[Sequence[str]], int],
        *,
        threadable: bool = False,
    ) -> None:
        self.source_runners[name] = run

    def define_builtin(
        self,
        name: str,
        run: Callable[[Sequence[str]], tuple[str | None, str | None, int]],
    ) -> None:
        self.builtins[name] = run

    def define_trace(self, toggle: Callable[[bool], bool]) -> None:
        self.trace_toggle = toggle

    def trace(self, filename: str, on: bool) -> None:
        self.traces.append((filename, on))

    def alias(self, name: str) -> TextAlias | FunctionAlias | None:
        if name in self.builtins and name not in self.aliases:
            return builtin_alias(name, self.builtins[name])
        if name in self.source_runners and name not in self.aliases:
            run = self.source_runners[name]
            return FunctionAlias(name, lambda args, _: run(args))
        return self.aliases.get(name)

    def definitions(self, name: str) -> list[Definition]:
        return list(self.defined.get(name, []))

    def alias_entries(self) -> dict[str, TextAlias | str]:
        found: dict[str, TextAlias | str] = {}
        for name, alias in self.aliases.items():
            found[name] = alias if isinstance(alias, TextAlias) else "a Python function"
        return found

    def forked_aliases(self) -> Callable[[], AbstractContextManager[None]]:
        return nullcontext

    def set_alias(self, name: str, text: str) -> None:
        assert self.alias_hooks is not None
        self.aliases[name] = self.alias_hooks[0](name, text)

    def remove_alias(self, name: str) -> Literal["removed", "missing", "builtin"]:
        if name in self.builtins:
            return "builtin"
        if name not in self.aliases:
            return "missing"
        del self.aliases[name]
        return "removed"

    def set_alias_hooks(
        self,
        compile: Callable[[str, str], TextAlias],
        report: Callable[[BaseException, TextIO], None],
    ) -> None:
        self.alias_hooks = (compile, report)

    def job_mark(self, number: int) -> str:
        return self.marks.get(number, "+")

    def jobs(self) -> list[JobRow]:
        return list(self.job_rows)

    def resume(self, number: int, foreground: bool) -> int:
        self.resumed.append((number, foreground))
        return self.resume_status

    def disown(self, number: int) -> int | None:
        self.disowned.append(number)
        (row,) = (r for r in self.job_rows if r.number == number)
        self.job_rows.remove(row)
        return None if row.thread else self.disown_group

    def stopped_jobs(self) -> int:
        return self.stopped

    def hangup_jobs(self) -> None:
        self.events.append("hangup")

    def fire_event(self, name: str, **kwargs: object) -> None:
        self.fired.append((name, kwargs))

    def start(
        self, commands: Sequence[Command], *, background: bool, line: str = ""
    ) -> FakeProc:
        self.events.append("start")
        if len(commands) == 1 and commands[0].argv[0] in self.source_runners:
            run = self.source_runners[commands[0].argv[0]]
            return FakeProc((run(commands[0].argv[1:]),))
        self.started.append(tuple(commands))
        self.background.append(background)
        for index, command in enumerate(commands):
            if command.argv[0] in self.missing:
                proc = FakeProc((127,) * len(commands))
                proc.not_found = index
                self.procs.append(proc)
                return proc
        scripted = self.statuses.pop(0) if self.statuses else (0,) * len(commands)
        self._write_outputs(commands)
        number = None
        if background:
            self._jobs += 1
            number = self._jobs
        proc = FakeProc(scripted, number)
        self.procs.append(proc)
        return proc

    def _write_outputs(self, commands: Sequence[Command]) -> None:
        stdin = [r for r in commands[0].redirects if (r.fd, r.mode) == (0, "r")]
        self.stdin_seen.append(
            Path(str(stdin[-1].target)).read_bytes() if stdin else None
        )
        out = self.stdout.pop(0) if self.stdout else b""
        err = self.stderr.pop(0) if self.stderr else b""
        to_files = [
            r for r in commands[-1].redirects if r.fd == 1 and r.mode in ("w", "a")
        ]
        for redirect in to_files:
            _write(redirect, out)
        if out and not to_files:
            os.write(1, out)  # the current stdout: the swapped one inside `$(…)`
        written: set[str | int] = set()
        for command in commands:
            for redirect in command.redirects:
                writes_stderr = redirect.fd == 2 and redirect.mode in ("w", "a")
                if writes_stderr and redirect.target not in written:
                    _write(redirect, err)
                    written.add(redirect.target)
        if err and not written:
            os.write(2, err)  # the current stderr: the swapped one inside `![… |-e]`

    def set_global_env(self, name: str, value: object) -> None:
        self.env[name] = value

    @property
    def global_env(self) -> Mapping[str, object]:
        return self.env

    def delete_global_env(self, name: str) -> None:
        self.env.pop(name, None)

    def bind_variables(self, variables: Variables) -> None:
        """Its `env` is a plain dict: the session's globals are not seen in it."""
        self.bound_variables = variables

    def bind_last_result(self, last_result: LastResult) -> None:
        self.bound_last_result = last_result

    @contextmanager
    def override_env(self, values: Mapping[str, object]) -> Iterator[None]:
        missing = object()
        saved = {name: self.env.get(name, missing) for name in values}
        self.env.update(values)
        try:
            yield
        finally:
            for name, value in saved.items():
                if value is missing:
                    self.env.pop(name, None)
                else:
                    self.env[name] = value

    def check_env(self, name: str, value: object) -> None:
        pass

    def env_typed(self, name: str, value: object) -> object:
        return value

    def env_str(self, name: str) -> str | None:
        value = self.env.get(name)
        return None if value is None else str(value)

    def env_text(self, name: str, value: object) -> str | None:
        return None if value is None else str(value)

    def env_value(self, name: str) -> object:
        return self.env[name]

    def env_overridden(self, name: str) -> bool:
        return False

    def env_strings(self) -> dict[str, str]:
        return {name: str(value) for name, value in self.env.items()}

    def expand_path(self, text: str) -> str:
        """Enough for the rows: `$NAME` of its env (an unset one stays) and a leading
        `~`."""
        text = re.sub(
            r"\$([A-Za-z_]\w*)",
            lambda m: str(self.env[m[1]]) if m[1] in self.env else m[0],
            text,
        )
        return os.path.expanduser(text) if text.startswith("~") else text

    def chdir(self, path: str) -> None:
        """Like the real backend: the process changes directory."""
        previous = os.getcwd()
        os.chdir(path)
        self.env["OLDPWD"] = previous
        self.env["PWD"] = os.getcwd()

    def in_job(self) -> bool:
        return False

    def sync_pwd(self) -> None:
        """`xonsh_builtins.sync_pwd`'s rule; ``sync_pwd_calls`` counts the calls."""
        self.sync_pwd_calls += 1
        pwd = str(self.env.get("PWD", ""))
        try:
            cwd = os.getcwd()
        except OSError:
            return
        try:
            if os.path.isabs(pwd) and os.path.samefile(pwd, cwd):
                return
        except OSError:
            pass
        self.env["PWD"] = cwd

    def take_exit(self) -> int | None:
        status, self.exit_status = self.exit_status, None
        return status

    def setup_interactive(self) -> None:
        self.interactive = True

    def command_names(self) -> Mapping[str, Literal["alias", "executable"]]:
        return self.commands

    def program_names(self) -> Iterable[str]:
        both = (n for n, k in self.commands.items() if k == "executable")
        return [*both, *self.aliased_programs]

    def runtime_builtins(self) -> frozenset[str]:
        return frozenset()

    def env_doc(self, name: str) -> str | None:
        return self.env_docs.get(name)


def _write(redirect: Redirect, data: bytes) -> None:
    with Path(str(redirect.target)).open("ab" if redirect.mode == "a" else "wb") as f:
        f.write(data)


class FakeSources:
    """Dict-backed ``Sources``: what completion reads, with nothing real behind it."""

    def __init__(
        self,
        *,
        commands: Mapping[str, str] | None = None,
        env: Mapping[str, str] | None = None,
        env_docs: Mapping[str, str] | None = None,
        env_sequences: Iterable[str] = (),
        namespace: Mapping[str, object] | None = None,
        cwd: str = "/",
        runtime_builtins: Iterable[str] = (),
        aliases: Mapping[str, str] | None = None,
        aliased_programs: Iterable[str] = (),
    ) -> None:
        self._aliased_programs = frozenset(aliased_programs)
        self._aliases = dict(aliases or {})
        self._runtime_builtins = frozenset(runtime_builtins)
        self._commands = dict(commands or {})
        self.env = dict(env or {})
        self.env_docs = dict(env_docs or {})
        self.env_sequences = frozenset(env_sequences)
        self._namespace = dict(namespace or {})
        self._cwd = cwd

    def commands(self) -> Mapping[str, str]:
        return self._commands

    def programs(self) -> Iterable[str]:
        plain = (n for n, k in self._commands.items() if k == "executable")
        return [*plain, *self._aliased_programs]

    def env_names(self) -> Iterable[str]:
        return list(self.env)

    def env_str(self, name: str) -> str | None:
        return self.env.get(name)

    def env_doc(self, name: str) -> str | None:
        return self.env_docs.get(name)

    def env_is_sequence(self, name: str) -> bool:
        return name in self.env_sequences

    def namespace(self) -> Mapping[str, object]:
        return self._namespace

    def runtime_builtins(self) -> frozenset[str]:
        return self._runtime_builtins

    def cwd(self) -> str:
        return self._cwd

    def child_env(self) -> Mapping[str, str]:
        return dict(self.env)

    def alias_text(self, name: str) -> str | None:
        return self._aliases.get(name)
