"""Command hooks: ``config.before_command`` and ``config.after_command``
(ARCHITECTURE.md §12.2)."""

import sys
from collections.abc import Callable

from xoxo.config import config
from xoxo.runtime import Session


class CommandHooks:
    """Runs the hooks around each input of the REPL.

    Each hook runs with `$?` kept. An exception is one line on stderr, then that hook
    is silent until it succeeds again; ^C stops the remaining hooks of that call."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self._reported: set[int] = set()  # id() of the hooks whose failure was said

    def before(self, text: str) -> None:
        self._run("before_command", list(config.before_command), lambda h: h(text))

    def after(self, text: str, status: int, seconds: float) -> None:
        self._run(
            "after_command",
            list(config.after_command),
            lambda h: h(text, status, seconds),
        )

    def _run(
        self, name: str, hooks: list[Callable[..., object]], call: Callable[..., object]
    ) -> None:
        for hook in hooks:
            saved = self.session.last_result
            try:
                call(hook)
            except KeyboardInterrupt:
                return
            except Exception as error:
                if id(hook) not in self._reported:
                    self._reported.add(id(hook))
                    print(
                        f"xoxo: {name}: {type(error).__name__}: {error}",
                        file=sys.stderr,
                    )
            else:
                self._reported.discard(id(hook))
            finally:
                self.session.last_result = saved
