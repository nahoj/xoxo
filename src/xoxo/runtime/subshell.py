"""A fork-less subshell (ARCHITECTURE.md §10.3, decision 42).

Python cannot fork a shell cheaply, so a subshell is the same process with the state a
command can change taken back afterwards: the directory, the environment, the
directory stack and the umask.
"""

import copy
import os
from collections.abc import Iterator, MutableMapping, MutableSequence, MutableSet
from contextlib import contextmanager

from xoxo.runtime.backend import Backend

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
    env = {
        name: _copy(value)
        for name, value in list(backend.env.items())
        if name != LAST_RETURN_CODE
    }
    dirstack = list(backend.dirstack)
    umask = os.umask(0)
    os.umask(umask)
    try:
        yield
    finally:
        os.umask(umask)
        backend.dirstack[:] = dirstack
        backend.chdir(cwd)  # first: it sets `$PWD` and `$OLDPWD`, which the next resets
        _restore_env(backend, env)


def _copy(value: object) -> object:
    """What ``value`` is now, for a later change in place (`$PATH.append(…)`) not to
    reach it: a copy of a mutable container, any other value itself (strings, numbers
    and paths cannot change; copying every variable took 9 ms). ``copy.copy`` is not
    enough: xonsh's `EnvPath` shares its list with its copy."""
    if isinstance(value, MutableSequence | MutableMapping | MutableSet):
        try:
            return copy.deepcopy(value)
        except Exception:  # a container that cannot be copied is kept as it is
            return value
    return value


def _restore_env(backend: Backend, saved: dict[str, object]) -> None:
    current = backend.env
    for name in [n for n in current if n not in saved and n != LAST_RETURN_CODE]:
        del current[name]
    for name, value in saved.items():
        if name not in current or current[name] != value:
            current[name] = value
