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
    lookup,
    pushed,
    remove,
    snapshot,
    unlayered,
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


def test_a_subshell_layer_hides_those_under_it() -> None:
    """Its copy is taken when it starts: nothing done in it reaches them."""
    outer = Layer({"A": CellType("a"), "E": CellType()})
    with pushed(outer), pushed(layer(subshell=True)):
        assert find("A") is None and visible() == {}
        assert write("E", 1)
        assert remove("A")
    with pytest.raises(ValueError):
        _ = outer.cells["E"].cell_contents
    assert outer.cells["A"].cell_contents == "a"


def test_a_snapshot_copies_what_is_visible() -> None:
    outer = Layer({"A": CellType("outer"), "E": CellType(), "L": CellType(["x"])})
    with pushed(outer), pushed(layer(A="inner", D=DELETED)):
        copy = snapshot()
    assert copy.subshell
    assert {name: cell.cell_contents for name, cell in copy.cells.items()} == {
        "A": "inner",
        "D": DELETED,
        "E": DELETED,
        "L": ["x"],
    }
    assert copy.cells["L"] is not outer.cells["L"]
    with pushed(copy):
        lookup("L").append("y")  # type: ignore[attr-defined]
        again = snapshot()
    assert outer.cells["L"].cell_contents == ["x"]
    assert again.cells["L"].cell_contents == ["x", "y"]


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


def test_a_subshell_leaves_the_exported_globals_as_they_were() -> None:
    flagged, mutable = [1], [2]
    names = session({"A": flagged, "B": mutable, "C": 3, "D": 4}, B="", D="")
    names.assign("A", flagged)
    with names.kept():
        mutable.append(5)
        names.namespace["D"] = "changed"
        names.assign("C", "written")
        with names.kept():
            names.assign("C", "again")
            assert names.remove("A")
        assert names.namespace["C"] == "written" and names.namespace["A"] is flagged
    assert names.namespace == {"A": flagged, "B": [2], "C": 3, "D": 4}
    assert names.namespace["A"] is flagged and names.flagged == {"A"}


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
