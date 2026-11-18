"""``Sources`` for completion, over the session (ARCHITECTURE.md §13.2)."""

import os
from collections.abc import Iterable, Mapping, Sequence

from xoxo.runtime.session import Session


class SessionSources:
    """The commands, the environment and the namespace of a running session."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def commands(self) -> Mapping[str, str]:
        return self._session.backend.command_names()

    def env_names(self) -> Iterable[str]:
        return list(self._session.backend.env)

    def env_str(self, name: str) -> str | None:
        return self._session.backend.env_str(name)

    def env_is_sequence(self, name: str) -> bool:
        value = self._session.backend.env.get(name)
        cls = type(value)  # not isinstance: it reads a user `__class__`
        return issubclass(cls, Sequence) and not issubclass(cls, str | bytes)

    def env_doc(self, name: str) -> str | None:
        return self._session.backend.env_doc(name)

    def namespace(self) -> Mapping[str, object]:
        return self._session.namespace

    def runtime_builtins(self) -> frozenset[str]:
        return self._session.backend.runtime_builtins()

    def cwd(self) -> str:
        try:
            return os.getcwd()
        except OSError:  # the directory was removed under us
            return self._session.backend.env_str("PWD") or "/"

    def child_env(self) -> Mapping[str, str]:
        backend = self._session.backend
        values = ((name, backend.env_str(name)) for name in list(backend.env))
        return {name: value for name, value in values if value is not None}
