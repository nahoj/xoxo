"""Building a session: the only place that picks a backend."""

import atexit
import builtins
import os
import signal
import sys
from datetime import date
from functools import partial
from importlib.resources import files
from types import FrameType

from xoxo.compiler import abi
from xoxo.config import config, rc_path
from xoxo.interpreter.aliases import AliasHooks, alias_builtin, unalias_builtin
from xoxo.interpreter.colors import print_tokens
from xoxo.interpreter.execute import open_script, run_source, source_file, source_xoxo
from xoxo.interpreter.help import help_builtin
from xoxo.interpreter.set_builtin import Set, trace_calling_code
from xoxo.interpreter.shopt import Shopt
from xoxo.runtime import Session
from xoxo.runtime.at_session import AtSession
from xoxo.runtime.types import Result
from xoxo.runtime.xonsh_backend import XonshBackend


def start_session(*, interactive: bool) -> Session:
    """Create the namespace, the xonsh backend and the session.

    Runs no rc file: the REPL runs ``rc.xo`` itself, through ``run_rc``, once SIGINT is
    caught.
    """
    namespace = {"__name__": "__main__", "__builtins__": builtins}
    backend = XonshBackend(namespace)
    backend.set_color_printer(print_tokens)
    session = Session(backend, namespace)
    session.own_streams = _own_streams()
    hooks = AliasHooks(session)
    backend.set_alias_hooks(hooks.compile, hooks.report)
    session.options = (
        config  # read live: `config.failglob = False` takes effect at once
    )
    backend.define_source("source", partial(source_file, session))
    backend.define_source("source-xoxo", partial(source_xoxo, session))
    backend.define_source("help", partial(help_builtin, session))
    shopt = Shopt(config)
    backend.define_builtin("shopt", shopt)
    backend.define_builtin("set", Set(shopt, partial(trace_calling_code, backend)))
    backend.define_builtin("alias", partial(alias_builtin, backend))
    backend.define_builtin("unalias", partial(unalias_builtin, backend))
    atexit.register(session.close)
    try:
        namespace[abi.OPS] = session.ops
        namespace[abi.SESSION] = AtSession(backend, lambda: session.last_result)
        install_exit_signals(session, hang_up_jobs=interactive)
        if interactive:
            session.interactive = True
            backend.setup_interactive()
    except KeyboardInterrupt:  # `main` dies of SIGINT, which skips the atexit hook
        session.close()
        raise
    return session


def _own_streams() -> tuple[int, int] | None:
    """Copies of descriptors 1 and 2 as they are now, where `$[…]` writes (decision
    163); None when either cannot be copied (a closed descriptor)."""
    copies: list[int] = []
    try:
        for fd in (1, 2):
            copies.append(os.dup(fd))
    except OSError:
        for copy in copies:
            os.close(copy)
        return None
    return copies[0], copies[1]


def run_rc(session: Session) -> None:
    """Run ``rc.xo`` in a session that ``start_session`` made. A ^C closes
    the session (``main`` dies of SIGINT, which skips the atexit hook) and propagates;
    ``exit N`` raises ``SystemExit``."""
    try:
        _run_rc(session)
    except KeyboardInterrupt:
        session.close()
        raise


def _run_rc(session: Session) -> None:
    """Run ``rc.xo`` as a script in the session's namespace.

    A missing file is first created from the default (``xoxo/data/rc.xo``, which is
    ``examples/rc.xo``), its first paragraph replaced by a dated line; if it cannot be,
    it is skipped. An unreadable one or an error in it is reported and the shell starts
    anyway (a broken rc must not lock the user out).
    """
    path = rc_path()
    if not path.exists():
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            example = (files("xoxo") / "data" / "rc.xo").read_text()
            # Its first paragraph is about the example; the rest stays.
            rest = example[example.index("\n#\n") :]
            header = (
                "# xoxo interactive-shell configuration file, copied from the default"
            )
            path.write_text(f"{header} on {date.today().isoformat()}.{rest}")
        except OSError:
            return
        print(f"xoxo: created {path} from the default", file=sys.stderr)
    src = open_script(str(path))
    if src is None:
        return
    run_source(session, src, interactive=False)
    session.last_result = Result(0)  # the user's first `$?` is not the rc's


def install_exit_signals(session: Session, *, hang_up_jobs: bool) -> None:
    """SIGTERM and SIGHUP close the session (its temp dir), restore the default action
    and kill the process with the same signal, so the caller still sees it. They
    replace the handlers xonsh installs (`SystemExit(sig)`, which leaves the directory).
    An interactive shell sends SIGHUP to its jobs first, as bash does.

    The handlers run on the main thread between two bytecodes: they only remove files
    and signal, never print or touch the terminal."""

    def handler(number: int, frame: FrameType | None) -> None:
        if hang_up_jobs and number == signal.SIGHUP:
            session.backend.hangup_jobs()
        session.close()
        signal.signal(number, signal.SIG_DFL)
        os.kill(os.getpid(), number)

    for number in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, handler)
