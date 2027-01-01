"""The converters of `Result` and `Job` (`.json()`, …) and the user's (`@converter`)."""

import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from xml.etree import ElementTree

import pytest

from xoxo.runtime import types
from xoxo.runtime.types import (
    CommandError,
    Job,
    NotCapturedError,
    Result,
    converter,
)

NAMES = ["json", "jsonl", "lines", "path", "paths", "yaml", "toml", "xml"]
ITERATORS = ["jsonl", "lines", "paths"]  # on a Job, values as the output arrives


@pytest.fixture(autouse=True)
def registry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(types, "_CONVERTERS", {})


def _result(out: bytes | str | None, status: int = 0) -> Result:
    return Result(status, (status,), out=out, cmd="cmd")


def _job(
    out: bytes | str | None, status: int = 0, stops: list[int] | None = None
) -> Job:
    """A job that has ``out`` to give, as one chunk; ``stops`` records its ending."""
    result = _result(out, status)
    return Job(
        "cmd",
        lambda: result,
        lambda: True,
        stream=None if out is None else lambda: iter([result.raw_out]),
        stop=lambda: None if stops is None else stops.append(1),
    )


BOTH = pytest.mark.parametrize("make", [_result, _job], ids=["Result", "Job"])


def _shown(value: object) -> object:
    if isinstance(value, Iterator):
        return list(value)
    if isinstance(value, ElementTree.Element):
        return ElementTree.tostring(value, encoding="unicode")
    return value


VALUES = [  # converter, stdout, value
    ("json", '{"a": [1, null]}\n', {"a": [1, None]}),
    ("jsonl", '{"a": 1}\n\n  \n2\n', [{"a": 1}, 2]),
    ("jsonl", "", []),
    ("lines", "a\n b \n\nc", ["a", " b ", "", "c"]),
    ("lines", "a\r\nb\n", ["a\r", "b"]),
    ("lines", "a\n\n", ["a", ""]),
    ("lines", "", []),
    ("path", " a b \nc\n", Path(" a b ")),
    ("path", "", None),
    ("path", "\nc\n", None),
    ("paths", "a\n\n b \n", [Path("a"), Path(" b ")]),
    ("paths", "", []),
    ("yaml", "a: [1, x]\n", {"a": [1, "x"]}),
    ("toml", 'a = 1\n[t]\nb = "x"\n', {"a": 1, "t": {"b": "x"}}),
    ("xml", "<a><b>x</b></a>\n", "<a><b>x</b></a>"),
    ("xml", b'<?xml version="1.0" encoding="latin-1"?><a>\xe9</a>', "<a>é</a>"),
]


@BOTH
@pytest.mark.parametrize(
    ("name", "out", "value"), VALUES, ids=[f"{n} {o!r}" for n, o, _ in VALUES]
)
def test_value(make, name: str, out: str | bytes, value: object) -> None:  # type: ignore[no-untyped-def]
    assert _shown(getattr(make(out), name)()) == value


@BOTH
@pytest.mark.parametrize("name", NAMES)
def test_a_failed_command_raises(make, name: str) -> None:  # type: ignore[no-untyped-def]
    texts = {"toml": "a = 1", "xml": "<a/>"}
    with pytest.raises(CommandError, match="cmd: exit status 3"):
        _shown(getattr(make(texts.get(name, "1\n"), 3), name)())


@pytest.mark.parametrize("name", NAMES)
def test_not_captured(name: str) -> None:
    for status in (0, 1):  # the missing flag is reported whatever the command did
        with pytest.raises(NotCapturedError, match=r"!\[… \|-o\]"):
            getattr(_result(None, status), name)()
    hint = "drop `-O`" if name in ITERATORS else r"!\[… \|-o\]"
    with pytest.raises(NotCapturedError, match=hint):
        getattr(_job(None), name)()


@pytest.mark.parametrize("name", ITERATORS)
def test_a_job_gives_values_before_it_ends(name: str) -> None:
    waited: list[int] = []

    def chunks() -> Iterator[bytes]:
        yield b"1\n"
        raise AssertionError("read past the first line")

    def wait() -> Result:
        waited.append(1)
        return Result(0)

    job = Job("cmd", wait, lambda: False, stream=chunks)
    values = getattr(job, name)()
    assert next(values) == {"jsonl": 1, "lines": "1", "paths": Path("1")}[name]
    assert waited == []
    values.close()
    assert waited == [1]


@pytest.mark.parametrize("name", ITERATORS)
def test_closing_an_iterator_ends_the_job(name: str) -> None:
    stops: list[int] = []
    for _ in getattr(_job("1\n2\n", stops=stops), name)():
        break
    assert stops == [1]


def test_a_bad_line_ends_the_job() -> None:
    stops: list[int] = []
    values = _job("1\nno\n2\n", stops=stops).jsonl()
    assert next(values) == 1
    with pytest.raises(ValueError, match="Expecting value") as info:
        next(values)
    assert stops == [1], info.value  # while the traceback is still held


@BOTH
def test_a_custom_converter(make) -> None:  # type: ignore[no-untyped-def]
    @converter
    def words(text: str) -> list[str]:
        return text.split()

    assert words("c") == ["c"]  # still the function
    assert make("a b\n").words() == ["a", "b"]
    with pytest.raises(CommandError):
        make("a", 1).words()
    with pytest.raises(NotCapturedError):
        make(None).words()


@BOTH
def test_a_custom_converter_is_replaced(make) -> None:  # type: ignore[no-untyped-def]
    for value in (1, 2):

        def same(text: str, value: int = value) -> int:
            return value

        converter(same)
    assert make("").same() == 2


def test_custom_converters_leave_the_other_errors_alone() -> None:
    converter(str.split)  # registered as `split`
    result = Result(0)
    assert result.split  # found
    assert getattr(result, "out", "default") == "default"
    assert not hasattr(result, "nothing_like_it")
    with pytest.raises(NotCapturedError, match=r"!\[… \|-e\]"):
        _ = result.err
    with pytest.raises(AttributeError, match="'Result' object has no attribute 'spli'"):
        _ = result.spli  # type: ignore[attr-defined]
    job = _job("")
    assert not hasattr(job, "nothing_like_it")
    with pytest.raises(AttributeError, match=r"\.out.*\.wait\(\)"):
        _ = job.out


REFUSED = [
    *NAMES,
    "parse",  # of a Result only
    "check_returncode",
    "returncode",
    "out",
    "argv",
    "wait",  # of a Job only
    "chunks",
    "done",
    "cmd",
    "pid",
    "_text",  # private
]


@pytest.mark.parametrize("name", REFUSED)
def test_a_name_in_use_is_refused(name: str) -> None:
    def func(text: str) -> str:
        return text

    func.__name__ = name
    with pytest.raises(ValueError, match=f"cannot be named `{name}`"):
        converter(func)
    assert types._CONVERTERS == {}


def test_yaml_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "yaml", None)
    with pytest.raises(ImportError, match="needs PyYAML: install the package `pyyaml`"):
        Result(0, out="a: 1").yaml()


def test_yaml_is_imported_by_the_first_yaml() -> None:
    code = (
        "import sys\n"
        "from xoxo.runtime.types import Result\n"
        "print('yaml' in sys.modules, Result(0, out='1').yaml(), 'yaml' in sys.modules)"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60
    )
    assert done.stdout == "False 1 True\n", done.stderr
