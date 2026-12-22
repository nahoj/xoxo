"""What Python code pays for the variables (decision 207): a read of a global and of a
builtin, through the guard (``compiler.guard``) and the namespace's ``Builtins``,
against the same loop under plain Python, with no export active and with one. And what
a subshell adds to a capture."""

import builtins
import gc
import subprocess
import sys
from time import perf_counter
from types import CellType, SimpleNamespace
from typing import TYPE_CHECKING, Any, cast

import pytest

from xoxo.compiler import compile_xoxo
from xoxo.runtime.ops import Ops
from xoxo.runtime.variables import Builtins, Layer, count_in, pushed
from xoxo.syntax import SourceFile

if TYPE_CHECKING:
    from xoxo.runtime.session import Session

LOOP = "def loop():\n    t = 0\n    for i in range(100_000):\n        t += len(g)\n"


def _best(namespace: dict[str, Any]) -> float:
    """The shortest of several runs of ``LOOP`` in ``namespace``, in seconds."""
    namespace["g"] = "abc"
    session = cast("Session", SimpleNamespace(namespace=namespace))
    namespace["__xoxo__"] = Ops(session)  # `reset` after the `def`, `hides`
    count_in(namespace)
    exec(compile_xoxo(SourceFile("<loop>", LOOP), interactive=False), namespace)
    times = []
    for _ in range(30):
        start = perf_counter()
        namespace["loop"]()
        times.append(perf_counter() - start)
    return min(times)


@pytest.mark.perf
def test_reading_a_global_and_a_builtin_costs_little() -> None:
    def unset(name: str) -> object:
        raise KeyError(name)

    enabled = gc.isenabled()
    gc.disable()
    try:
        plain = _best({"__builtins__": builtins})
        ours = _best({"__builtins__": Builtins(unset)})
        with pushed(Layer({"unrelated": CellType(1)})):
            exporting = _best({"__builtins__": Builtins(unset)})
    finally:
        if enabled:
            gc.enable()
    # 1.7 measured on 2026-12-22 (1.5 on 3.13): CPython specializes a global read only
    # when the builtins are a plain dict
    assert ours <= 2.5 * plain, f"{ours / plain:.2f} times plain Python"
    assert exporting <= 10 * plain, f"{exporting / plain:.2f} times plain Python"


# `$(…)` and `${ … }` in turn, for both to meet the same load; the best of each.
CAPTURES = """
from time import perf_counter

def sub():
    x = $(true)

def current():
    x = ${ true }

best = {sub: 9.0, current: 9.0}
for _ in range(100):
    for f in (sub, current):
        start = perf_counter()
        f()
        best[f] = min(best[f], perf_counter() - start)
print(1000 * (best[sub] - best[current]))
"""


@pytest.mark.perf
def test_a_subshell_costs_little() -> None:
    """A process of its own: the real environment, without the test's."""
    command = [sys.executable, "-m", "xoxo", "-c", CAPTURES]
    done = subprocess.run(command, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    # 1.6 ms measured on 2026-12-22
    assert float(done.stdout) <= 2, f"$(true) costs {done.stdout.strip()} ms more"
