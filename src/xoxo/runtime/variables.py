"""The shell's variables above the environment's store: the exported locals of the
calls running on this thread and the variables of subshells (the layers, decision
207), and the session's globals, which `$NAME` reads and some of which are
environment variables (``Variables``). And the namespace's builtins, through which a
bare name reaches the environment (``Builtins``).

A layer holds cells. An exported local's cell is the function's own closure cell, so the
function, its callees and the children share one value; while it is empty (after `del`)
the name is unset for the callees and the children. `@.env.swap` pushes a layer too.
``runtime.xonsh_env`` reads the stack inside Xonsh's environment, then the session's
globals. Under them is the environment's own store, which this module never writes:
``write``, ``remove``, ``Variables.assign`` and ``Variables.remove`` say when the caller
has to.

A subshell's layer starts with a copy of everything below it and hides those layers:
nothing done in the subshell reaches their cells.

The shell and process variables (``syntax.shell_names``) have no global: the
environment alone holds them.

How many pushed layers have a cell is mirrored in the session's namespace
(``count_in``): while it is 0, generated code reads globals as plain Python does
(``compiler.guard``).
"""

import builtins
import copy
import threading
from collections.abc import (
    Callable,
    Iterator,
    Mapping,
    MutableMapping,
    MutableSequence,
    MutableSet,
)
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from types import CellType
from typing import Any, Final, Protocol

from xoxo.syntax.shell_names import is_shell_name

__all__ = [
    "COUNT",
    "DELETED",
    "STACK",
    "STORE_ONLY",
    "Builtins",
    "Layer",
    "Store",
    "Variables",
    "copied",
    "count_in",
    "export",
    "find",
    "has_export_layer",
    "hides",
    "lookup",
    "pushed",
    "remove",
    "snapshot",
    "unlayered",
    "visible",
    "write",
]


class _Deleted:
    def __repr__(self) -> str:
        return "DELETED"


DELETED: Final = _Deleted()
"""What a cell holds for a name that is unset: the store's value does not show."""


@dataclass(eq=False)
class Layer:
    cells: dict[str, CellType] = field(default_factory=dict)
    subshell: bool = False
    """A subshell's own layer: a write that finds no cell creates one here."""
    call: bool = False
    """The layer of a function's call: where its exports go."""
    counted: bool = field(default=False, init=False)


STACK: ContextVar[tuple[Layer, ...]] = ContextVar("xoxo_variables", default=())
"""The layers of the running thread, outermost first."""

COUNT: Final = "__xoxo_n__"
"""The global of the namespace that says how many pushed layers have a cell."""


class _Count:
    lock = threading.RLock()  # reentrant: a signal handler may export too
    layers = 0
    namespace: dict[str, Any] | None = None

    @classmethod
    def change(cls, layer: Layer, counted: bool) -> None:
        with cls.lock:
            if layer.counted == counted:
                return
            layer.counted = counted
            cls.layers += 1 if counted else -1
            if cls.namespace is not None:
                cls.namespace[COUNT] = cls.layers


def count_in(namespace: dict[str, Any]) -> None:
    """Keep ``COUNT`` of ``namespace`` up to date: one namespace at a time, the last
    one given, as the environment has one session."""
    with _Count.lock:
        _Count.namespace = namespace
        namespace[COUNT] = _Count.layers


def _count(layer: Layer) -> None:
    """Count ``layer``, a pushed one, once it has a cell."""
    if layer.cells and not layer.counted:
        _Count.change(layer, True)


@contextmanager
def pushed(layer: Layer) -> Iterator[Layer]:
    """``layer`` innermost while the body runs."""
    STACK.set((*STACK.get(), layer))
    try:
        _count(layer)
        yield layer
    finally:
        # not `reset`: generators may leave their blocks out of order
        STACK.set(tuple(other for other in STACK.get() if other is not layer))
        _Count.change(layer, False)


def _target() -> Layer | None:
    """Where an export goes: the layer of the running call, or that of the subshell
    started since, which its cells must not leave."""
    return next((x for x in reversed(STACK.get()) if x.call or x.subshell), None)


def has_export_layer() -> bool:
    return _target() is not None


def export(name: str, cell: CellType) -> None:
    """Put ``cell``, a local's, in the layer of the running call (``_target``)."""
    layer = _target()
    assert layer is not None  # the compiler gives the function one (``exports``)
    layer.cells[name] = cell
    _count(layer)


STORE_ONLY: ContextVar[bool] = ContextVar("xoxo_store_only", default=False)
"""Whether the running thread sees neither the layers nor the session's globals."""


@contextmanager
def unlayered() -> Iterator[None]:
    """The body reads and writes the store itself: no layer, no session global."""
    token, only = STACK.set(()), STORE_ONLY.set(True)
    try:
        yield
    finally:
        STACK.reset(token)
        STORE_ONLY.reset(only)


def _reachable() -> Iterator[Layer]:
    """The layers a name is looked up in, innermost first."""
    for layer in reversed(STACK.get()):
        yield layer
        if layer.subshell:
            return


def find(name: str) -> CellType | None:
    """The innermost cell of ``name``."""
    for layer in _reachable():
        cell = layer.cells.get(name)
        if cell is not None:
            return cell
        if layer.subshell:
            break
    return None


def _value(cell: CellType) -> object:
    try:
        return cell.cell_contents
    except ValueError:  # a local without a value
        return DELETED


def lookup(name: str) -> object:
    """What the layers hold for ``name``, ``DELETED`` included (an empty cell too);
    ``KeyError`` when they say nothing."""
    cell = find(name)
    if cell is None:
        raise KeyError(name)
    return _value(cell)


def hides(name: str) -> bool:
    """Whether a read of the global ``name`` is the layers' to answer: they hold it,
    or it is unset there and no builtin."""
    # every global read under an export comes here, most often for a name that no
    # layer has: that answer first, at the least cost
    for layer in STACK.get():
        if name in layer.cells:
            cell = find(name)  # None: under a subshell's layer
            if cell is None:
                return False
            return name not in vars(builtins) or _value(cell) is not DELETED
    return False


def visible() -> dict[str, object]:
    """``lookup`` for every name the layers say something about."""
    found: dict[str, object] = {}
    for layer in reversed(list(_reachable())):
        for name, cell in list(layer.cells.items()):
            found[name] = _value(cell)
    return found


def _own() -> Layer | None:
    """The layer of the innermost subshell."""
    return next((layer for layer in _reachable() if layer.subshell), None)


def write(name: str, value: object) -> bool:
    """Assign the innermost cell of ``name``, else create one in the innermost
    subshell's layer; False when there is neither: the store is to be written."""
    cell = find(name)
    if cell is not None:
        cell.cell_contents = value
        return True
    own = _own()
    if own is None:
        return False
    own.cells[name] = CellType(value)
    _count(own)
    return True


def remove(name: str) -> bool:
    """``del`` as ``write`` assigns. A function's export is dropped from its layer,
    and what is under it shows again; a subshell is left with ``DELETED``."""
    for layer in _reachable():
        if name in layer.cells and not layer.subshell:
            del layer.cells[name]
            return True
    own = _own()
    if own is None:
        return False
    own.cells[name] = CellType(DELETED)
    _count(own)
    return True


def snapshot() -> Layer:
    """The layer of a subshell that starts now: every visible value, in new cells."""
    cells = {name: CellType(copied(value)) for name, value in visible().items()}
    return Layer(cells, subshell=True)


def copied(value: object) -> object:
    """What ``value`` is now, for a later change in place (`$PATH.append(…)`) not to
    reach it: a copy of a mutable container, any other value itself (strings, numbers
    and paths cannot change; copying every variable took 9 ms). ``copy.copy`` is not
    enough: xonsh's `EnvPath` shares its list with its copy."""
    if isinstance(value, MutableSequence | MutableMapping | MutableSet):
        try:
            return copy.deepcopy(value)
        except Exception:  # a container that cannot be copied is kept as it is
            return value
    return value


class Store(Protocol):
    """The environment, as ``Variables`` uses it (``Backend``)."""

    @property
    def env(self) -> MutableMapping[str, object]: ...

    @property
    def global_env(self) -> Mapping[str, object]: ...

    def delete_global_env(self, name: str) -> None: ...

    def env_overridden(self, name: str) -> bool: ...

    def env_str(self, name: str) -> str | None: ...

    def env_text(self, name: str, value: object) -> str | None: ...


_MISSING: Final = object()


def _private(name: object) -> bool:
    """A name whose global is never an environment variable: a shell or process name,
    which has no global, a dunder name, and `_` (bash and zsh put it in the environment
    of every command, so `for _ in …` would export it)."""
    if not isinstance(name, str) or name == "_" or is_shell_name(name):
        return True
    return name.startswith("__") and name.endswith("__")


class Variables(MutableMapping[str, object]):
    """The shell's variables, as `$NAME` reads and writes them where `NAME` is no
    local: what the layers, a `swap` or a `NAME=v` say; else the session's global;
    else the environment (builtins are never in it). Writes go to the environment,
    which assigns a global of that name (``assign``). Iteration lists the environment:
    a global that is not exported is reached by its name only.

    The globals that are environment variables are those flagged, and every global
    whose name is set in the store. The namespace stays the one home of their values,
    so every way of binding a name counts. A library's globals are not the session's:
    they stay private to it."""

    def __init__(self, namespace: dict[str, Any], store: Store) -> None:
        self.namespace = namespace
        self.store = store
        self.flagged: set[str] = set()
        # For each running subshell: what a global held, a copy of it made then, and
        # whether it was flagged.
        self._kept: list[dict[str, tuple[object, object, bool]]] = []

    def _is_exported(self, name: str) -> bool:
        return not _private(name) and (
            name in self.flagged or name in self.store.global_env
        )

    def _unexported(self, name: object) -> bool:
        """Whether `$name` is a global that the environment does not have: one that
        is not exported and that nothing above the globals hides."""
        if not isinstance(name, str) or name not in self.namespace:
            return False
        if STORE_ONLY.get() or self._is_exported(name) or is_shell_name(name):
            return False
        try:
            lookup(name)
        except KeyError:
            return not self.store.env_overridden(name)
        return False

    def __getitem__(self, name: str) -> object:
        if self._unexported(name):
            return self.namespace[name]
        try:
            return self.store.env[name]
        except KeyError:  # xonsh's words for an unset export are about its own marker
            raise KeyError(f"Unknown environment variable: ${name}") from None

    def __contains__(self, name: object) -> bool:
        return self._unexported(name) or name in self.store.env

    def __setitem__(self, name: str, value: object) -> None:
        self.store.env[name] = value

    def __delitem__(self, name: str) -> None:
        if self._unexported(name):
            self._keep(name)
            del self.namespace[name]
        else:
            del self.store.env[name]

    def __iter__(self) -> Iterator[str]:
        return iter(self.store.env)

    def __len__(self) -> int:
        return len(self.store.env)

    def text(self, name: str) -> str | None:
        """``self[name]`` as the text a child would get, or None when unset or when
        a child gets none; ``ExpansionError`` when the value has no text."""
        if self._unexported(name):
            return self.store.env_text(name, self.namespace[name])
        return self.store.env_str(name)

    def lookup(self, name: str) -> object:
        """The value of the global ``name`` if it is exported, else ``KeyError``."""
        if not self._is_exported(name):
            raise KeyError(name)
        return self.namespace[name]

    def exported(self) -> Mapping[str, object]:
        """``lookup`` for every global that is exported."""
        found: dict[str, object] = {}
        # copies: another thread may write meanwhile
        for name in (*list(self.store.global_env), *list(self.flagged)):
            value = self.namespace.get(name, _MISSING)
            if value is not _MISSING and not _private(name):
                found[name] = value
        return found

    def _entry(self, name: str) -> tuple[object, object, bool]:
        value = self.namespace.get(name, _MISSING)
        return value, copied(value), name in self.flagged

    def _keep(self, name: str) -> None:
        for kept in self._kept:
            if name not in kept:
                kept[name] = self._entry(name)

    def assign(self, name: str, value: object) -> bool:
        """A write through the environment: when the session has a global ``name``,
        assigns and flags it; else False, and the store is to be written."""
        if _private(name) or name not in self.namespace:
            return False
        self._keep(name)
        self.namespace[name] = value
        self.flagged.add(name)
        return True

    def export(self, name: str) -> None:
        """`export NAME` where no local is ``name``: the global is flagged; a name
        that only the environment has, a caller's export included, needs nothing."""
        if not _private(name) and name in self.namespace:
            self._keep(name)
            self.flagged.add(name)
        elif name not in self.store.env:
            raise NameError(f"name {name!r} is not defined")

    def remove(self, name: str) -> bool:
        """`del` through the environment: an exported global is deleted and its flag
        dropped; then the caller removes the name from the store. Else False."""
        if name not in self.namespace or not self._is_exported(name):
            return False
        self._keep(name)
        self.namespace.pop(name, None)
        self.flagged.discard(name)
        return True

    def unset(self, name: str) -> None:
        """What follows Python's `del` of the global ``name``: it is no variable
        any more."""
        if not _private(name):
            self.flagged.discard(name)
            self.store.delete_global_env(name)

    def retype(self, name: str, old: object, new: object) -> None:
        """The global ``name``, still ``old``, becomes ``new``: the same variable,
        typed as the environment types it."""
        if self.namespace.get(name, _MISSING) is old:
            self.namespace[name] = new

    @contextmanager
    def kept(self) -> Iterator[None]:
        """A subshell's: what its body does to a global that is a variable, or to
        one through the environment, is undone when it ends."""
        kept = {name: self._entry(name) for name in self.exported()}
        self._kept.append(kept)
        try:
            yield
        finally:
            # by identity: two subshells' records may be equal
            self._kept = [other for other in self._kept if other is not kept]
            for name, (value, before, flagged) in kept.items():
                if value is _MISSING:
                    self.namespace.pop(name, None)
                else:  # the same object unless it was changed in place
                    same = before is value or value == before
                    self.namespace[name] = value if same else before
                (self.flagged.add if flagged else self.flagged.discard)(name)


class Builtins(dict[str, Any]):
    """The ``__builtins__`` of the namespace: Python's builtins, then the variables
    that are set, so that a bare name reaches one (`print(HOME)`), also in functions,
    lambdas, comprehensions and class bodies.

    It is a copy of ``builtins`` without `_` (the last value displayed, which
    changes). A builtin *added* later is found; one *replaced* later
    (``builtins.open = …``) is not seen by xoxo code."""

    def __init__(self, variable: Callable[[str], object]) -> None:
        """``variable``: the value of a variable that is set, else ``KeyError``."""
        super().__init__(vars(builtins))
        self.pop("_", None)
        self._variable = variable

    def __missing__(self, name: str) -> object:
        try:
            return vars(builtins)[name]
        except KeyError:
            return self._variable(name)
