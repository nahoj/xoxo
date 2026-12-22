"""What providers read.

The shell implements ``Sources`` over the session and the backend; tests use a
dict-backed fake. That is what makes the runtime-independence property testable: the
contexts never depend on a source, the candidates do.
"""

from collections.abc import Iterable, Mapping
from typing import Protocol


class Sources(Protocol):
    """The runtime data that candidates are made of."""

    def commands(self) -> Mapping[str, str]:
        """Command names, each as `"alias"` or `"executable"`."""
        ...

    def programs(self) -> Iterable[str]:
        """The names of the executables of `$PATH`, aliased or not."""
        ...

    def env_names(self) -> Iterable[str]:
        """The names of the environment variables."""
        ...

    def env_str(self, name: str) -> str | None:
        """The text `$name` expands to in a word (`$HOME/…` path prefixes), or None."""
        ...

    def env_is_sequence(self, name: str) -> bool:
        """Whether the value of ``name`` is a sequence (`$PATH`) rather than a string:
        the kind that inference types it with."""
        ...

    def env_doc(self, name: str) -> str | None:
        """What is documented about a variable, or None."""
        ...

    def namespace(self) -> Mapping[str, object]:
        """The live namespace of the session: read with ``getattr_static`` only."""
        ...

    def runtime_builtins(self) -> frozenset[str]:
        """The names the runtime links into `builtins` (not offered as Python names)."""
        ...

    def cwd(self) -> str:
        """The current directory."""
        ...

    def child_env(self) -> Mapping[str, str]:
        """The environment a child process sees (what carapace is run with)."""
        ...

    def alias_text(self, name: str) -> str | None:
        """The text of the string or list alias ``name``; None for a function alias, a
        builtin and a name that is no alias."""
        ...
