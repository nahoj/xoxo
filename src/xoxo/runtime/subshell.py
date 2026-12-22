"""A fork-less subshell.

Python cannot fork a shell cheaply, so a subshell is the same process with the state a
command can change taken back afterwards: the directory, the environment, the
directory stack and the umask. The session's globals that are variables are not this
module's: ``variables.Variables.kept`` goes around it. Under a function's exports, the
body runs in a copy of them.
"""

import os
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext

from xoxo.runtime.backend import Backend
from xoxo.runtime.variables import STACK, copied, pushed, snapshot, unlayered

# Like `$?`, it keeps the status of what ran inside, so a subshell does not restore it.
LAST_RETURN_CODE = "LAST_RETURN_CODE"


@contextmanager
def subshell(backend: Backend) -> Iterator[None]:
    """Run the body, then restore the directory, environment, directory stack and
    umask as they were: also when the body raises or calls `exit` (``SystemExit``).

    The environment is restored in place (xonsh holds references to the mapping):
    added variables are deleted, changed ones reset to what they were at the start
    (a mutable container, such as `$PATH`, is copied then).
    """
    cwd = os.getcwd()
    with unlayered():  # the store: what is above it is restored by its owner
        env = {
            name: copied(value)
            for name, value in list(backend.env.items())
            if name != LAST_RETURN_CODE
        }
    dirstack = list(backend.dirstack)
    umask = os.umask(0)
    os.umask(umask)
    # A copy of the exports: what the body writes must not reach the callers' cells.
    layered = pushed(snapshot()) if STACK.get() else nullcontext()
    try:
        with layered:
            yield
    finally:
        os.umask(umask)
        backend.dirstack[:] = dirstack
        backend.chdir(cwd)  # first: it sets `$PWD` and `$OLDPWD`, which the next resets
        with unlayered():
            _restore_env(backend, env)


def _restore_env(backend: Backend, saved: dict[str, object]) -> None:
    current = backend.env
    for name in [n for n in current if n not in saved and n != LAST_RETURN_CODE]:
        del current[name]
    for name, value in saved.items():
        if name not in current or current[name] != value:
            current[name] = value
