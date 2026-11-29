"""`set` over a ``Config`` of its own and a recording trace (decision 160)."""

import pytest

from xoxo.config import Config
from xoxo.interpreter.set_builtin import USAGE, Set
from xoxo.interpreter.shopt import Shopt, option_names

Result = tuple[str | None, str | None, int]


class Rig:
    def __init__(self, *, traceable: bool = True) -> None:
        self.target = Config()
        self.traces: list[bool] = []
        self.traceable = traceable
        self.set = Set(Shopt(self.target), self.trace)

    def trace(self, on: bool) -> bool:
        self.traces.append(on)
        return self.traceable


def invalid(letter: str, reason: str | None = None) -> str:
    suffix = f": {reason}" if reason else ""
    return f"set: {letter}: invalid option{suffix}\n{USAGE}"


def test_o_sets_and_unsets_a_shopt_option() -> None:
    rig = Rig()
    assert rig.set(["-o", "dotglob"]) == (None, None, 0)
    assert rig.target.dotglob is True
    assert rig.set(["+o", "dotglob"]) == (None, None, 0)
    assert rig.target.dotglob is False


def test_o_alone_lists_as_shopt() -> None:
    rig = Rig()
    out, err, status = rig.set(["-o"])
    assert (err, status) == (None, 0)
    assert out == Shopt(rig.target)([])[0]
    assert out is not None
    assert out.splitlines()[0] == "carapace       \ton"


def test_plus_o_alone_prints_set_lines() -> None:
    rig = Rig()
    out, err, status = rig.set(["+o"])
    assert (err, status) == (None, 0)
    assert out is not None
    lines = out.splitlines()
    assert [line.split()[-1] for line in lines] == option_names()
    assert lines[0] == "set -o carapace"
    assert "set +o dotglob" in lines


def test_an_unknown_option_name_is_status_1() -> None:
    rig = Rig()
    assert rig.set(["-o", "nosuch"]) == (
        None,
        "set: nosuch: invalid shell option name\n",
        1,
    )


def test_an_empty_name_is_a_name() -> None:
    # `""[:1] in "-+"` is true: the empty word was read as no name (review)
    assert Rig().set(["-o", ""])[1:] == ("set: : invalid shell option name\n", 1)


def test_o_then_plus_o_in_one_call() -> None:
    rig = Rig()
    assert rig.set(["-o", "dotglob", "+o", "jedi"]) == (None, None, 0)
    assert (rig.target.dotglob, rig.target.jedi) == (True, False)


def test_o_before_an_option_lists_as_bash_does() -> None:
    rig = Rig()
    out, err, status = rig.set(["-o", "-x"])
    assert (out, err, status) == (Shopt(rig.target)([])[0], None, 0)
    assert rig.traces == [True]


def test_letters_combine() -> None:
    rig = Rig()
    assert rig.set(["-xo", "dotglob"]) == (None, None, 0)
    assert rig.traces == [True]
    assert rig.target.dotglob is True


def test_x_and_plus_x() -> None:
    rig = Rig()
    assert rig.set(["-x"]) == (None, None, 0)
    assert rig.set(["+x"]) == (None, None, 0)
    assert rig.traces == [True, False]


def test_x_without_xoxo_code_is_status_1() -> None:
    rig = Rig(traceable=False)
    assert rig.set(["-x"]) == (None, "set: -x: no xoxo code to trace\n", 1)


@pytest.mark.parametrize(
    ("args", "first"),
    [
        (["-e"], invalid("-e", "a script already stops at a failed command")),
        (["-u"], invalid("-u", "an unset `$NAME` is already an error")),
        (["-k"], invalid("-k")),
        (["+L"], invalid("+L")),
        (["word"], f"set: word: invalid option\n{USAGE}"),
    ],
)
def test_any_other_letter_is_status_2(args: list[str], first: str) -> None:
    assert Rig().set(args) == (None, first, 2)


def test_no_argument_is_the_usage() -> None:
    assert Rig().set([]) == (None, USAGE, 2)
