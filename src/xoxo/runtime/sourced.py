"""The globals of the files that a subshell sources: its `source` binds there, not in
the session's namespace (``Sourced``, a field of the subshell's own layer)."""

from collections.abc import Iterator
from typing import Any

from xoxo.runtime import variables
from xoxo.runtime.variables import DELETED, Builtins, Variables

__all__ = ["Sourced", "source_namespace"]

_OWN_ITEMS = ("__builtins__", "__xoxo_n__")  # each instance's own


def _plain(name: str) -> bool:
    """A name that no variable of the shell stands for."""
    return name == "_" or (name.startswith("__") and name.endswith("__"))


class Sourced(dict[str, Any]):
    """A file that a subshell sources, and the functions that it defines, run with
    this dict as their globals, laid over the body and the session: its own items are
    what they bound, plus `__builtins__` and `__xoxo_n__` (code there always asks the
    layers). Another name is looked up in the layers, then among the body's locals,
    then in the session's namespace; `in`, `get` and iteration answer for them all.

    Python calls ``__missing__`` and, from module-level code, ``__setitem__`` and
    ``__delitem__``. A function's `global` writes and deletes the items themselves.

    Known limits:

    - A function defined *outside* the subshell that does `global n; n = …` writes the
      session's `n`, and does not see its own write if a file bound `n` in the
      subshell. So does a function of an outer subshell's file in a nested one.
    - A function's `global n` does not reach a local `n` of the body, nor a `$n` that
      the subshell had set.
    - `:=` in a comprehension of the file does not reach the body's local of that
      name.
    - In a class body of a file, a builtin comes before a session's global that has
      its name.
    """

    def __init__(self, session: Variables) -> None:
        def variable(name: str) -> object:
            """For a class body, which goes from the items to the builtins."""
            try:
                return self[name]
            except KeyError:
                return session.store.env_value(name)

        super().__init__(__builtins__=Builtins(variable), __xoxo_n__=1)
        self.session = session
        self.flagged: set[str] = set()
        self.assigned: set[str] = set()
        """The items that a `$NAME = …` wrote: it comes before a local around."""
        self.of_body: set[str] = set()
        """The body's locals that a file assigned: the functions called there see
        them too."""
        self.around: frozenset[str] = frozenset()
        """What the subshells around this one had bound when it started."""

    def binds(self, name: str) -> bool:
        """Whether ``name`` is an item: a file bound it."""
        return dict.__contains__(self, name)

    def holds(self, name: str) -> bool:
        """Whether a read of the global ``name`` is answered from here: it is an item,
        or a local of the body that a file assigned."""
        if dict.__contains__(self, name):
            return True
        if name not in self.of_body:
            return False
        cell = variables.local_cell(name)
        return cell is not None and variables.value_of(cell) is not DELETED

    def held(self, name: str) -> object:
        """What ``holds`` answers for; ``KeyError``."""
        if dict.__contains__(self, name) or self.holds(name):
            return self[name]
        raise KeyError(name)

    def forked(self) -> "Sourced":
        """What a subshell of this one starts with: the same items, a copy of those
        that are exported."""
        found = Sourced(self.session)
        for name, value in list(dict.items(self)):
            if name in _OWN_ITEMS:
                continue
            exported = self.session.is_exported(name)
            dict.__setitem__(
                found, name, variables.copied(value) if exported else value
            )
        found.flagged = set(self.flagged)
        found.assigned = set(self.assigned)
        found.of_body = set(self.of_body)
        found.around = frozenset(dict.keys(found))
        return found

    def assign(self, name: str, value: object) -> bool:
        """`$NAME = value` of what a file bound, which exports it, as a write through
        the environment does a session's global; False when no file bound it."""
        if not self.binds(name):
            return False
        dict.__setitem__(self, name, value)
        self.flagged.add(name)
        self.assigned.add(name)
        return True

    def discard(self, name: str) -> None:
        """No file binds ``name`` any more."""
        dict.pop(self, name, None)
        self.flagged.discard(name)
        self.assigned.discard(name)

    def __missing__(self, name: str) -> object:
        cell = variables.find(name)
        if cell is None:
            cell = variables.local_cell(name)
            if cell is None or variables.value_of(cell) is DELETED:
                return self.session.session_namespace[name]
        value = variables.value_of(cell)
        if value is DELETED:
            raise KeyError(name)
        return value

    def __setitem__(self, name: str, value: object) -> None:
        if not _plain(name):
            variables.drop_deleted(name)  # `del h`, then `def h`: not a variable
            if variables.assign_cell(name, value):
                dict.pop(self, name, None)
                return
            if (local := variables.local_cell(name)) is not None:
                local.cell_contents = value
                dict.pop(self, name, None)
                self.of_body.add(name)
                return
        dict.__setitem__(self, name, value)

    def __delitem__(self, name: str) -> None:
        if _plain(name):
            dict.__delitem__(self, name)
            return
        if name not in self:
            raise KeyError(name)
        # what would show again below has to be marked as unset
        if (
            name in self.session.session_namespace
            or name in self.around
            or self.session.inherited(name)
        ):
            variables.unset_in_subshell(name)
            return
        self.discard(name)
        if (local := variables.local_cell(name)) is not None:
            variables.empty(local)

    def __contains__(self, name: object) -> bool:
        try:
            self[name]  # type: ignore[index]
        except KeyError:
            return False
        return True

    def get(self, name: str, default: Any = None) -> Any:
        try:
            return self[name]
        except KeyError:
            return default

    def __iter__(self) -> Iterator[str]:
        found = dict.fromkeys(self.session.session_namespace)
        found.update(dict.fromkeys(variables.visible()))
        for layer in variables.STACK.get():
            found.update(dict.fromkeys(layer.locals))
        found.update(dict.fromkeys(dict.keys(self)))
        return (name for name in found if name in self)

    def keys(self) -> Any:
        return dict.fromkeys(self).keys()


def source_namespace(session: Variables) -> dict[str, Any]:
    """Where a sourced file runs: the session's namespace; in a subshell, its own
    ``Sourced``, made if there is none."""
    own = variables.own_layer()
    if own is None:
        return session.session_namespace
    if own.sourced is None:
        own.sourced = Sourced(session)
        variables.count(own)
    return own.sourced
