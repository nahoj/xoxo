"""Per-process state."""

import contextlib
import os
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Protocol

from xoxo.runtime.backend import Backend
from xoxo.runtime.job_pipes import OpenJobPipes
from xoxo.runtime.jobs import BackgroundJobs
from xoxo.runtime.last_result import LastResult
from xoxo.runtime.ops import Ops
from xoxo.runtime.streams import TempDir
from xoxo.runtime.types import Result
from xoxo.runtime.variables import Builtins, Variables, count_in

if TYPE_CHECKING:
    from collections.abc import Callable


class Options(Protocol):
    """The settings the runtime reads, each time it needs them: ``xoxo.config.config``
    in the shell (``start_session``), ``DefaultOptions`` otherwise."""

    failglob: bool
    dotglob: bool
    nocaseglob: bool
    pipefail: bool


@dataclass
class DefaultOptions:
    """The defaults of ``xoxo.config.Config``, for a session the shell did not start."""

    failglob: bool = True
    dotglob: bool = False
    nocaseglob: bool = False
    pipefail: bool = False


class Session:
    """The backend, the execution namespace, the shell's variables (which the
    namespace's builtins reach), `$?`, the temp directory and the ``Ops`` of generated
    code."""

    def __init__(self, backend: Backend, namespace: dict[str, Any]) -> None:
        self.backend = backend
        self.namespace = namespace
        self.variables = Variables(namespace, backend)
        backend.bind_variables(self.variables)
        namespace["__builtins__"] = Builtins(backend.env_value)
        count_in(namespace)
        self.temp = TempDir()
        self._last_result = LastResult(backend)
        backend.bind_last_result(self._last_result)
        self.last_result = Result(0)
        self.interactive = False  # set by `start_session`: announce `p &`
        self.stops = 0  # the pipelines that ^Z stopped: a capture then stops waiting
        # Copies of descriptors 1 and 2 as the session found them (`start_session`):
        # where `$[…]` writes. None: it writes where `![…]` does.
        self.own_streams: tuple[int, int] | None = None
        self.background = BackgroundJobs()
        # Shows the user a line that no command writes, from any thread (the REPL puts
        # its own, which keeps the line being typed).
        self.warn: Callable[[str], None] = self._write_warning
        self.job_pipes = OpenJobPipes(lambda line: self.warn(line))  # of `!(…)` jobs
        self.options: Options = DefaultOptions()
        self.ops = Ops(self)

    @property
    def last_result(self) -> Result:
        """The result of the last pipeline: `$?` (``runtime.last_result``)."""
        return self._last_result.get()

    @last_result.setter
    def last_result(self, result: Result) -> None:
        self._last_result.set(result)

    def _write_warning(self, line: str) -> None:
        """On the shell's own stderr, whatever captures it meanwhile."""
        fd = 2 if self.own_streams is None else self.own_streams[1]
        with contextlib.suppress(OSError):
            os.write(fd, f"{line}\n".encode(errors="surrogateescape"))

    def leave(self) -> None:
        """The shell is about to leave: what would keep it from it is closed. Before
        Python waits for the threads, which comes before its exit hooks."""
        self.job_pipes.leave()

    def close(self) -> None:
        """Remove what the session left on disk, and close its own streams."""
        self.leave()
        self.temp.cleanup()
        if self.own_streams is not None:
            for fd in self.own_streams:
                with contextlib.suppress(OSError):
                    os.close(fd)
            self.own_streams = None
