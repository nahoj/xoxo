"""``providers._static``: reads that run no user code (criterion P2)."""

import sys
import types

import pytest

from xoxo.completion.providers._static import importable


def module(name: str, **names: object) -> types.ModuleType:
    made = types.ModuleType(name)
    made.__dict__.update(names)
    return made


class K:
    pass


@pytest.mark.parametrize(
    ("exported", "expected"),
    [
        (True, ("pkgx", "K")),  # 3.13's `pathlib._local.Path`, exported by `pathlib`
        (False, ("pkgx._impl", "K")),  # not exported: the private module stays
    ],
)
def test_a_class_of_a_private_submodule_is_named_by_its_package(
    exported: bool, expected: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(K, "__module__", "pkgx._impl")
    monkeypatch.setitem(sys.modules, "pkgx._impl", module("pkgx._impl", K=K))
    monkeypatch.setitem(
        sys.modules, "pkgx", module("pkgx", **({"K": K} if exported else {}))
    )
    assert importable(K) == expected


def test_a_class_its_module_does_not_hold_is_not_importable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(K, "__module__", "pkgx")
    monkeypatch.setitem(sys.modules, "pkgx", module("pkgx"))
    assert importable(K) is None
