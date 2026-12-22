"""Python completion from static reads (criterion P2)."""

import os
import pkgutil
import sys
import types
from pathlib import Path

import pytest

from tests.fakes import FakeSources
from xoxo.completion.contexts import Attr, Module, Names, Py, PyBase, Typed
from xoxo.completion.providers import python
from xoxo.completion.results import ProviderResult
from xoxo.runtime.types import Result
from xoxo.syntax.source import Span


def run(base: PyBase, prefix: str = "", **namespace: object) -> ProviderResult:
    ctx = Py(base, prefix, Span(0, 0))
    return python.provide(ctx, FakeSources(namespace=namespace))


def names(result: ProviderResult) -> set[str]:
    return {c.name for c in result.candidates}


class Plain:
    """A class with a class attribute, a method and an instance attribute."""

    shared = 1

    def __init__(self) -> None:
        self.own = 2

    def method(self) -> None: ...


# --- names ---------------------------------------------------------------------------


def test_names_are_the_namespace_builtins_and_keywords() -> None:
    result = run(Names(), "b", base_name=1, other=2)
    found = {c.name: (c.kind, c.meta) for c in result.candidates}
    assert found["base_name"] == ("py", "int")
    assert found["bool"] == ("py", "type")
    assert found["break"] == ("keyword", "")
    assert "other" not in found
    assert result.marker is None


@pytest.mark.parametrize("start", [True, False])
def test_export_and_local_x_at_a_statement_start(start: bool) -> None:
    found = names(run(Names(start)))
    assert ({"export", "local -x"} <= found) is start


def test_the_namespace_comes_before_the_builtins() -> None:
    result = run(Names(), "len", len="mine")
    assert next((c.name, c.meta) for c in result.candidates) == ("len", "str")


# --- attributes ----------------------------------------------------------------------

ATTR_ROWS = [
    (Attr(("os", "path")), "jo", {"join"}),
    (Attr(("os",)), "pa", {"path", "pathsep"}),
    (Attr(("str",)), "upp", {"upper"}),  # a builtin, as a class
    (Attr(("Plain",)), "", {"shared", "method", "__init__"}),
    (Attr(("plain",)), "", {"shared", "method", "own"}),  # class chain and instance
    (Attr(("plain", "method")), "__c", {"__call__"}),
    (Attr(("os", "nope", "x")), "", set()),
    (Typed(str), "str", {"strip"}),
    (Typed(Result), "", {"returncode", "pipestatus", "out", "err", "cmd"}),
    (Typed(Result), "re", {"returncode"}),
    (Typed(Result), "pi", {"pipestatus"}),
    (Typed(Path), "exi", {"exists"}),
]


def attr_row_id(row: object) -> str:
    """A set's repr varies with the hash seed: ids must agree in every xdist worker."""
    return repr(sorted(row)) if isinstance(row, set) else repr(row)


@pytest.mark.parametrize(("base", "prefix", "contains"), ATTR_ROWS, ids=attr_row_id)
def test_attributes(base: PyBase, prefix: str, contains: set[str]) -> None:
    result = run(base, prefix, os=os, Plain=Plain, plain=Plain())
    found = names(result)
    assert contains <= found
    assert found or not contains  # nothing is found only where nothing is expected
    assert result.marker is None


def test_an_undefined_first_name_says_so() -> None:
    """`x = os.pa⇥` before `import os`: not silent (T7.9)."""
    result = run(Attr(("nope",)), "", os=os)
    assert result.candidates == ()
    assert (
        result.marker == "python: `nope` is not defined, so its attributes are unknown"
    )
    result = run(Attr(("nope", "x")), "", os=os)  # the first name, not a later one
    assert result.marker is not None and "`nope`" in result.marker
    assert run(Attr(("os", "nope")), "", os=os).marker is None  # a missing attribute


def test_instance_members_have_the_type_of_their_value() -> None:
    result = run(Attr(("plain",)), "", plain=Plain())
    assert {c.name: c.meta for c in result.candidates}["own"] == "int"


def test_a_property_is_not_read() -> None:
    class WithProperty:
        @property
        def computed(self) -> object:
            raise AssertionError("the property was read")

    result = run(Attr(("w", "computed")), "", w=WithProperty())
    assert (result.candidates, result.marker) == (
        (),
        "python: `w.computed` is computed at run time",
    )


# --- modules -------------------------------------------------------------------------


def test_top_level_modules() -> None:
    assert {"argparse", "sys", "os"} <= names(run(Module(""), "a")) | {"sys", "os"}
    assert {"argparse", "array"} <= names(run(Module(""), "ar"))
    assert "sys" in names(run(Module(""), "sy"))  # built in: not a file


def test_submodules_of_a_package_and_of_a_loaded_module() -> None:
    assert "dom" in names(run(Module("xml"), "do"))  # found on disk, not imported
    assert "path" in names(run(Module("os"), "pa"))  # loaded, not a file
    assert "decoder" in names(run(Module("json"), "dec"))
    assert names(run(Module("no_such_package"), "")) == set()


def test_members_of_a_module_only_when_it_is_imported() -> None:
    assert "dumps" in names(run(Module("json", members=True), "du"))
    assert "dumps" not in names(run(Module("json"), "du"))  # `import json.du`
    sys.modules.pop("zipapp", None)
    result = run(Module("zipapp", members=True), "")
    assert "zipapp" not in sys.modules  # nothing was imported
    assert (names(result), result.marker) == (
        set(),
        "python: `zipapp` is not imported, its names are unknown",
    )


def test_the_module_list_is_built_once(monkeypatch: pytest.MonkeyPatch) -> None:
    python.warm_up()

    def fail(*_a: object, **_k: object) -> None:
        raise AssertionError("the module list was built again")

    monkeypatch.setattr(pkgutil, "iter_modules", fail)
    assert "argparse" in names(run(Module(""), "argp"))


# --- no user code ----------------------------------------------------------------


CALLS: list[str] = []


def record(what: str) -> None:
    CALLS.append(what)


class TrapMeta(type):
    def __getattribute__(cls, name: str) -> object:
        record(f"meta.__getattribute__({name})")
        return super().__getattribute__(name)

    def __dir__(cls) -> list[str]:
        record("meta.__dir__")
        return []

    def __instancecheck__(cls, obj: object) -> bool:
        record("meta.__instancecheck__")
        return False


class TrapDescriptor(metaclass=TrapMeta):
    def __get__(self, obj: object, cls: type | None = None) -> object:
        record("descriptor.__get__")
        return 1


class Trap(metaclass=TrapMeta):
    plain_attr = 1
    descriptor = TrapDescriptor()

    def __getattr__(self, name: str) -> object:
        record(f"__getattr__({name})")
        return 1

    def __getattribute__(self, name: str) -> object:
        record(f"__getattribute__({name})")
        return super().__getattribute__(name)

    def __dir__(self) -> list[str]:
        record("__dir__")
        return []

    @property
    def prop(self) -> object:
        record("prop")
        return 1

    @property  # type: ignore[misc]
    def __class__(self) -> type:  # type: ignore[override]
        record("__class__")
        return Trap

    def method(self) -> None:
        record("method")


class EqMeta(type):
    def __eq__(cls, other: object) -> bool:
        record("eqmeta.__eq__")
        return False

    __hash__ = type.__hash__


class EqTrap(metaclass=EqMeta):
    def m(self) -> str:
        return "s"


def trapped_module() -> types.ModuleType:
    module = types.ModuleType("trapped")
    module.x = 1  # type: ignore[attr-defined]
    module.__dict__["__getattr__"] = lambda name: record(f"module.__getattr__({name})")
    module.__dict__["__dir__"] = lambda: record("module.__dir__") or []
    return module


@pytest.mark.parametrize(
    "base",
    [
        Names(),
        Attr(("trap",)),
        Attr(("trap", "prop")),
        Attr(("trap", "descriptor")),
        Attr(("trap", "method")),
        Attr(("Trap",)),
        Attr(("Trap", "descriptor")),
        Attr(("mod",)),
        Attr(("mod", "x")),
        Typed(Trap),
        Attr(("eq",)),
        Attr(("eq", "m")),
        Attr(("EqTrap",)),
        Typed(EqTrap),
        Module("trapped", members=True),
    ],
    ids=repr,
)
def test_user_code_never_runs(base: PyBase, monkeypatch: pytest.MonkeyPatch) -> None:
    """A namespace of trap objects: classes, instances, descriptors, modules whose
    every hook records a call. Completing never touches one."""
    module = trapped_module()
    monkeypatch.setitem(sys.modules, "trapped", module)
    trap = Trap()
    CALLS.clear()
    result = run(base, "", trap=trap, Trap=Trap, mod=module, eq=EqTrap(), EqTrap=EqTrap)
    list(result.candidates)
    assert CALLS == []


def test_the_traps_are_listed_without_being_read() -> None:
    CALLS.clear()
    found = names(run(Attr(("trap",)), "", trap=Trap()))
    assert {"plain_attr", "descriptor", "prop", "method"} <= found
    assert "x" in names(run(Attr(("mod",)), "", mod=trapped_module()))
    assert CALLS == []


def test_names_the_runtime_links_into_builtins_are_not_offered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import builtins

    monkeypatch.setattr(builtins, "evalx", print, raising=False)
    ctx = Py(Names(), "eva", Span(0, 0))
    plain = python.provide(ctx, FakeSources())
    hidden = python.provide(ctx, FakeSources(runtime_builtins={"evalx"}))
    assert names(plain) == {"eval", "evalx"}
    assert names(hidden) == {"eval"}


def test_the_session_object_offers_its_three_names_and_nothing_else() -> None:
    from xoxo.runtime.at_session import AtSession, EnvView

    public = {n for n in names(run(Typed(AtSession))) if not n.startswith("_")}
    assert public == {"env", "imp", "lastcmd"}
    metas = {
        c.name: c.meta for c in run(Typed(AtSession)).candidates if c.name in public
    }
    assert metas == {"env": "property", "imp": "property", "lastcmd": "property"}
    assert {"get", "swap", "help"} <= names(run(Typed(EnvView)))
    assert "detype" not in names(run(Typed(EnvView), "d"))
