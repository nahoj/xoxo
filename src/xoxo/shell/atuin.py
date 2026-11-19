"""atuin: its history of each input, and its search on ^R (ARCHITECTURE.md §12.2)."""

import os
import shutil
import subprocess
import sys
import threading
import time
import uuid
from typing import Any

from prompt_toolkit.application import run_in_terminal
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.key_binding.key_processor import KeyPressEvent

from xoxo.config import config
from xoxo.runtime import Session
from xoxo.shell.keys import handle_enter

_SHELL = "xonsh"  # the integration of atuin that runs ptk in the shell's process
_ACCEPT = "__atuin_accept__:"
_MARK = "_xoxo_atuin"


class AtuinHooks:
    """The two command hooks and the ^R search of one session."""

    def __init__(self, session: Session, path: str) -> None:
        self.session = session
        self.path = path
        self.entry_id = ""  # the id atuin gave the input that runs

    def _env(self, **extra: str) -> dict[str, str]:
        return {**self.session.backend.env_strings(), "ATUIN_SHELL": _SHELL, **extra}

    def before(self, text: str) -> None:
        self.entry_id = ""
        if text[:1].isspace():  # private input: not recorded (repl.is_private)
            return
        try:
            done = subprocess.run(
                [self.path, "history", "start", "--hook", "--", text],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=self._env(),
                timeout=2,
                text=True,
            )
        except (OSError, subprocess.SubprocessError):
            return
        if done.returncode == 0:
            self.entry_id = done.stdout.strip()

    def after(self, text: str, status: int, seconds: float) -> None:
        entry_id, self.entry_id = self.entry_id, ""
        if not entry_id:
            return
        nanos = max(0, round(seconds * 1e9))
        try:
            process = subprocess.Popen(
                [
                    self.path,
                    "history",
                    "end",
                    "--hook",
                    "--exit",
                    str(status),
                    "--duration",
                    str(nanos),
                    "--",
                    entry_id,
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=self._env(),
                start_new_session=True,
            )
        except OSError:
            return
        threading.Thread(target=process.wait, daemon=True).start()  # no zombie

    def search(self, query: str) -> str:
        """Run atuin's search on the terminal; its choice (stderr), or ``""``."""
        try:
            done = subprocess.run(
                [self.path, "search", "--interactive"],
                stderr=subprocess.PIPE,
                env=self._env(ATUIN_QUERY=query),
                text=True,
            )
        except OSError:
            return ""
        return done.stderr.rstrip("\n")

    def search_binding(self) -> KeyBindings:
        """^R: atuin's search; its choice replaces the buffer, or runs it."""
        bindings = KeyBindings()

        @bindings.add("c-r")
        def _(event: KeyPressEvent) -> None:
            buffer = event.current_buffer
            query = buffer.text

            async def choose() -> None:
                _apply(buffer, await run_in_terminal(lambda: self.search(query)))

            event.app.create_background_task(choose())

        return bindings


def _apply(buffer: Buffer, choice: str) -> None:
    if not choice:
        return
    accept = choice.startswith(_ACCEPT)
    buffer.reset()
    buffer.insert_text(choice.removeprefix(_ACCEPT))
    if accept:
        handle_enter(buffer)


def uuid7_hex() -> str:
    """A UUIDv7 as atuin makes its session ids. ``uuid.uuid7`` is new in 3.14; on 3.13
    the same layout (RFC 9562): 48 bits of Unix milliseconds, the version, random bits,
    the variant."""
    if sys.version_info >= (3, 14):
        return uuid.uuid7().hex
    value = (time.time_ns() // 1_000_000) << 80 | int.from_bytes(os.urandom(10))
    value = value & ~(0xF << 76) | 0x7 << 76  # version 7
    value = value & ~(0x3 << 62) | 0x2 << 62  # variant 10
    return f"{value:032x}"


def install(session: Session) -> AtuinHooks | None:
    """Set the session id, add the two hooks to ``config`` (once), and return them;
    None, with one line, when ``atuin`` is not on the session's ``$PATH``."""
    path = shutil.which("atuin", path=session.backend.env_str("PATH"))
    if path is None:
        print("xoxo: atuin: not found on $PATH", file=sys.stderr)
        return None
    env = session.backend.env
    shlvl = session.backend.env_str("SHLVL") or ""
    if (
        session.backend.env_str("ATUIN_SESSION") is None
        or session.backend.env_str("ATUIN_SHLVL") != shlvl
    ):
        env["ATUIN_SESSION"] = uuid7_hex()
        env["ATUIN_SHLVL"] = shlvl
    hooks = AtuinHooks(session, path)
    before: Any = hooks.before
    after: Any = hooks.after
    config.before_command[:] = [h for h in config.before_command if not _ours(h)]
    config.after_command[:] = [h for h in config.after_command if not _ours(h)]
    config.before_command.append(_marked(before))
    config.after_command.append(_marked(after))
    return hooks


def _ours(hook: object) -> bool:
    return getattr(hook, _MARK, False)


def _marked(function: Any) -> Any:
    def hook(*args: Any) -> object:
        return function(*args)

    setattr(hook, _MARK, True)
    return hook
