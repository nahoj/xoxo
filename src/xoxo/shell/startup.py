"""Building a session (ARCHITECTURE.md §12): the only place that picks a backend."""

import atexit
import builtins

from xoxo.runtime import Session
from xoxo.runtime.xonsh_backend import XonshBackend


def start_session(*, interactive: bool, rc: bool) -> Session:
    """Create the namespace, the xonsh backend and the session.

    ``rc`` says whether to run ``rc.xo``; there is none until milestone M7.
    """
    namespace = {"__name__": "__main__", "__builtins__": builtins}
    backend = XonshBackend(namespace)
    session = Session(backend, namespace)
    atexit.register(session.close)
    namespace["__xoxo__"] = session.ops
    if interactive:
        backend.setup_interactive()
    return session
