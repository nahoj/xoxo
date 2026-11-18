"""Building a session (ARCHITECTURE.md §12): the only place that picks a backend."""

import atexit
import builtins

from xoxo.config import rc_path
from xoxo.runtime import Session
from xoxo.runtime.types import Result
from xoxo.runtime.xonsh_backend import XonshBackend
from xoxo.shell.execute import open_script, run_source


def start_session(*, interactive: bool, rc: bool) -> Session:
    """Create the namespace, the xonsh backend and the session.

    ``rc`` says whether to run ``rc.xo``: only an interactive shell does (decision 65).
    ``exit N`` in the rc file raises ``SystemExit`` out of here.
    """
    namespace = {"__name__": "__main__", "__builtins__": builtins}
    backend = XonshBackend(namespace)
    session = Session(backend, namespace)
    atexit.register(session.close)
    namespace["__xoxo__"] = session.ops
    if interactive:
        session.interactive = True
        backend.setup_interactive()
        if rc:
            _run_rc(session)
    return session


def _run_rc(session: Session) -> None:
    """Run ``rc.xo`` as a script in the session's namespace.

    A missing file is skipped; an unreadable one or an error in it is reported and the
    shell starts anyway (a broken rc must not lock the user out).
    """
    path = rc_path()
    if not path.exists():
        return
    src = open_script(str(path))
    if src is None:
        return
    run_source(session, src, interactive=False)
    session.last_result = Result(0)  # the user's first `$?` is not the rc's
