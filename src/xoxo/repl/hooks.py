"""Command hooks: ``config.before_command``, ``config.after_command`` and xonsh's
``on_precommand`` and ``on_postcommand`` events (ARCHITECTURE.md §12.2)."""

import sys
import time
from typing import Any

from xoxo.config import config
from xoxo.runtime import Session


class CommandHooks:
    """Runs the hooks around each input of the REPL.

    Each hook runs with `$?` kept. An exception is one line on stderr, then that hook
    is silent until it succeeds again; ^C stops the remaining hooks of that call. The
    runtime's events are fired in the same guard: `before` runs the config hooks, then
    `on_precommand`; `after` runs `on_postcommand`, then the config hooks."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self._reported: set[int] = set()  # id() of the hooks whose failure was said

    def before(self, text: str) -> None:
        hooks = [("before_command", h, text) for h in config.before_command]
        self._run([*hooks, ("on_precommand", self._precommand, text)])

    def after(self, text: str, status: int, seconds: float, started: float) -> None:
        """``started`` is the input's ``time.time()`` at its start."""
        now = time.time()
        post = ("on_postcommand", self._postcommand, text, status, started, now)
        hooks = [
            ("after_command", h, text, status, seconds) for h in config.after_command
        ]
        self._run([post, *hooks])

    def _precommand(self, text: str) -> None:
        # xonsh passes the source with its newline (base_shell.py `default`)
        self.session.backend.fire_event("on_precommand", cmd=text + "\n")

    def _postcommand(self, text: str, status: int, t0: float, t1: float) -> None:
        self.session.backend.fire_event(
            "on_postcommand", cmd=text + "\n", rtn=status, out=None, ts=[t0, t1]
        )

    def _run(self, calls: list[tuple[Any, ...]]) -> None:
        for name, hook, *args in calls:
            key = id(getattr(hook, "__func__", hook))
            saved = self.session.last_result
            try:
                hook(*args)
            except KeyboardInterrupt:
                return
            except Exception as error:
                if key not in self._reported:
                    self._reported.add(key)
                    print(
                        f"xoxo: {name}: {type(error).__name__}: {error}",
                        file=sys.stderr,
                    )
            else:
                self._reported.discard(key)
            finally:
                self.session.last_result = saved
