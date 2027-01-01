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

A subshell (``forked``, ``entered``) runs on a copy of each layer, then its own, so that
nothing done in it reaches the cells of its callers, the store or the session's
globals. Its own layer holds what it writes, the shell and process variables by value
at its start, and the cells of its body's locals that are inherited variables. The
exported globals that can change in place (``Variables.lists``) are copied in a base
layer, outermost, so that a change through the bare name stays there too. Its own
layer also keeps the cells of all its body's locals, and the namespace of the files
that it sources (``runtime.sourced``), which is then the running shell's
(``Variables.namespace``).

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
from typing import TYPE_CHECKING, Any, Final, Protocol

from xoxo.runtime.curried import CURRIED
from xoxo.syntax.shell_names import is_shell_name

if TYPE_CHECKING:  # it imports this module
    from xoxo.runtime.sourced import Sourced

__all__ = [
    "COUNT",
    "DELETED",
    "MUTABLE",
    "STACK",
    "STORE_ONLY",
    "Builtins",
    "Layer",
    "Store",
    "Variables",
    "assign_cell",
    "copied",
    "copy_of_local",
    "count",
    "count_in",
    "drop_deleted",
    "empty",
    "entered",
    "export",
    "find",
    "forked",
    "has_export_layer",
    "hides",
    "in_subshell",
    "inherit",
    "keep_copy",
    "local_cell",
    "lookup",
    "names",
    "own_layer",
    "pushed",
    "pushed_subshell",
    "remove",
    "sourced",
    "sourced_item",
    "unlayered",
    "unset",
    "unset_in_subshell",
    "value_of",
    "visible",
    "without",
    "write",
]


class _Deleted:
    def __repr__(self) -> str:
        return "DELETED"


DELETED: Final = _Deleted()
"""What a cell holds for a name that is unset: the store's value does not show."""

MUTABLE: Final = (MutableSequence, MutableMapping, MutableSet)
"""The containers that can change in place."""


@dataclass(eq=False)
class Layer:
    cells: dict[str, CellType] = field(default_factory=dict)
    subshell: bool = False
    """A subshell's own layer: a write that finds no cell creates one here."""
    call: bool = False
    """The layer of a function's call: where its exports go."""
    inherited: dict[str, CellType] = field(default_factory=dict)
    """In a subshell's own layer, the body's locals that were variables when it started.
    One that has a value comes before ``cells``; one that has none says nothing."""
    originals: dict[str, object] = field(default_factory=dict)
    """For each cell that is a copy of a session global (a subshell's), the global's
    object when the copy was made: the cell counts only while ``namespace`` still holds
    it, so that the new value of a `global X` and `X = …` shows."""
    namespace: Mapping[str, object] = field(default_factory=dict)
    """The session's globals, for ``originals``."""
    locals: dict[str, tuple[CellType, CellType]] = field(default_factory=dict)
    """In a subshell's own layer and its copies, the body's locals: for each, the
    body's own cell, and the cell that this layer's shell has (the same, or a copy)."""
    sourced: "Sourced | None" = None
    """In a subshell's own layer, the globals of the files that it sources."""
    counted: bool = field(default=False, init=False)
    closed: bool = field(default=False, init=False)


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


def count(layer: Layer) -> None:
    """Count ``layer``, a pushed one, once it has a cell or sourced files; a
    subshell's once it has one of a name that has a global (no shell or process one)."""
    if layer.counted:
        return
    if layer.sourced is not None:
        pass
    elif layer.subshell:
        names = (*layer.cells, *layer.inherited)
        if all(map(is_shell_name, names)):
            return
    elif not layer.cells:
        return
    _Count.change(layer, True)


@contextmanager
def pushed(layer: Layer) -> Iterator[Layer]:
    """``layer`` innermost while the body runs."""
    STACK.set((*STACK.get(), layer))
    try:
        count(layer)
        yield layer
    finally:
        # not `reset`: generators may leave their blocks out of order
        STACK.set(tuple(other for other in STACK.get() if other is not layer))
        layer.closed = True
        _Count.change(layer, False)


def forked(
    shell: Mapping[str, object], session: "Variables | None" = None
) -> tuple[Layer, ...]:
    """The layers of a subshell that starts now: a base layer with a copy of each of
    ``session``'s ``lists``, if it has some; a copy of each layer of now (new cells,
    ``copied`` values); then its own, which starts with ``shell``, the shell and process
    variables of the store, by value, and with a copy of what the files sourced around
    it bound."""
    copies = tuple(map(_copy, STACK.get()))
    # a name that a layer holds stays there: `del` uncovers the store's
    held = {name for layer in copies for name in layer.cells}
    values = {n: CellType(copied(v)) for n, v in shell.items() if n not in held}
    own = Layer(values, subshell=True)
    if (around := sourced()) is not None:
        own.sourced = around.forked()
    if session is None or not (lists := session.lists()):
        return (*copies, own)
    base = Layer(
        {n: CellType(copied(typed)) for n, (_, typed) in lists.items()},
        subshell=True,
        originals={n: original for n, (original, _) in lists.items()},
        namespace=session.session_namespace,
    )
    # outermost: a caller's export of the name wins, and `del $X` of it uncovers this
    return (base, *copies, own)


@contextmanager
def entered(layers: tuple[Layer, ...]) -> Iterator[Layer]:
    """The body runs on ``layers``, those of a subshell (``forked``), instead of the
    thread's; gives the subshell's own."""
    outer = STACK.get()
    STACK.set(layers)
    try:
        for layer in layers:
            count(layer)
        yield layers[-1]
    finally:
        # a generator may have left a block of an outer layer meanwhile
        STACK.set(tuple(layer for layer in outer if not layer.closed))
        for layer in layers:
            _Count.change(layer, False)


@contextmanager
def pushed_subshell(
    shell: Mapping[str, object], session: "Variables | None" = None
) -> Iterator[Layer]:
    """``entered`` the layers of a subshell of the calling thread (``forked``)."""
    with entered(forked(shell, session)) as own:
        yield own


def _copy(layer: Layer) -> Layer:
    """``layer`` as a subshell that starts now has it."""
    cells = {name: CellType(copied(value_of(cell))) for name, cell in _cells(layer)}
    originals = {
        name: original
        for name, original in list(layer.originals.items())
        # not where an inherited local is what is copied
        if name in cells and _cell(layer, name) is layer.cells.get(name)
    }
    body = {}
    for name, (lexical, cell) in list(layer.locals.items()):
        if (value := value_of(cell)) is not DELETED:
            # one cell for the two where the local is the variable
            shared = cells.get(name) if _cell(layer, name) is cell else None
            body[name] = (lexical, CellType(value) if shared is None else shared)
    return Layer(
        cells,
        subshell=layer.subshell,
        call=layer.call,
        originals=originals,
        namespace=layer.namespace,
        locals=body,
    )


def _target() -> Layer | None:
    """Where an export goes: the layer of the running call, or that of the subshell
    started since, which its cells must not leave."""
    return next((x for x in reversed(STACK.get()) if x.call or x.subshell), None)


def has_export_layer() -> bool:
    return _target() is not None


@contextmanager
def without(name: str, cell: CellType) -> Iterator[None]:
    """The body reads ``name`` as if the running call had not exported ``cell``."""
    layer = _target()
    if layer is None or layer.cells.get(name) is not cell:
        yield
        return
    del layer.cells[name]
    try:
        yield
    finally:
        layer.cells[name] = cell


def export(name: str, cell: CellType) -> None:
    """Put ``cell``, a local's, in the layer of the running call (``_target``)."""
    layer = _target()
    assert layer is not None  # the compiler gives the function one (``exports``)
    layer.cells[name] = cell
    layer.originals.pop(name, None)
    layer.inherited.pop(name, None)
    count(layer)


def inherit(name: str, cell: CellType, inherited: bool = True) -> None:
    """``cell`` is the local ``name`` of the body of the running subshell; with
    ``inherited``, it is the variable of that name."""
    own = own_layer()
    assert own is not None  # a subshell's body runs in one
    own.locals[name] = (cell, cell)
    if inherited:
        own.inherited[name] = cell
        count(own)


def local_cell(name: str) -> CellType | None:
    """The cell of the innermost body's local ``name``, empty or not."""
    for layer in reversed(STACK.get()):
        if (found := layer.locals.get(name)) is not None:
            return found[1]
    return None


def copy_of_local(name: str, lexical: CellType) -> CellType | None:
    """What the running shell has for the body's local ``name`` whose cell is
    ``lexical``."""
    for layer in reversed(STACK.get()):
        found = layer.locals.get(name)
        if found is not None and found[0] is lexical:
            return found[1]
    return None


def sourced() -> "Sourced | None":
    """The namespace of the sourced files of the running shell, if it is a subshell
    that has one."""
    for layer in reversed(STACK.get()):
        if layer.sourced is not None:
            return layer.sourced
    return None


def sourced_item(name: str) -> object:
    """What a sourced file of the running subshell gave ``name``; ``KeyError``."""
    found = sourced()
    if found is None:
        raise KeyError(name)
    return found.held(name)


def unset(name: str) -> None:
    """What follows `del` of a local of a subshell's body: an inherited one, which has
    no value any more, is unset rather than silent."""
    own = own_layer()
    if own is not None and name in own.inherited:
        own.cells[name] = own.inherited.pop(name)
        own.originals.pop(name, None)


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


def value_of(cell: CellType) -> object:
    """``DELETED`` for an empty cell."""
    try:
        return cell.cell_contents
    except ValueError:  # a local without a value
        return DELETED


def _cell(layer: Layer, name: str) -> CellType | None:
    """What ``layer`` holds for ``name``."""
    if layer.inherited:
        cell = layer.inherited.get(name)
        if cell is not None and value_of(cell) is not DELETED:
            return cell
    original = layer.originals.get(name)  # never None: a container
    if original is not None and layer.namespace.get(name) is not original:
        return None  # the copy of a global that has been replaced since
    return layer.cells.get(name)


def _cells(layer: Layer) -> Iterator[tuple[str, CellType]]:
    """``_cell`` for every name that ``layer`` holds."""
    for name, cell in list(layer.cells.items()):
        if name not in layer.originals or _cell(layer, name) is cell:
            yield name, cell
    for name, cell in list(layer.inherited.items()):
        if value_of(cell) is not DELETED:
            yield name, cell


def find(name: str) -> CellType | None:
    """The innermost cell of ``name``."""
    # xonsh reads hundreds of unset names per command: no call per layer
    for layer in reversed(STACK.get()):
        if name in layer.cells or name in layer.inherited:
            cell = _cell(layer, name)
            if cell is not None:
                return cell
    return None


def lookup(name: str) -> object:
    """What the layers hold for ``name``, ``DELETED`` included (an empty cell too);
    ``KeyError`` when they say nothing."""
    cell = find(name)
    if cell is None:
        raise KeyError(name)
    return value_of(cell)


def hides(name: str) -> bool:
    """Whether a read of the global ``name`` is the layers' to answer: they hold it,
    or it is unset there and no builtin, or a sourced file of the subshell gave it."""
    # every global read under an export comes here, most often for a name that no
    # layer has: that answer first, at the least cost
    for layer in STACK.get():
        if name in layer.cells or name in layer.inherited:
            cell = find(name)  # None: inherited, and not assigned yet
            if cell is None:
                return False
            return name not in vars(builtins) or value_of(cell) is not DELETED
        if layer.sourced is not None and layer.sourced.holds(name):
            cell = find(name)
            if cell is None or name not in vars(builtins):
                return True
            return value_of(cell) is not DELETED
    return False


def visible() -> dict[str, object]:
    """``lookup`` for every name the layers say something about."""
    found: dict[str, object] = {}
    for layer in STACK.get():
        for name, cell in _cells(layer):
            found[name] = value_of(cell)
    return found


def names() -> dict[str, None]:
    """The keys of ``visible``, at less cost: xonsh takes the length of the
    environment for each entry of `$PATH` that it expands."""
    found: dict[str, None] = {}
    for layer in STACK.get():
        if layer.originals:
            found.update((n, None) for n, _ in _cells(layer))
            continue
        found.update(dict.fromkeys(layer.cells))
        if layer.inherited:
            found.update((n, None) for n, c in _cells(layer) if n in layer.inherited)
    return found


def own_layer() -> Layer | None:
    """The layer of the innermost subshell."""
    for layer in reversed(STACK.get()):
        if layer.subshell:
            return layer
    return None


def in_subshell() -> bool:
    return own_layer() is not None


def assign_cell(name: str, value: object) -> bool:
    """Assign the innermost cell of ``name``; False when there is none."""
    for layer in reversed(STACK.get()):
        if (cell := _cell(layer, name)) is not None:
            cell.cell_contents = value
            # what a subshell writes is its own, whatever becomes of the global
            layer.originals.pop(name, None)
            return True
    return False


def write(name: str, value: object) -> bool:
    """``assign_cell``; else, in a subshell, what its sourced files bound or its
    body's local is written, or a cell of its own is made. False outside one: the
    store is to be written."""
    if assign_cell(name, value):
        return True
    own = own_layer()
    if own is None:
        return False
    cell = CellType(value)
    if own.sourced is not None:  # as a session's global, or the body's local
        if own.sourced.assign(name, value):
            return True
        if (local := local_cell(name)) is not None:
            local.cell_contents = value
            cell = local
    own.cells[name] = cell
    own.originals.pop(name, None)
    count(own)
    return True


def drop_deleted(name: str) -> None:
    """``name`` is no more unset by the running subshell itself."""
    own = own_layer()
    if own is None or (cell := own.cells.get(name)) is None:
        return
    if value_of(cell) is DELETED:
        del own.cells[name]


def empty(cell: CellType) -> None:
    """Take the value of ``cell``, if it has one."""
    if value_of(cell) is not DELETED:
        del cell.cell_contents


def keep_copy(
    name: str, value: object, original: object, namespace: Mapping[str, object]
) -> None:
    """In the innermost subshell's own layer, when no cell counts for ``name``:
    ``value``, a copy of ``original``, the global that ``namespace`` holds."""
    own = own_layer()
    assert own is not None  # the caller is in a subshell
    own.cells[name] = CellType(value)
    own.originals[name] = original
    own.namespace = namespace
    count(own)


def remove(name: str) -> bool:
    """``del`` as ``write`` assigns, from the innermost layer out. A function's export
    is dropped from its layer (in a subshell, from the copy), and what is under it
    shows again. At a subshell's layer that has the name, or when no layer has it, the
    innermost subshell's own layer gets ``DELETED``; False when there is none."""
    for layer in reversed(STACK.get()):
        if _cell(layer, name) is not None:
            if layer.subshell:
                break
            del layer.cells[name]
            return True
    return unset_in_subshell(name)


def unset_in_subshell(name: str) -> bool:
    """``name`` is unset for the rest of the innermost subshell, whatever is below;
    False outside one."""
    own = own_layer()
    if own is None:
        return False
    if own.sourced is not None:  # no more bound, by a file or by the body
        own.sourced.discard(name)
        if (local := local_cell(name)) is not None:
            empty(local)
    own.inherited.pop(name, None)
    own.originals.pop(name, None)
    own.cells[name] = CellType(DELETED)
    count(own)
    return True


def copied(value: object) -> object:
    """What ``value`` is now, for a later change in place (`$PATH.append(…)`) not to
    reach it: a copy of a mutable container, any other value itself (strings, numbers
    and paths cannot change; copying every variable took 9 ms). ``copy.copy`` is not
    enough: xonsh's `EnvPath` shares its list with its copy."""
    if isinstance(value, MUTABLE):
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

    def check_env(self, name: str, value: object) -> None: ...

    def env_str(self, name: str) -> str | None: ...

    def env_text(self, name: str, value: object) -> str | None: ...

    def env_value(self, name: str) -> object: ...

    def env_typed(self, name: str, value: object) -> object: ...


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
    local: what the layers, a `swap` or a `NAME=v` say; else the running shell's
    global (``namespace``: the session's, under what a subshell's sourced files bound);
    else the environment (builtins are never in it). Writes go to the environment,
    which assigns a global of that name (``assign``). Iteration lists the environment:
    a global that is not exported is reached by its name only.

    The globals that are environment variables are those flagged, and every global
    whose name is set in the store. The namespace stays the one home of their values,
    so every way of binding a name counts. A library's globals are not the session's:
    they stay private to it."""

    def __init__(self, namespace: dict[str, Any], store: Store) -> None:
        self.session_namespace = namespace
        self.store = store
        self.flagged: set[str] = set()

    @property
    def namespace(self) -> dict[str, Any]:
        """The globals of the running shell."""
        found = sourced()
        return self.session_namespace if found is None else found

    def flags(self) -> set[str]:
        """The names that `export` or a write through the environment flagged."""
        found = sourced()
        return self.flagged if found is None else self.flagged | found.flagged

    def is_exported(self, name: str) -> bool:
        """Whether a global of this name is an environment variable."""
        return not _private(name) and (
            name in self.flags() or name in self.store.global_env
        )

    def _unexported(self, name: object) -> bool:
        """Whether `$name` is a global that the environment does not have: one that
        is not exported and that nothing above the globals hides."""
        if not isinstance(name, str) or name not in self.namespace:
            return False
        if STORE_ONLY.get() or self.is_exported(name) or is_shell_name(name):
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
        self.store.check_env(name, value)
        self.store.env[name] = value

    def __delitem__(self, name: str) -> None:
        if self._unexported(name):
            if not unset_in_subshell(name):  # a subshell keeps the global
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

    def lists(self) -> dict[str, tuple[object, object]]:
        """The exported globals that can change in place and that no layer holds: what
        a subshell starts with a copy of. For each, the global's object and its value as
        the environment types it, which the main thread makes the global."""
        main = threading.current_thread() is threading.main_thread()
        found: dict[str, tuple[object, object]] = {}
        session, files = self.session_namespace, sourced()
        for name, value in self._exported_in(session).items():
            if not isinstance(value, MUTABLE) or find(name) is not None:
                continue
            if files is not None and files.binds(name):  # ``Sourced.forked``
                continue
            try:
                typed = self.store.env_typed(name, value)
            except Exception:  # it does not show in the environment (``xonsh_env``)
                typed = value
            if main and session.get(name, _MISSING) is value:
                session[name] = typed
            found[name] = (typed if main else value, typed)
        return found

    def lookup(self, name: str) -> object:
        """The value of the global ``name`` if it is exported, else ``KeyError``."""
        # most variables are no global: that answer first, at the least cost
        if name not in self.namespace or not self.is_exported(name):
            raise KeyError(name)
        return self.namespace[name]

    def exported(self) -> Mapping[str, object]:
        """``lookup`` for every global that is exported."""
        return self._exported_in(self.namespace)

    def _exported_in(self, namespace: Mapping[str, object]) -> dict[str, object]:
        found: dict[str, object] = {}
        # copies: another thread may write meanwhile
        for name in (*list(self.store.global_env), *list(self.flags())):
            value = namespace.get(name, _MISSING)
            if value is not _MISSING and not _private(name):
                found[name] = value
        return found

    def assign(self, name: str, value: object) -> bool:
        """A write through the environment: when the session has a global ``name``,
        assigns and flags it; else False, and the store is to be written."""
        if _private(name) or name not in self.namespace:
            return False
        self.namespace[name] = value
        self.flagged.add(name)
        return True

    def export(self, name: str, local: Callable[[], object] | None = None) -> None:
        """`export NAME` where no local is ``name``: the global is flagged; a name
        that only the environment has, a caller's export included, needs nothing.

        In a subshell, the current value is copied into its layer instead: that of
        ``local`` when ``name`` is a local of a function around the body. A local of
        the body exports its cell, and a name that a sourced file bound is flagged, as
        the session's global is."""
        own = own_layer()
        if own and (cell := find(name)) is not None and value_of(cell) is not DELETED:
            return
        files = sourced()
        if local is not None:
            if files is None or name not in files.assigned:  # else it is the variable
                value = local()
                self.store.check_env(name, value)
                write(name, copied(value))
        elif own and (body := local_cell(name)) is not None:
            if (value := value_of(body)) is not DELETED:
                self.store.check_env(name, value)
            own.cells[name] = body
            own.originals.pop(name, None)
            count(own)
        elif files is not None and files.binds(name):
            self.store.check_env(name, files[name])
            files.flagged.add(name)
        elif not _private(name) and name in self.namespace:
            self.store.check_env(name, self.namespace[name])
            if own:
                write(name, copied(self.namespace[name]))
            else:
                self.flagged.add(name)
        elif name not in self.store.env:
            raise NameError(f"name {name!r} is not defined")

    def inherited(self, name: str) -> bool:
        """Whether ``name`` is a variable: set in a layer or in the environment, or
        an exported global."""
        try:
            return lookup(name) is not DELETED
        except KeyError:
            return (
                (name in self.flags() and name in self.namespace)
                or name in self.store.global_env
                or self.store.env_overridden(name)
            )

    def remove(self, name: str) -> bool:
        """`del` through the environment: an exported global is deleted and its flag
        dropped; then the caller removes the name from the store. Else False."""
        if name not in self.namespace or not self.is_exported(name):
            return False
        self.namespace.pop(name, None)
        self.flagged.discard(name)
        return True

    def unset(self, name: str) -> None:
        """What follows Python's `del` of the global ``name``: it is no variable
        any more. Nothing to do in a sourced namespace, which has seen it."""
        if not _private(name) and sourced() is None:
            self.flagged.discard(name)
            self.store.delete_global_env(name)

    def retype(self, name: str, old: object, new: object) -> None:
        """The global ``name``, still ``old``, becomes ``new``: the same variable,
        typed as the environment types it."""
        if self.namespace.get(name, _MISSING) is old:
            self.namespace[name] = new


class Builtins(dict[str, Any]):
    """The ``__builtins__`` of the namespace: Python's builtins, then the variables
    that are set, so that a bare name reaches one (`print(HOME)`), also in functions,
    lambdas, comprehensions and class bodies.

    It is a copy of ``builtins`` without `_` (the last value displayed, which
    changes), with xoxo's `map` and `filter` (``runtime.curried``). A builtin *added*
    later is found; one *replaced* later (``builtins.open = …``) is not seen by xoxo
    code."""

    def __init__(self, variable: Callable[[str], object]) -> None:
        """``variable``: the value of a variable that is set, else ``KeyError``."""
        super().__init__(vars(builtins))
        self.pop("_", None)
        self.update(CURRIED)
        self._variable = variable

    def __missing__(self, name: str) -> object:
        try:
            return vars(builtins)[name]
        except KeyError:
            return self._variable(name)
