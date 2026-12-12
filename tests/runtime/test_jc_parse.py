import sys

import pytest

from xoxo.runtime.jc_parse import parse
from xoxo.runtime.types import NotCapturedError, Result

ENV = [{"name": "A", "value": "1"}]
HOSTS = [{"ip": "127.0.0.1", "hostname": ["localhost"]}]


@pytest.mark.parametrize(
    ("text", "argv", "parser", "expected"),
    [
        ("A=1\n", ("env",), None, ENV),
        ("A=1\n", ("/usr/bin/env",), None, ENV),
        ("A=1\n", ("env", "-i"), None, ENV),
        ("", ("git", "log"), None, []),  # two words: `git log` has a parser of its own
        ("127.0.0.1 localhost\n", ("cat", "/etc/hosts"), "hosts", HOSTS),
        ("A=1\n", ("cat",), "env", ENV),  # a named parser wins over the command
    ],
    ids=["env", "path", "flag", "two words", "named", "named over magic"],
)
def test_parse(
    text: str, argv: tuple[str, ...], parser: str | None, expected: object
) -> None:
    assert parse(text, argv, parser) == expected


@pytest.mark.parametrize("argv", [("nosuchcmd",), ()], ids=["unknown", "empty"])
def test_no_parser(argv: tuple[str, ...]) -> None:
    with pytest.raises(LookupError, match=r"no jc parser for .*name one: `.parse"):
        parse("", argv, None)


def test_jc_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "jc", None)
    with pytest.raises(ModuleNotFoundError, match="needs jc: install the package `jc`"):
        parse("", ("env",), "env")


def test_result_parse() -> None:
    assert Result(0, (0,), out="A=1\n", argv=("env",)).parse() == ENV
    with pytest.raises(NotCapturedError):
        Result(0, (0,), argv=("env",)).parse()
    assert Result(0, (0,), out="A=1\n").inverted().argv == ()
