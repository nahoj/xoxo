# jedi measurement (T8.3)

Settles decision 85 and the warm-up list of A§13.9 before any product code. Machine:
11th Gen Intel i5-1135G7 (8 threads), Linux 7.0, Python 3.14.4 and 3.12.16, jedi 0.20.1,
parso 0.8.7, prompt_toolkit from `uv.lock`. Every child process ran with a temp `HOME`,
`XDG_*`, `TMPDIR` and a temp `jedi.settings.cache_directory`. "Cold, empty cache": a
fresh process and an empty cache directory (the very first session). "Populated": a
fresh process whose cache directory was filled by an earlier process (every later
session). "Warm": same process, after the first completion, 20 runs of the same shape.
The script is in the appendix.

## Outcome

1. **Design B stays** (`jedi.Script` + `InterpreterEnvironment()` over the shadow, free
   names declared from importable types). Design A (`Interpreter` over a filtered
   namespace) does not pass P2: with the filter of the task (item 3) the traps that are
   a list or a dict holding a trap fire (`__class__`, `__dir__`, `__getattr__`), and
   even with a filter that also checks the contents of containers, a plain instance
   whose attribute holds a trap fires (`holder.inner.` reads `inner` live, and probes its
   `__class__`, `__dir__`, `__getattribute__`, `__wrapped__`, and the metaclass's
   `__getattribute__`). A filter that is sound would have to walk the object graph, which
   is unbounded. B fires no trap on any of the 13 cases, on 3.12 and 3.14. A control
   (`Interpreter` over the unfiltered namespace) fires on all 13, so the detection works.
2. **F4 holds** with B on both versions: warm p95 ≤ 137 ms for every shape (one outlier
   in 6 runs of `counter` at 220 ms on 3.12); the first Tab after the warm-up ≤ 149 ms.
3. **Warm-up list W2**: `"".` , `pathlib.Path("").`, `subprocess.run([]).`, a `Result`
   placeholder (A§13.9's list) plus `re.match("", "").` and a `list[pathlib.Path]`
   subscript. Without a warm-up the first Tab is 0.93–1.44 s (empty cache) and 0.16–0.36 s
   (populated), so the warm-up is required; W1 (the four of A§13.9 alone) left one first
   Tab at 281 ms (`re.match`, 3.12, empty cache), so two shapes are added.
   W2 takes 2.0–2.3 s in its thread on an empty cache and 0.66–0.83 s on a populated one.
4. **Typing while the warm-up runs**: no key lost in 100 keys at 20 ms (all runs).

## Measurements

Import `jedi`: 47–54 ms (3.14), 39–51 ms (3.12), in a fresh process.

Design B, in ms; two values are 3.14 ; 3.12. "Warm" is from the run with the full list
and a populated cache.

| shape | cold, empty cache (ms) | cold, populated cache (ms) | warm median / p95 (ms) | first Tab after W2 (ms, min–max of 6) |
|---|---|---|---|---|
| literal | 980 ; 1096 | 270 ; 282 | 55 / 64 ; 57 / 61 | 54–75 ; 55–58 |
| call_path | 1063 ; 1197 | 294 ; 288 | 36 / 48 ; 35 / 44 | 33–34 ; 33–44 |
| list_subscript | 1335 ; 1439 | 325 ; 350 | 54 / 86 ; 52 / 54 | 53–68 ; 49–52 |
| dict_subscript | 979 ; 1219 | 253 ; 284 | 63 / 81 ; 63 / 65 | 60–80 ; 61–66 |
| subprocess_run | 1118 ; 1260 | 287 ; 310 | 32 / 33 ; 34 / 45 | 33–71 ; 31–37 |
| re_match | 653 ; 793 | 164 ; 180 | 17 / 21 ; 20 / 22 | 17–21 ; 18–23 |
| counter | 1089 ; 1159 | 357 ; 342 | 103 / 134 ; 105 / 121 | 116–120 ; 117–149 |
| xoxo_str | 991 ; 1158 | 264 ; 312 | 59 / 68 ; 61 / 67 | 57–76 ; 59–78 |
| xoxo_result | 1113 ; 1343 | 264 ; 342 | 58 / 74 ; 59 / 81 | 56–72 ; 56–74 |
| it_str | 968 ; 1140 | 260 ; 290 | 59 / 61 ; 62 / 65 | 59–80 ; 61–79 |
| it_len | 932 ; 1030 | 207 ; 218 | 19 / 20 ; 20 / 22 | 19–20 ; 21–23 |

Design A (`Interpreter`), for the record: warm medians equal B's for the shapes that
use no live free names (53–105 ms); `rows[0].pa` and `d["k"].up` answer in 1–3 ms but
return nothing on 3.12 (jedi's safe mode does not infer through the live container
there), and 2–3 ms on 3.14.

### Warm-up and typing (item 4)

100 keys at 20 ms in a ptk session with pipe input, 3 runs per row (empty cache; populated):

| | median | p95 | max | keys lost | warm-up in its thread |
|---|---|---|---|---|---|
| no warm-up (3.14 ; 3.12) | 0.4 ; 0.4 ms | 0.5 ; 0.5 | 2.9 ; 2.8 | 0 | |
| W1, empty cache | 8.5 ; 5.8 | 23.7 ; 21.3 | 53 ; 89 | 0 | 2.0 ; 2.3 s |
| W1, populated | 0.5 ; 0.5 | 10.7 ; 15.7 | 26 ; 39 | 0 | 0.6 ; 0.7 s |
| all shapes, empty | 10.6 ; 10.6 | 26.2 ; 28.8 | 33 ; 117 | 0 | 2.7 ; 3.1 s |
| all shapes, populated | 0.5 ; 0.5 | 15.8 ; 15.7 | 26 ; 37 | 0 | 1.0 ; 1.1 s |

The GIL costs a keystroke 5–10 ms on average during a first-ever warm-up (p95 ≈ 25 ms,
worst 117 ms once: parso's parse of the typeshed stubs), and nothing visible on later
sessions (the cache is populated: p95 ≤ 16 ms). No key is lost. W2 lies between W1 and
"all shapes".

### P2: traps (item 3)

Cases: an instance with `__getattr__`, `__getattribute__`, `__dir__`, a property, a
`__wrapped__` property and a `__class__` property (`trap.`, `trap.prop.`,
`trap.method().`, `trap.__wrapped__.`, `trap.zzz.`); a class and an instance of a class
with a metaclass `__getattribute__`/`__dir__`; a module with a module `__getattr__` and
`__dir__` (`mod.`, `mod.x.`); a list holding a trap; a dict whose values are traps; a
plain instance with an attribute holding a trap. Cases that fire:

| design | fires |
|---|---|
| A0: `Interpreter`, namespace not filtered (control) | all 13 |
| A: `Interpreter`, filtered (task item 3) | list of a trap, dict of traps, plain instance holding a trap (3.14); plain instance holding a trap (3.12) |
| A+: the filter also checks the contents of containers (≤ 1000 items, depth 3) | plain instance holding a trap |
| B: `Script`, declarations from importable types | none |

Notes for T8.5 that came out of B's declarations:

- A class is read through `type.__dict__["__module__"].__get__(cls)` and
  `type.__dict__["__qualname__"].__get__(cls)`: `__qualname__` is not in the class's own
  dict, so `type.__dict__["__dict__"]` (as `providers/python.py` reads classes) does not
  give it. Both are slots of `type`, so no user code runs, even with a metaclass
  `__getattribute__`.
- A module that is in `sys.modules` but has no source file (`types.ModuleType("m")`)
  declared as `import m as x` gives no candidate and fires nothing: jedi cannot find it.
- Declarations never send jedi to a live object: jedi resolves `import trapmod` from the
  file on `sys.path`, and `trap: trapmod.Trap` statically.

### Imports (item 3, last part)

| module reached by the shadow | design A | design B |
|---|---|---|
| pure-Python, not imported, with an import-time side effect | stays unimported, no side effect | stays unimported, no side effect |
| pure-Python stdlib (`colorsys`), not imported | stays unimported | stays unimported |
| compiled (`unicodedata`), not imported | **imported** | **imported** |
| compiled module imported by a pure-Python module that jedi parses | **imported** | **imported** |

jedi imports compiled modules, even those with typeshed stubs, to read their members.
For B this can only happen for a module that is not yet imported when a declared (hence
already imported) module's source imports it. It runs the module's initialisation, never
a Python function of the user. This is the one P2 exception B cannot close from outside
(a `sys.meta_path` guard would be process-wide while jedi runs in a thread). A§13.9 now
says it; decision 85 stays "to confirm" with the author.

## Appendix: script

Run: `uv run python -I jedi_measure.py all <py314> <py312>`, where the two arguments are the
interpreters of the 3.14 `.venv` and of `/tmp/xoxo-py312` (`UV_PROJECT_ENVIRONMENT=/tmp/xoxo-py312
uv sync --python 3.12`). Warm-up list `w2` was added after the first run and measured
by `warm B w2 <cache>` (3 runs x empty/populated cache x 2 versions).

```python
"""Measurements for T8.3 (jedi: design A `Interpreter` vs design B `Script` over a shadow).

Run from the repo root:   uv run python -I jedi_measure.py all  > results.jsonl
Children run under PY314 (the repo's .venv) and PY312 (a 3.12 environment synced with
`UV_PROJECT_ENVIRONMENT=/tmp/xoxo-py312 uv sync --python 3.12`), with a temp HOME, XDG_*
and TMPDIR and a temp jedi cache directory. Modes (children): cold, warm, traps, imports,
gil. Output: one JSON object per line.
"""

import json
import math
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# --- shapes ---------------------------------------------------------------------------
# name: (free names -> value factory name, B preamble lines, body lines, expected name)

PRE_PATH = ["import pathlib", "import builtins", "Path = pathlib.Path", "p: builtins.str"]
SHAPES: dict[str, dict] = {
    "literal": dict(free=[], pre=[], body='"a b".upper().spl', expect="split"),
    "call_path": dict(
        free=["Path", "p"], pre=PRE_PATH, body="Path(p).parent.na", expect="name"
    ),
    "list_subscript": dict(
        free=["rows"],
        pre=["import pathlib", "rows: list[pathlib.Path]"],
        body="rows[0].pa",
        expect="parent",
    ),
    "dict_subscript": dict(
        free=["d"],
        pre=["import builtins", "d: dict[builtins.str, builtins.str]"],
        body='d["k"].up',
        expect="upper",
    ),
    "subprocess_run": dict(
        free=["subprocess"],
        pre=["import subprocess as subprocess"],
        body='subprocess.run(["x"]).std',
        expect="stdout",
    ),
    "re_match": dict(
        free=["re"], pre=["import re as re"], body='re.match("a", "b").gr', expect="group"
    ),
    "counter": dict(
        free=["collections"],
        pre=["import collections as collections"],
        body='collections.Counter("ab").most',
        expect="most_common",
    ),
    "xoxo_str": dict(
        free=["__xoxo_s0__"],
        pre=["import builtins", "__xoxo_s0__: builtins.str"],
        body="__xoxo_s0__.split()[0].st",
        expect="startswith",
    ),
    "xoxo_result": dict(
        free=["__xoxo_s1__"],
        pre=["from xoxo.runtime.types import Result", "__xoxo_s1__: Result"],
        body="__xoxo_s1__.out.spl",
        expect="split",
    ),
    "it_str": dict(  # ls |> .splitlines() |> it[0].st
        free=["__xoxo_v0__"],
        pre=["import builtins", "__xoxo_v0__: builtins.str"],
        body="__xoxo_v1__ = __xoxo_v0__.splitlines()\nit = __xoxo_v1__\nit[0].st",
        expect="startswith",
    ),
    "it_len": dict(  # xs |> len |> .bit
        free=["xs"],
        pre=["import builtins", "xs: list[builtins.str]"],
        body="__xoxo_v0__ = xs\n__xoxo_v1__ = len(__xoxo_v0__)\nit = __xoxo_v1__\nit.bit",
        expect="bit_length",
    ),
}
LIVE = {
    "Path": lambda: __import__("pathlib").Path,
    "p": lambda: "x",
    "rows": lambda: [__import__("pathlib").Path("x")],
    "d": lambda: {"k": "v"},
    "subprocess": lambda: __import__("subprocess"),
    "re": lambda: __import__("re"),
    "collections": lambda: __import__("collections"),
    "__xoxo_s0__": lambda: "",
    "__xoxo_s1__": lambda: __import__("xoxo.runtime.types").runtime.types.Result(0, out=""),
    "__xoxo_v0__": lambda: "a\nb",
    "xs": lambda: ["a"],
}
# Warm-up lists: a shape is (preamble, text before the dot with an empty prefix).
W1 = ["literal", "call_path", "subprocess_run", "xoxo_result"]  # A§13.9's first list
WALL = list(SHAPES)
W2 = [*W1, "re_match", "list_subscript"]  # chosen: W1 plus the two that exceeded 100 ms
WARMUPS = {"none": [], "w1": W1, "w2": W2, "all": WALL}


def empty_prefix(body: str) -> str:
    """The shape's body cut after its last dot (an empty prefix completes everything)."""
    return body[: body.rindex(".") + 1]


# --- the two designs -----------------------------------------------------------------


def complete_b(jedi, pre: list[str], body: str):
    src = "\n".join([*pre, body])
    script = jedi.Script(src, environment=jedi.InterpreterEnvironment())
    lines = src.split("\n")
    return script.complete(len(lines), len(lines[-1]))


def is_plain(obj, deep: int = 0, recurse: bool = False) -> bool:
    """Design A's filter: provably plain objects (modules without `__getattr__`,
    instances whose class chain defines no `__getattr__`/`__getattribute__`/`__dir__`
    and whose metaclass is `type`). With `recurse`, containers are plain only when
    their (bounded) contents are."""
    t = type(obj)
    if issubclass(t, type):
        return t is type and "__getattr__" not in type.__dict__["__dict__"].__get__(obj)
    mro = type.__dict__["__mro__"].__get__(t)
    if type(t) is not type:
        return False
    if issubclass(t, __import__("types").ModuleType):
        return "__getattr__" not in object.__getattribute__(obj, "__dict__")
    for k in mro:
        if k is object:
            continue  # `object` itself defines `__getattribute__` and `__dir__`
        kd = type.__dict__["__dict__"].__get__(k)
        if any(h in kd for h in ("__getattr__", "__getattribute__", "__dir__")):
            return False
    if recurse and t in (list, tuple, set, frozenset, dict):
        if deep > 3 or len(obj) > 1000:
            return False
        items = list(obj.keys()) + list(obj.values()) if t is dict else list(obj)
        return all(is_plain(i, deep + 1, True) for i in items)
    return True


def complete_a(jedi, ns: dict, body: str, recurse: bool = False, unfiltered: bool = False):
    if not unfiltered:
        ns = {k: v for k, v in ns.items() if is_plain(v, 0, recurse)}
    lines = body.split("\n")
    return jedi.Interpreter(body, [ns]).complete(len(lines), len(lines[-1]))


def run_shape(jedi, design: str, name: str, prefix_only: bool = False):
    s = SHAPES[name]
    body = empty_prefix(s["body"]) if prefix_only else s["body"]
    if design == "B":
        return complete_b(jedi, s["pre"], body)
    return complete_a(jedi, {k: LIVE[k]() for k in s["free"]}, body)


def setup_jedi(cache: str):
    t = time.perf_counter()
    import jedi

    imp = (time.perf_counter() - t) * 1000
    jedi.settings.cache_directory = cache
    return jedi, imp


def pctl(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[max(0, math.ceil(q * len(xs)) - 1)]


# --- modes ------------------------------------------------------------------------------


def mode_cold(design: str, shape: str, cache: str) -> None:
    jedi, imp = setup_jedi(cache)
    import xoxo.runtime.types  # noqa: F401  (declared by shape xoxo_result)

    t = time.perf_counter()
    got = run_shape(jedi, design, shape)
    ms = (time.perf_counter() - t) * 1000
    ok = SHAPES[shape]["expect"] in {c.name for c in got}
    print(json.dumps(dict(mode="cold", design=design, shape=shape, import_ms=imp, first_ms=ms, ok=ok)))


def mode_warm(design: str, warmup: str, cache: str, runs: int = 20) -> None:
    import xoxo.runtime.types  # noqa: F401

    for mod in ("pathlib", "subprocess", "re", "collections"):
        __import__(mod)
    jedi, imp = setup_jedi(cache)
    t = time.perf_counter()
    for name in WARMUPS[warmup]:
        run_shape(jedi, design, name, prefix_only=True)
    warm_ms = (time.perf_counter() - t) * 1000
    out = dict(mode="warm", design=design, warmup=warmup, import_ms=imp, warmup_ms=warm_ms, shapes={})
    for name, s in SHAPES.items():
        t = time.perf_counter()
        got = run_shape(jedi, design, name)
        first = (time.perf_counter() - t) * 1000
        ok = s["expect"] in {c.name for c in got}
        ts = []
        for _ in range(runs):
            t = time.perf_counter()
            run_shape(jedi, design, name)
            ts.append((time.perf_counter() - t) * 1000)
        out["shapes"][name] = dict(
            first=first, median=statistics.median(ts), p95=pctl(ts, 0.95), ok=ok
        )
    print(json.dumps(out))


TRAPMOD = '''
import sys, types
CALLS = []
def record(w): CALLS.append(w)
class TrapMeta(type):
    def __getattribute__(cls, name):
        record(f"meta.__getattribute__({name})"); return super().__getattribute__(name)
    def __dir__(cls):
        record("meta.__dir__"); return []
    def __instancecheck__(cls, obj):
        record("meta.__instancecheck__"); return False
class TrapDescriptor(metaclass=TrapMeta):
    def __get__(self, obj, cls=None):
        record("descriptor.__get__"); return 1
class Trap(metaclass=TrapMeta):
    plain_attr = 1
    descriptor = TrapDescriptor()
    def __getattr__(self, name):
        record(f"__getattr__({name})"); return 1
    def __getattribute__(self, name):
        record(f"__getattribute__({name})"); return super().__getattribute__(name)
    def __dir__(self):
        record("__dir__"); return []
    @property
    def prop(self):
        record("prop"); return 1
    @property
    def __wrapped__(self):
        record("__wrapped__"); return 1
    @property
    def __class__(self):
        record("__class__"); return Trap
    def method(self):
        record("method")
class MetaOnly(metaclass=TrapMeta):
    attr = 1
mod = types.ModuleType("trapmod_dyn")
mod.x = 1
mod.__dict__["__getattr__"] = lambda name: record(f"module.__getattr__({name})")
mod.__dict__["__dir__"] = lambda: record("module.__dir__") or []
sys.modules["trapmod_dyn"] = mod
class Holder:
    pass
trap = Trap()
holder = Holder()
holder.inner = trap
rows = [trap]
d = {"k": trap}
'''
# (case, body, free names)
TRAP_CASES = [
    ("instance", "trap.", ["trap"]),
    ("instance.prop", "trap.prop.", ["trap"]),
    ("instance.method()", "trap.method().", ["trap"]),
    ("instance.__wrapped__", "trap.__wrapped__.", ["trap"]),
    ("instance.undefined", "trap.zzz.", ["trap"]),
    ("class with meta __getattribute__", "MetaOnly.", ["MetaOnly"]),
    ("class Trap", "Trap.", ["Trap"]),
    ("class Trap()", "Trap().", ["Trap"]),
    ("module __getattr__", "mod.", ["mod"]),
    ("module __getattr__ .x", "mod.x.", ["mod"]),
    ("list holding a trap", "rows[0].", ["rows"]),
    ("plain instance holding a trap", "holder.inner.", ["holder"]),
    ("dict of traps", 'd["k"].', ["d"]),
]


def declare(name: str, obj) -> list[str]:
    """Design B's declaration of a free name (A§13.9), from reads that run no code."""
    t = type(obj)
    sm = sys.modules

    def importable(cls) -> str | None:
        m = type.__dict__["__module__"].__get__(cls)  # getset of `type`: no user code
        q = type.__dict__["__qualname__"].__get__(cls)
        return f"{m}.{q}" if isinstance(m, str) and m in sm and isinstance(q, str) else None

    if issubclass(t, __import__("types").ModuleType):
        n = object.__getattribute__(obj, "__dict__").get("__name__")
        return [f"import {n} as {name}"] if sm.get(n) is obj else []
    if issubclass(t, type):
        q = importable(obj)
        return [f"import {q.rsplit('.', 1)[0]}", f"{name} = {q}"] if q else []
    if t in (list, tuple, set, dict):
        if t is dict:
            items = list(dict.items(obj))[:1]
            k = importable(type(items[0][0])) if items else None
            v = importable(type(items[0][1])) if items else None
            mods = {x.rsplit(".", 1)[0] for x in (k, v) if x}
            return [*(f"import {m}" for m in sorted(mods)), f"{name}: dict[{k}, {v}]"] if k and v else []
        first = (list.__getitem__(obj, 0) if t is list else tuple.__getitem__(obj, 0)) if len(obj) else None
        q = importable(type(first)) if first is not None else None
        return [f"import {q.rsplit('.', 1)[0]}", f"{name}: {t.__name__}[{q}]"] if q else []
    q = importable(t)
    return [f"import {q.rsplit('.', 1)[0]}", f"{name}: {q}"] if q else []


def mode_traps(cache: str) -> None:
    tmp = tempfile.mkdtemp()
    Path(tmp, "trapmod.py").write_text(TRAPMOD)
    sys.path.insert(0, tmp)
    import trapmod

    jedi, _ = setup_jedi(cache)
    live = dict(
        trap=trapmod.trap, Trap=trapmod.Trap, MetaOnly=trapmod.MetaOnly,
        mod=trapmod.mod, rows=trapmod.rows, d=trapmod.d, holder=trapmod.holder,
    )
    # the provider's reads of the live objects are not completion work: declare first
    decls = {n: declare(n, v) for n, v in live.items()}
    for case, body, free in TRAP_CASES:
        for design in ("A0", "A", "A+", "B"):
            trapmod.CALLS.clear()
            try:
                if design == "B":
                    pre = [ln for n in free for ln in decls[n]]
                    got = complete_b(jedi, pre, body)
                else:
                    got = complete_a(jedi, {n: live[n] for n in free}, body, recurse=design == "A+", unfiltered=design == "A0")
                n = len(got)
            except Exception as e:  # noqa: BLE001
                n = f"error {type(e).__name__}"
            fired = sorted(set(trapmod.CALLS))
            print(json.dumps(dict(mode="traps", case=case, design=design, candidates=n, fired=fired)))
    print(json.dumps(dict(mode="traps-decls", decls=decls)))


def mode_imports(cache: str) -> None:
    tmp = tempfile.mkdtemp()
    marker = Path(tmp, "marker")
    Path(tmp, "sidefx.py").write_text(f"open({str(marker)!r}, 'w').write('imported')\nVALUE = 1\n")
    sys.path.insert(0, tmp)
    jedi, _ = setup_jedi(cache)
    Path(tmp, "viaimp.py").write_text("import unicodedata as u\nimport sidefx as s\n")
    for design in ("A", "B"):
        src = "import viaimp\nviaimp.u."
        before = set(sys.modules)
        run = (jedi.Script(src, environment=jedi.InterpreterEnvironment()) if design == "B"
               else jedi.Interpreter(src, [{}]))
        comps = run.complete(2, 9)
        print(json.dumps(dict(mode="imports", design=design, kind="transitive", module="viaimp",
                              candidates=len(comps), imported="viaimp" in sys.modules,
                              new_modules=sorted(set(sys.modules) - before)[:8], marker=marker.exists())))
        marker.unlink(missing_ok=True)
        for m in ("unicodedata", "sidefx", "viaimp"):
            sys.modules.pop(m, None)
    for design in ("A", "B"):
        for label, mod in (("pure-Python", "sidefx"), ("pure-Python stdlib", "colorsys"), ("compiled", "unicodedata")):
            before = set(sys.modules)
            src = f"import {mod}\n{mod}."
            if design == "B":
                comps = jedi.Script(src, environment=jedi.InterpreterEnvironment()).complete(2, len(mod) + 1)
            else:
                comps = jedi.Interpreter(src, [{}]).complete(2, len(mod) + 1)
            new = sorted(set(sys.modules) - before)
            print(json.dumps(dict(mode="imports", design=design, kind=label, module=mod,
                                  candidates=len(comps), imported=mod in sys.modules,
                                  new_modules=new[:8], n_new=len(new), marker=marker.exists())))
            marker.unlink(missing_ok=True)
            sys.modules.pop(mod, None)


def mode_gil(with_warmup: str, cache: str) -> None:
    import threading

    from prompt_toolkit import PromptSession
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput

    import xoxo.runtime.types  # noqa: F401

    for mod in ("pathlib", "subprocess", "re", "collections"):
        __import__(mod)
    n, gap = 100, 0.02
    sent: list[float] = []
    handled: list[float] = []
    info: dict = {}

    def warm() -> None:
        t = time.perf_counter()
        jedi, imp = setup_jedi(cache)
        t1 = time.perf_counter()
        for name in WARMUPS[with_warmup.split(":")[1]]:
            run_shape(jedi, "B", name, prefix_only=True)
        info["import_ms"] = (t1 - t) * 1000
        info["warmup_ms"] = (time.perf_counter() - t1) * 1000

    with create_pipe_input() as pipe:
        session: PromptSession = PromptSession(input=pipe, output=DummyOutput())
        session.default_buffer.on_text_insert.add_handler(lambda _b: handled.append(time.perf_counter()))

        def typist() -> None:
            time.sleep(0.5)  # the prompt is up
            if with_warmup.startswith("yes"):
                threading.Thread(target=warm, daemon=True).start()
            for _ in range(n):
                sent.append(time.perf_counter())
                pipe.send_text("a")
                time.sleep(gap)
            time.sleep(0.2)
            pipe.send_text("\r")

        threading.Thread(target=typist, daemon=True).start()
        text = session.prompt("> ")
    lat = [(h - s) * 1000 for s, h in zip(sent, handled, strict=False)]
    print(json.dumps(dict(
        mode="gil", warmup=with_warmup, typed=n, got=len(text), lost=n - len(text),
        lat_median=statistics.median(lat), lat_p95=pctl(lat, 0.95), lat_max=max(lat), **info,
    )))


# --- orchestrator ----------------------------------------------------------------------


def child(py: str, env: dict, label: str, *args: str) -> None:
    r = subprocess.run([py, "-I", __file__, *args], env=env, capture_output=True, text=True)
    for line in r.stdout.splitlines():
        rec = json.loads(line)
        rec["py"], rec["cache"] = py, label
        print(json.dumps(rec), flush=True)
    if r.returncode:
        print(json.dumps(dict(mode="error", py=py, args=args, stderr=r.stderr[-600:])), flush=True)


def main_all(pythons: list[str]) -> None:
    home = tempfile.mkdtemp(prefix="xoxo-jedi-home-")
    env = {
        "HOME": home, "XDG_CACHE_HOME": f"{home}/cache", "XDG_CONFIG_HOME": f"{home}/config",
        "XDG_STATE_HOME": f"{home}/state", "XDG_DATA_HOME": f"{home}/data", "TMPDIR": home,
        "PATH": os.environ["PATH"],
    }
    for py in pythons:
        populated = tempfile.mkdtemp(prefix="jedi-pop-", dir=home)
        fresh = lambda: tempfile.mkdtemp(dir=home)  # noqa: E731
        for design in ("B", "A"):
            for shape in SHAPES:
                child(py, env, "empty", "cold", design, shape, fresh())
        child(py, env, "fill", "warm", "B", "all", populated)  # fills the cache
        for design in ("B", "A"):
            for shape in SHAPES:
                child(py, env, "populated", "cold", design, shape, populated)
        for design in ("B", "A"):
            for warmup in WARMUPS:  # (w2 added after the first run)
                child(py, env, "empty", "warm", design, warmup, fresh())
                child(py, env, "populated", "warm", design, warmup, populated)
        child(py, env, "empty", "traps", fresh())
        child(py, env, "empty", "imports", fresh())
        for mode in ("no", "yes:w1", "yes:all"):
            child(py, env, "empty", "gil", mode, fresh())
            child(py, env, "populated", "gil", mode, populated)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "cold":
        mode_cold(a[1], a[2], a[3])
    elif a[0] == "warm":
        mode_warm(a[1], a[2], a[3])
    elif a[0] == "traps":
        mode_traps(a[1])
    elif a[0] == "imports":
        mode_imports(a[1])
    elif a[0] == "gil":
        mode_gil(a[1], a[2])
    else:
        main_all(a[1:])
```
