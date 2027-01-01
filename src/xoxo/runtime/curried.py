"""``map`` and ``filter`` as xoxo code has them (``variables.Builtins``): with a
function alone, each gives a function of the iterable, for the value pipes
(`xs |> map(str.strip) |> filter(None)`). Python modules keep Python's.

They stay types, subclasses of Python's: any other call gives Python's own object,
``isinstance`` and ``issubclass`` answer as for Python's, and a user's subclass is a
subclass of Python's. The metaclass derives from ``ABCMeta`` so that such a subclass
can also have an abstract base class.
"""

import builtins
import inspect
from abc import ABCMeta
from typing import Any, Final

__all__ = ["CURRIED"]

_PYTHON: dict[type, type] = {}
"""For each class made here, the builtin that it stands for. A user's subclass of one
is not in it."""


class _Curried(ABCMeta):
    def __call__(cls, /, *args: Any, **kwargs: Any) -> Any:
        python = _PYTHON.get(cls)
        if python is None:
            return super().__call__(*args, **kwargs)
        # `filter` takes no keyword: Python's error now, not when it is applied
        if len(args) != 1 or (kwargs and python is builtins.filter):
            return python(*args, **kwargs)
        (function,) = args

        def apply(iterable: Any, /) -> Any:
            return python(function, iterable, **kwargs)

        apply.__name__ = apply.__qualname__ = f"{python.__name__}(f)"  # its repr
        return apply

    @property
    def __signature__(cls) -> inspect.Signature:
        """Python's, for ``help``: else that of ``__call__`` would show."""
        if (python := _PYTHON.get(cls)) is None:
            raise AttributeError("__signature__")
        return inspect.signature(python)

    def __instancecheck__(cls, instance: Any) -> bool:
        if (python := _PYTHON.get(cls)) is None:
            return super().__instancecheck__(instance)
        return isinstance(instance, python)

    def __subclasscheck__(cls, subclass: type) -> bool:
        if (python := _PYTHON.get(cls)) is None:
            return super().__subclasscheck__(subclass)
        return issubclass(subclass, python)


def _curried(python: type) -> type:
    body = {"__module__": "builtins", "__doc__": python.__doc__}
    made = _Curried(python.__name__, (python,), body)
    _PYTHON[made] = python
    return made


CURRIED: Final = {python.__name__: _curried(python) for python in (map, filter)}
