"""What the jedi provider relies on in jedi's internals (architecture.md, Risks).

The guards wrap `jedi.inference.compiled.access.load_module` and `get_module_info` of
its `subprocess.functions`: a new jedi is a deliberate upgrade, so these rows fail when
it changes what the wrappers need."""

import importlib
import inspect
import sys
from pathlib import Path
from typing import Any

import pytest
from jedi.inference.compiled import access
from jedi.inference.compiled.subprocess import functions

from tests.completion.contexts import CURSOR
from tests.completion.test_jedi import complete
from xoxo.completion.providers import jedi as provider
from xoxo.config import config


def test_load_module_takes_the_state_the_name_and_the_path() -> None:
    provider._load()
    original = access.load_module.__wrapped__  # type: ignore[attr-defined]
    assert list(inspect.signature(original).parameters) == [
        "inference_state",
        "dotted_name",
        "sys_path",
    ]


def test_create_access_path_exists() -> None:
    assert callable(access.create_access_path)


def test_the_in_process_path_reaches_the_wrapper(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    unloaded = [
        m for m in ("syslog", "_lsprof", "mmap", "_curses") if m not in sys.modules
    ]
    if not unloaded:
        pytest.skip("every candidate compiled module is loaded already")
    target = unloaded[0]
    provider._load()
    # The provider's own deadline (2 s) can cut jedi before it infers the import under
    # load (T17.0g); this row is about what jedi calls, not how fast.
    monkeypatch.setattr(config, "completion_timeout", 30.0)
    guard = access.load_module
    calls: list[str] = []

    def counting(inference_state: Any, dotted_name: str, sys_path: Any) -> Any:
        calls.append(dotted_name)
        return guard(inference_state, dotted_name, sys_path)

    monkeypatch.setattr(access, "load_module", counting)
    (tmp_path / "xoxo_compat_lazy.py").write_text(
        f"def f():\n    import {target}\n    return {target}\n"
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    importlib.invalidate_caches()
    lazy = importlib.import_module("xoxo_compat_lazy")
    try:
        provider.reset()
        done = complete("@ lazy.f()." + CURSOR, namespace={"lazy": lazy})
    finally:
        sys.modules.pop("xoxo_compat_lazy", None)
    assert provider.TIMED_OUT not in done.markers, "jedi did not answer in 30 s"
    assert target in calls, "jedi no longer calls load_module for a compiled module"
    assert target not in sys.modules


def test_the_wrapper_answers_none_for_a_module_that_is_not_loaded() -> None:
    provider._load()
    assert access.load_module(None, "no_such_module_xoxo", sys.path) is None


def test_the_guard_wraps_once() -> None:
    provider._load()
    first = access.load_module
    provider._guard_imports()
    provider._guard_imports()
    assert access.load_module is first


def test_jedi_never_replaces_sys_path(monkeypatch: pytest.MonkeyPatch) -> None:
    """The user's `sys.path.insert` would be lost, and their import fail."""
    provider._load()
    monkeypatch.setattr(config, "completion_timeout", 30.0)
    original = functions._find_module
    before = sys.path
    seen: list[tuple[str, bool]] = []

    def finding(string: str, *args: Any, **kwargs: Any) -> Any:
        seen.append((string, sys.path is before))
        return original(string, *args, **kwargs)

    monkeypatch.setattr(functions, "_find_module", finding)
    provider.reset()
    done = complete("@ __import__('fractions').Fraction(1).limit" + CURSOR)
    assert provider.TIMED_OUT not in done.markers, "jedi did not answer in 30 s"
    assert seen, "jedi no longer looks for modules with `_find_module`"
    assert all(kept for _, kept in seen)


def test_modules_are_found_on_the_path_that_jedi_gives(tmp_path: Path) -> None:
    provider._load()
    (tmp_path / "xoxo_compat_found.py").write_text("x = 1\n")

    def find(name: str, path: list[str]) -> tuple[Any, bool | None]:
        return functions.get_module_info(
            None, string=name, full_name=name, sys_path=path, is_global_search=True
        )

    assert find("xoxo_compat_found", [str(tmp_path)])[1] is False
    assert find("xoxo_compat_found", [])[1] is None
    assert find("json", sys.path)[1] is True
    assert find("_io", sys.path) == (None, False)
