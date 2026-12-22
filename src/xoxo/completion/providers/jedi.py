"""Attributes of an expression that only inference can type, through jedi.

jedi never sees an object of the session (criterion P2): it is given
source, the shadow of the expression with a declaration for each name it reads, made
from what the object's class says without running anything. It runs in one daemon
worker thread, the caller waits up to ``config.completion_timeout``, and an answer
that comes late is kept for the next Tab on the same text. jedi is imported on first
use (never before the first prompt, F5), by this module only.

No live objects (P2): jedi's ``Interpreter`` probes the objects it is given (measured in
jedi 0.20.1, in safe mode: ``__getattr__("__wrapped__")``, ``__dir__``, and it descends
into live containers), so it gets none. ``jedi.Script(source,
environment=jedi.InterpreterEnvironment())`` gets a preamble that declares each free
name from what can be read without running code: a module in ``sys.modules`` as
``import m as name``; an instance of a class importable by its ``__module__`` and
``__qualname__`` as ``name: m.Class``; such a class as ``name = m.Class``; an exact
``list``, ``tuple``, ``set`` or ``dict`` as that type, with the class of its first item
when importable the same way; anything else gets no declaration (marker "`x` cannot be
inferred"). Classes are read with ``type(obj)`` and ``type.__dict__``, never
``getattr`` on the object. A module is declared only when jedi would read it from its
file: jedi asks every finder of ``sys.meta_path``, and a finder whose loader has no
file (an import hook such as pytest's rewriter) makes it import the module and read
live objects, so the provider declares a module, and a class of it, only when it and
each package above it that is loaded has a ``SourceFileLoader``, an
``ExtensionFileLoader`` or the ``BuiltinImporter``.

The covered shapes are an attribute after a base the static path cannot type: calls,
subscripts, literals, parenthesized expressions, chains that mix them, xoxo forms in
them, and the input of a value-pipe stage after Python stages. Names, plain chains,
``Typed`` bases and modules stay on the static path, so which provider answers depends
on the shape of the text, never on time.

On timeout the marker is ``python: jedi timed out`` and the job keeps running; its
answer is kept in a one-entry cache keyed by the shadow source. ``drain(timeout)`` (for
tests) submits an empty job and waits for it. The warm-up infers a fixed list of shapes
(``"".``, ``pathlib.Path("").``, ``subprocess.run([]).``, a ``Result`` placeholder,
``re.match("", "").``, a ``list[pathlib.Path]`` subscript) so that the first Tab finds
their modules parsed (0.7 to 0.8 s with a populated cache, 2 to 2.3 s on a first
session; typing loses no key). jedi's cache directory is ``$XDG_CACHE_HOME/xoxo/jedi``:
a first completion in a fresh process is 0.9 to 1.4 s with it empty and 0.16 to 0.36 s
populated. parso writes its pickles in place, so a process that exits during the
warm-up leaves a truncated file that every later job fails on: when a job raises
``EOFError`` or ``pickle.UnpicklingError`` the worker clears the directory and runs the
job once more. If jedi cannot be imported the marker is ``python: jedi is not
available``; ``config.jedi = False`` gives ``python: jedi is off``.

The language server's queries (hover, definition, references, signature help) run on the
same worker through ``submit``, which hands the job jedi and its
environment: ``lsp.python`` imports no jedi.
"""

import builtins
import gc
import importlib.machinery
import os
import pickle
import queue
import shutil
import sys
import threading
import time
import types
from collections.abc import Callable
from concurrent.futures import Future, TimeoutError
from pathlib import Path
from typing import Any

from xoxo.completion.contexts import Expr, Py, Shadow
from xoxo.completion.providers._static import importable, instance_dict
from xoxo.completion.rank import matches
from xoxo.completion.results import Candidate, ProviderResult
from xoxo.completion.sources import Sources
from xoxo.config import config

OFF = "python: jedi is off"
UNAVAILABLE = "python: jedi is not available"
TIMED_OUT = "python: jedi timed out"

# What the first Tab on each common shape needs parsed (T8.3's W2): the sources, with an
# empty prefix after the last `.`. Measured: 0.7-0.8 s with a populated cache.
WARM_UP = (
    '"".',
    'import pathlib\npathlib.Path("").',
    "import subprocess\nsubprocess.run([]).",
    "from xoxo.runtime.types import Result\n__xoxo_s0__: Result\n__xoxo_s0__.",
    'import re\nre.match("", "").',
    "import pathlib\nrows: list[pathlib.Path]\nrows[0].",
)

# A job that takes longer than this (seconds) parsed a big module (a first `numpy`
# inference: 1 s, and F2 after it 16 -> 46 ms p95, back to 19-20 ms with a freeze):
# its heap is frozen too. Not after every job.
SLOW_JOB = 0.5

_Names = tuple[tuple[str, str], ...]  # (name, jedi's type)
_Key = tuple[str, int, int]  # source, line, column


def provide(ctx: Py, sources: Sources) -> ProviderResult:
    """The candidates of an ``Expr`` base that start with the prefix."""
    base = ctx.base
    assert isinstance(base, Expr)
    if not config.jedi:
        return ProviderResult(marker=OFF)
    if _load() is None:
        return ProviderResult(marker=UNAVAILABLE)
    source, line, column, undeclared = _request(base.shadow, sources)
    try:
        found = _infer((source, line, column)).result(timeout=config.completion_timeout)
    except TimeoutError:
        return ProviderResult(marker=TIMED_OUT)
    candidates = tuple(
        Candidate(name, "py", kind) for name, kind in found if matches(name, ctx.prefix)
    )
    marker = None
    if not candidates and undeclared:
        marker = f"python: `{undeclared[0]}` cannot be inferred"
    return ProviderResult(candidates, marker)


def warm_up() -> None:
    """Import jedi and infer the shapes of ``WARM_UP`` once, in the worker thread, so
    that the first Tab finds their modules parsed. Waits for them, so that a Tab made
    meanwhile queues behind and finds the same caches.

    ``gc.freeze()`` after jedi's import and after each shape (the interim):
    jedi leaves about 400 k tracked objects in the shell, and every full collection
    would walk them (the longest pause during the warm-up, and later F2's 5k command
    names: 24 -> 108-140 ms p95). A frozen object is skipped by every later
    collection. The cost: a cycle among frozen objects that dies later is never freed
    (acyclic garbage still is, by reference counting), and whatever else the shell
    held at that moment is frozen with it (small, and it lives as long as the shell)."""
    if not config.jedi or _load() is None:
        return
    gc.freeze()  # jedi's import: see below
    for source in WARM_UP:
        lines = source.split("\n")
        _infer((source, len(lines), len(lines[-1]))).result()
        gc.freeze()


# --- jedi, loaded on first use -------------------------------------------------------

_lock = threading.Lock()
_jedi: Any = None
_failed = False
_environment: Any = None


def cache_directory() -> Path:
    """Where jedi (parso) keeps what it parsed: `$XDG_CACHE_HOME/xoxo/jedi`."""
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "xoxo" / "jedi"


def _load() -> Any:
    """The jedi module, configured once; None when it cannot be imported."""
    global _jedi, _failed, _environment
    with _lock:
        if _jedi is None and not _failed:
            try:
                import jedi
            except Exception:  # a broken install: ImportError, or an error at import
                _failed = True
                return None
            _guard_imports()
            _guard_sys_path()
            jedi.settings.cache_directory = str(cache_directory())
            _environment = jedi.InterpreterEnvironment()
            _jedi = jedi
        return _jedi


def _guard_imports() -> None:
    """Make jedi import nothing. jedi imports a compiled module with
    `__import__` in one function, `access.load_module`, which runs the `__init__.py` of
    the packages above the module and swaps `sys.path` process-wide. It is replaced once
    by a function that answers for a module already in `sys.modules` (what the original
    returns after its import, with no swap) and with None, the original's answer for a
    module it cannot import, for any other. Called under the lock, before any job."""
    from jedi.inference.compiled import access

    original = access.load_module
    if getattr(original, "__xoxo_guard__", False):
        return

    def load_module(inference_state: Any, dotted_name: str, sys_path: Any) -> Any:
        module = sys.modules.get(dotted_name)
        if module is None:
            return None
        return access.create_access_path(inference_state, module)

    load_module.__xoxo_guard__ = True  # type: ignore[attr-defined]
    load_module.__wrapped__ = original  # type: ignore[attr-defined]  # for the compat rows
    access.load_module = load_module


def _guard_sys_path() -> None:
    """Make jedi look for a module without swapping `sys.path`, which is the process's:
    an import of the user's failed meanwhile, and their `sys.path.insert(…)` was lost.
    The one function that does it, `functions.get_module_info`, is replaced once by one
    that gives its finder the path. Called under the lock, before any job."""
    from jedi.inference.compiled.subprocess import functions

    original = functions.get_module_info
    if getattr(original, "__xoxo_guard__", False):
        return

    def get_module_info(
        inference_state: Any, sys_path: Any = None, **kwargs: Any
    ) -> Any:
        if sys_path is not None:
            found = original(inference_state, path=list(sys_path), **kwargs)
            if found[1] is not None:
                return found
        # a builtin that no finder gives: jedi asks for it only without a path
        return original(inference_state, **kwargs)

    get_module_info.__xoxo_guard__ = True  # type: ignore[attr-defined]
    get_module_info.__wrapped__ = original  # type: ignore[attr-defined]  # as above
    functions.get_module_info = get_module_info


# --- the worker thread and the one-entry cache ---------------------------------------


class _Worker:
    """One daemon thread that runs the jobs one after the other: jedi keeps global
    caches and is not meant to run twice at once."""

    def __init__(self) -> None:
        self._jobs: queue.Queue[tuple[Callable[[], Any], Future[Any]]] = queue.Queue()
        threading.Thread(target=self._run, name="xoxo-jedi", daemon=True).start()

    def submit[T](self, job: Callable[[], T]) -> Future[T]:
        future: Future[T] = Future()
        self._jobs.put((job, future))
        return future

    def _run(self) -> None:
        while True:
            job, future = self._jobs.get()
            started = time.perf_counter()
            try:
                try:
                    result = job()
                except (EOFError, pickle.UnpicklingError):
                    # A pickle in parso's cache is truncated (a process exited while
                    # writing it): clear the directory, run the job once more.
                    shutil.rmtree(cache_directory(), ignore_errors=True)
                    result = job()
                future.set_result(result)
            except BaseException as error:  # reported to whoever waits
                future.set_exception(error)
            if time.perf_counter() - started > SLOW_JOB:
                gc.freeze()  # it parsed a big module: see `warm_up`


_worker: _Worker | None = None
_cache: tuple[_Key, Future[_Names]] | None = None


def _infer(key: _Key) -> Future[_Names]:
    """The answer for ``key``: the pending or finished one if the last request had the
    same key, else a new job."""
    global _cache
    with _lock:
        if _cache is not None and _cache[0] == key:
            cached = _cache[1]
            if not (cached.done() and cached.exception() is not None):
                return cached  # a failure is not kept: it is tried again
        future = _enqueue(lambda: _run(*key))
        _cache = (key, future)
        return future


def _enqueue[T](job: Callable[[], T]) -> Future[T]:
    """``job`` on the worker, started on first use. Called with the lock held."""
    global _worker
    if _worker is None:
        _worker = _Worker()
    return _worker.submit(job)


def submit[T](job: Callable[[Any, Any], T]) -> Future[T] | None:
    """``job(jedi, environment)`` on the worker, for the language server's queries:
    ``lsp.python`` imports no jedi and gets it here. Not through the one-entry cache.
    None when ``config.jedi`` is off or jedi cannot be imported; the caller waits for
    the future as ``provide`` does."""
    if not config.jedi:
        return None
    jedi = _load()
    if jedi is None:
        return None
    with _lock:
        return _enqueue(lambda: job(jedi, _environment))


def reset() -> None:
    """Forget the cached answer (for tests); a job already running goes on."""
    global _cache
    with _lock:
        _cache = None


def drain(timeout: float) -> bool:
    """Wait until every job submitted so far has ended (for tests): a job that a test's
    timeout left running would change the process's descriptors and recursion limit
    under the next test. True when they ended in time, or there is no worker. The
    worker runs jobs in order, so an empty job ends after all earlier ones; nothing is
    cancelled."""
    with _lock:
        worker = _worker
    if worker is None:
        return True
    try:
        worker.submit(lambda: ()).result(timeout)
    except TimeoutError:
        return False
    return True


def _run(source: str, line: int, column: int) -> _Names:
    """In the worker thread: jedi's completions at a position of the source."""
    script = _jedi.Script(source, environment=_environment)
    return tuple((c.name, c.type) for c in script.complete(line, column))


# --- the declarations of the free names ----------------------------------------------


def _request(shadow: Shadow, sources: Sources) -> tuple[str, int, int, list[str]]:
    """The source to give jedi (declarations in front of the shadow), the position of
    the cursor in it, and the names that cannot be declared."""
    imports: list[str] = []
    declarations: list[str] = []
    undeclared: list[str] = []
    namespace = sources.namespace()
    for name in shadow.free_names:
        if name not in namespace:
            if name not in vars(builtins):
                undeclared.append(name)
            continue
        found = _declare(name, namespace[name])
        if found is None:
            undeclared.append(name)
        else:
            imports += found[0]
            declarations.append(found[1])
    for placeholder, variable in shadow.env:
        kind = "list[str]" if sources.env_is_sequence(variable) else "str"
        declarations.append(f"{placeholder}: {kind}")
    lines = [*dict.fromkeys(imports), *declarations]
    source = "\n".join([*lines, shadow.source])
    return source, shadow.line + len(lines), shadow.column, undeclared


def _declare(name: str, obj: object) -> tuple[list[str], str] | None:
    """The imports and the line that tell jedi what ``name`` is, from what the object's
    class says (no attribute of the object is read); None if it cannot be said."""
    cls = type(obj)
    if issubclass(cls, types.ModuleType):
        module = instance_dict(obj).get("__name__")
        if (
            isinstance(module, str)
            and sys.modules.get(module) is obj
            and _is_read(module)
        ):
            return [f"import {module}"], f"import {module} as {name}"
        return None
    imports: list[str] = []
    if issubclass(cls, type):
        reference = _reference(obj, imports)  # type: ignore[arg-type]
        return None if reference is None else (imports, f"{name} = {reference}")
    if any(cls is kind for kind in (list, tuple, set, frozenset, dict)):
        return _declare_container(name, obj)
    reference = _reference(cls, imports)
    return None if reference is None else (imports, f"{name}: {reference}")


def _reference(cls: type, imports: list[str]) -> str | None:
    """`module.Qualname` of a class that can be imported by that name, after adding the
    import to ``imports``."""
    found = importable(cls)
    if found is None or not _is_read(found[0]):
        return None
    module, qualname = found
    imports.append(f"import {module}")
    return f"{module}.{qualname}"


_LOADERS = (
    importlib.machinery.SourceFileLoader,
    importlib.machinery.ExtensionFileLoader,
    importlib.machinery.BuiltinImporter,
    importlib.machinery.FrozenImporter,
)


def _is_read(module: str) -> bool:
    """Whether jedi reads the module and each package above it from files (or, for a
    compiled one, from the loaded module, which is imported already). jedi asks every
    finder of `sys.meta_path`; one that answers with a loader that has no file (an
    import hook such as pytest's) makes jedi import the module, and then it reads live
    objects: such a module is not declared (measured in T8.5's trap rows)."""
    parts = module.split(".")
    for end in range(1, len(parts) + 1):
        loaded = sys.modules.get(".".join(parts[:end]))
        if loaded is None:
            continue  # jedi finds it on `sys.path`, or does not find it: nothing live
        spec = instance_dict(loaded).get("__spec__")
        if type(spec) is not importlib.machinery.ModuleSpec:
            return False
        loader = vars(spec).get("loader")
        if not any(loader is k or type(loader) is k for k in _LOADERS):
            return False  # identity only: `==` could run the loader's code
    return True


def _declare_container(name: str, obj: Any) -> tuple[list[str], str]:
    """`list[pathlib.Path]` from the class of the first item, when it can be named;
    the bare type otherwise. Reads one item of an exact builtin container."""
    cls = type(obj)
    kind = cls.__name__
    imports: list[str] = []
    if len(obj) == 0:
        return [], f"{name}: {kind}"
    if cls is dict:
        key, value = next(iter(dict.items(obj)))
        named = [_reference(type(key), imports), _reference(type(value), imports)]
        if None in named:
            return [], f"{name}: dict"
        return imports, f"{name}: dict[{named[0]}, {named[1]}]"
    item = _reference(type(next(iter(obj))), imports)
    if item is None:
        return [], f"{name}: {kind}"
    return imports, f"{name}: {kind}[{item}{', ...' if cls is tuple else ''}]"
