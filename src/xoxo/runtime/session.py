"""Per-process state (ARCHITECTURE.md §10.4)."""

from dataclasses import dataclass
from typing import Any, Protocol

from xoxo.runtime.backend import Backend
from xoxo.runtime.jobs import BackgroundJobs
from xoxo.runtime.ops import Ops
from xoxo.runtime.streams import TempDir
from xoxo.runtime.subshell import LAST_RETURN_CODE
from xoxo.runtime.types import Result


class Options(Protocol):
    """The settings the runtime reads, each time it needs them: ``xoxo.config.config``
    in the shell (``start_session``), ``DefaultOptions`` otherwise."""

    failglob: bool
    globfollow: bool
    dotglob: bool
    nocaseglob: bool


@dataclass
class DefaultOptions:
    """The defaults of ``xoxo.config.Config``, for a session the shell did not start."""

    failglob: bool = True
    globfollow: bool = True
    dotglob: bool = False
    nocaseglob: bool = False


class Session:
    """The backend, the execution namespace, `$?`, the temp directory and the ``Ops``
    of generated code."""

    def __init__(self, backend: Backend, namespace: dict[str, Any]) -> None:
        self.backend = backend
        self.namespace = namespace
        self.temp = TempDir()
        self.last_result = Result(0)
        self.interactive = False  # set by `start_session`: announce `p &`
        self.background = BackgroundJobs()
        self.options: Options = DefaultOptions()
        self.ops = Ops(self)

    @property
    def last_result(self) -> Result:
        """The result of the last pipeline: `$?`."""
        return self._last_result

    @last_result.setter
    def last_result(self, result: Result) -> None:
        """Set `$?`; `$LAST_RETURN_CODE` follows it, as an int."""
        self._last_result = result
        self.backend.env[LAST_RETURN_CODE] = result.returncode

    def close(self) -> None:
        """Remove what the session left on disk."""
        self.temp.cleanup()
