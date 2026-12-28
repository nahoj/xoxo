"""``variables``: the layers over the environment's store."""

import builtins
import threading
from contextvars import copy_context
from types import CellType
from typing import TYPE_CHECKING, Any

import pytest

from xoxo.runtime.variables import (
    COUNT,
    DELETED,
    STACK,
    STORE_ONLY,
    Builtins,
    Layer,
    Variables,
    count_in,
    export,
    find,
    hides,
    inherit,
    lookup,
    pushed,
    pushed_subshell,
    remove,
    unlayered,
    unset,
    visible,
    write,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


def layer(subshell: bool = False, **values: object) -> Layer:
    return Layer({name: CellType(value) for name, value in values.items()}, subshell)


def test_without_a_layer_the_store_is_to_be_written() -> None:
    assert find("A") is None and visible() == {}
    assert not write("A", 1) and not remove("A")
    with pytest.raises(KeyError):
        lookup("A")


def test_the_innermost_cell_is_read_and_assigned() -> None:
    outer, inner = layer(A="outer", B="b"), layer(A="inner")
    with pushed(outer), pushed(inner):
        assert find("A") is inner.cells["A"]
        assert visible() == {"A": "inner", "B": "b"}
        assert write("A", 1) and write("B", 2)
        assert not write("C", 3)  # no subshell: the store's
    assert (inner.cells["A"].cell_contents, outer.cells["A"].cell_contents) == (
        1,
        "outer",
    )
    assert outer.cells["B"].cell_contents == 2


def test_a_cell_is_the_locals_own() -> None:
    def function() -> tuple[object, object]:
        x = "before"

        def inner() -> str:
            return x

        assert inner.__closure__ is not None
        with pushed(Layer({"x": inner.__closure__[0]})):
            write("x", "written")
            seen = x
            x = "assigned"
            return seen, lookup("x")

    assert function() == ("written", "assigned")


def test_an_empty_cell_is_unset_and_takes_a_write() -> None:
    empty = Layer({"A": CellType()})
    with pushed(layer(A="outer")), pushed(empty):
        assert lookup("A") is DELETED and visible() == {"A": DELETED}
        assert write("A", "inner")
        assert lookup("A") == "inner"
    assert empty.cells["A"].cell_contents == "inner"


def test_removing_an_export_shows_what_is_under_it() -> None:
    outer, inner = layer(A="outer"), layer(A="inner")
    with pushed(outer), pushed(inner):
        assert remove("A")
        assert lookup("A") == "outer"
        assert remove("A")
        assert not remove("A")  # the store's
    assert not inner.cells and not outer.cells


def test_a_subshell_creates_what_it_does_not_find() -> None:
    own = layer(subshell=True)
    with pushed(own), pushed(layer(B="b")):
        assert write("A", 1) and write("B", 2)
    assert {name: cell.cell_contents for name, cell in own.cells.items()} == {"A": 1}


@pytest.mark.parametrize("below", [{}, {"A": "1"}], ids=["store", "own"])
def test_a_name_removed_in_a_subshell_stays_unset(below: dict[str, object]) -> None:
    with pushed(layer(subshell=True, **below)):
        assert remove("A")
        assert lookup("A") is DELETED
        assert write("A", 2)
        assert lookup("A") == 2


def test_an_export_removed_in_a_subshell() -> None:
    """The function's export goes, then the subshell's own variable is unset."""
    with pushed(layer(subshell=True, A="own")), pushed(layer(A="export")):
        assert remove("A") and lookup("A") == "own"
        assert remove("A") and lookup("A") is DELETED


def test_a_subshell_runs_on_copies_then_its_own_layer() -> None:
    """Nothing done in it reaches the cells of its callers."""
    outer = Layer({"A": CellType("outer"), "E": CellType(), "L": CellType(["x"])})
    inner = layer(A="inner", D=DELETED)
    shell = {"PATH": ["/bin"], "A": "store"}
    with pushed(outer), pushed(inner), pushed_subshell(shell) as own:
        assert visible() == {
            "A": "inner",
            "D": DELETED,
            "E": DELETED,
            "L": ["x"],
            "PATH": ["/bin"],
        }
        # by value; `A` is in a layer: its copy is what `del` uncovers
        assert own.cells.keys() == {"PATH"}
        assert lookup("PATH") is not shell["PATH"]
        lookup("L").append("y")  # type: ignore[attr-defined]
        with pushed_subshell({}):
            assert lookup("L") == ["x", "y"]
            assert write("A", "written") and remove("L")
        assert (lookup("A"), lookup("L")) == ("inner", ["x", "y"])
        assert write("E", 1)
        assert remove("A") and lookup("A") == "outer"
    assert outer.cells["L"].cell_contents == ["x"]
    assert outer.cells["A"].cell_contents == "outer"
    assert inner.cells["A"].cell_contents == "inner"
    with pytest.raises(ValueError):
        _ = outer.cells["E"].cell_contents
    assert STACK.get() == ()


def test_an_inherited_local() -> None:
    """It says nothing until it is assigned, and unset once it is deleted."""
    cell = CellType()
    with pushed(layer(A="caller")), pushed_subshell({}) as own:
        inherit("A", cell)
        assert lookup("A") == "caller" and visible() == {"A": "caller"}
        assert write("A", "a callee's") and lookup("A") == "a callee's"
        cell.cell_contents = "assigned"
        assert lookup("A") == "assigned" and visible() == {"A": "assigned"}
        with pushed_subshell({}) as inner:
            assert inner.inherited == {} and lookup("A") == "assigned"
        del cell.cell_contents
        unset("A")
        assert lookup("A") is DELETED and own.cells["A"] is cell
        cell.cell_contents = "again"
        assert lookup("A") == "again"


def test_a_subshell_layer_of_shell_names_is_not_counted() -> None:
    namespace: dict[str, Any] = {}
    count_in(namespace)
    start = namespace[COUNT]
    with pushed_subshell({"PATH": [], "LC_ALL": "C"}):
        assert namespace[COUNT] == start
        assert write("A", 1)
        assert namespace[COUNT] == start + 1
    assert namespace[COUNT] == start


def test_layers_are_removed_after_an_exception() -> None:
    with pytest.raises(RuntimeError), pushed(layer()), pushed(layer()):
        raise RuntimeError
    assert STACK.get() == ()


def test_the_layers_with_a_cell_are_counted() -> None:
    namespace: dict[str, Any] = {}
    count_in(namespace)
    start = namespace[COUNT]
    empty, own = Layer(call=True), layer(subshell=True)
    with pushed(own), pushed(empty), pushed(layer(A=1)):
        assert namespace[COUNT] == start + 1
        export("B", CellType(2))
        export("C", CellType(3))  # the same layer
        assert namespace[COUNT] == start + 2 and empty.cells.keys() == {"B", "C"}
        assert write("D", 4)  # none of the reachable layers has it: the subshell's
        assert namespace[COUNT] == start + 3
    assert namespace[COUNT] == start


def test_an_export_does_not_leave_a_subshell_started_in_the_call() -> None:
    call, own, cell = Layer(call=True), layer(subshell=True), CellType(1)
    with pushed(call):
        with pushed(own):
            export("A", cell)
        assert not call.cells and own.cells == {"A": cell}


def test_blocks_left_out_of_order_take_their_own_layer() -> None:
    """A generator suspended in a `swap` may close after a later block opened."""
    first, second = pushed(layer(A=1)), pushed(layer(B=2))
    first.__enter__()
    second.__enter__()
    first.__exit__(None, None, None)
    assert visible() == {"B": 2}
    second.__exit__(None, None, None)
    assert STACK.get() == ()


@pytest.mark.parametrize(
    ("name", "cell", "hidden"),
    [
        ("A", CellType(1), True),
        ("A", CellType(), True),  # unset: no global shows
        ("len", CellType(1), True),
        ("len", CellType(), False),  # unset: the builtin does
    ],
)
def test_what_hides_a_global(name: str, cell: CellType, hidden: bool) -> None:
    assert not hides(name)
    with pushed(Layer({name: cell})):
        assert hides(name) is hidden


def test_unlayered_hides_every_layer_for_its_body() -> None:
    one = layer(A=1)
    with pushed(one):
        with unlayered():
            assert find("A") is None
        assert STACK.get() == (one,)


def test_the_layers_are_the_threads() -> None:
    seen: list[dict[str, object]] = []

    def read() -> None:
        seen.append(visible())

    with pushed(layer(A=1)):
        for thread in (
            threading.Thread(target=read),
            threading.Thread(target=copy_context().run, args=(read,)),
        ):
            thread.start()
            thread.join(10)
    assert seen == [{}, {"A": 1}]


class Store:
    def __init__(self, **values: object) -> None:
        self.global_env: Mapping[str, object] = values

    def check_env(self, name: str, value: object) -> None:
        pass

    def env_overridden(self, name: str) -> bool:
        return False

    def delete_global_env(self, name: str) -> None:
        assert isinstance(self.global_env, dict)
        self.global_env.pop(name, None)


def session(namespace: dict[str, Any], **store: object) -> Variables:
    return Variables(namespace, Store(**store))


def test_a_global_is_exported_when_it_is_flagged_or_set_in_the_store() -> None:
    names = session(
        {"A": 1, "B": 2, "C": 3, "_": 4, "__name__": 5},
        A="old",
        D="old",
        _="old",
        __name__="old",
    )
    assert names.exported() == {"A": 1}
    assert names.assign("B", 6) and names.namespace["B"] == 6
    assert names.exported() == {"A": 1, "B": 6}
    for name in ("_", "__name__", "D"):  # never a global's, or no global
        assert not names.assign(name, 7)
    with pytest.raises(KeyError):
        names.lookup("C")


def test_removing_and_unsetting() -> None:
    names = session({"A": 1, "B": 2}, A="old", B="old")
    assert not names.remove("C")
    assert names.remove("A") and "A" not in names.namespace
    del names.namespace["B"]  # Python's `del`, then what follows it
    names.unset("B")
    assert names.store.global_env == {"A": "old"} and names.exported() == {}


def test_export_in_a_subshell_copies_the_value() -> None:
    mutable = [1]
    names = session({"A": mutable, "B": 2}, A="")
    with pushed_subshell({}):
        names.export("A")
        names.export("B")
        names.export("C", lambda: "local")
        assert lookup("A") == mutable and lookup("A") is not mutable
        assert (lookup("B"), lookup("C")) == (2, "local")
    assert names.flagged == set()


def test_what_a_name_is_inherited_from() -> None:
    names = session({"A": 1, "B": 2, "F": 3}, A="", S="")
    names.flagged.add("F")
    with pushed(layer(L=1, D=DELETED)):
        found = [name for name in "ABDFLSZ" if names.inherited(name)]
    assert found == ["A", "F", "L", "S"]


def test_unlayered_hides_the_session_too() -> None:
    assert not STORE_ONLY.get()
    with unlayered():
        assert STORE_ONLY.get()
    assert not STORE_ONLY.get()


def test_the_builtins_of_the_namespace(monkeypatch: pytest.MonkeyPatch) -> None:
    variables = {"HOME": "/h", "print": "inherited"}
    mapping = Builtins(variables.__getitem__)
    namespace: dict[str, Any] = {"__builtins__": mapping}
    assert eval("HOME", namespace) == "/h"
    assert eval("print", namespace) is print  # a builtin comes first
    with pytest.raises(NameError, match="'nope'"):
        eval("nope", namespace)
    # `_` changes, and a builtin may come later: both are looked up as they are then
    monkeypatch.setattr(builtins, "_", "shown", raising=False)
    monkeypatch.setattr(builtins, "added_xoxo", 1, raising=False)
    assert eval("(_, added_xoxo)", namespace) == ("shown", 1)
