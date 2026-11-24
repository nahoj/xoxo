"""xonsh's variable patterns without a scan of every variable (T25.2, decision 151).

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

import threading
from collections.abc import Mapping
from typing import Any

from xonsh.environ import Env, InternalEnvironDict, VarPattern

__all__ = ["install"]

_lock = threading.Lock()


class _Vars(dict[str, Any]):
    """``Env._vars`` that knows its defaults that are a ``VarPattern``."""

    _patterns: tuple[tuple[str, VarPattern], ...] | None = None

    def patterns(self) -> tuple[tuple[str, VarPattern], ...]:
        found = self._patterns
        if found is None:
            found = tuple(
                (name, var.default)
                for name, var in self.items()
                if isinstance(var.default, VarPattern)
            )
            self._patterns = found
        return found

    def _changed(self) -> None:
        self._patterns = None

    def __setitem__(self, key: str, value: Any) -> None:
        self._changed()
        super().__setitem__(key, value)

    def __delitem__(self, key: str) -> None:
        self._changed()
        super().__delitem__(key)

    def pop(self, *args: Any) -> Any:
        self._changed()
        return super().pop(*args)

    def popitem(self) -> tuple[str, Any]:
        self._changed()
        return super().popitem()

    def clear(self) -> None:
        self._changed()
        super().clear()

    def update(self, *args: Any, **kwargs: Any) -> None:
        self._changed()
        super().update(*args, **kwargs)

    def setdefault(self, key: str, default: Any = None) -> Any:
        self._changed()
        return super().setdefault(key, default)

    def __ior__(self, other: Any) -> "_Vars":  # type: ignore[override,misc]
        self._changed()
        super().update(other)
        return self


def _tracked_vars(env: Env) -> _Vars:
    """``env._vars`` as a ``_Vars``: replaced once, at the first call (``Env.__init__``
    makes it, then writes the inherited variables, so that is within its own thread)."""
    found = env._vars
    if type(found) is not _Vars:
        with _lock:
            found = env._vars
            if type(found) is not _Vars:
                found = env._vars = _Vars(found)
    return found


def _find_var_pattern(self: Env, key: str) -> Any:
    """xonsh's ``Env._find_var_pattern``: the same order, the same answers."""
    d = self._d
    if d._may_hold_pattern:
        for val in d.values():
            if isinstance(val, VarPattern) and val.match(key):
                return val.to_var()
    for name, pattern in _tracked_vars(self).patterns():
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
    Env._xonsh_find_var_pattern = Env._find_var_pattern
    Env._find_var_pattern = _find_var_pattern
    Env._xoxo_patterns = True


install()
