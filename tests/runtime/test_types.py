import subprocess
import traceback

import pytest

from xoxo.runtime.types import (
    Command,
    CommandError,
    ExpansionError,
    Job,
    NotCapturedError,
    Redirect,
    RedirectError,
    Result,
)


@pytest.mark.parametrize(("returncode", "truth"), [(0, True), (1, False), (127, False)])
def test_truth(returncode: int, truth: bool) -> None:
    assert bool(Result(returncode)) is truth


def test_inverted() -> None:
    ok = Result(0, (0, 0), out="x", cmd="a | b")
    assert ok.inverted().returncode == 1
    assert Result(2).inverted().returncode == 0
    assert ok.inverted() == Result(1, (0, 0), out="x", cmd="a | b")
    assert ok.returncode == 0  # the original is unchanged


REPRS = [
    (Result(0), "<returncode=0>"),
    (Result(0, (0,), out="data"), "<returncode=0>"),
    (Result(1, err=""), "<returncode=1>"),
    (Result(1, err="boom\n"), "<returncode=1 err='boom'>"),
    (Result(2, err="x" * 40), f"<returncode=2 err='{'x' * 40}'>"),
    (Result(2, err="x" * 41), f"<returncode=2 err='{'x' * 40}…'>"),
]


@pytest.mark.parametrize(("result", "text"), REPRS)
def test_repr(result: Result, text: str) -> None:
    assert repr(result) == text


@pytest.mark.parametrize("other", [0, 1, "x", ""])
def test_compare_with_int_or_str_raises(other: object) -> None:
    with pytest.raises(TypeError, match=r"\.returncode"):
        _ = Result(0) == other
    with pytest.raises(TypeError):
        _ = Result(0) != other


STREAMS = [  # construction argument, raw, decoded
    ("a\n", b"a\n", "a\n"),
    (b"a\n", b"a\n", "a\n"),
    (b"\xff", b"\xff", "\udcff"),
    ("\udcff", b"\xff", "\udcff"),
    ("é", b"\xc3\xa9", "é"),
    (b"", b"", ""),
]


@pytest.mark.parametrize(("given", "raw", "text"), STREAMS)
def test_streams(given: str | bytes, raw: bytes, text: str) -> None:
    result = Result(0, out=given, err=given)
    assert (result.raw_out, result.raw_err) == (raw, raw)
    assert (result.out, result.err) == (text, text)
    assert Result(0, out=given) == Result(0, out=raw)


@pytest.mark.parametrize("name", ["out", "raw_out", "err", "raw_err"])
def test_not_captured(name: str) -> None:
    flag = "-o" if name.endswith("out") else "-e"
    with pytest.raises(NotCapturedError, match=flag):
        getattr(Result(0), name)
    assert getattr(Result(0), name, None) is None  # an AttributeError


def test_compare_by_value() -> None:
    assert Result(0, (0,), "o", "e", "c") == Result(0, (0,), "o", "e", "c")
    assert Result(0) != Result(1)
    assert Result(0, cmd="a") != Result(0, cmd="b")
    assert Result(0) != None  # noqa: E711


def test_hashable() -> None:
    a = Result(0)
    assert {a: 1}[a] == 1
    assert len({a, Result(0), a}) == 1  # hashed by value


def test_command_defaults() -> None:
    cmd = Command(("ls",))
    assert cmd.redirects == ()
    assert cmd.env == {}
    assert Redirect(1, "w", "/tmp/x").mode == "w"


def test_command_error_message() -> None:
    result = Result(2, (2,), cmd="make -j8")
    error = CommandError(result)
    assert str(error) == "make -j8: exit status 2"
    assert error.result is result


def test_error_hierarchy() -> None:
    assert issubclass(RedirectError, ExpansionError)


def test_job_wait_is_idempotent() -> None:
    calls: list[int] = []
    state = {"done": False}

    def finish() -> Result:
        calls.append(1)
        return Result(0)

    job = Job("sleep 1 &", finish, lambda: state["done"], 42)
    assert (job.cmd, job.pid) == ("sleep 1 &", 42)
    assert not job.done
    state["done"] = True
    assert job.done
    assert job.wait() is job.wait()
    assert len(calls) == 1


def test_a_job_is_not_a_result() -> None:
    job = Job("sleep 1", lambda: Result(0), lambda: False)
    with pytest.raises(TypeError, match=r"\.wait\(\)"):
        bool(job)
    for name in ("returncode", "out", "err", "pipestatus"):
        with pytest.raises(AttributeError, match=rf"\.{name}.*\.wait\(\)"):
            getattr(job, name)
    assert not hasattr(job, "nothing_like_it")
    assert job.pid is None
    assert job.wait().returncode == 0  # nothing was waited for by the checks above


def test_a_job_has_a_repr() -> None:
    state = {"done": False}
    job = Job("sleep 1", lambda: Result(0), lambda: state["done"])
    assert repr(job) == "<job 'sleep 1' running>"
    job.wait()
    assert repr(job) == "<job 'sleep 1' done>"


def test_a_stream_that_was_not_captured_is_an_error_not_none() -> None:
    result = Result(0, (0,), out="o\n")
    assert result.out == "o\n"
    with pytest.raises(NotCapturedError, match=r"!\[… \|-e\]"):
        _ = result.err
    with pytest.raises(NotCapturedError, match=r"!\[… \|-o\]"):
        _ = Result(0).out
    assert (getattr(result, "out", None), getattr(result, "err", None)) == ("o\n", None)


def test_not_captured_is_an_attribute_error() -> None:
    """So that `getattr` with a default and `hasattr` work as they do for any attribute."""
    result = Result(0)
    assert issubclass(NotCapturedError, AttributeError)
    assert getattr(result, "out", "default") == "default"
    assert not hasattr(result, "err")


def test_an_empty_capture_is_not_an_error() -> None:
    assert (Result(0, out="", err="").out, Result(0, out="", err="").err) == ("", "")


def test_the_stored_texts_do_not_invite_a_wrong_suggestion() -> None:
    """With `_out`, Python appends "Did you mean: '_out'?" to the AttributeError."""
    with pytest.raises(NotCapturedError) as info:
        _ = Result(0).out
    assert "Did you mean" not in "".join(traceback.format_exception(info.value))


def test_a_result_is_frozen() -> None:
    result = Result(0)
    with pytest.raises(AttributeError):
        result.returncode = 1  # type: ignore[misc]


def test_a_command_error_is_a_called_process_error() -> None:
    result = Result(3, (3,), out="o\n", err="e\n", cmd="sh -c 'exit 3'")
    error = CommandError(result)
    assert isinstance(error, subprocess.CalledProcessError)
    assert (error.returncode, error.cmd, error.output, error.stdout, error.stderr) == (
        3,
        "sh -c 'exit 3'",
        "o\n",
        "o\n",
        "e\n",
    )
    assert error.result is result
    assert str(error) == "sh -c 'exit 3': exit status 3"


def test_a_command_error_of_a_result_without_captures_has_no_output() -> None:
    error = CommandError(Result(1, cmd="false"))
    assert (error.output, error.stderr) == (None, None)
