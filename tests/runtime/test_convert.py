"""The conversion tables of the language reference (Conversions): one row per behaviour."""

import os
from collections.abc import Iterator
from pathlib import Path, PurePosixPath

import pytest

from xoxo.runtime.convert import (
    exit_status,
    report_exit,
    strip_text,
    to_args,
    to_scalar,
    to_stdin_bytes,
)
from xoxo.runtime.types import ExpansionError, Result, decode


def gen() -> Iterator[object]:
    yield "a"
    yield 2


class FsPath:
    """An `os.PathLike` that is not a `Path`."""

    def __fspath__(self) -> str:
        return "/fs/path"


class BytesPath:
    def __fspath__(self) -> bytes:
        return b"/b/\xff"


# (value, arguments)
ARGS = [
    ("x y", ["x y"]),
    ("", [""]),
    (Path("a/b"), ["a/b"]),
    (PurePosixPath("c"), ["c"]),
    (FsPath(), ["/fs/path"]),
    (b"bytes", ["bytes"]),
    (b"\xff", [os.fsdecode(b"\xff")]),
    (BytesPath(), [os.fsdecode(b"/b/\xff")]),
    (3, ["3"]),
    (-1, ["-1"]),
    (1.5, ["1.5"]),
    (["a", "b"], ["a", "b"]),
    (("a", 1, 2.5), ["a", "1", "2.5"]),
    ([1, "a", Path("p")], ["1", "a", "p"]),
    ([], []),
    ((), []),
    (range(3), ["0", "1", "2"]),
    (gen(), ["a", "2"]),
    ({"k": 1}, ["k"]),  # a dict is an iterable: its keys
    ({"x"}, ["x"]),
    ([b"b", Path("q")], ["b", "q"]),
]


@pytest.mark.parametrize(
    ("value", "expected"), ARGS, ids=[repr(v)[:24] for v, _ in ARGS]
)
def test_to_args(value: object, expected: list[str]) -> None:
    assert to_args(value) == expected


# (value, a word of the message)
BAD = [
    (None, "None"),
    (True, "bool"),
    (False, "bool"),
    (Result(0), "Result"),
    (object(), "object"),
    ([["x"]], "list"),  # an element must be a scalar
    ([None], "None"),
    ([True], "bool"),
    (["a", ("b",)], "tuple"),
    (lambda: 1, "function"),
]


@pytest.mark.parametrize(("value", "word"), BAD, ids=[w + repr(v)[:20] for v, w in BAD])
def test_to_args_errors_name_the_type(value: object, word: str) -> None:
    with pytest.raises(ExpansionError, match=word):
        to_args(value)


# `to_scalar` is the scalar rows only: inside "…" a list is an error.
SCALARS = [
    ("a", "a"), (Path("p"), "p"), (b"b", "b"), (7, "7"), (0.5, "0.5"), (FsPath(), "/fs/path"),
]  # fmt: skip


@pytest.mark.parametrize(("value", "expected"), SCALARS)
def test_to_scalar(value: object, expected: str) -> None:
    assert to_scalar(value) == expected


@pytest.mark.parametrize(
    ("value", "word"), [(["a"], "list"), ([], "list"), (None, "None"), (True, "bool")]
)
def test_to_scalar_refuses_everything_else(value: object, word: str) -> None:
    with pytest.raises(ExpansionError, match=word):
        to_scalar(value)


def test_decode_and_back() -> None:
    assert decode(b"h\xc3\xa9") == "hé"
    assert decode(b"") == ""
    raw = b"a\xffb"
    assert os.fsencode(decode(raw)) == raw  # undecodable bytes survive a round trip


STRIPS = [
    ("a\n\n", "a"), ("a", "a"), ("a\nb\n", "a\nb"), ("\n\n", ""), ("", ""),
    ("a \n", "a "), ("a\r\n", "a\r"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), STRIPS)
def test_strip_text(text: str, expected: str) -> None:
    assert strip_text(text) == expected


# (value, bytes written)
STDIN = [
    ("x", b"x\n"),
    ("x\n", b"x\n"),
    ("x\n\n", b"x\n\n"),
    ("", b""),
    ("\n", b"\n"),
    ("é", "é\n".encode()),
    (decode(b"a\xff"), b"a\xff\n"),
    (b"raw", b"raw"),
    (b"", b""),
    (["a", "b"], b"a\nb\n"),
    ([], b""),
    (("a",), b"a\n"),
    (["a", b"b"], b"a\nb\n"),
    (["a\n"], b"a\n\n"),  # each element is a line, whatever it ends with
    ([""], b"\n"),
    ((s for s in ("x", "y")), b"x\ny\n"),
    # anything else is its `str()`, an element too
    (3, b"3\n"),
    (None, b"None\n"),
    (True, b"True\n"),
    (Path("p"), b"p\n"),
    (Result(0), b"<returncode=0>\n"),
    ([1, None], b"1\nNone\n"),
    # a dict, and an element that is a dict, list or tuple: a line of JSON (decision 202)
    ({"a": 1}, b'{"a": 1}\n'),
    ({"é": Path("/x")}, '{"é": "/x"}\n'.encode()),
    ({}, b"{}\n"),
    ([{"a": 1}, {"a": 2}], b'{"a": 1}\n{"a": 2}\n'),
    ([(1, "a")], b'[1, "a"]\n'),
    ([["a"]], b'["a"]\n'),
    ([[1, 2], "x", 3, None], b"[1, 2]\nx\n3\nNone\n"),
]


@pytest.mark.parametrize(
    ("value", "expected"), STDIN, ids=[repr(v)[:30] for v, _ in STDIN]
)
def test_to_stdin_bytes(value: object, expected: bytes) -> None:
    assert to_stdin_bytes(value) == expected


@pytest.mark.parametrize(
    ("code", "status"), [(3, 3), (0, 0), (None, 0), ("boom", 1), ("", 1)]
)
def test_exit_status(code: object, status: int) -> None:
    assert exit_status(SystemExit(code)) == status


@pytest.mark.parametrize(
    ("code", "printed"), [("bye", "bye\n"), ("", "\n"), (3, ""), (None, "")]
)
def test_report_exit(
    code: object, printed: str, capsys: pytest.CaptureFixture[str]
) -> None:
    leaving = SystemExit(code)
    assert report_exit(leaving) == exit_status(leaving)
    assert capsys.readouterr().err == printed
