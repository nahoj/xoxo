"""The prompt's display of values (decision 201): layout, tables, the hook's protocol."""

import builtins
import sys
from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import pytest

from xoxo.config import config
from xoxo.repl.display import displayhook, render
from xoxo.runtime.types import Result

TABLE = " n    size\n─────────────\n a       3\n bb     10\n"


class BrokenRich:
    def __rich_repr__(self) -> Any:
        raise RuntimeError("broken")

    def __repr__(self) -> str:
        return "<broken>"


class BrokenRepr:
    def __repr__(self) -> str:
        raise ValueError("no repr")


@pytest.fixture(autouse=True)
def restore_config() -> Iterator[None]:
    saved = replace(config)
    yield
    for name, value in vars(saved).items():
        setattr(config, name, value)


def lines(text: str) -> list[str]:
    return [line.rstrip() for line in text.splitlines()]


CASES = [
    pytest.param(
        {"name": "xoxo", "deps": ["xonsh", "prompt_toolkit", "jedi"]},
        [
            "{",
            "    'name': 'xoxo',",
            "    'deps': ['xonsh', 'prompt_toolkit', 'jedi']",
            "}",
        ],
        id="a dict that does not fit: one item per line",
    ),
    pytest.param({"a": 1}, ["{'a': 1}"], id="fits: one line"),
    pytest.param(
        [{"n": "a", "size": 3}, {"n": "bb", "size": 10}],
        [" n    size", "───────────", " a       3", " bb     10"],
        id="dict rows: a table with a header, numbers on the right",
    ),
    pytest.param(
        [{"n": "a"}, {"n": "b", "m": 1}],
        [" n   m", "───────", " a", " b   1"],
        id="a missing key is an empty cell",
    ),
    pytest.param(
        [(1, "a"), (2, "b")],
        [" 1   a", " 2   b"],
        id="tuples of scalars: a table without header",
    ),
    pytest.param([[1, 2], [3]], ["[[1, 2], [3]]"], id="unequal lengths: no table"),
    pytest.param([{"a": 1}, 3], ["[{'a': 1}, 3]"], id="a dict and an int: no table"),
    pytest.param([{"a": 1}], ["[{'a': 1}]"], id="one row: no table"),
    pytest.param(
        [{"a": [1]}, {"a": [2]}],
        ["[{'a': [1]}, {'a': [2]}]"],
        id="a container as a value: no table",
    ),
    pytest.param(Result(0), ["<returncode=0>"], id="a Result"),
    pytest.param("a[b]", ["'a[b]'"], id="a str is its repr, markup is not read"),
]


@pytest.mark.parametrize(("value", "expected"), CASES)
def test_render(value: object, expected: list[str]) -> None:
    assert lines(render(value, 50, color=False)) == expected


def test_a_container_is_split_only_when_it_does_not_fit() -> None:
    value = {"name": "xoxo", "deps": ["xonsh", "prompt_toolkit", "jedi"]}
    assert len(render(value, 40, color=False).splitlines()) > 4
    assert len(render(value, 100, color=False).splitlines()) == 1


def test_a_table_cell_is_not_read_as_markup() -> None:
    out = render([{"a": "[b]x"}, {"a": "y"}], 40, color=False)
    assert "[b]x" in out


def test_color_adds_escapes_only_when_asked() -> None:
    assert "\x1b[" not in render({"a": 1}, 40, color=False)
    assert "\x1b[" in render({"a": 1}, 40, color=True)


def test_the_hook_shows_nothing_for_none_and_binds_underscore(
    capsys: pytest.CaptureFixture[str],
) -> None:
    builtins._ = "before"  # type: ignore[attr-defined]
    displayhook(None)
    assert capsys.readouterr().out == "" and builtins._ == "before"  # type: ignore[attr-defined]
    displayhook({"a": 1})
    assert capsys.readouterr().out == "{'a': 1}\n"
    assert builtins._ == {"a": 1}  # type: ignore[attr-defined]


def test_pretty_off_is_pythons_repr(capsys: pytest.CaptureFixture[str]) -> None:
    config.pretty = False
    displayhook([{"a": 1}, {"a": 2}])
    assert capsys.readouterr().out == "[{'a': 1}, {'a': 2}]\n"


def test_a_broken_rich_repr_falls_back_to_repr(
    capsys: pytest.CaptureFixture[str],
) -> None:
    displayhook(BrokenRich())
    assert capsys.readouterr().out == "<broken>\n"


def test_a_raising_repr_is_shown_by_rich_not_raised(
    capsys: pytest.CaptureFixture[str],
) -> None:
    displayhook(BrokenRepr())  # rich catches it: `<repr-error …>`
    assert "repr-error" in capsys.readouterr().out


def test_the_default_hook_is_not_replaced_by_importing() -> None:
    assert sys.displayhook is sys.__displayhook__
