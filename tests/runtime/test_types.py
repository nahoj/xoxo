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


@pytest.mark.parametrize(("rc", "truth"), [(0, True), (1, False), (127, False)])
def test_truth(rc: int, truth: bool) -> None:
    assert bool(Result(rc)) is truth


def test_inverted() -> None:
    ok = Result(0, (0, 0), out="x", cmd="a | b")
    assert ok.inverted().rc == 1
    assert Result(2).inverted().rc == 0
    assert ok.inverted() == Result(1, (0, 0), out="x", cmd="a | b")
    assert ok.rc == 0  # the original is unchanged


REPRS = [
    (Result(0), "<rc=0>"),
    (Result(0, (0,), out="data"), "<rc=0>"),
    (Result(1, err=""), "<rc=1>"),
    (Result(1, err="boom\n"), "<rc=1 err='boom'>"),
    (Result(2, err="x" * 40), f"<rc=2 err='{'x' * 40}'>"),
    (Result(2, err="x" * 41), f"<rc=2 err='{'x' * 40}…'>"),
]


@pytest.mark.parametrize(("result", "text"), REPRS)
def test_repr(result: Result, text: str) -> None:
    assert repr(result) == text


@pytest.mark.parametrize("other", [0, 1, "x", ""])
def test_compare_with_int_or_str_raises(other: object) -> None:
    with pytest.raises(TypeError, match=r"\.rc"):
        _ = Result(0) == other
    with pytest.raises(TypeError):
        _ = Result(0) != other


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

    job = Job("sleep 1 &", finish, lambda: state["done"])
    assert job.cmd == "sleep 1 &"
    assert not job.done
    state["done"] = True
    assert job.done
    assert job.wait() is job.wait()
    assert len(calls) == 1


def test_a_job_is_not_a_result() -> None:
    job = Job("sleep 1", lambda: Result(0), lambda: False)
    with pytest.raises(TypeError, match=r"\.wait\(\)"):
        bool(job)
    for name in ("rc", "returncode", "out", "err", "pipestatus"):
        with pytest.raises(AttributeError, match=rf"\.{name}.*\.wait\(\)"):
            getattr(job, name)
    assert not hasattr(job, "nothing_like_it")
    assert job.wait().rc == 0  # nothing was waited for by the checks above


def test_a_job_has_a_repr() -> None:
    state = {"done": False}
    job = Job("sleep 1", lambda: Result(0), lambda: state["done"])
    assert repr(job) == "<job 'sleep 1' running>"
    job.wait()
    assert repr(job) == "<job 'sleep 1' done>"


def test_a_stream_that_was_not_captured_is_an_error_not_none() -> None:
    result = Result(0, (0,), out="o\n")
    assert result.out == "o\n"
    with pytest.raises(NotCapturedError, match=r"!\[-e …\]"):
        _ = result.err
    with pytest.raises(NotCapturedError, match=r"!\[-o …\]"):
        _ = Result(0).out
    assert (result.stream("out"), result.stream("err")) == ("o\n", None)


def test_not_captured_is_an_attribute_error() -> None:
    """So that `getattr` with a default and `hasattr` work as they do for any attribute."""
    result = Result(0)
    assert issubclass(NotCapturedError, AttributeError)
    assert getattr(result, "out", "default") == "default"
    assert not hasattr(result, "err")


def test_an_empty_capture_is_not_an_error() -> None:
    assert (Result(0, out="", err="").out, Result(0, out="", err="").err) == ("", "")


def test_with_streams_keeps_the_rest() -> None:
    result = Result(2, (0, 2), cmd="a | b").with_streams("o", None)
    assert (result.rc, result.rcs, result.cmd, result.out) == (2, (0, 2), "a | b", "o")
    assert result.stream("err") is None


def test_a_result_is_frozen() -> None:
    result = Result(0)
    with pytest.raises(AttributeError):
        result.rc = 1  # type: ignore[misc]
