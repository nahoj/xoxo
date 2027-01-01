"""The seam between xoxo and a process runtime.

Data only: expanded argv lists and redirections to paths go in, exit statuses come
out. No runtime object reaches generated code or users.

``Proc.wait`` returns one status per command, normalized: a signal ``n`` is ``128+n``, a
command that did not start is 127, a stopped (^Z) pipeline is 148. ``Proc.not_found`` is
the index of the command the runtime could not find (nothing started) and
``not_found_name`` the name looked for when it is not that command's first word
(``command NAME``): the backend only says which, and ``Ops`` writes the message, with
its hint, where that command's stderr goes. ``Backend.start`` takes commands joined by
``|`` with redirects ``r``, ``w``, ``a`` and ``dup`` only, and raises ``RedirectError``
when a target cannot be opened or the redirections cannot run. ``command_names`` is
called from the completion and warm-up threads and must be thread-safe.
``define_source`` and ``define_builtin`` make ``NAME ARGS…`` call a runner of the
interpreter on the main thread; the runner says what is wrong and the backend only
gives the status."""

from collections.abc import Callable, Iterable, Mapping, MutableMapping, Sequence
from contextlib import AbstractContextManager
from typing import TYPE_CHECKING, Literal, Protocol, TextIO

from xoxo.runtime.aliases import FunctionAlias, TextAlias
from xoxo.runtime.definitions import Definition
from xoxo.runtime.types import Command
from xoxo.runtime.variables import Variables

if TYPE_CHECKING:  # both import this module
    from xoxo.runtime.jobs import JobRow
    from xoxo.runtime.last_result import LastResult


class Proc(Protocol):
    """A started pipeline."""

    pids: tuple[int, ...]
    job_number: int | None
    """The runtime's number for a background start (`jobs`, `fg %N`); None for a
    foreground one or a pipeline with no process of its own."""

    not_found: int | None
    """The index of the first command the runtime could not find (nothing was
    started, every status is 127), or None. The caller says so."""

    not_found_name: str | None
    """The name that was looked for when it is not that command's first word (`command
    NAME` looks for NAME), else None."""

    stopped: bool
    """Set by ``wait``: ^Z stopped the pipeline, whose commands are still there."""

    lazy: bool
    """A command of it runs only in ``wait``, on the caller's thread."""

    def wait(self) -> tuple[int, ...]:
        """Wait; per-command statuses (signal n is 128+n, not started 127)."""
        ...

    @property
    def done(self) -> bool: ...


class Backend(Protocol):
    """What xoxo needs from a process runtime."""

    def start(
        self, commands: Sequence[Command], *, background: bool, line: str = ""
    ) -> Proc:
        """Start commands joined by `|`; RedirectError if a target cannot be opened,
        ExpansionError if a variable has no text form. ``line`` is how `jobs` lists
        the job this makes, if any."""
        ...

    @property
    def env(self) -> MutableMapping[str, object]:
        """The environment with typed values (`$PATH` is a list)."""
        ...

    def set_global_env(self, name: str, value: object) -> None:
        """Set a variable in the environment's own store, past the layers
        (``runtime.variables``): what must outlive a subshell."""
        ...

    @property
    def global_env(self) -> Mapping[str, object]:
        """The variables of the environment's own store: what is set in it, not the
        defaults of the runtime."""
        ...

    def delete_global_env(self, name: str) -> None:
        """Remove a variable from the store, if it is there."""
        ...

    def bind_variables(self, variables: Variables) -> None:
        """The globals of ``variables``'s session that are environment variables are
        part of the environment (``Variables``)."""
        ...

    @property
    def bound_variables(self) -> Variables | None:
        """What ``bind_variables`` was last given."""
        ...

    def bind_last_result(self, last_result: "LastResult") -> None:
        """The session's `$?`, of which each stage's or job's thread gets its own."""
        ...

    @property
    def bound_last_result(self) -> "LastResult | None":
        """What ``bind_last_result`` was last given."""
        ...

    def override_env(
        self, values: Mapping[str, object]
    ) -> AbstractContextManager[object]:
        """``values`` set for the running thread while the body runs, over everything;
        then what was there before."""
        ...

    def check_env(self, name: str, value: object) -> None:
        """``ExpansionError`` when ``value``, to be written to the variable ``name``,
        has no text form."""
        ...

    def env_typed(self, name: str, value: object) -> object:
        """``value`` as the environment types the variable ``name``: itself for a name
        without a type. ``check_env`` first."""
        ...

    def env_str(self, name: str) -> str | None:
        """The string a child process sees for ``name``, or None when it gets none;
        ``ExpansionError`` when the value has no text."""
        ...

    def env_text(self, name: str, value: object) -> str | None:
        """``env_str`` of the variable ``name`` if it held ``value``."""
        ...

    def env_value(self, name: str) -> object:
        """The value of the variable ``name`` if it is set (a default that the
        runtime registers is not), else ``KeyError``."""
        ...

    def env_overridden(self, name: str) -> bool:
        """Whether the running thread has ``name`` from ``override_env``."""
        ...

    def env_strings(self) -> dict[str, str]:
        """The whole environment as a child process sees it."""
        ...

    def expand_path(self, text: str) -> str:
        """``text`` as xonsh's p-strings expand it: `$NAME` (set ones only, while
        `$EXPAND_ENV_VARS`) and a leading `~` (while
        `$XONSH_SUBPROC_ARG_EXPANDUSER`)."""
        ...

    @property
    def dirstack(self) -> list[str]:
        """The caller's directory stack, mutable (a stage's or job's thread has its own:
        for subshells)."""
        ...

    def chdir(self, path: str) -> None:
        """Change directory, updating `$PWD` and `$OLDPWD`."""
        ...

    def in_job(self) -> bool:
        """Whether this thread is a `&` job's, which the terminal's ^Z does not stop."""
        ...

    def sync_pwd(self) -> None:
        """`$PWD` follows the real directory when it was changed behind the shell's
        back (`os.chdir`); a `$PWD` naming the same directory is kept."""
        ...

    def take_exit(self) -> int | None:
        """The pending `exit` status, cleared by the call."""
        ...

    def setup_interactive(self) -> None:
        """Take terminal ownership and enable job control."""
        ...

    def define_source(
        self,
        name: str,
        run: Callable[[Sequence[str]], int],
        *,
        threadable: bool = False,
    ) -> None:
        """Make `NAME ARGS…` call ``run(ARGS)`` and take its status: xoxo's own
        `source`, `help`, etc. The text of its messages is the runner's. `command NAME`
        runs it. It runs on the main thread, unless it is ``threadable`` and has stages
        or ends in `&`."""
        ...

    def define_builtin(
        self,
        name: str,
        run: Callable[[Sequence[str]], tuple[str | None, str | None, int]],
    ) -> None:
        """Make `NAME ARGS…` a builtin answered by ``run(ARGS)``: its standard output,
        its standard error (None when empty) and its status. `command NAME` runs it."""
        ...

    def define_trace(self, toggle: Callable[[bool], bool]) -> None:
        """Make `trace on` and `trace off` without a file call ``toggle(on)``, which
        says whether there was code to trace; `trace` with anything else stays the
        runtime's."""
        ...

    def trace(self, filename: str, on: bool) -> None:
        """`trace on FILE` or `trace off FILE`: xonsh's tracer prints each line run in
        ``filename``, the current frame's included."""
        ...

    def runtime_builtins(self) -> frozenset[str]:
        """The names the runtime links into `builtins` for its own use: they stay
        usable, completion leaves them out."""
        ...

    def command_names(self) -> Mapping[str, Literal["alias", "executable"]]:
        """Every command name known to the runtime, with its kind."""
        ...

    def program_names(self) -> Iterable[str]:
        """The names of the programs on `$PATH`, aliased or not."""
        ...

    def env_doc(self, name: str) -> str | None:
        """What the runtime documents about a variable, or None."""
        ...

    def job_mark(self, number: int) -> str:
        """`+` for the current job, `-` for the previous one, else a space: the mark of
        `jobs`, as the runtime computes it."""
        ...

    def jobs(self) -> "list[JobRow]":
        """The jobs that have not ended, the current one first (the order `fg` and `bg`
        read their argument in)."""
        ...

    def resume(self, number: int, foreground: bool) -> int:
        """Continue job ``number`` (one of ``jobs``) in the foreground, waiting for it,
        or in the background. Prints nothing of the job's. The status of the job's
        last command after a foreground resume (130 after ^C, 148 if stopped again),
        else 0. A job that is threads runs already: in the foreground it is waited for,
        and 130 (a second ^C) or 148 (^Z) say that it goes on."""
        ...

    def disown(self, number: int) -> int | None:
        """Take job ``number`` (one of ``jobs``) out of the table, leaving it as it
        is. The process group of its processes, None for a job that is threads."""
        ...

    def stopped_jobs(self) -> int:
        """How many jobs are stopped (^Z)."""
        ...

    def fire_event(self, name: str, **kwargs: object) -> None:
        """Fire the runtime's event ``name`` (`on_precommand`, `on_postcommand`,
        `on_ptk_create`) with ``kwargs``. A handler that raises is reported by the
        runtime and does not stop the others."""
        ...

    def hangup_jobs(self) -> None:
        """Send SIGHUP to the runtime's jobs: the shell is hung up, as in bash."""
        ...

    def alias(self, name: str) -> TextAlias | FunctionAlias | None:
        """What ``name`` is as an alias, as data: a string or list alias, a user's
        function alias, one of xoxo's builtins (``define_builtin``, as
        ``builtin_alias``) or sources (``define_source``), or None (no alias, another
        builtin, any other callable). Called on the main thread by ``Ops`` for the
        first word of every command."""
        ...

    def definitions(self, name: str) -> list[Definition]:
        """What ``name`` runs, in `type -a`'s order: the alias table's entry, then the
        files of `$PATH` (each file once)."""
        ...

    def alias_entries(self) -> dict[str, TextAlias | str]:
        """The aliases that are not builtins, for `alias`: a ``TextAlias`` (a list alias
        as a command alias with literal words), or for any other the words that say
        what it is (`a Python function`, `a xonsh alias`)."""
        ...

    def forked_aliases(self) -> Callable[[], AbstractContextManager[None]]:
        """Copy the alias table now, for a subshell; gives the context manager under
        which the running thread reads and writes the copy."""
        ...

    def set_alias(self, name: str, text: str) -> None:
        """`aliases[name] = text`: compiled by the hook (``set_alias_hooks``), which
        raises on a bad text."""
        ...

    def remove_alias(self, name: str) -> Literal["removed", "missing", "builtin"]:
        """Delete the alias ``name`` unless it is a builtin (a name `command` runs as
        itself) or absent."""
        ...

    def set_alias_hooks(
        self,
        compile: Callable[[str, str], TextAlias],
        report: Callable[[BaseException, TextIO], None],
    ) -> None:
        """How a string alias is compiled (``compile(name, text)``, which raises on a
        bad text) and how an exception raised in the runtime's thread is reported. Set
        by the shell before the rc file runs; until then a string alias is refused."""
        ...
