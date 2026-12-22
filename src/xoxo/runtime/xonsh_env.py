"""Patches of xonsh's ``Env``, and of ``XSH.ctx``:

- its variable patterns without a scan of every variable (T25.2, decision 151);
- a path variable assigned a value that refers to itself;
- xoxo's layers (``runtime.variables``, decision 207), then the session's globals
  that are variables, between its thread-local variables and its global ones, for
  reads, writes and what children get;
- the text of a value for a child, or an error (``text_of``);
- no key left in the thread-local variables after a ``swap``;
- `XSH.ctx`, where xonsh runs a sourced file, is a subshell's own namespace in it.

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

import builtins
import contextlib
import os
import threading
from collections.abc import (
    Container,
    Iterator,
    Mapping,
)
from typing import Any

from xonsh.built_ins import XonshSession
from xonsh.environ import Env, EnvPath, InternalEnvironDict, VarPattern

import xoxo.runtime.process_variables as process
import xoxo.runtime.variables as variables
from xoxo.runtime.sourced import source_namespace
from xoxo.runtime.types import ExpansionError
from xoxo.syntax.shell_names import is_process_name

__all__ = ["as_typed", "bind", "check_texts", "detyped_value", "install", "text_of"]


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


# --- the layers and the session's globals ------------------------------------------


def _var_of(env: Env, name: str) -> Any:
    """The ``Var`` that xonsh registers ``name`` with or matches by a pattern, or
    None. ``Env._find_var_pattern`` reads every value of the environment, so it
    cannot be called while one is being read."""
    var = env._vars.get(name)
    if var is not None:
        return var
    stored = env._d._global
    if env._d._may_hold_pattern:
        for value in list(stored.values()):
            if isinstance(value, VarPattern) and value.match(name):
                return value.to_var()
    for key, pattern in env._vars.patterns():
        if key not in stored and pattern.match(name):
            return pattern.to_var()
    return None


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


def as_typed(env: Env, name: str, value: object) -> object:
    """``value`` as ``env`` types the variable ``name``: itself for a name without a
    type."""
    var = _var_of(env, name)
    if var is None or var.convert is None or var.validate(value):
        return value
    return var.convert(value)


def _changed_in_place(typed: object, value: object) -> bool:
    """Whether ``value`` must be replaced by ``typed`` for a change in place
    (`$PATH.append(…)`) to stay: a path written as a string or a list. On the main
    thread, or in a subshell, whose cells are its thread's own; the other threads only
    read."""
    if typed is value or not isinstance(value, str | list | tuple):
        return False
    if not isinstance(typed, variables.MUTABLE):
        return False
    return (
        threading.current_thread() is threading.main_thread() or variables.in_subshell()
    )


def _copy_in(key: str, value: object) -> object:
    """``value``, a mutable one copied into the running subshell's layer first."""
    kept = variables.copied(value)
    if isinstance(kept, variables.MUTABLE):
        variables.write(key, kept)
    return kept


class _Bound(Mapping[str, object]):
    """``LIVE``, then the session's exported globals, typed as ``env`` types them: the
    map of the session's environment. A global that cannot be typed does not show; a
    layer's value that cannot is given as it is."""

    def __init__(self, env: Env, session: variables.Variables) -> None:
        self.env = env
        self.data = env._d
        self.session = session

    def __getitem__(self, key: str) -> object:
        # nearly every read finds no cell: that answer first, at the least cost
        if variables.find(key) is None:
            return self._below(key)
        value = LIVE[key]
        if value is Env.DELETE_VAR:
            return value
        try:
            typed = as_typed(self.env, key, value)
        except Exception:
            return value
        if _changed_in_place(typed, value) and (cell := variables.find(key)):
            cell.cell_contents = typed
        return typed

    def _below(self, key: str) -> object:
        """What is under the layers: the session's global; ``KeyError`` when the
        store's own value will do. A subshell's read of a mutable value copies it into
        its layer first, so that a change in place (`$MANPATH.append(…)`) stays
        there."""
        if variables.STORE_ONLY.get():
            raise KeyError(key)
        if key in self.session.namespace:
            try:
                value = self.session.lookup(key)
            except KeyError:
                pass
            else:
                try:
                    typed = as_typed(self.env, key, value)
                except Exception:
                    raise KeyError(key) from None
                files = variables.sourced()
                # what a file of the subshell bound is its own already
                own = files is not None and files.binds(key)
                if variables.in_subshell() and not own:
                    kept = variables.copied(typed)
                    if isinstance(kept, variables.MUTABLE):
                        namespace = self.session.session_namespace
                        variables.keep_copy(key, kept, value, namespace)
                    return kept
                if _changed_in_place(typed, value):
                    self.session.retype(key, value, typed)
                return typed
        stored = self.data._global.get(key)
        if type(stored) in _SCALARS or not variables.in_subshell():
            raise KeyError(key)
        kept = _copy_in(key, stored)
        if kept is stored:
            raise KeyError(key)
        return kept

    def __iter__(self) -> Iterator[str]:
        layered = variables.visible()
        yield from layered
        if not variables.STORE_ONLY.get():
            for name in self.session.exported():
                if name not in layered and name in self:
                    yield name

    def __len__(self) -> int:
        return sum(1 for _ in self)


_BOUND: _Bound | None = None


def bind(env: Env, session: variables.Variables | None) -> None:
    """The globals of ``session`` that are variables are part of ``env``, and a write
    of a process variable to ``env``'s store reaches the process: one environment and
    one session at a time, the ones bound last. None unbinds."""
    global _BOUND
    if session is None:
        _BOUND = None
        return
    _leave_locale_alone(env)
    _BOUND = _Bound(env, session)


def _is_text(value: object) -> bool:
    return isinstance(value, str)


def _leave_locale_alone(env: Env) -> None:
    """xonsh's converter of an `LC_…` variable calls ``setlocale``, also for a value
    that is a thread's or a layer's: these are plain strings instead, and ``_store``
    does what the shell's own value needs."""
    for name, var in list(env._vars.items()):
        if isinstance(name, str) and name.startswith("LC_"):
            env._vars[name] = var._replace(validate=_is_text, convert=str, detype=str)


def _of_the_process(data: InternalEnvironDict, key: object) -> Env | None:
    """The environment of the process, when ``key`` of ``data`` is a process variable
    of its own store."""
    bound = _BOUND
    if bound is None or bound.data is not data:
        return None
    return bound.env if isinstance(key, str) and is_process_name(key) else None


def _store(data: InternalEnvironDict, key: str, value: object) -> None:
    """A write to the store: the shell's own value, which the process follows."""
    env = _of_the_process(data, key)
    if env is None:
        data._global[key] = value
        return
    with process.LOCK:  # the store and the process keep the same value
        data._global[key] = value
        process.apply(key, _text(env, key, value))


def _unstore(data: InternalEnvironDict, key: str) -> None:
    """``del`` of ``_store``: ``KeyError`` when the store does not have ``key``."""
    if _of_the_process(data, key) is None:
        del data._global[key]
        return
    with process.LOCK:
        del data._global[key]
        process.apply(key, None)


def _live(data: InternalEnvironDict) -> Mapping[str, object]:
    bound = _BOUND
    return bound if bound is not None and bound.data is data else LIVE


def _session_of(data: InternalEnvironDict) -> variables.Variables | None:
    """The session whose globals a write to ``data`` may reach."""
    bound = _BOUND
    if bound is None or bound.data is not data or variables.STORE_ONLY.get():
        return None
    return bound.session


def _maps(self: InternalEnvironDict) -> list[Mapping[str, object]]:
    return [self._local, _live(self), self._global]


def _extra_keys(data: InternalEnvironDict) -> dict[str, None]:
    """The keys of ``data`` that may not be among its global variables. Without the
    values: a session global in the store is a key of it already, and xonsh takes
    the length of the environment for each entry of `$PATH` that it expands."""
    keys = variables.names()
    session = _session_of(data)
    if session is not None:
        keys.update((n, None) for n in list(session.flags()) if n in session.namespace)
    keys.update(dict.fromkeys(data._local))
    return keys


def _iter(self: InternalEnvironDict) -> Iterator[str]:
    keys = dict.fromkeys(self._global)
    keys.update(_extra_keys(self))
    return iter(keys)


def _len(self: InternalEnvironDict) -> int:
    stored, extra = self._global, _extra_keys(self)
    # over the few extra keys: a difference of key views would walk every variable
    return len(stored) + sum(key not in stored for key in extra)


def _setitem(self: InternalEnvironDict, key: str, value: object) -> None:
    # The thread-local layer first: `NAME=v cmd` wins over an export.
    local = self._local
    if key in local:
        local[key] = value
    elif not variables.write(key, value):
        session = _session_of(self)
        if session is None or not session.assign(key, value):
            _store(self, key, value)


def _delitem(self: InternalEnvironDict, key: str) -> None:
    local = self._local
    if key in local:
        del local[key]
    elif not variables.remove(key):
        session = _session_of(self)
        if session is not None and session.remove(key):
            self._global.pop(key, None)  # a flagged global may not be there
        else:
            _unstore(self, key)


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
    session = _session_of(self)
    if session is not None and session.remove(key):
        self._global.pop(key, None)
        return value
    if key not in self._global:
        return self._global.pop(key, *default)
    value = self._global[key]
    _unstore(self, key)
    return value


# --- what children get -----------------------------------------------------------

# Values that are text, or that `str()` gives the text of (`bool` is an `int`).
_PLAIN = (str, int, float, os.PathLike)
_SCALARS = frozenset({str, int, float, bool, type(None)})


class _NoText(Exception):
    """A value with no text form: the caller says what that means."""


def _no_text(name: str, value: object, where: str, hint: str) -> ExpansionError:
    kind = type(value).__name__
    article = "an" if kind[0].lower() in "aeiou" else "a"
    return ExpansionError(
        f"${name}: {article} {kind} has no text form{where}\nhint: {hint}"
    )


def _converted(env: Env, name: str, value: object) -> str | None:
    """The text of the variable ``name`` for a child process, or None when a child
    does not get it; ``_NoText`` when ``value`` has none. A name that xonsh registers
    or matches by a pattern goes through its converter and detyper."""
    if value is None or value is Env.DELETE_VAR:
        return None
    var = _var_of(env, name)
    if var is None and not isinstance(value, _PLAIN):
        raise _NoText
    detyper = env.get_detyper(name)  # of a name xonsh does not know: `str`
    if detyper is None:
        return None
    try:
        if var is not None and var.convert is not None and not var.validate(value):
            value = var.convert(value)
        return detyper(value)  # type: ignore[no-any-return]
    except Exception:
        raise _NoText from None


def text_of(env: Env, name: str, value: object, hint: str | None = None) -> str | None:
    """The text that a word gets for the variable ``name``, which holds ``value``;
    None when a child process would not get it. ``ExpansionError``, with ``hint``
    (`@(name)`, which reads the value as it is), when it has no text."""
    try:
        return _converted(env, name, value)
    except _NoText:
        raise _no_text(name, value, " here", hint or f"`@({name})`") from None


def _text(env: Env, key: str, value: object) -> str | None:
    """``_converted``, where a value with no text is one that a child does not get:
    ``check_texts`` says it before a command starts."""
    try:
        return _converted(env, key, value)
    except _NoText:
        return None


def check_texts(env: Env, replaced: Container[str] = ()) -> None:
    """The ``ExpansionError`` of a variable that a child of ``env`` cannot receive, if
    there is one; ``replaced``: the names that the command sets itself. For each
    command, so a stored string, number or path, and a value of the type xonsh gives
    its name, are not converted (`$PATH` alone takes 1 ms)."""
    values: dict[str, object] = {
        key: value
        for key, value in list(env._d._global.items())
        if not (value is None or isinstance(value, _PLAIN))
    }
    session = _session_of(env._d)
    if session is not None:
        values.update(session.exported())  # as they are: not typed yet
    values.update(LIVE)
    values.update(env._d._local)
    for overlay in env._overlay_stack:
        values.update(overlay)
    for key, value in values.items():
        if key not in replaced:
            var = _var_of(env, str(key))
            if var is None or not var.validate(value):
                try:
                    _converted(env, str(key), value)
                except _NoText:
                    where = "; a command cannot receive it"
                    hint = f"`del ${key}`, or another name for the value"
                    raise _no_text(str(key), value, where, hint) from None


def _same(value: object, stored: object) -> bool:
    """Whether ``value`` has the text that the store's copy gives ``stored``, known
    without converting it: `$PATH` takes 1 ms. A mutable object that is the store's
    own may have changed since that copy was made."""
    if isinstance(value, EnvPath):
        return (
            isinstance(stored, EnvPath)
            and value is not stored
            and bool(value._l == stored._l)
        )
    return value is stored and type(value) in _SCALARS


def _detype(self: Env) -> dict[str, str]:
    """xonsh's ``Env.detype``, where the copy it keeps holds the global variables only.
    The layers, the session's globals, the thread-local variables and the overlays are
    added to it at each call, so that one of them does not cost a new copy (14 ms).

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
    over: dict[str, object] = dict(_live(self._d))
    over.update(self._d._local)
    for overlay in self._overlay_stack:
        over.update(overlay)
    if not over:
        return base
    result = dict(base)
    stored = self._d._global
    for key, value in over.items():
        if _same(value, stored.get(key)):  # a subshell's copy that it has not changed
            continue
        name = key if isinstance(key, str) else str(key)
        text = _text(self, name, value)
        if text is None:
            result.pop(name, None)
        else:
            result[name] = text
    return result


def detyped_value(env: Env, name: str) -> str | None:
    """``env.detype().get(name)``, without detyping the other variables, for what reads
    the one variable: ``ExpansionError`` when its value has no text."""
    for overlay in reversed(env._overlay_stack):
        if name in overlay:
            return _read(env, name, overlay[name])
    try:
        value = env._d[name]
    except KeyError:
        return None
    return _read(env, name, value)


def _read(env: Env, name: str, value: object) -> str | None:
    """``text_of`` for a variable of the environment: a builtin's name (`dir`) does
    not reach it, `@($name)` does."""
    bound = _BOUND
    known = bound is not None and name in bound.session.namespace
    hint = f"`@(${name})`" if not known and hasattr(builtins, name) else None
    return text_of(env, name, value, hint)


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


def _ctx(xsh: XonshSession) -> Any:
    """``XSH.ctx`` of the bound session's shell that runs (``source_namespace``). A
    property, not a swap of the attribute, which is the process's."""
    ctx = xsh.__dict__["ctx"]
    bound = _BOUND
    if bound is None or ctx is not bound.session.session_namespace:
        return ctx
    return source_namespace(bound.session)


def _set_ctx(xsh: XonshSession, ctx: Any) -> None:
    xsh.__dict__["ctx"] = ctx


def install() -> None:
    """Replace the methods; once."""
    if getattr(Env, "_xoxo_patterns", False):
        return
    cls = InternalEnvironDict
    cls._may_hold_pattern = False
    cls.maps = property(_maps, cls.maps.fset)
    cls.__iter__ = _iter
    cls.__len__ = _len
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
    # a data descriptor: it wins over the attribute that `__init__` and `load` set
    XonshSession.ctx = property(_ctx, _set_ctx)
    Env._xoxo_patterns = True


install()
