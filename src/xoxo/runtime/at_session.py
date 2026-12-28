"""The object behind `@.`: xoxo's session, in xonsh's spelling.

Three attributes and nothing else: ``env`` (a view of the backend's environment),
``imp`` (inline import) and ``lastcmd`` (the last ``Result``, as `$?`). Not xonsh's
``XSH``: no xonsh object is reachable from here, and this module imports none.
"""

import importlib
import sys
from collections.abc import Callable, Iterator, MutableMapping
from contextlib import contextmanager
from types import CellType, ModuleType
from typing import Any, Final

from xoxo.runtime.backend import Backend
from xoxo.runtime.types import Result
from xoxo.runtime.variables import Layer, Variables, pushed

ATTRIBUTES: Final = ("env", "imp", "lastcmd")
# The attributes of xonsh's `XSH` that xonsh code reaches through `@.`.
_XONSH_NAMES = frozenset(
    {
        "aliases", "builtins", "commands_cache", "completers", "ctx", "execer",
        "exit", "help", "history", "modules", "parser", "shell", "stderr_uncaptured",
        "stdout_uncaptured",
    }
)  # fmt: skip


class EnvView(MutableMapping[str, object]):
    """The shell's variables, as `$NAME` outside a function: a ``MutableMapping``
    (`[]`, `get`, `in`, `del`, iteration), with two methods of Xonsh's environment."""

    def __init__(self, backend: Backend, variables: Variables) -> None:
        self._backend = backend
        self._variables = variables

    def __getitem__(self, name: str) -> object:
        try:
            return self._variables[name]
        except KeyError:  # not the backend's own message and frame (`$NOPE` in xonsh)
            raise KeyError(name) from None

    def __setitem__(self, name: str, value: object) -> None:
        self._variables[name] = value

    def __delitem__(self, name: str) -> None:
        try:
            del self._variables[name]
        except KeyError:
            raise KeyError(name) from None

    def __iter__(self) -> Iterator[str]:
        return iter(self._variables)

    def __len__(self) -> int:
        return len(self._variables)

    def __contains__(self, name: object) -> bool:
        return name in self._variables

    def __repr__(self) -> str:
        return f"<xoxo environment: {len(self)} variables>"

    @contextmanager
    def swap(self, **values: object) -> Iterator["EnvView"]:
        """Export the variables for the duration of the block, in the running thread.
        On exit, also on an exception, each one has the value it had before, or is
        unset if it was.

        ```xoxo
        with @.env.swap(LC_ALL="C"): $ sort names.txt
        ```
        """
        cells = {
            name: CellType(self._backend.env_typed(name, value))
            for name, value in values.items()
        }
        with pushed(Layer(cells)):
            yield self

    def help(self, name: str) -> None:
        """Print the documentation of the variable ``name``."""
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
    """xoxo's session object, in the spelling that Xonsh uses. It is read-only, and
    nothing of Xonsh's own session is reachable from it."""

    __slots__ = ("_env", "_imp", "_last")
    _env: EnvView
    _imp: InlineImporter
    _last: Callable[[], Result]

    def __init__(
        self, backend: Backend, variables: Variables, last: Callable[[], Result]
    ) -> None:
        object.__setattr__(self, "_env", EnvView(backend, variables))
        object.__setattr__(self, "_imp", InlineImporter())
        object.__setattr__(self, "_last", last)

    @property
    def env(self) -> EnvView:
        """The environment: a mapping of names to values."""
        return self._env

    @property
    def imp(self) -> InlineImporter:
        """Inline import: `@.imp.NAME` is the module `NAME`, imported on the spot, as
        are its submodules.

        ```xoxo
        data = @.imp.json.loads(text)
        ```
        """
        return self._imp

    @property
    def lastcmd(self) -> Result:
        """The last command's ``Result``, as `$?`."""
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
