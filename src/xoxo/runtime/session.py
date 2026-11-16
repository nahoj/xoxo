"""Per-process state (ARCHITECTURE.md §10.4)."""

from typing import Any

from xoxo.runtime.backend import Backend
from xoxo.runtime.ops import Ops
from xoxo.runtime.streams import TempDir
from xoxo.runtime.types import Result


class Session:
    """The backend, the execution namespace, `$?`, the temp directory and the ``Ops``
    of generated code."""

    def __init__(self, backend: Backend, namespace: dict[str, Any]) -> None:
        self.backend = backend
        self.namespace = namespace
        self.last_result = Result(0)
        self.temp = TempDir()
        self.ops = Ops(self)

    def close(self) -> None:
        """Remove what the session left on disk."""
        self.temp.cleanup()
