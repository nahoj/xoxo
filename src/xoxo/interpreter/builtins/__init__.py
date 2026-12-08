"""The builtins written over the interpreter (decision 115): `alias`, `unalias`, `help`,
`set`, `shopt`, `source`, `source-xoxo`.

What lives here needs the compiler, ``config`` or the session; ``interpreter.startup``
alone imports the package, through ``define_builtins``. Not here: the builtins written
over xonsh's tables (`cd`, `jobs`, `fg`, `bg`, `command`) are
``runtime.xonsh_builtins``, and `AliasHooks` (compiling a string alias) is
``interpreter.aliases``.
"""

from functools import partial

from xoxo.config import config
from xoxo.interpreter.builtins.alias import alias_builtin, unalias_builtin
from xoxo.interpreter.builtins.help import help_builtin
from xoxo.interpreter.builtins.options import Set, Shopt, trace_calling_code
from xoxo.interpreter.builtins.source import source_file, source_xoxo
from xoxo.runtime import Session
from xoxo.runtime.backend import Backend

__all__ = ["define_builtins"]


def define_builtins(session: Session, backend: Backend) -> None:
    """Register the builtins of the package on ``backend``."""
    backend.define_source("source", partial(source_file, session))
    backend.define_source("source-xoxo", partial(source_xoxo, session))
    backend.define_source("help", partial(help_builtin, session))
    shopt = Shopt(config)
    backend.define_builtin("shopt", shopt)
    backend.define_builtin("set", Set(shopt, partial(trace_calling_code, backend)))
    backend.define_builtin("alias", partial(alias_builtin, backend))
    backend.define_builtin("unalias", partial(unalias_builtin, backend))
