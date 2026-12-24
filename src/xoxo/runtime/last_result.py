"""`$?`: the shell's, and a stage's or job's thread's own."""

from collections.abc import Callable
from contextvars import ContextVar

from xoxo.runtime.backend import Backend
from xoxo.runtime.types import Result

__all__ = ["LAST_RETURN_CODE", "LastResult"]

LAST_RETURN_CODE = "LAST_RETURN_CODE"

# A list: a write is seen by the copies of the thread's context too.
_OWN: ContextVar[list[Result] | None] = ContextVar("xoxo_own_result", default=None)


class LastResult:
    """The result of the last pipeline, on the calling thread. `$LAST_RETURN_CODE`
    follows it, as an int."""

    def __init__(self, backend: Backend) -> None:
        self._backend = backend
        self._shell = Result(0)

    def get(self) -> Result:
        own = _OWN.get()
        return self._shell if own is None else own[0]

    def set(self, result: Result) -> None:
        """The shell's `$LAST_RETURN_CODE` is in the environment's own store (it
        outlives a subshell); a thread's is in its layer."""
        own = _OWN.get()
        if own is None:
            self._shell = result
            self._backend.set_global_env(LAST_RETURN_CODE, result.returncode)
        else:
            own[0] = result
            self._backend.env[LAST_RETURN_CODE] = result.returncode

    def forked(self) -> Callable[[], None]:
        """Taken where a thread's subshell is: what gives it, called there, a `$?` of
        its own that starts as the caller's is now."""
        start = self.get()

        def enter() -> None:
            _OWN.set([start])
            self.set(start)

        return enter
