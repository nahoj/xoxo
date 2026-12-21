"""The layers that sit on top of the shell's environment: the exported locals of the
calls running on this thread, and the variables of subshells (decision 207).

A layer holds cells. An exported local's cell is the function's own closure cell, so the
function, its callees and the children share one value. ``runtime.xonsh_env`` reads the
stack inside Xonsh's environment. Under the layers is the environment's own store, which
this module never touches: ``write`` and ``remove`` say when the caller has to.

A subshell's layer starts with a copy of everything below it and hides those layers:
nothing done in the subshell reaches their cells.
"""

import copy
from collections.abc import Iterator, MutableMapping, MutableSequence, MutableSet
from contextlib import contextmanager, suppress
from contextvars import ContextVar
from dataclasses import dataclass, field
from types import CellType
from typing import Final

__all__ = [
    "DELETED",
    "STACK",
    "Layer",
    "copied",
    "find",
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


@dataclass
class Layer:
    cells: dict[str, CellType] = field(default_factory=dict)
    subshell: bool = False
    """A subshell's own layer: a write that finds no cell creates one here."""


STACK: ContextVar[tuple[Layer, ...]] = ContextVar("xoxo_variables", default=())
"""The layers of the running thread, outermost first."""


@contextmanager
def pushed(layer: Layer) -> Iterator[Layer]:
    """``layer`` innermost while the body runs."""
    token = STACK.set((*STACK.get(), layer))
    try:
        yield layer
    finally:
        STACK.reset(token)


@contextmanager
def unlayered() -> Iterator[None]:
    """No layer while the body runs: it reads and writes the store itself."""
    token = STACK.set(())
    try:
        yield
    finally:
        STACK.reset(token)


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
    return None


def lookup(name: str) -> object:
    """What the layers hold for ``name``, ``DELETED`` included; ``KeyError`` when they
    say nothing. An empty cell (a local without a value) says nothing."""
    for layer in _reachable():
        cell = layer.cells.get(name)
        if cell is not None:
            with suppress(ValueError):
                return cell.cell_contents
    raise KeyError(name)


def visible() -> dict[str, object]:
    """``lookup`` for every name the layers say something about."""
    found: dict[str, object] = {}
    for layer in reversed(list(_reachable())):
        for name, cell in list(layer.cells.items()):
            with suppress(ValueError):
                found[name] = cell.cell_contents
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
