"""A fork-less subshell.

Python cannot fork a shell cheaply, so a subshell is the same process: its variables
are layers above the environment (``variables.pushed_subshell``), and the state that
is the process's or Xonsh's, the directory, the directory stack and the umask, is
taken back afterwards.
"""

import os
from collections.abc import Iterator
from contextlib import contextmanager

from xoxo.runtime.backend import Backend
from xoxo.runtime.variables import pushed_subshell
from xoxo.syntax.shell_names import is_shell_name


@contextmanager
def subshell(backend: Backend) -> Iterator[None]:
    """Run the body on its own variables, then restore the directory, directory stack
    and umask as they were: also when the body raises or calls `exit`
    (``SystemExit``)."""
    cwd = os.getcwd()
    dirstack = list(backend.dirstack)
    umask = os.umask(0)
    os.umask(umask)
    shell = {
        name: value
        for name, value in list(backend.global_env.items())
        if is_shell_name(name)
    }
    try:
        with pushed_subshell(shell):
            yield
    finally:
        os.umask(umask)
        backend.dirstack[:] = dirstack
        os.chdir(cwd)  # not `backend.chdir`: the outer `$PWD` was never touched
