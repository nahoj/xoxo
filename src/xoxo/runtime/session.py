"""Per-process state (ARCHITECTURE.md §10.4)."""

from typing import Any

from xoxo.runtime.backend import Backend
from xoxo.runtime.ops import Ops
from xoxo.runtime.types import Result


class Session:
    """The backend, the execution namespace, `$?` and the ``Ops`` of generated code."""

    def __init__(self, backend: Backend, namespace: dict[str, Any]) -> None:
        self.backend = backend
        self.namespace = namespace
        self.last_result = Result(0)
        self.ops = Ops(self)
