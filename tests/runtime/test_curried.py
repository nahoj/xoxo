"""``runtime.curried``: where xoxo's ``map`` and ``filter`` must be Python's. What a
function alone gives is in ``tests/cases/chains.xo``."""

import builtins
import inspect
from collections.abc import Callable, Iterable
from typing import Any

import pytest

from xoxo.runtime.curried import CURRIED

BOTH = pytest.mark.parametrize("name", ["map", "filter"])


def _outcome(call: Callable[[], Any]) -> object:
    try:
        made = call()
        return (type(made), list(made))
    except Exception as error:
        return (type(error), str(error))


CALLS: list[tuple[tuple[Any, ...], dict[str, Any]]] = [
    ((), {}),
    ((), {"strict": True}),
    ((str, [1, 2]), {}),
    ((None, [0, 1]), {}),
    ((max, [1, 3], [2, 0]), {}),
    ((str, [1]), {"nope": 1}),
    ((str, 3), {}),
]


@BOTH
@pytest.mark.parametrize(("args", "kwargs"), CALLS, ids=map(repr, CALLS))
def test_any_other_call_is_pythons(
    name: str, args: tuple[Any, ...], kwargs: dict[str, Any]
) -> None:
    ours, theirs = CURRIED[name], getattr(builtins, name)
    assert _outcome(lambda: ours(*args, **kwargs)) == _outcome(
        lambda: theirs(*args, **kwargs)
    )


@pytest.mark.parametrize("kwargs", [{}, {"strict": True}, {"nope": 1}], ids=str)
def test_the_keywords_of_map_go_through(kwargs: dict[str, Any]) -> None:
    """`strict` is 3.14's: on 3.13 the function raises Python's error."""
    assert _outcome(lambda: CURRIED["map"](str, **kwargs)([1])) == _outcome(
        lambda: builtins.map(str, [1], **kwargs)
    )


@BOTH
def test_they_are_types_as_pythons(name: str) -> None:
    ours: Any = CURRIED[name]
    theirs = getattr(builtins, name)
    made = ours(str, [1])
    assert type(made) is theirs
    assert isinstance(made, ours) and issubclass(theirs, ours)
    assert not isinstance([], ours) and not issubclass(list, ours)
    assert repr(ours) == repr(theirs)

    class Sub(ours, Iterable):  # type: ignore[type-arg]
        pass

    own = Sub(str, [1])
    assert type(own) is Sub and isinstance(own, ours) and isinstance(own, theirs)
    assert issubclass(Sub, ours) and not isinstance(made, Sub)
    with pytest.raises(TypeError):
        Sub(str)  # Python's: a subclass takes no function alone


@BOTH
def test_their_signature_is_pythons(name: str) -> None:
    """For ``help``. Python 3.13 has none, for either."""

    def signature(of: Any) -> object:
        try:
            return inspect.signature(of)
        except ValueError:
            return ValueError

    assert signature(CURRIED[name]) == signature(getattr(builtins, name))
