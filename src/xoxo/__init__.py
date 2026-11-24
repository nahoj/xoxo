"""xoxo: a shell language mixing Unix shell syntax and Python.

The runtime's public names (``runtime/types.py``) are importable from here:
``from xoxo import CommandError``. They load lazily (PEP 562), so ``import xoxo`` and
``xoxo --version`` import nothing more (F5).
"""

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from xoxo.runtime.types import CommandError, Job, Result

__version__ = "0.1.0"

__all__ = ["CommandError", "Job", "Result", "__version__"]

_LAZY = frozenset({"CommandError", "Job", "Result"})


def __getattr__(name: str) -> Any:
    if name in _LAZY:
        from xoxo.runtime.types import CommandError, Job, Result

        return {"CommandError": CommandError, "Job": Job, "Result": Result}[name]
    raise AttributeError(f"module 'xoxo' has no attribute {name!r}")
