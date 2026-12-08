"""Patches of xonsh's ``Env``: its variable patterns without a scan of every variable
(T25.2, decision 151), and a path variable assigned a value that refers to itself.

Reserved to the backend, which imports it for its effect: ``Env._find_var_pattern`` is
replaced by a version that gives the same answer for every key.

xonsh's method looks at every value of the environment and every default variable
(159, two of them a ``VarPattern``) each time a variable outside the defaults is set,
read through its type or detyped: several calls per write, and ``Env()`` pays it for
each inherited variable. This version scans

- the defaults that are a pattern only: a cached list, dropped when ``_vars`` changes
  (``_Vars`` is a ``dict`` that says so);
- the values of ``_d`` only when a ``VarPattern`` was stored in one at some point
  (``InternalEnvironDict._may_hold_pattern``, set by every method that stores a value;
  never cleared, so a cache is never stale for a thread: a pattern stored by any thread,
  global or thread-local, turns the scan on for all).

`tests/backend/test_xonsh_compat.py` fails when xonsh's method, the dict's methods or
``Env._vars`` writers change, and run the original method against this one.
"""

import os
import threading
from collections.abc import Mapping
from typing import Any

from xonsh.environ import Env, EnvPath, InternalEnvironDict, VarPattern

__all__ = ["install"]


class _Vars(dict[str, Any]):
    """``Env._vars`` that knows its defaults that are a ``VarPattern``.

    Every writer holds a lock for the write and the invalidation together, and so does
    the computation of the list: a list computed while a write is under way cannot be
    stored after that write's invalidation. A reader that finds a list cached before a
    write simply read before the write."""

    _patterns: tuple[tuple[str, VarPattern], ...] | None = None
    _guard = threading.RLock()

    def patterns(self) -> tuple[tuple[str, VarPattern], ...]:
        found = self._patterns
        if found is None:
            with self._guard:
                found = self._patterns
                if found is None:
                    found = tuple(
                        (name, var.default)
                        for name, var in self.items()
                        if isinstance(var.default, VarPattern)
                    )
                    self._patterns = found
        return found

    def __setitem__(self, key: str, value: Any) -> None:
        with self._guard:
            super().__setitem__(key, value)
            self._patterns = None

    def __delitem__(self, key: str) -> None:
        with self._guard:
            super().__delitem__(key)
            self._patterns = None

    def pop(self, *args: Any) -> Any:
        with self._guard:
            try:
                return super().pop(*args)
            finally:
                self._patterns = None

    def popitem(self) -> tuple[str, Any]:
        with self._guard:
            try:
                return super().popitem()
            finally:
                self._patterns = None

    def clear(self) -> None:
        with self._guard:
            super().clear()
            self._patterns = None

    def update(self, *args: Any, **kwargs: Any) -> None:
        with self._guard:
            try:
                super().update(*args, **kwargs)
            finally:
                self._patterns = None

    def setdefault(self, key: str, default: Any = None) -> Any:
        with self._guard:
            try:
                return super().setdefault(key, default)
            finally:
                self._patterns = None

    def __ior__(self, other: Any) -> "_Vars":  # type: ignore[override,misc]
        self.update(other)
        return self


class _TrackedVars:
    """``Env._vars``, always a ``_Vars``: the dict ``Env.__init__`` assigns is wrapped
    when it is assigned, before any thread can see the environment, so no write goes
    to a dict that is replaced afterwards."""

    def __get__(self, env: Any, owner: Any = None) -> Any:
        if env is None:
            return self
        found = env.__dict__["_vars"]
        if type(found) is not _Vars:  # an Env made before the install
            found = env.__dict__["_vars"] = _Vars(found)
        return found

    def __set__(self, env: Any, value: Any) -> None:
        env.__dict__["_vars"] = value if type(value) is _Vars else _Vars(value)


def _find_var_pattern(self: Env, key: str) -> Any:
    """xonsh's ``Env._find_var_pattern``: the same order, the same answers."""
    d = self._d
    if d._may_hold_pattern:
        for val in d.values():
            if isinstance(val, VarPattern) and val.match(key):
                return val.to_var()
    for name, pattern in self._vars.patterns():
        if name not in d and pattern.match(key):
            return pattern.to_var()
    return None


def _storing(original: Any, values: Any) -> Any:
    """``original`` (a method of ``InternalEnvironDict`` that stores values), after it
    records that a ``VarPattern`` may be among them. ``values(args)`` gives the values,
    or ``None`` when it cannot tell without consuming them (taken as a yes)."""

    def method(self: InternalEnvironDict, *args: Any) -> Any:
        if not self._may_hold_pattern:
            stored = values(args)
            if stored is None or any(isinstance(v, VarPattern) for v in stored):
                self._may_hold_pattern = True
        return original(self, *args)

    method.__name__ = original.__name__
    method.__doc__ = original.__doc__
    return method


def _without_self_reference(key: str, new: Any, old: Any) -> Any:
    """``new`` for the path variable ``key``, where each entry that is only a
    reference to ``key`` (`$PATH`, `${PATH}`) is replaced by the entries ``old`` holds
    (T35.2, decision 195). xonsh keeps the entry and expands it at each read, which
    refers to itself forever (``RecursionError``)."""
    if isinstance(new, str):
        entries = new.split(os.pathsep)
    elif isinstance(new, list | tuple):
        entries = list(new)
    else:
        return new
    own = (f"${key}", f"${{{key}}}")
    if not any(isinstance(entry, str) and entry in own for entry in entries):
        return new
    kept = list(old._l)  # the entries as stored, not expanded
    return [
        part
        for entry in entries
        for part in (kept if isinstance(entry, str) and entry in own else [entry])
    ]


def _set_item(original: Any) -> Any:
    def method(self: Env, key: str, val: Any, *args: Any, **kwargs: Any) -> Any:
        old = self._d.get(key) if isinstance(key, str) else None
        if isinstance(old, EnvPath):
            val = _without_self_reference(key, val, old)
        return original(self, key, val, *args, **kwargs)

    method.__name__ = original.__name__
    method.__doc__ = original.__doc__
    return method


def install() -> None:
    """Replace the method, and the storing methods of the dict; once."""
    if getattr(Env, "_xoxo_patterns", False):
        return
    cls = InternalEnvironDict
    cls._may_hold_pattern = False
    cls.__setitem__ = _storing(cls.__setitem__, lambda a: a[1:2])
    cls.set_locally = _storing(cls.set_locally, lambda a: a[1:2])
    cls.set_local_overrides = _storing(cls.set_local_overrides, lambda a: a[0].values())
    # ChainMap's `|=` updates the local map directly.
    cls.__ior__ = _storing(
        cls.__ior__,
        lambda a: a[0].values() if isinstance(a[0], Mapping) else None,
    )
    Env._set_item = _set_item(Env._set_item)
    Env._vars = _TrackedVars()
    Env._xonsh_find_var_pattern = Env._find_var_pattern
    Env._find_var_pattern = _find_var_pattern
    Env._xoxo_patterns = True


install()
