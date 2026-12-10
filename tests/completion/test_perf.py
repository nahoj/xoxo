"""Latency budgets F2, F3 and F5 (architecture.md, Latency budgets). Run with `pytest -m perf`.

F6 (keys typed during a slow provider) is in ``tests/repl/test_completion.py`` and F7
(only routed providers run) in ``tests/completion/test_routes.py``: they check
behaviour, not time. Thresholds are three times the budgets (study §4.8).
"""

import os
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from prompt_toolkit.completion import DummyCompleter

from tests.completion.test_carapace import ENV
from tests.completion.test_carapace import fake as fake
from tests.conftest import STATE_VARS
from tests.fakes import FakeSources
from xoxo.completion.engine import Engine
from xoxo.completion.providers import carapace
from xoxo.config import config

pytestmark = pytest.mark.perf


def timings_ms(work: Callable[[], object], runs: int) -> list[float]:
    times = []
    for _ in range(runs):
        start = time.perf_counter()
        work()
        times.append((time.perf_counter() - start) * 1000)
    return sorted(times)


def p95_ms(work: Callable[[], object], runs: int = 40) -> float:
    return timings_ms(work, runs)[int(runs * 0.95)]


# --- F2: in-process kinds, warm ----------------------------------------------------


@pytest.fixture
def busy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Engine:
    """An engine over a directory of 1k entries and an index of 5k commands."""
    for number in range(1_000):
        (tmp_path / f"entry-{number:04}").write_text("")
    (tmp_path / "d").mkdir()
    for number in range(1_000):
        (tmp_path / "d" / f"f{number:04}").write_text("")
    commands = {f"cmd-{number:04}": "executable" for number in range(5_000)}
    monkeypatch.setattr(carapace, "commands", lambda _s: frozenset())
    return Engine(FakeSources(commands=commands, cwd=str(tmp_path), env={"HOME": "/h"}))


# (text, F2 threshold in ms): three times the 30 ms budget
F2 = [
    ("cmd-1", 90.0),  # 1111 commands
    ("cmd-", 90.0),  # all 5k
    ("", 90.0),  # all 5k and the keywords
    ("xoxo-unrouted entry-0", 90.0),  # 1k entries, 100 match
    ("xoxo-unrouted ", 90.0),  # 1k entries
    ("echo $HO", 90.0),
    ("x = str.", 90.0),
    ("ls d/{f", 90.0),  # a brace alternative (T15.9): 1k entries, all match
]


@pytest.mark.parametrize(("text", "limit"), F2)
def test_f2_in_process_kinds(busy: Engine, text: str, limit: float) -> None:
    busy.complete(text, len(text))  # warm
    assert p95_ms(lambda: busy.complete(text, len(text))) <= limit


@pytest.fixture(scope="module")
def jedi_warmed_up() -> None:
    """jedi imported and warmed up in this process, as in a shell after its first
    prompt: its heap must not slow the collections that later completions cause."""
    config.jedi = True
    Engine(FakeSources()).warm_up()


@pytest.mark.parametrize(("text", "limit"), [("cmd-", 90.0), ("", 90.0)])
def test_f2_after_jedi_has_warmed_up(
    jedi_warmed_up: None, busy: Engine, text: str, limit: float
) -> None:
    """T9.0c: the two rows that failed when they ran after jedi's rows (the cycle
    collector walked jedi's 400 k objects at every full collection)."""
    busy.complete(text, len(text))  # warm
    assert p95_ms(lambda: busy.complete(text, len(text))) <= limit


# --- F3: an external provider ------------------------------------------------------


def test_f3_a_fast_carapace(fake: Path) -> None:
    sources = FakeSources(cwd="/", env=ENV)
    engine = Engine(sources)
    carapace.commands(sources)  # warm: the list is read once
    engine.complete("fast a", 6)
    assert p95_ms(lambda: engine.complete("fast a", 6), runs=20) <= 300.0  # 3 x 100 ms


def test_f3_a_slow_carapace_ends_in_a_marker_at_the_timeout(
    fake: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(config, "completion_timeout", 0.5)
    sources = FakeSources(cwd="/", env=ENV)
    carapace.commands(sources)
    engine = Engine(sources)
    started = time.perf_counter()
    result = engine.complete("slow a", 6)
    elapsed = time.perf_counter() - started
    assert (result.items, result.markers) == ((), (carapace.TIMED_OUT,))
    assert 0.5 <= elapsed <= 1.5


# --- F5: startup -------------------------------------------------------------------


def child_env(tmp_path: Path) -> dict[str, str]:
    env = {**os.environ, **{name: str(tmp_path / name.lower()) for name in STATE_VARS}}
    env["HOME"] = str(tmp_path)
    return env


def test_f5_nothing_of_completion_is_imported_to_run_a_command(tmp_path: Path) -> None:
    done = subprocess.run(
        [sys.executable, "-X", "importtime", "-m", "xoxo", "-c", ""],
        capture_output=True,
        text=True,
        env=child_env(tmp_path),
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    imported = [line for line in done.stderr.splitlines() if "xoxo.completion" in line]
    assert imported == []
    modules = [line.rpartition("|")[2].strip() for line in done.stderr.splitlines()]
    assert [m for m in modules if m.partition(".")[0] in ("jedi", "parso")] == []


def test_f5_jedi_is_not_imported_by_the_engine_or_a_static_completion(
    tmp_path: Path,
) -> None:
    """jedi comes with the first inference (or the warm-up), not with the engine, the
    routes or a completion that does not need it."""
    code = (
        "import sys; sys.path.insert(0, sys.argv[1])\n"
        "from tests.fakes import FakeSources\n"
        "from xoxo.completion import Engine\n"
        "e = Engine(FakeSources(namespace={'os': 1}))\n"
        "for t in ('@ o', '@ os.pa', 'ls -', '@ $(ls).sp', 'x = 1'):\n"
        "    e.complete(t, len(t))\n"
        "bad = [m for m in sys.modules if m.partition('.')[0] in ('jedi', 'parso')]\n"
        "assert not bad, bad\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code, str(Path(__file__).resolve().parents[2])],
        capture_output=True,
        text=True,
        env=child_env(tmp_path),
        timeout=60,
    )
    assert done.returncode == 0, done.stderr


def test_f5_the_first_complete_is_fast(busy: Engine) -> None:
    """A cold engine, including the first scan, the routes and the providers."""
    started = time.perf_counter()
    busy.complete("cmd-1", 5)
    assert (time.perf_counter() - started) * 1000 <= 600.0  # 3 x 200 ms


def test_f5_the_first_prompt_is_fast_with_a_big_history(tmp_path: Path) -> None:
    """T7.3: a 10 000-entry history file is read in the background; the prompt and
    its auto-suggest do not wait for it (three times the 200 ms budget of F5)."""
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput

    from tests.fakes import FakeBackend
    from xoxo.repl.loop import Repl
    from xoxo.runtime import Session

    path = tmp_path / "history"
    entries = (
        f"\n# 2026-01-01 00:00:00.000000\n+echo entry {i}\n" for i in range(10_000)
    )
    path.write_text("".join(entries))
    session = Session(FakeBackend(), {})
    saved = config.history_path
    config.history_path = path
    try:
        started = time.perf_counter()
        with create_pipe_input() as pipe:
            pipe.send_text("\x04")
            Repl(
                session, input=pipe, output=DummyOutput(), completer=DummyCompleter()
            ).run()
        elapsed = (time.perf_counter() - started) * 1000
    finally:
        config.history_path = saved
    assert elapsed <= 600.0, elapsed
