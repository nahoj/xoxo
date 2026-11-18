import pytest

from xoxo.runtime.notfound import not_found_message


def line(name: str) -> str:
    return f"xoxo: {name}: command not found\n"


# (name, in the namespace, hint or None)
ROWS = [
    ("nosuch", False, None),
    ("nosuch", True, "`nosuch` is a Python name: `@ nosuch` for its value"),
    ("x", True, "`x` is a Python name: `@ x` for its value"),
    (
        "export",
        False,
        'set a variable with `$NAME = "value"`, or `NAME=value cmd` for one command',
    ),
    ("unset", False, "`del $NAME`"),
    ("alias", False, '`aliases["name"] = "cmd args"`'),
    ("history", False, "the history is prompt_toolkit's: Up, and ^R to search"),
    ("type", False, "`which NAME` says what a name runs"),
    # a Python name wins over the table of known shell words
    ("export", True, "`export` is a Python name: `@ export` for its value"),
    ("print", False, None),  # a builtin, not a key of the namespace
    ("my-cmd", True, None),  # not an identifier
]


@pytest.mark.parametrize(("name", "defined", "hint"), ROWS)
def test_the_message_and_its_hint(name: str, defined: bool, hint: str | None) -> None:
    namespace: dict[str, object] = {name: 1} if defined else {}
    expected = line(name) + ("" if hint is None else f"hint: {hint}\n")
    assert not_found_message(name, namespace) == expected


def test_the_namespace_is_only_tested_for_keys() -> None:
    class Trap(dict[str, object]):
        def __getitem__(self, key: str) -> object:
            raise AssertionError("read")

    assert "hint" in not_found_message("x", Trap(x=1))
