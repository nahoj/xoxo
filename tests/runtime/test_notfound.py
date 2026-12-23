import pytest

from xoxo.runtime.notfound import not_found_message


def line(name: str) -> str:
    return f"xoxo: {name}: command not found\n"


REMOVED = "this xonsh builtin is not available in xoxo"
MOVED = "write a variable as `a = 1`; `$NAME = …` for the environment"

# (name, in the namespace, hint or None)
ROWS = [
    ("nosuch", False, None),
    ("nosuch", True, "`nosuch` is a Python name: `@ nosuch` for its value"),
    ("x", True, "`x` is a Python name: `@ x` for its value"),
    (
        "export",
        False,
        "`export X` or `export X = v` starts a line; `NAME=value cmd` for one command",
    ),
    ("unset", False, "`del $NAME`"),
    ("history", False, "the history is prompt_toolkit's: Up, and ^R to search"),
    ("type", False, "`which NAME` says what a name runs"),
    ("until", False, "`while not $ cmd: …`"),
    ("function", False, "`def name(): $ cmd`"),
    (
        "local",
        False,
        "an assignment already makes a local; `local -x X = v` starts a line",
    ),
    ("declare", False, MOVED),
    ("typeset", False, MOVED),
    ("select", False, "no `select`: print the choices, then `input()`"),
    (
        "@",
        False,
        "`@ ` starts Python at the start of a statement or after `&&` and `||`; "
        "in a pipeline, `{ @ f() }`",
    ),
    ("xreset", False, REMOVED),
    ("timeit", False, REMOVED),
    ("source-cmd", False, REMOVED),
    ("execx", False, REMOVED),
    ("1+2", False, "write arithmetic as `@(1+2)`"),
    ("2*(3+4)", False, "write arithmetic as `@(2*(3+4))`"),
    ("-1", False, "write arithmetic as `@(-1)`"),
    ("x+1", False, "write arithmetic as `@(x+1)`"),
    # near misses of the arithmetic shape
    ("docker-compose", False, None),
    ("git-lfs", False, None),
    ("x-y", False, None),
    ("7z", False, None),
    ("2to3", False, None),
    ("my-cmd2", False, None),
    ("./a-1", False, None),
    ("a/1+2", False, None),
    ("do", False, None),
    ("done", False, None),
    ("then", False, None),
    ("fi", False, None),
    ("esac", False, None),
    ("}", False, None),
    # a Python name wins over the table of known shell words
    ("export", True, "`export` is a Python name: `@ export` for its value"),
    ("select", True, "`select` is a Python name: `@ select` for its value"),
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


SUBSCRIPT_HINT = "`d` is a Python name: `@ ` before the line for its value"


@pytest.mark.parametrize("name", ["d[a]", "d.x", 'd["a"]'])
def test_a_subscript_of_a_python_name(name: str) -> None:
    assert (
        not_found_message(name, {"d": {}}) == line(name) + f"hint: {SUBSCRIPT_HINT}\n"
    )


@pytest.mark.parametrize("name", ["d[a]", "d.x", "e.x", "nosuch[a]"])
def test_a_subscript_of_another_name_has_no_hint(name: str) -> None:
    assert not_found_message(name, {"d2": 1}) == line(name)
