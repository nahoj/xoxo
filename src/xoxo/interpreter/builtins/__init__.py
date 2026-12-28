"""The builtins xoxo writes (decision 115): `alias`, `unalias`, `command`, `help`,
`jobs`, `fg`, `bg`, `disown`, `set`, `shopt`, `source`, `source-xoxo`, and `trace on`
and `trace off` without a file.

They reach the runtime through the ``Backend`` and the compiler, ``config`` or the
session; ``interpreter.startup`` alone imports the package, through
``define_builtins``. Not here: Xonsh's builtins that xoxo keeps or wraps (`cd`, `pushd`,
…), in ``runtime.xonsh_builtins``, and `AliasHooks` (compiling a string alias), in
``interpreter.aliases``.
"""

from functools import partial

from xoxo.config import config
from xoxo.interpreter.builtins.alias import alias_builtin, unalias_builtin
from xoxo.interpreter.builtins.command import command_builtin_run
from xoxo.interpreter.builtins.help import help_builtin
from xoxo.interpreter.builtins.jobs import (
    bg_builtin,
    disown_builtin,
    fg_builtin,
    jobs_builtin,
)
from xoxo.interpreter.builtins.options import Set, Shopt, trace_calling_code
from xoxo.interpreter.builtins.source import source_file, source_xoxo
from xoxo.runtime import Session
from xoxo.runtime.backend import Backend
from xoxo.runtime.jobs import BackgroundJobs

__all__ = ["define_backend_builtins", "define_builtins"]


def define_builtins(session: Session, backend: Backend) -> None:
    """Register the builtins of the package on ``backend``."""
    backend.define_source("source", partial(source_file, session))
    backend.define_source("source-xoxo", partial(source_xoxo, session))
    backend.define_source("help", partial(help_builtin, session), threadable=True)
    shopt = Shopt(config)
    backend.define_builtin("shopt", shopt)
    trace = partial(trace_calling_code, backend)
    backend.define_builtin("set", Set(shopt, trace))
    backend.define_trace(trace)
    backend.define_builtin("alias", partial(alias_builtin, backend))
    backend.define_builtin("unalias", partial(unalias_builtin, backend))
    define_backend_builtins(backend, session.background)


def define_backend_builtins(backend: Backend, background: BackgroundJobs) -> None:
    """Register the builtins that need the ``Backend`` and the announced jobs:
    `command`, `jobs`, `fg`, `bg`, `disown`."""
    backend.define_builtin("command", partial(command_builtin_run, backend))
    backend.define_source("fg", partial(fg_builtin, backend, background))
    backend.define_builtin("jobs", partial(jobs_builtin, backend))
    backend.define_builtin("bg", partial(bg_builtin, backend))
    backend.define_builtin("disown", partial(disown_builtin, backend, background))
