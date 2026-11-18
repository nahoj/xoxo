"""Python names, attributes and modules, from static reads only (ARCHITECTURE.md §13.5).

Nothing here runs user code (criterion P2): no ``dir(obj)`` (it calls ``__dir__``), no
attribute access that could reach a property, ``__getattr__`` or a module's PEP 562
hooks, no import. Attributes and members are read from the dicts of the object and of
its class chain, as ``inspect.getattr_static`` does; it is not used itself because it
reads ``cls.__dict__`` through the class's metaclass, which may be user code.
"""

import builtins
import importlib.machinery
import keyword
import pkgutil
import sys
import types
from collections.abc import Iterator, Mapping
from functools import cache

from xoxo.completion.contexts import Attr, Expr, Module, Names, Py, Typed
from xoxo.completion.results import Candidate, Kind, ProviderResult
from xoxo.completion.sources import Sources

_MISSING = object()


def provide(ctx: Py, sources: Sources) -> ProviderResult:
    """The candidates of a Python context that start with its prefix."""
    base = ctx.base
    marker = None
    if isinstance(base, Names):
        found = _names(sources.namespace())
    elif isinstance(base, Typed):
        found = _members(base.cls)
    elif isinstance(base, Expr):
        return ProviderResult((), "needs inference")  # until the jedi provider (T8.5)
    elif isinstance(base, Attr):
        found, marker = _attributes(base, sources.namespace())
    else:
        found, marker = _modules(base)
    candidates = tuple(
        Candidate(name, kind, meta)
        for name, kind, meta in found
        if name.startswith(ctx.prefix)
    )
    return ProviderResult(candidates, marker)


def warm_up() -> None:
    """Build the list of top-level modules, which is slow the first time."""
    _top_level_modules()


# --- names -------------------------------------------------------------------------

_Found = Iterator[tuple[str, Kind, str]]  # (name, kind, meta)


def _names(namespace: Mapping[str, object]) -> _Found:
    for name, value in namespace.items():
        yield name, "py", _type_name(value)
    for name, value in vars(builtins).items():
        yield name, "py", _type_name(value)
    for word in keyword.kwlist:
        yield word, "keyword", ""


# --- attributes --------------------------------------------------------------------


def _attributes(
    base: Attr, namespace: Mapping[str, object]
) -> tuple[_Found, str | None]:
    """The members of the object that the chain names, if reading it is safe."""
    first, *rest = base.chain
    obj = namespace.get(first, _MISSING)
    if obj is _MISSING:
        obj = vars(builtins).get(first, _MISSING)
    if obj is _MISSING:
        marker = f"python: `{first}` is not defined, so its attributes are unknown"
        return iter(()), marker
    for name in rest:
        if obj is _MISSING:
            break
        obj = _static_attribute(obj, name)
        if obj is not _MISSING and _is_data_descriptor(obj):
            return iter(()), f"python: `{'.'.join(base.chain)}` is computed at run time"
    if obj is _MISSING:
        return iter(()), None
    return _members(obj), None


def _static_attribute(obj: object, name: str) -> object:
    """What ``obj.name`` finds first, without running anything; ``_MISSING`` if there
    is none. A data descriptor of the class comes before the instance's own dict."""
    if issubclass(type(obj), types.ModuleType):
        return _instance_dict(obj).get(name, _MISSING)
    is_class = _is_class(obj)
    cls: type = obj if is_class else type(obj)  # type: ignore[assignment]
    found = next(
        (d[name] for k in _mro(cls) if name in (d := _class_dict(k))), _MISSING
    )
    if is_class or (found is not _MISSING and _is_data_descriptor(found)):
        return found
    return _instance_dict(obj).get(name, found)


def _is_data_descriptor(obj: object) -> bool:
    """Whether reading the attribute would run code (a property, a slot, …)."""
    # Read from the class chain's dicts: `hasattr` could run a metaclass's hook.
    return any(
        name in _class_dict(klass)
        for klass in _mro(type(obj))
        for name in ("__set__", "__delete__")
    )


def _members(obj: object) -> _Found:
    """The names that ``obj`` has, with the type of what they hold: those of a module's
    dict; of a class, its class chain; of any other object, its class chain and its own
    dict."""
    entries: dict[str, object] = {}
    if issubclass(type(obj), types.ModuleType):
        entries.update(_instance_dict(obj))
    else:
        is_class = _is_class(obj)
        cls: type = obj if is_class else type(obj)  # type: ignore[assignment]
        for klass in reversed(_mro(cls)):
            entries.update(_class_dict(klass))
        if not is_class:
            entries.update(_instance_dict(obj))
    for name, value in entries.items():
        yield name, "py", _type_name(value)


def _type_name(obj: object) -> str:
    """The name of the class of ``obj``; ``cls.__name__`` could reach a metaclass."""
    return str(type.__dict__["__name__"].__get__(type(obj)))


def _is_class(obj: object) -> bool:
    return issubclass(type(obj), type)  # `isinstance` could read a user `__class__`


def _mro(cls: type) -> tuple[type, ...]:
    return type.__dict__["__mro__"].__get__(cls)  # type: ignore[no-any-return]


def _class_dict(cls: type) -> Mapping[str, object]:
    return type.__dict__["__dict__"].__get__(cls)  # type: ignore[no-any-return]


def _instance_dict(obj: object) -> Mapping[str, object]:
    try:
        return object.__getattribute__(obj, "__dict__")  # type: ignore[no-any-return]
    except AttributeError:
        return {}


# --- modules -----------------------------------------------------------------------


@cache
def _top_level_modules() -> tuple[str, ...]:
    names = {info.name for info in pkgutil.iter_modules()}
    return tuple(sorted(names | set(sys.builtin_module_names)))


def _modules(base: Module) -> tuple[_Found, str | None]:
    """The modules under ``base.dotted``; with ``members``, the names of the module
    too when it is already imported."""
    dotted = base.dotted
    loaded = sys.modules.get(dotted) if dotted else None
    found: list[tuple[str, Kind, str]] = [
        (name, "py", "module") for name in _submodules(dotted)
    ]
    marker = None
    if base.members and dotted:
        if loaded is None:
            marker = f"python: `{dotted}` is not imported, its names are unknown"
        else:
            found += _members(loaded)
    return iter(found), marker


def _submodules(dotted: str) -> Iterator[str]:
    """The modules directly under ``dotted``, found without importing anything."""
    if not dotted:
        yield from _top_level_modules()
        return
    prefix = dotted + "."
    for name in tuple(sys.modules):  # one level: `os.path` is loaded, not on disk
        if name.startswith(prefix) and "." not in name[len(prefix) :]:
            yield name[len(prefix) :]
    for info in pkgutil.iter_modules(_search_path(dotted)):
        yield info.name


def _search_path(dotted: str) -> list[str]:
    """Where the package ``dotted`` keeps its modules, from ``sys.modules`` or from
    the finders (which read directories and run no module code)."""
    loaded = sys.modules.get(dotted)
    if loaded is not None:
        path = _instance_dict(loaded).get("__path__")
        return [str(p) for p in path] if isinstance(path, list) else []
    path = None
    for part in dotted.split("."):
        spec = importlib.machinery.PathFinder.find_spec(part, path)
        if spec is None or spec.submodule_search_locations is None:
            return []
        path = list(spec.submodule_search_locations)
    return path or []
