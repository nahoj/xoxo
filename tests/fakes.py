"""Test doubles."""

from collections.abc import Mapping, MutableMapping, Sequence
from typing import Literal

from xoxo.runtime.types import Command


class FakeProc:
    def __init__(self, statuses: tuple[int, ...]) -> None:
        self.pids = tuple(range(1000, 1000 + len(statuses)))
        self._statuses = statuses

    def wait(self) -> tuple[int, ...]:
        return self._statuses

    @property
    def done(self) -> bool:
        return True


class FakeBackend:
    """Records the commands it starts and returns scripted statuses.

    ``statuses`` is a queue of per-command status tuples, one per started pipeline;
    when it is empty every command succeeds.
    """

    def __init__(self, statuses: Sequence[tuple[int, ...]] = ()) -> None:
        self.statuses = list(statuses)
        self.started: list[tuple[Command, ...]] = []
        self.background: list[bool] = []
        self.events: list[str] = []
        self.env: MutableMapping[str, object] = {}
        self.dirstack: list[str] = []
        self.exit_status: int | None = None
        self.interactive = False

    def start(self, commands: Sequence[Command], *, background: bool) -> FakeProc:
        self.events.append("start")
        self.started.append(tuple(commands))
        self.background.append(background)
        scripted = self.statuses.pop(0) if self.statuses else (0,) * len(commands)
        return FakeProc(scripted)

    def env_str(self, name: str) -> str | None:
        value = self.env.get(name)
        return None if value is None else str(value)

    def chdir(self, path: str) -> None:
        self.env["PWD"] = path

    def take_exit(self) -> int | None:
        status, self.exit_status = self.exit_status, None
        return status

    def setup_interactive(self) -> None:
        self.interactive = True

    def command_names(self) -> Mapping[str, Literal["alias", "executable"]]:
        return {}
