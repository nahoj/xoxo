"""What the jedi provider relies on in jedi's internals (architecture.md, Risks).

The import guard wraps `jedi.inference.compiled.access.load_module`: a new jedi is a
deliberate upgrade, so these rows fail when it changes what the wrapper needs."""

import importlib
import inspect
import sys
from pathlib import Path
from typing import Any

import pytest
from jedi.inference.compiled import access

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
