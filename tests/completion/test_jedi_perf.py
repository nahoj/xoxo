"""F4 (architecture.md, Latency budgets): jedi inference, warm and the first Tab after the warm-up. Run with
`pytest -m perf`. Thresholds are three times the budgets (p95 150 ms, first Tab 300 ms)."""

import json
import os
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.completion.contexts import CURSOR
from tests.completion.test_jedi import ROWS, complete
from tests.conftest import STATE_VARS
from tests.fakes import FakeSources
from xoxo.completion.engine import Engine
from xoxo.completion.providers import jedi as provider
from xoxo.config import config

pytestmark = pytest.mark.perf

REPO = Path(__file__).resolve().parents[2]
# One shape per family of the jedi provider (T9.0c); every shape stays a correctness row of
# `test_jedi.ROWS`. The 29 rows of ROWS would each repeat the warm-up for little.
SHAPES = [
    '@ "a b".upper().spl',
    "@ rows[0].pa",
    '@ d["k"].up',
    '@ Path("x").re',
    '@ subprocess.run(["x"]).std',
    '@ re.match("a", "b").gr',
    '@ collections.Counter("ab").most',
    "@ ![ls].out.spl",
    "ls |> .splitlines() |> x => x[0].st",
    "if xs |> len |> .bit",
    "for p in ps: p.na",
]
MEASURED = [row for text in SHAPES for row in ROWS if row[0] == text and row[3]]


@pytest.fixture(scope="module")
def warmed_up() -> Iterator[None]:
    """jedi imported and warmed up once for the whole module."""
    config.jedi = True
    Engine(FakeSources()).warm_up()
    yield


@pytest.mark.parametrize(
    ("marked", "namespace", "sources", "expected"),
    MEASURED,
    ids=[row[0] for row in MEASURED],
)
def test_f4_warm_p95(
    warmed_up: None,
    marked: str,
    namespace: dict,
    sources: dict,
    expected: set[str],
) -> None:
    complete(marked + CURSOR, namespace=namespace, **sources)  # the shape's first run
    times = []
    for _ in range(15):
        provider.reset()  # the one-entry cache would answer the same text at once
        started = time.perf_counter()
        done = complete(marked + CURSOR, namespace=namespace, **sources)
        times.append((time.perf_counter() - started) * 1000)
    assert expected <= {item.display for item in done.items}
    assert sorted(times)[13] <= 450.0  # 3 x 150 ms; the second slowest of 15


FIRST_TAB = """
import json, sys, time
sys.path.insert(0, {root!r})
from tests.completion.contexts import CURSOR
from tests.completion.test_jedi import ROWS, complete
from tests.fakes import FakeSources
from xoxo.completion.engine import Engine

started = time.perf_counter()
Engine(FakeSources()).warm_up()
warm_up = (time.perf_counter() - started) * 1000
first = {{}}
for marked, namespace, sources, expected in ROWS:
    if expected:
        started = time.perf_counter()
        complete(marked + "\\u00a6", namespace=namespace, **sources)
        first[marked] = (time.perf_counter() - started) * 1000
print(json.dumps({{"warm_up": warm_up, "first": first}}))
"""


def test_f4_the_first_tab_after_the_warm_up(tmp_path: Path) -> None:
    """A fresh process with an empty jedi cache (the very first session): after the
    warm-up, the first Tab of every shape (3 x 300 ms)."""
    env = {**os.environ, **{n: str(tmp_path / n.lower()) for n in STATE_VARS}}
    env["HOME"] = str(tmp_path)
    done = subprocess.run(
        [sys.executable, "-c", FIRST_TAB.format(root=str(REPO))],
        capture_output=True,
        text=True,
        env=env,
        cwd=REPO,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
    result = json.loads(done.stdout.splitlines()[-1])
    slow = {m: t for m, t in result["first"].items() if t > 900.0}
    assert slow == {}, result
