"""``variables``: the layers over the environment's store."""

import threading
from contextvars import copy_context
from types import CellType

import pytest

from xoxo.runtime.variables import (
    DELETED,
    STACK,
    Layer,
    find,
    lookup,
    pushed,
    remove,
    snapshot,
    unlayered,
    visible,
    write,
)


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


def test_an_empty_cell_says_nothing_and_takes_a_write() -> None:
    empty = Layer({"A": CellType()})
    with pushed(layer(A="outer")), pushed(empty):
        assert lookup("A") == "outer" and visible() == {"A": "outer"}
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
