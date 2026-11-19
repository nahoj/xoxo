"""Reads of an object that run no user code (criterion P2).

Used by the static Python provider and by the declarations of the jedi provider. Each
function reads what the object holds from the dicts and slots of the types involved,
as ``inspect.getattr_static`` does; it is not used itself because it reads
``cls.__dict__`` through the class's metaclass, which may be user code.
"""

import sys
import types
from collections.abc import Mapping


def type_name(obj: object) -> str:
    """The name of the class of ``obj``; ``cls.__name__`` could reach a metaclass."""
    return str(type.__dict__["__name__"].__get__(type(obj)))


def is_class(obj: object) -> bool:
    return issubclass(type(obj), type)  # `isinstance` could read a user `__class__`


def mro(cls: type) -> tuple[type, ...]:
    return type.__dict__["__mro__"].__get__(cls)  # type: ignore[no-any-return]


def class_dict(cls: type) -> Mapping[str, object]:
    return type.__dict__["__dict__"].__get__(cls)  # type: ignore[no-any-return]


def instance_dict(obj: object) -> Mapping[str, object]:
    try:
        return object.__getattribute__(obj, "__dict__")  # type: ignore[no-any-return]
    except AttributeError:
        return {}


def importable(cls: type) -> tuple[str, str] | None:
    """(module, qualified name) of a class that this name finds again, else None: the
    module must be loaded and each part is found in the dicts, never by `getattr`.
    A class of a private submodule that its package exports under the same name gives
    the package (on 3.13 `pathlib.Path` is `pathlib._local.Path`, which jedi cannot
    infer)."""
    module = type.__dict__["__module__"].__get__(cls)
    qualname = type.__dict__["__qualname__"].__get__(cls)
    if not isinstance(module, str) or not isinstance(qualname, str):
        return None
    if _lookup(module, qualname) is not cls:
        return None
    parts = module.split(".")
    for end in range(1, len(parts)):
        if parts[end].startswith("_"):
            public = ".".join(parts[:end])
            if _lookup(public, qualname) is cls:
                return (public, qualname)
            break
    return (module, qualname)


def _lookup(module: str, qualname: str) -> object:
    """What ``module.qualname`` names among loaded modules, read from the dicts; None
    if nothing."""
    holder: object = sys.modules.get(module)
    if holder is None or not issubclass(type(holder), types.ModuleType):
        return None
    for part in qualname.split("."):
        entries = instance_dict(holder) if not is_class(holder) else class_dict(holder)  # type: ignore[arg-type]
        holder = entries.get(part)
        if holder is None:
            return None
    return holder
