"""Patches of xonsh's ``Env``:

- its variable patterns without a scan of every variable (T25.2, decision 151);
- a path variable assigned a value that refers to itself;
- xoxo's layers (``runtime.variables``, decision 207) between its thread-local
  variables and its global ones, for reads, writes and what children get;
- no key left in the thread-local variables after a ``swap``.

Reserved to the backend, which imports it for its effect.

``Env._find_var_pattern`` is replaced by a version that gives the same answer for every
key.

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

`tests/backend/test_xonsh_compat.py` fails when a replaced method, the dict's class or
``Env._vars`` writers change, and `test_xonsh_env.py` runs the original
``_find_var_pattern`` against this one.
"""

import contextlib
import os
import threading
from collections.abc import Iterator, Mapping
from typing import Any

from xonsh.environ import Env, EnvPath, InternalEnvironDict, VarPattern

import xoxo.runtime.variables as variables

__all__ = ["detyped_value", "install"]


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
    (T35.2). xonsh keeps the entry and expands it at each read, which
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


# --- the layers ------------------------------------------------------------------


class _Live(Mapping[str, object]):
    """The thread's layers as one of the maps of the environment's dict."""

    def __getitem__(self, key: str) -> object:
        value = variables.lookup(key)
        return Env.DELETE_VAR if value is variables.DELETED else value

    def __iter__(self) -> Iterator[str]:
        return iter(variables.visible())

    def __len__(self) -> int:
        return len(variables.visible())


LIVE = _Live()


def _maps(self: InternalEnvironDict) -> list[Mapping[str, object]]:
    return [self._local, LIVE, self._global]


def _setitem(self: InternalEnvironDict, key: str, value: object) -> None:
    # The thread-local layer first: `NAME=v cmd` wins over an export.
    local = self._local
    if key in local:
        local[key] = value
    elif not variables.write(key, value):
        self._global[key] = value


def _delitem(self: InternalEnvironDict, key: str) -> None:
    local = self._local
    if key in local:
        del local[key]
    elif not variables.remove(key):
        del self._global[key]


def _pop(self: InternalEnvironDict, key: str, *default: object) -> object:
    local = self._local
    if key in local:
        return local.pop(key)
    value = self.get(key, Env.DELETE_VAR)
    if value is not Env.DELETE_VAR and variables.remove(key):
        return value
    if key in LIVE:  # unset by a layer: the store's value is not there to take
        if default:
            return default[0]
        raise KeyError(key)
    return self._global.pop(key, *default)


# --- what children get -----------------------------------------------------------


def _text(env: Env, key: str, value: object) -> str | None:
    """``value`` as ``Env.detype`` gives it to a child; None when it gives none."""
    if value is Env.DELETE_VAR:
        return None
    detyper = env.get_detyper(key)
    if detyper is None:
        return None
    try:
        return detyper(value)  # type: ignore[no-any-return]
    except Exception as exc:
        raise RuntimeError(f"Error during detyping ${key}: {exc}") from exc


def _detype(self: Env) -> dict[str, str]:
    """xonsh's ``Env.detype``, where the copy it keeps holds the global variables only.
    The layers, the thread-local variables and the overlays are added to it at each
    call, so that one of them does not cost a new copy (14 ms).

    Only the main thread stores the copy: a thread that builds it while a write happens
    would store it after the write dropped it, and the next reads would miss that write
    (the REPL's `xoxo-warm` thread read the environment while a `source` set a
    variable: `$X is not set`, T17.0f). Any thread reads a stored one."""
    base: dict[str, str] | None = self._detyped
    if base is None:
        base = {}
        for key, value in dict(self._d._global).items():
            name = key if isinstance(key, str) else str(key)
            text = _text(self, name, value)
            if text is not None:
                base[name] = text
        if threading.current_thread() is threading.main_thread():
            self._detyped = base
    over: dict[str, object] = dict(LIVE)
    over.update(self._d._local)
    for overlay in self._overlay_stack:
        over.update(overlay)
    if not over:
        return base
    result = dict(base)
    for key, value in over.items():
        name = key if isinstance(key, str) else str(key)
        text = _text(self, name, value)
        if text is None:
            result.pop(name, None)
        else:
            result[name] = text
    return result


def detyped_value(env: Env, name: str) -> str | None:
    """``env.detype().get(name)``, without detyping the other variables."""
    for overlay in reversed(env._overlay_stack):
        if name in overlay:
            return _text(env, name, overlay[name])
    try:
        value = env._d[name]
    except KeyError:
        return None
    return _text(env, name, value)


def _unpinning(original: Any) -> Any:
    """``Env.swap`` that leaves no key in the thread-local variables: xonsh puts the
    value it found back there, where it would hide what is set afterwards."""

    @contextlib.contextmanager
    def swap(
        self: Env, other: Any = None, overlay: Any = None, **kwargs: Any
    ) -> Iterator[Env]:
        local = self._d._local
        names = [*(other or ()), *kwargs]
        names += [  # a deprecated name sets its other one too
            var.sync for name in names if (var := self._vars.get(name)) and var.sync
        ]
        added = [name for name in names if name not in local]
        try:
            with original(self, other, overlay, **kwargs):
                yield self
        finally:
            for name in added:
                local.pop(name, None)

    swap.__doc__ = original.__doc__
    return swap


def install() -> None:
    """Replace the methods; once."""
    if getattr(Env, "_xoxo_patterns", False):
        return
    cls = InternalEnvironDict
    cls._may_hold_pattern = False
    cls.maps = property(_maps, cls.maps.fset)
    cls.__delitem__ = _delitem
    cls.pop = _pop
    cls.__setitem__ = _storing(_setitem, lambda a: a[1:2])
    cls.set_locally = _storing(cls.set_locally, lambda a: a[1:2])
    cls.set_local_overrides = _storing(cls.set_local_overrides, lambda a: a[0].values())
    # ChainMap's `|=` updates the local map directly.
    cls.__ior__ = _storing(
        cls.__ior__,
        lambda a: a[0].values() if isinstance(a[0], Mapping) else None,
    )
    Env._set_item = _set_item(Env._set_item)
    Env._xonsh_detype = Env.detype
    Env.detype = _detype
    Env._xonsh_swap = Env.swap
    Env.swap = _unpinning(Env.swap)
    Env._vars = _TrackedVars()
    Env._xonsh_find_var_pattern = Env._find_var_pattern
    Env._find_var_pattern = _find_var_pattern
    Env._xoxo_patterns = True


install()
