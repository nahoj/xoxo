"""`shopt` over a ``Config`` of its own."""

import pytest

from xoxo.config import Config
from xoxo.interpreter.builtins.options import Shopt, option_names


def make() -> tuple[Shopt, Config]:
    target = Config()
    return Shopt(target), target


def test_the_options_are_the_boolean_fields() -> None:
    assert option_names() == [
        "carapace",
        "jedi",
        "highlight",
        "autopair",
        "failglob",
        "dotglob",
        "nocaseglob",
        "pipefail",
        "pretty",
    ]


def test_set_and_unset() -> None:
    shopt, target = make()
    assert shopt(["-u", "failglob", "jedi"]) == (None, None, 0)
    assert (target.failglob, target.jedi) == (False, False)
    assert shopt(["-s", "failglob"]) == (None, None, 0)
    assert target.failglob is True


def test_the_list_in_bashs_words() -> None:
    shopt, target = make()
    target.jedi = False
    out, err, status = shopt([])
    assert (err, status) == (None, 0)
    assert out is not None
    assert "jedi           \toff\n" in out
    assert out.splitlines()[0] == "carapace       \ton"
    assert shopt(["-p", "jedi"]) == ("shopt -u jedi\n", None, 1)
    assert shopt(["-u"]) == (
        "jedi           \toff\ndotglob        \toff\nnocaseglob     \toff\npipefail       \toff\n",
        None,
        0,
    )
    assert shopt(["-up"]) == (
        "shopt -u jedi\nshopt -u dotglob\nshopt -u nocaseglob\nshopt -u pipefail\n",
        None,
        0,
    )


def test_the_status_of_a_query() -> None:
    shopt, target = make()
    target.jedi = False
    assert shopt(["-q", "failglob"]) == (None, None, 0)
    assert shopt(["-q", "failglob", "jedi"]) == (None, None, 1)


@pytest.mark.parametrize(
    ("args", "err", "status"),
    [
        (["-s", "nope"], "shopt: nope: invalid shell option name\n", 1),
        (["nope"], "shopt: nope: invalid shell option name\n", 1),
        (["-x"], "shopt: -x: invalid option\nshopt: usage: shopt [-pqsu] [optname ...]\n", 2),
        (["-o", "pipefail"], "shopt: -o: invalid option\nshopt: usage: shopt [-pqsu] [optname ...]\n", 2),
        (["-su", "jedi"], "shopt: cannot set and unset shell options simultaneously\n", 1),
        (["-s", "prompt"], "shopt: prompt: invalid shell option name\n", 1),
    ],
)  # fmt: skip
def test_errors(args: list[str], err: str, status: int) -> None:
    shopt, _ = make()
    assert shopt(args) == (None, err, status)


def test_a_valid_name_is_set_beside_an_invalid_one() -> None:
    shopt, target = make()
    assert shopt(["-u", "nope", "jedi"])[2] == 1
    assert target.jedi is False


def test_double_dash_ends_the_flags() -> None:
    shopt, _ = make()
    assert shopt(["--", "-s"])[1] == "shopt: -s: invalid shell option name\n"
