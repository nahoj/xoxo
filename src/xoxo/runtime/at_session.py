"""The object behind `@.`: xoxo's session, in xonsh's spelling (ARCHITECTURE.md §10.7).

Three attributes and nothing else: ``env`` (a view of the backend's environment),
``imp`` (inline import) and ``lastcmd`` (the last ``Result``, as `$?`). Not xonsh's
``XSH``: no xonsh object is reachable from here, and this module imports none.
"""

import importlib
import sys
from collections.abc import Callable, Iterator, MutableMapping
from contextlib import contextmanager
from types import ModuleType
from typing import Any, Final

from xoxo.runtime.backend import Backend
from xoxo.runtime.types import Result

ATTRIBUTES: Final = ("env", "imp", "lastcmd")
# The attributes of xonsh's `XSH` that xonsh code reaches through `@.`.
_XONSH_NAMES = frozenset(
    {
        "aliases", "builtins", "commands_cache", "completers", "ctx", "execer",
        "exit", "help", "history", "modules", "parser", "shell", "stderr_uncaptured",
        "stdout_uncaptured",
    }
)  # fmt: skip
_MISSING = object()


class EnvView(MutableMapping[str, object]):
    """The backend's environment: `[]`, `get`, `in`, `del`, and the two methods that
    xonsh's environment has and shell code uses, ``swap`` and ``help``."""

    def __init__(self, backend: Backend) -> None:
        self._backend = backend

    def __getitem__(self, name: str) -> object:
        try:
            return self._backend.env[name]
        except KeyError:  # not the backend's own message and frame (`$NOPE` in xonsh)
            raise KeyError(name) from None

    def __setitem__(self, name: str, value: object) -> None:
        self._backend.env[name] = value

    def __delitem__(self, name: str) -> None:
        try:
            del self._backend.env[name]
        except KeyError:
            raise KeyError(name) from None

    def __iter__(self) -> Iterator[str]:
        return iter(self._backend.env)

    def __len__(self) -> int:
        return len(self._backend.env)

    def __contains__(self, name: object) -> bool:
        return name in self._backend.env

    def __repr__(self) -> str:
        return f"<xoxo environment: {len(self)} variables>"

    @contextmanager
    def swap(self, **values: object) -> Iterator["EnvView"]:
        """Set the variables for the duration of the block. On exit, also on an
        exception, each one has the value it had before, or is removed if it was
        unset."""
        env = self._backend.env
        previous = {name: env.get(name, _MISSING) for name in values}
        try:
            env.update(values)
            yield self
        finally:
            for name, value in previous.items():
                if value is _MISSING:
                    env.pop(name, None)
                else:
                    env[name] = value

    def help(self, name: str) -> None:
        """Print what the runtime documents about the variable."""
        doc = self._backend.env_doc(name)
        print(doc if doc else f"${name}: no documentation")


class _Module:
    """Stands for a module: attributes read, set and deleted go to it, and a missing
    attribute is a submodule, imported on the spot (`@.imp.xml.etree.ElementTree` works
    as `import xml.etree.ElementTree` would). It is not `sys.modules[name]`:
    `importlib.reload` takes that."""

    __slots__ = ("_module",)

    def __init__(self, module: ModuleType) -> None:
        object.__setattr__(self, "_module", module)

    def __getattr__(self, name: str) -> Any:
        module: ModuleType = object.__getattribute__(self, "_module")
        if name.startswith("__") and name.endswith("__"):
            return getattr(module, name)
        try:
            value = getattr(module, name)
        except AttributeError:
            fullname = f"{module.__name__}.{name}"
            try:
                value = importlib.import_module(fullname)
            except ModuleNotFoundError as error:
                if error.name != fullname:  # an import inside the submodule failed
                    raise
                raise AttributeError(
                    f"module {module.__name__!r} has no attribute {name!r}"
                ) from None
        return _Module(value) if isinstance(value, ModuleType) else value

    def __setattr__(self, name: str, value: object) -> None:
        setattr(object.__getattribute__(self, "_module"), name, value)

    def __delattr__(self, name: str) -> None:
        delattr(object.__getattribute__(self, "_module"), name)

    @property  # type: ignore[misc]
    def __class__(self) -> type:
        # `isinstance(m, ModuleType)` and `inspect.ismodule(m)` hold for the proxy.
        return type(object.__getattribute__(self, "_module"))

    def __dir__(self) -> list[str]:
        return dir(object.__getattribute__(self, "_module"))

    def __repr__(self) -> str:
        return repr(object.__getattribute__(self, "_module"))


class InlineImporter:
    """`@.imp.NAME` is the module NAME, imported on the spot."""

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        try:
            return _Module(importlib.import_module(name))
        except ModuleNotFoundError as error:
            if error.name != name:
                raise
            raise AttributeError(f"no module named {name!r}") from None

    def __dir__(self) -> list[str]:
        return sorted(sys.stdlib_module_names)


class AtSession:
    """What `@.` is."""

    __slots__ = ("_env", "_imp", "_last")
    _env: EnvView
    _imp: InlineImporter
    _last: Callable[[], Result]

    def __init__(self, backend: Backend, last: Callable[[], Result]) -> None:
        object.__setattr__(self, "_env", EnvView(backend))
        object.__setattr__(self, "_imp", InlineImporter())
        object.__setattr__(self, "_last", last)

    @property
    def env(self) -> EnvView:
        """The environment: a mapping of names to values."""
        return self._env

    @property
    def imp(self) -> InlineImporter:
        """Inline import: `@.imp.os.path.join(…)`."""
        return self._imp

    @property
    def lastcmd(self) -> Result:
        """The last result: `$?`."""
        return self._last()

    def __getattr__(self, name: str) -> Any:
        if name in _XONSH_NAMES or name.startswith("subproc_"):
            raise AttributeError(
                f"`@.{name}` is xonsh's: xoxo does not expose xonsh's session "
                f"(`@.` has {_names()})"
            )
        raise AttributeError(f"`@.` has no `{name}` (it has {_names()})")

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError(f"`@.` is read-only (it has {_names()})")

    def __dir__(self) -> list[str]:
        return list(ATTRIBUTES)

    def __repr__(self) -> str:
        return "<xoxo session: @.env, @.imp, @.lastcmd>"


def _names() -> str:
    return "`env`, `imp` and `lastcmd`"
