"""``ancestor_path``: the names of `$PWD`'s ancestors and `\\src\\me` lowered to `../..`."""

import pytest

from xoxo.runtime.ancestor_path import AncestorError, ancestors, lower, names_of

ANCESTORS = [
    ("/home/me/x", ["me", "home", "/"]),
    ("/home/me/x/", ["me", "home", "/"]),
    ("/home/me/./x", ["me", "home", "/"]),
    ("/", []),
    ("/home", ["/"]),
    ("/a/b\\c/d/e", ["d"]),
    ("/a/b\nc/d", []),
]


@pytest.mark.parametrize(("pwd", "expected"), ANCESTORS)
def test_ancestors(pwd: str, expected: list[str]) -> None:
    assert ancestors(pwd) == expected


NAMES_OF = [
    ("\\a", ["a"]),
    ("\\a\\b", ["a", "b"]),
    ("\\a\\b\\", ["a", "b"]),
    ("\\", None),
    ("\\\\a", None),
    ("\\a\\\\b", None),
    ("a", None),
    ("", None),
]


@pytest.mark.parametrize(("value", "expected"), NAMES_OF)
def test_names_of(value: str, expected: list[str] | None) -> None:
    assert names_of(value) == expected


LOWER = [
    ("\\x", "/a/x/y", ".."),
    ("\\x\\a", "/a/x/y", "../.."),
    ("\\x\\a", "/a/x/y/z", None),
    ("\\y\\x", "/a/x/y/z", "../.."),
    ("\\y\\x\\a", "/a/x/y/z", "../../.."),
    ("\\y\\", "/a/x/y/z", ".."),
    ("\\q", "/a/x/y", None),
    ("\\x", "/a/x/y/z", None),
    ("\\a\\b\\c", "/a/b", None),
    ("\\x\\a\\/", "/a/x/y", "../../.."),  # the root (decision 187)
    ("\\/", "/a", ".."),
    ("\\/", "/a/x", None),
    ("-P", "/a/b", "-P"),
    ("..", "/a/b", ".."),
    ("/tmp", "/a/b", "/tmp"),
]


@pytest.mark.parametrize(("arg", "pwd", "expected"), LOWER)
def test_lower(arg: str, pwd: str, expected: str | None) -> None:
    if expected is None:
        with pytest.raises(AncestorError, match="not an ancestor of"):
            lower(arg, pwd)
    else:
        assert lower(arg, pwd) == expected
