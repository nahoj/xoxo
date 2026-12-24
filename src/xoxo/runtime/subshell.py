"""A fork-less subshell.

Python cannot fork a shell cheaply, so a subshell is the same process: its variables
are layers above the environment (``variables``), its aliases a copy of the table
(``Backend.forked_aliases``), and it has to take care of the state
that is the process's or Xonsh's, the directory, the directory stack and the umask.

On the calling thread (``subshell``: `( … )`, `$(…)`, `<(…)`) they are taken back
afterwards. In a thread of its own (``Fork``: a pipeline stage or a `&` job that runs
Python code) the directory and the umask are the thread's where the system allows it
(Linux), so that nothing is restored; elsewhere they are the process's, and `cd` is
refused (``own_cwd``). Its directory stack and `$?` are its own copies.
"""

import contextlib
import contextvars
import os
import sys
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from xoxo.runtime import variables
from xoxo.runtime.backend import Backend
from xoxo.syntax.shell_names import is_shell_name

__all__ = [
    "NO_OWN_CWD",
    "NO_OWN_CWD_HINT",
    "OWN_DIRSTACK",
    "Fork",
    "own_cwd",
    "subshell",
]

# Without `os.unshare(CLONE_FS)`, a thread has no directory of its own, so `cd` in a
# stage's is an error. macOS seems to have a per-thread directory (the
# `__pthread_chdir` and `__pthread_fchdir` syscalls, reportedly `pthread_fchdir_np` in
# recent SDKs): unchecked, until a user cares.
NO_OWN_CWD = "a pipeline stage cannot change directory on this system"
NO_OWN_CWD_HINT = "put `( cd DIR; … )` alone, or use `git -C DIR`"

_SHARED_CWD: contextvars.ContextVar[bool] = contextvars.ContextVar(
    "xoxo_shared_cwd", default=False
)

# The directory stack of the running stage's or job's thread; None: the shell's.
# ``Backend.dirstack`` gives the caller's.
OWN_DIRSTACK: contextvars.ContextVar[list[str] | None] = contextvars.ContextVar(
    "xoxo_own_dirstack", default=None
)


def own_cwd() -> bool:
    """Whether `cd` on the calling thread leaves the directory of the rest of the
    shell alone: false in a stage's or a job's thread that shares the process's."""
    return not _SHARED_CWD.get()


def _unshare_cwd() -> bool:
    """Give the calling thread a directory and a umask of its own, which the threads
    and processes that it starts inherit. False where the system cannot, a sandbox
    that refuses `unshare` included."""
    if sys.platform != "linux":
        return False
    try:
        os.unshare(os.CLONE_FS)
    except OSError:
        return False
    return True


def _shell_variables(backend: Backend) -> dict[str, object]:
    """The shell and process variables of the store."""
    return {
        name: value
        for name, value in list(backend.global_env.items())
        if is_shell_name(name)
    }


@contextmanager
def subshell(backend: Backend) -> Iterator[None]:
    """Run the body on its own variables and aliases, then restore the directory,
    directory stack and umask as they were: also when the body raises or calls `exit`
    (``SystemExit``)."""
    cwd = os.getcwd()
    dirstack = list(backend.dirstack)
    umask = os.umask(0)
    os.umask(umask)
    try:
        shell = _shell_variables(backend)
        with (
            variables.pushed_subshell(shell, backend.bound_variables),
            backend.forked_aliases()(),
        ):
            yield
    finally:
        backend.dirstack[:] = dirstack
        # A thread that shares the process's directory cannot `cd`: what it found may
        # be what the shell has left since.
        if own_cwd():
            os.umask(umask)
            os.chdir(cwd)  # not `backend.chdir`: the outer `$PWD` was never touched


class Fork:
    """The subshell of a thread that runs a stage or a `&` job: what it starts from is
    taken here, on the thread that builds the pipeline, as a fork would (the context,
    a copy of the layers, of the aliases and of the directory stack, the directory,
    `$?`)."""

    def __init__(self, backend: Backend) -> None:
        self._backend = backend
        self._context = contextvars.copy_context()
        self._layers = variables.forked(
            _shell_variables(backend), backend.bound_variables
        )
        self._aliases = backend.forked_aliases()
        self._dirstack = list(backend.dirstack)
        last = backend.bound_last_result
        self._enter_result = None if last is None else last.forked()
        self._cwd: str | None = None
        with contextlib.suppress(OSError):  # the directory was removed
            self._cwd = os.getcwd()

    def run[T](self, body: Callable[[], T]) -> T:
        """``body`` in the subshell, on the thread that xonsh runs it on."""
        return self._context.copy().run(self._run, body)

    def _run[T](self, body: Callable[[], T]) -> T:
        # An unthreadable function runs on the main thread: the process is its own.
        if threading.current_thread() is threading.main_thread():
            with subshell(self._backend):
                return body()
        if _unshare_cwd():
            if self._cwd is not None:  # the caller may have moved since: `f & cd /`
                with contextlib.suppress(OSError):
                    os.chdir(self._cwd)
        else:
            _SHARED_CWD.set(True)
        OWN_DIRSTACK.set(self._dirstack)
        with variables.entered(self._layers), self._aliases():
            if self._enter_result is not None:
                self._enter_result()
            return body()
