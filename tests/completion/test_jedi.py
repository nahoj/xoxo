"""Python inference through jedi, with the real jedi unless a row says so."""

import codecs
import collections
import importlib
import io
import itertools
import os
import pathlib
import re
import subprocess
import sys
import threading
import time
import warnings
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from tests.completion.contexts import CURSOR
from tests.fakes import FakeSources
from xoxo.completion.analyze import analyze
from xoxo.completion.contexts import Expr, Py
from xoxo.completion.engine import Engine
from xoxo.completion.providers import jedi as provider
from xoxo.completion.results import Completions
from xoxo.config import config


@pytest.fixture(autouse=True)
def fresh() -> Iterator[None]:
    saved = config.jedi, config.completion_timeout
    # Under xdist's load a cold jedi call can pass the 2 s default (T9.4c); the tests
    # that look at the timeout set their own.
    config.completion_timeout = 30.0
    provider.reset()
    yield
    config.jedi, config.completion_timeout = saved
    provider.reset()


class Holder:
    """A plain object that holds a trap in an attribute."""

    def __init__(self, inner: object) -> None:
        self.inner = inner


def complete(marked: str, **kwargs: Any) -> Completions:
    namespace = kwargs.pop("namespace", {})
    sources = FakeSources(namespace=namespace, **kwargs)
    text = marked.replace(CURSOR, "")
    return Engine(sources).complete(text, marked.index(CURSOR))


def names(done: Completions) -> set[str]:
    return {item.display for item in done.items}


# --- the shapes of the jedi provider ------------------------------------------------------------

ROWS: list[tuple[str, dict[str, Any], dict[str, Any], set[str]]] = [
    # (text, namespace, other sources, names that must be offered)
    ('@ Path("x").re', {"Path": Path}, {}, {"read_text", "read_bytes"}),
    ('@ Path(p).parent.na', {"Path": Path, "p": "x"}, {}, {"name"}),
    ("@ rows[0].pa", {"rows": [Path("x")]}, {}, {"parent", "parents", "parts"}),
    ('@ d["k"].up', {"d": {"k": "v"}}, {}, {"upper"}),
    ('@ "a b".upper().spl', {}, {}, {"split", "splitlines"}),
    ("@ [1, 2].app", {}, {}, {"append"}),
    ("@ {1: 2}.ke", {}, {}, {"keys"}),
    ("@ (a + b).bit", {"a": 1, "b": 2}, {}, {"bit_length", "bit_count"}),
    ("@ $(ls).split()[0].st", {}, {}, {"startswith", "strip"}),
    # p-strings (T25.3): a `Path`
    ('@ p"/tmp".exi', {}, {}, {"exists"}),
    ('x = p"/tmp".parent.na', {}, {}, {"name"}),
    ('x = pf"{a}/b".parent.na', {"a": "x"}, {}, {"name"}),
    ('x = p"a" |> .parent |> .na', {}, {}, {"name"}),
    # g-strings (T26.3): a `list[str]`, a `list[Path]`
    ('x = g"*".app', {}, {}, {"append"}),
    ('x = g"*"[0].upp', {}, {}, {"upper"}),
    ('x = gp"*"[0].ste', {}, {}, {"stem"}),
    ('x = g"*" |> .app', {}, {}, {"append"}),
    # xoxo's session object (`@.`): the shadow types the placeholder
    ("x = @.lastcmd.out.spl", {}, {}, {"split", "splitlines"}),
    ("@.env.keys().isd", {}, {}, {"isdisjoint"}),
    ("@ ![ls].out.spl", {}, {}, {"split", "splitlines"}),
    ("@ $HOME.spl", {}, {"env": {"HOME": "/h"}}, {"split", "splitlines"}),
    ("@ $PATH.ap", {}, {"env": {"PATH": "/a"}, "env_sequences": ["PATH"]}, {"append"}),
    ('@ subprocess.run(["x"]).std', {"subprocess": subprocess}, {}, {"stdout", "stderr"}),
    ('@ re.match("a", "b").gr', {"re": re}, {}, {"group", "groups", "groupdict"}),
    ('@ collections.Counter("ab").most', {"collections": collections}, {}, {"most_common"}),
    ("@ obj.joinpath(\"x\").na", {"obj": pathlib.PurePosixPath("a/b")}, {}, {"name"}),
    ('@ os.getcwd().spl', {"os": os}, {}, {"split", "splitlines"}),  # frozen
    ('@ os.path.join("a", "b").spl', {"os": os}, {}, {"split", "splitlines"}),
    ('@ os.environ.get("H").spl', {"os": os}, {}, {"split", "splitlines"}),
    ('@ io.StringIO("x").getv', {"io": io}, {}, {"getvalue"}),
    ('@ codecs.lookup("utf-8").na', {"codecs": codecs}, {}, {"name"}),
    ("@ x |> f(y).bi", {"f": len, "y": "s"}, {}, set()),  # a stage's base: no crash
    # the input of a value-pipe stage after Python stages (T8.6)
    ("if xs |> len |> .bit", {"xs": ["a"]}, {}, {"bit_length", "bit_count"}),
    # the value of an operation (T82); a sign or a star is no binary operator
    ("@ a + b |> .bit", {"a": 1, "b": 2}, {}, {"bit_length", "bit_count"}),
    ("@ a + p.name |> .up", {"a": "x", "p": Path("y")}, {}, {"upper"}),
    ("f(*xs |> .app", {"xs": []}, {}, {"append"}),
    ("f(1, *xs |> .app", {"xs": []}, {}, {"append"}),
    ("@ {**d |> .ke", {"d": {}}, {}, {"keys"}),
    ("@ -x |> .bit", {"x": 1}, {}, {"bit_length", "bit_count"}),
    ("@ a == x |> .bit", {"a": "x", "x": 1}, {}, {"bit_length", "bit_count"}),
    ("@ s |> str.upper |> .sp", {"s": "x"}, {}, {"split", "splitlines"}),
    ("@ x |$ wc |> .st", {"x": "a"}, {}, {"startswith", "strip"}),
    ("@ $(ls) |> .split() |> x => x[0].up", {}, {}, {"upper"}),
    ("ls |> .splitlines() |> x => x[0].st", {}, {}, {"startswith", "strip"}),
    ("$(ls) |> x => x.split() |> .app", {}, {}, {"append"}),
    ("@ p |> Path |> .parent |> .na", {"p": "x", "Path": Path}, {}, {"name"}),
    ("y = len(x).bit", {"x": "s"}, {}, {"bit_length"}),
    ("if len(x).bit", {"x": "s"}, {}, {"bit_length"}),
    ("@ print(len(x).bit", {"x": "s"}, {}, {"bit_length"}),
    ("@ [i for i in x][0].up", {"x": ["a"]}, {}, {"upper"}),
    ("ls @(Path(p).parent.na", {"Path": Path, "p": "x"}, {}, {"name"}),  # P8
    # names bound by a header of the line (M9)
    ("for p in ps: p.na", {"ps": [Path("x")]}, {}, {"name"}),
    ("x = 1; for p in ps: p.na", {"ps": [Path("x")]}, {}, {"name"}),  # T43
    ("with open(f) as fh: for line in fh: print(line.st", {"open": open, "f": "x"}, {}, {"startswith", "strip"}),
    ("@ for p in ps: p.na", {"ps": [Path("x")]}, {}, {"name"}),
    ("def f(x: str): x.up", {}, {}, {"upper"}),
    ("for f in $(ls) |> .split(): f.up", {}, {}, {"upper"}),
    ("for i, s in enumerate(xs): if s: s.up", {"xs": ["a"], "enumerate": enumerate}, {}, {"upper"}),
]  # fmt: skip


@pytest.mark.parametrize(
    ("marked", "namespace", "sources", "expected"),
    ROWS,
    ids=[row[0] for row in ROWS],
)
def test_shapes(
    marked: str, namespace: dict[str, Any], sources: dict[str, Any], expected: set[str]
) -> None:
    done = complete(marked + CURSOR, namespace=namespace, **sources)
    assert expected <= names(done)
    assert not any(m.startswith("completion failed") for m in done.markers)


def test_the_last_operand_of_an_operation_is_not_the_value_of_the_pipe() -> None:
    done = complete(f"@ a + b |> .{CURSOR}", namespace={"a": 1, "b": "x"})
    assert "split" not in names(done)


def test_only_names_with_the_prefix_are_offered() -> None:
    done = complete('@ "a".spl' + CURSOR)
    assert names(done) == {"split", "splitlines"}
    assert {item.meta for item in done.items} == {"function"}


def test_a_class_defined_at_the_prompt_cannot_be_inferred() -> None:
    class Local:
        def method(self) -> str:
            return ""

    done = complete("@ loc.method().up" + CURSOR, namespace={"loc": Local()})
    assert done.items == ()
    assert done.markers == ("python: `loc` cannot be inferred",)


def test_a_name_that_is_not_defined_cannot_be_inferred() -> None:
    done = complete("@ f(x).a" + CURSOR)
    assert done.markers == ("python: `f` cannot be inferred",)


# --- the declarations (what jedi is told about each free name) ----------------------

ENV_ROWS = [("HOME", "str"), ("PATH", "list[str]")]


def request(marked: str, namespace: dict[str, Any], **sources: Any) -> str:
    text = marked.replace(CURSOR, "")
    ctx = analyze(text, marked.index(CURSOR))
    assert isinstance(ctx, Py) and isinstance(ctx.base, Expr)
    source, line, column, _ = provider._request(
        ctx.base.shadow, FakeSources(namespace=namespace, **sources)
    )
    lines = source.split("\n")
    assert (line, column) == (len(lines), len(lines[-1]))  # the cursor is at the end
    return source


DECLARATIONS: list[tuple[str, dict[str, Any], str]] = [
    ("@ m.f(x).", {"m": pathlib}, "import pathlib\nimport pathlib as m\nm.f(x)."),
    ("@ C(x).", {"C": Path}, "import pathlib\nC = pathlib.Path\nC(x)."),
    ("@ o.f(x).", {"o": os}, "import os\nimport os as o\no.f(x)."),  # frozen
    ("@ p.f(x).", {"p": Path("x")}, "import pathlib\np: pathlib.PosixPath\np.f(x)."),
    ("@ s.f(x).", {"s": "text"}, "import builtins\ns: builtins.str\ns.f(x)."),
    ("@ r[0].f(x).", {"r": [Path("x")]}, "import pathlib\nr: list[pathlib.PosixPath]\nr[0].f(x)."),
    ("@ t[0].f(x).", {"t": ("a",)}, "import builtins\nt: tuple[builtins.str, ...]\nt[0].f(x)."),
    ("@ st[0].f(x).", {"st": {"a"}}, "import builtins\nst: set[builtins.str]\nst[0].f(x)."),
    ("@ d[0].f(x).", {"d": {"a": 1}}, "import builtins\nd: dict[builtins.str, builtins.int]\nd[0].f(x)."),
    ("@ e[0].f(x).", {"e": []}, "e: list\ne[0].f(x)."),
    ("@ o[0].f(x).", {"o": [Holder(1)]}, "o: list\no[0].f(x)."),  # an import hook: see below
    ("@ z[0].f(x).", {"z": {1: object(), 2: 3}}, "import builtins\nz: dict[builtins.int, builtins.object]\nz[0].f(x)."),
    ("@ g.f(x).", {"g": (lambda: 1)}, "g.f(x)."),  # a function: nothing to say of it
    ("@ f(x).", {}, "f(x)."),  # not in the namespace: not declared (jedi knows builtins)
]  # fmt: skip


@pytest.mark.parametrize(
    ("marked", "namespace", "source"),
    DECLARATIONS,
    ids=[row[0] + str(list(row[1])) for row in DECLARATIONS],
)
def test_declarations(marked: str, namespace: dict[str, Any], source: str) -> None:
    assert request(marked + CURSOR, namespace) == source


@pytest.mark.parametrize(("variable", "declared"), ENV_ROWS)
def test_an_env_value_is_typed_by_its_kind(variable: str, declared: str) -> None:
    source = request(
        f"@ ${variable}.sp" + CURSOR,
        {},
        env={variable: "x"},
        env_sequences=["PATH"],
    )
    assert source == f"__xoxo_s0__: {declared}\n__xoxo_s0__.sp"


# --- P2: no user code, no import -----------------------------------------------------

# The traps of test_python_provider.py, in a module of their own: a module that pytest
# does not rewrite, so that jedi finds its file as it finds any module of a project.
TRAPS = """
import sys
import types

CALLS = []


def record(what):
    CALLS.append(what)


class TrapMeta(type):
    def __getattribute__(cls, name):
        record(f"meta.__getattribute__({name})")
        return super().__getattribute__(name)

    def __dir__(cls):
        record("meta.__dir__")
        return []

    def __instancecheck__(cls, obj):
        record("meta.__instancecheck__")
        return False


class TrapDescriptor(metaclass=TrapMeta):
    def __get__(self, obj, cls=None):
        record("descriptor.__get__")
        return 1


class Trap(metaclass=TrapMeta):
    plain_attr = 1
    descriptor = TrapDescriptor()

    def __getattr__(self, name):
        record(f"__getattr__({name})")
        return 1

    def __getattribute__(self, name):
        record(f"__getattribute__({name})")
        return super().__getattribute__(name)

    def __dir__(self):
        record("__dir__")
        return []

    @property
    def prop(self):
        record("prop")
        return 1

    @property
    def __wrapped__(self):
        record("__wrapped__")
        return 1

    @property
    def __class__(self):
        record("__class__")
        return Trap

    def method(self):
        record("method")


class Holder:
    def __init__(self, inner):
        self.inner = inner


class EqMeta(type):
    def __eq__(cls, other):
        record("eqmeta.__eq__")
        return False

    __hash__ = type.__hash__


class EqTrap(metaclass=EqMeta):
    def m(self):
        return "s"


def trapped_module():
    module = types.ModuleType("trapped")
    module.x = 1
    module.__dict__["__getattr__"] = lambda name: record(f"module.__getattr__({name})")
    module.__dict__["__dir__"] = lambda: record("module.__dir__") or []
    return module
"""
_modules = itertools.count()


@pytest.fixture
def traps(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """The module of traps, imported from a file on `sys.path`."""
    name = f"xoxo_traps_{next(_modules)}"
    (tmp_path / f"{name}.py").write_text(TRAPS)
    monkeypatch.syspath_prepend(str(tmp_path))
    importlib.invalidate_caches()
    module = importlib.import_module(name)
    yield module
    sys.modules.pop(name, None)


def trap_namespace(traps: Any) -> dict[str, Any]:
    trap = traps.Trap()
    return {
        "trap": trap,
        "Trap": traps.Trap,
        "mod": traps.trapped_module(),
        "rows": [trap],
        "d": {"k": trap},
        "holder": traps.Holder(trap),
        "meta": traps.TrapMeta,
        "eq": traps.EqTrap(),
        "EqTrap": traps.EqTrap,
    }


# What each text infers: the traps must be read from their file, never from the live
# objects. Texts that name the trap class give candidates (jedi reads the class's
# source); the others only have to fire nothing.
TRAP_TEXTS = [
    "trap.", "trap.prop.", "trap.method().", "trap.descriptor.", "trap.zzz.",
    "Trap.", "Trap().", "Trap.descriptor.", "mod.", "mod.x.", "rows[0].",
    'd["k"].', "holder.inner.", "holder.inner.method().", "meta.", "meta(1).",
    "trap.method().x.", "rows[0].method().", "eq.m().up", "eq.", "EqTrap.",
]  # fmt: skip


@pytest.mark.parametrize("text", TRAP_TEXTS)
def test_no_trap_fires(text: str, traps: Any) -> None:
    namespace = trap_namespace(traps)
    traps.CALLS.clear()
    done = complete(f"@ {text}" + CURSOR, namespace=namespace)
    assert traps.CALLS == []
    assert not any(m.startswith("completion failed") for m in done.markers)


@pytest.mark.parametrize(
    "text", ["for t in rows: t.", "for t in rows: t.method().", "with mod as m: m."]
)
def test_no_trap_fires_for_a_name_bound_by_a_header(text: str, traps: Any) -> None:
    namespace = trap_namespace(traps)
    traps.CALLS.clear()
    Engine(FakeSources()).warm_up()
    modules = set(sys.modules)
    done = complete(text + CURSOR, namespace=namespace)
    assert traps.CALLS == []
    assert set(sys.modules) == modules
    assert not any(m.startswith("completion failed") for m in done.markers)


def test_a_module_that_an_import_hook_loads_is_not_declared() -> None:
    # pytest's hook loads this test module: jedi would import it to read it (and then
    # read its live objects), so its classes are not declared
    done = complete("@ holder.inner().a" + CURSOR, namespace={"holder": Holder(1)})
    assert done.markers == ("python: `holder` cannot be inferred",)


def test_sys_modules_is_the_same_after_a_completion() -> None:
    Engine(FakeSources()).warm_up()  # jedi and its own modules are loaded
    namespace = {"Path": Path, "rows": [Path("x")], "subprocess": subprocess}
    before = set(sys.modules)
    for text in ('@ Path("x").re', "@ rows[0].pa", '@ subprocess.run(["x"]).std'):
        complete(text + CURSOR, namespace=namespace)
    assert set(sys.modules) - before == set()


@pytest.mark.parametrize(
    ("marked", "namespace", "sources", "expected"),
    ROWS,
    ids=[row[0] for row in ROWS],
)
def test_no_row_of_the_shapes_changes_sys_modules(
    marked: str, namespace: dict[str, Any], sources: dict[str, Any], expected: set[str]
) -> None:
    Engine(FakeSources()).warm_up()
    before = set(sys.modules)
    complete(marked + CURSOR, namespace=namespace, **sources)
    assert set(sys.modules) - before == set()


def test_a_compiled_module_that_a_source_imports_is_not_imported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    unloaded = [
        m for m in ("syslog", "_lsprof", "mmap", "_curses") if m not in sys.modules
    ]
    if not unloaded:
        pytest.skip("every candidate compiled module is loaded already")
    target = unloaded[0]
    (tmp_path / "xoxo_lazy.py").write_text(
        f"def f():\n    import {target}\n    return {target}\n"
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    importlib.invalidate_caches()
    lazy = importlib.import_module("xoxo_lazy")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            complete("@ lazy.f()." + CURSOR, namespace={"lazy": lazy})
        assert target not in sys.modules
    finally:
        sys.modules.pop("xoxo_lazy", None)


# --- threading, timeout and the cache ------------------------------------------------


def slow_run(
    monkeypatch: pytest.MonkeyPatch, seconds: float
) -> list[tuple[str, int, int]]:
    """jedi replaced by a job that takes ``seconds``; returns the calls it receives."""
    calls: list[tuple[str, int, int]] = []

    def run(source: str, line: int, column: int) -> tuple[tuple[str, str], ...]:
        calls.append((source, line, column))
        time.sleep(seconds)
        return (("split", "function"), ("strip", "function"))

    monkeypatch.setattr(provider, "_run", run)
    return calls


def test_a_slow_jedi_is_a_marker_and_its_answer_is_kept(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = slow_run(monkeypatch, 0.4)
    config.completion_timeout = 0.05
    started = time.perf_counter()
    first = complete('@ "a".s' + CURSOR)
    assert time.perf_counter() - started < 0.3
    assert (first.items, first.markers) == ((), ("python: jedi timed out",))
    time.sleep(0.5)  # the job finishes in its thread
    second = complete('@ "a".s' + CURSOR)
    assert names(second) == {"split", "strip"}
    assert second.markers == ()
    assert len(calls) == 1  # answered from the cache


def test_drain_waits_for_a_job_that_is_running(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    release = threading.Event()

    def run(source: str, line: int, column: int) -> tuple[tuple[str, str], ...]:
        release.wait(30)
        return ()

    monkeypatch.setattr(provider, "_run", run)
    provider._infer(("x", 1, 1))
    try:
        assert provider.drain(0.05) is False
    finally:
        release.set()
    assert provider.drain(5.0) is True


def test_drain_with_no_worker_is_true(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(provider, "_worker", None)
    assert provider.drain(0.05) is True


def test_the_same_text_while_the_job_runs_waits_for_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = slow_run(monkeypatch, 0.3)
    config.completion_timeout = 0.05
    assert complete('@ "a".s' + CURSOR).markers == ("python: jedi timed out",)
    config.completion_timeout = 2.0
    assert names(complete('@ "a".s' + CURSOR)) == {"split", "strip"}
    assert len(calls) == 1  # no second job for the same text


def test_another_text_is_another_job(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = slow_run(monkeypatch, 0)
    complete('@ "a".s' + CURSOR)
    complete('@ "b".s' + CURSOR)
    complete('@ "b".s' + CURSOR)
    assert len(calls) == 2


def test_jedi_runs_in_one_daemon_thread_that_is_not_the_caller(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[threading.Thread] = []

    def run(source: str, line: int, column: int) -> tuple[tuple[str, str], ...]:
        seen.append(threading.current_thread())
        return ()

    monkeypatch.setattr(provider, "_run", run)
    complete('@ "a".s' + CURSOR)
    complete('@ "b".s' + CURSOR)
    assert len(seen) == 2 and seen[0] is seen[1]
    assert seen[0] is not threading.current_thread() and seen[0].daemon


def test_an_error_in_jedi_is_the_engines_marker_and_is_not_kept(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(source: str, line: int, column: int) -> tuple[tuple[str, str], ...]:
        raise ValueError("boom")

    monkeypatch.setattr(provider, "_run", broken)
    done = complete('@ "a".s' + CURSOR)
    assert done.markers == ("completion failed: ValueError: boom",)
    slow_run(monkeypatch, 0)
    assert names(complete('@ "a".s' + CURSOR)) == {"split", "strip"}


# --- off and absent ------------------------------------------------------------------


def test_jedi_can_be_turned_off() -> None:
    config.jedi = False
    done = complete('@ "a".s' + CURSOR)
    assert (done.items, done.markers) == ((), ("python: jedi is off",))


def test_a_failing_import_is_a_marker(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(provider, "_jedi", None)
    monkeypatch.setattr(provider, "_failed", False)
    monkeypatch.setitem(sys.modules, "jedi", None)  # `import jedi` raises ImportError
    done = complete('@ "a".s' + CURSOR)
    assert (done.items, done.markers) == ((), ("python: jedi is not available",))
    # the static path is the same either way
    assert "os" in names(complete("@ o" + CURSOR, namespace={"os": 1}))


# --- warm-up and cache directory -----------------------------------------------------


def test_warm_up_infers_the_listed_shapes_in_the_worker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = slow_run(monkeypatch, 0)
    Engine(FakeSources()).warm_up()
    assert [source for source, _, _ in calls] == list(provider.WARM_UP)
    assert all(
        (line, column) == (source.count("\n") + 1, len(source.split("\n")[-1]))
        for source, line, column in calls
    )


def count_freezes(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """`gc.freeze` replaced by a recorder (the real one would freeze the test run)."""
    import gc

    freezes: list[str] = []
    monkeypatch.setattr(gc, "freeze", lambda: freezes.append("freeze"))
    return freezes


def test_warm_up_freezes_the_heap_after_the_import_and_after_each_shape(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    slow_run(monkeypatch, 0)
    freezes = count_freezes(monkeypatch)
    Engine(FakeSources()).warm_up()
    assert len(freezes) == 1 + len(provider.WARM_UP)


def test_a_slow_job_freezes_the_heap_and_a_fast_one_does_not(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    slow_run(monkeypatch, 0)
    freezes = count_freezes(monkeypatch)
    complete('@ "a".s' + CURSOR)
    assert freezes == []
    monkeypatch.setattr(provider, "SLOW_JOB", 0.05)
    slow_run(monkeypatch, 0.1)
    complete('@ "b".s' + CURSOR)
    assert freezes == ["freeze"]


def test_warm_up_does_nothing_when_jedi_is_off(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = slow_run(monkeypatch, 0)
    config.jedi = False
    provider.warm_up()
    assert calls == []


def test_the_cache_directory_is_under_xdg_cache_home(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    assert provider.cache_directory() == tmp_path / "xoxo" / "jedi"
    import os

    import jedi

    assert provider._load() is jedi  # type: ignore[comparison-overlap]
    assert jedi.settings.cache_directory.startswith(
        os.environ["HOME"].rsplit("/", 1)[0]
    )


def test_a_truncated_parse_cache_is_cleared_and_the_job_retried(tmp_path: Path) -> None:
    """A process that exits while parso writes a pickle leaves a truncated file that
    parso's loader does not catch: the worker clears the directory and retries (T21.0a)."""
    cache = tmp_path / "cache"
    home = tmp_path / "home"
    env = {
        **os.environ,
        "HOME": str(home),
        "XDG_CACHE_HOME": str(cache),
        "XDG_CONFIG_HOME": str(home / "config"),
        "XDG_DATA_HOME": str(home / "data"),
        "XDG_STATE_HOME": str(home / "state"),
    }
    code = (
        "import sys; from xoxo.config import config; config.completion_timeout = 30.0; "
        "from xoxo.cli import main; sys.exit(main(sys.argv[1:]))"
    )

    def ask() -> dict[str, Any]:
        import json

        done = subprocess.run(
            [sys.executable, "-c", code, "--complete", '@ "a b".upper().spl'],
            capture_output=True,
            text=True,
            env=env,
            cwd=tmp_path,
            timeout=60,
        )
        assert done.returncode == 0, done.stderr
        result: dict[str, Any] = json.loads(done.stdout)
        return result

    first = ask()
    assert "split" in [item["text"] for item in first["items"]], first["markers"]
    pickles = list((cache / "xoxo" / "jedi").rglob("*.pkl"))
    assert pickles
    for pickled in pickles:
        pickled.write_bytes(pickled.read_bytes()[:100])
    second = ask()
    assert "split" in [item["text"] for item in second["items"]]
    assert not [m for m in second["markers"] if "completion failed" in m]
