"""``destination``: file descriptors 0, 1 and 2 swapped for a ``with`` (E4).

pytest captures fd 1 and replaces ``sys.stdout`` with its own file, so the tests give
``print`` a stream on the real descriptor and read the targets, not ``capfd``.
"""

import os
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from xoxo.runtime.aliases import THREADED, Threaded
from xoxo.runtime.streams import destination, flush_std
from xoxo.runtime.types import Redirect, RedirectError


@contextmanager
def streams_on_the_descriptors() -> Iterator[None]:
    """``print`` and ``sys.stderr`` write to descriptors 1 and 2 themselves. (Inside a
    test: pytest puts its own streams back when each test starts.)"""
    saved = sys.stdout, sys.stderr
    with open(1, "w", closefd=False) as out, open(2, "w", closefd=False) as err:
        sys.stdout, sys.stderr = out, err
        try:
            yield
        finally:
            out.flush()
            err.flush()
            sys.stdout, sys.stderr = saved


def w(fd: int, path: Path) -> Redirect:
    return Redirect(fd, "w", str(path))


def dup(fd: int, target: int) -> Redirect:
    return Redirect(fd, "dup", target)


def sh(script: str) -> None:
    subprocess.run(["sh", "-c", script], check=True)


def identity(fd: int) -> tuple[int, int]:
    """What the descriptor refers to."""
    stat = os.fstat(fd)
    return stat.st_dev, stat.st_ino


def test_a_child_writes_to_the_target(tmp_path: Path) -> None:
    target = tmp_path / "out"
    before = identity(1)
    with destination([w(1, target)]):
        sh("echo x")
    assert target.read_text() == "x\n"
    assert identity(1) == before


def test_print_follows_the_destination(tmp_path: Path) -> None:
    target = tmp_path / "out"
    with streams_on_the_descriptors(), destination([w(1, target)]):
        print("from python")  # no flush by hand: the exit flushes
    assert target.read_text() == "from python\n"


def test_python_and_children_keep_their_order(tmp_path: Path) -> None:
    target = tmp_path / "out"
    with streams_on_the_descriptors(), destination([w(1, target)]):
        print("1")
        flush_std()
        sh("echo 2")
        print("3")
    assert target.read_text() == "1\n2\n3\n"


def test_stderr_is_a_destination_too(tmp_path: Path) -> None:
    err, out = tmp_path / "err", tmp_path / "out"
    with streams_on_the_descriptors(), destination([w(2, err)]):
        sh("echo e >&2; echo o")
        print("e2", file=sys.stderr)
    assert err.read_text() == "e\ne2\n"
    assert not out.exists()


def test_several_descriptors_at_once(tmp_path: Path) -> None:
    out, err = tmp_path / "out", tmp_path / "err"
    with destination([w(1, out), w(2, err)]):
        sh("echo o; echo e >&2")
    assert (out.read_text(), err.read_text()) == ("o\n", "e\n")


def test_stdin_is_read_from_the_target(tmp_path: Path) -> None:
    source, out = tmp_path / "in", tmp_path / "out"
    source.write_text("from the file\n")
    before = identity(0)
    with destination([Redirect(0, "r", str(source)), w(1, out)]):
        sh("cat")
    assert out.read_text() == "from the file\n"
    assert identity(0) == before


def test_nested_destinations_restore_in_order(tmp_path: Path) -> None:
    outer, inner = tmp_path / "outer", tmp_path / "inner"
    with destination([w(1, outer)]):
        sh("echo 1")
        with destination([w(1, inner)]):
            sh("echo 2")
        sh("echo 3")
    assert (outer.read_text(), inner.read_text()) == ("1\n3\n", "2\n")


def test_the_descriptors_are_restored_after_an_exception(tmp_path: Path) -> None:
    before = identity(1)
    with pytest.raises(RuntimeError), destination([w(1, tmp_path / "out")]):
        raise RuntimeError("boom")
    assert identity(1) == before


def test_a_target_that_cannot_be_opened_restores_what_was_swapped(
    tmp_path: Path,
) -> None:
    before = identity(1)
    with (
        pytest.raises(RedirectError, match="missing/x: No such file"),
        destination([w(1, tmp_path / "ok"), w(2, tmp_path / "missing" / "x")]),
    ):
        pytest.fail("the body must not run")
    assert identity(1) == before


def test_no_descriptor_leaks(tmp_path: Path) -> None:
    def open_descriptors() -> int:
        return len(os.listdir("/dev/fd"))

    before = open_descriptors()
    for _ in range(3):
        with destination([w(1, tmp_path / "out"), w(2, tmp_path / "err")]):
            pass
    assert open_descriptors() == before


def test_a_child_inherits_the_swapped_descriptor_but_not_the_saved_one(
    tmp_path: Path,
) -> None:
    target = tmp_path / "out"
    with destination([w(1, target)]):
        # the child lists its open descriptors: 0, 1, 2 and nothing more
        sh("ls /dev/fd | sort -n | tr '\\n' ' '; echo")
    assert set(target.read_text().split()) - {"0", "1", "2", "3"} == set()


# --- the modes of a group's redirections (T6.3) ---------------------------------------


def test_append_keeps_what_the_file_holds(tmp_path: Path) -> None:
    target = tmp_path / "out"
    target.write_text("old\n")
    with destination([Redirect(1, "a", str(target))]):
        sh("echo new")
    assert target.read_text() == "old\nnew\n"


def test_write_truncates(tmp_path: Path) -> None:
    target = tmp_path / "out"
    target.write_text("old\n")
    with destination([w(1, target)]):
        sh("echo new")
    assert target.read_text() == "new\n"


def test_both_streams_to_one_file(tmp_path: Path) -> None:
    """`&>` is `w` of stdout, then `dup` of stderr into it."""
    target = tmp_path / "out"
    with destination([w(1, target), dup(2, 1)]):
        sh("echo o; echo e >&2")
    assert sorted(target.read_text().split()) == ["e", "o"]


def test_stderr_follows_stdout_when_the_dup_comes_after(tmp_path: Path) -> None:
    """`> f 2>&1`."""
    out, other = tmp_path / "out", tmp_path / "other"
    with destination([w(1, other)]):
        with destination([w(1, out), dup(2, 1)]):
            sh("echo o; echo e >&2")
        sh("echo back")
    assert sorted(out.read_text().split()) == ["e", "o"]
    assert other.read_text() == "back\n"


def test_a_dup_before_the_redirection_keeps_stderr_where_it_was(
    tmp_path: Path,
) -> None:
    """`2>&1 > f`: stderr is the old stdout, stdout is the file."""
    outer, out = tmp_path / "outer", tmp_path / "out"
    with destination([w(1, outer)]), destination([dup(2, 1), w(1, out)]):
        sh("echo o; echo e >&2")
    assert (out.read_text(), outer.read_text()) == ("o\n", "e\n")


def test_stdout_to_stderr(tmp_path: Path) -> None:
    """`1>&2`: stdout is a second name for stderr."""
    err = tmp_path / "err"
    with destination([w(2, err), dup(1, 2)]):
        sh("echo o; echo e >&2")
    assert sorted(err.read_text().split()) == ["e", "o"]


def test_an_fd_named_twice_goes_back_to_the_original(tmp_path: Path) -> None:
    """`&> f 2> g`: stderr ends in `g`, and both streams are restored to the start."""
    out, err = tmp_path / "out", tmp_path / "err"
    before = identity(1), identity(2)
    with destination([w(1, out), dup(2, 1), w(2, err)]):
        sh("echo o; echo e >&2")
    assert (out.read_text(), err.read_text()) == ("o\n", "e\n")
    assert (identity(1), identity(2)) == before


def test_a_here_string_is_not_a_destination() -> None:
    with (
        pytest.raises(ValueError, match="here-string"),
        destination([Redirect(0, "here", "x")]),
    ):
        pytest.fail("the body must not run")


# --- in a function alias's thread (T36.8, decision 176) ------------------------------


class Pointed:
    """A ``Threaded.point`` that records its calls and its undos."""

    def __init__(self) -> None:
        self.calls: list[tuple[int, int]] = []
        self.undone: list[int] = []

    def __call__(self, fd: int, n: int) -> Callable[[], None]:
        self.calls.append((fd, n))
        return lambda: self.undone.append(fd)


@contextmanager
def threaded(fds: dict[int, int] | None = None) -> Iterator[Pointed]:
    point = Pointed()
    token = THREADED.set(Threaded("f", fds or {}, point))
    try:
        yield point
    finally:
        THREADED.reset(token)


def current() -> dict[int, int]:
    found = THREADED.get()
    assert found is not None
    return dict(found.fds)


def test_in_a_thread_the_process_descriptors_stay(tmp_path: Path) -> None:
    before = identity(0), identity(1), identity(2)
    with threaded() as point, destination([w(1, tmp_path / "o"), w(2, tmp_path / "e")]):
        assert (identity(0), identity(1), identity(2)) == before
        assert sorted(point.calls) == [(1, current()[1]), (2, current()[2])]
    assert (identity(0), identity(1), identity(2)) == before
    assert sorted(point.undone) == [1, 2]


def test_in_a_thread_the_map_follows_the_written_order(tmp_path: Path) -> None:
    """`2>&1 > f`: fd 2 keeps the old fd 1."""
    with threaded({1: 40}) as point, destination([dup(2, 1), w(1, tmp_path / "f")]):
        now = current()
        assert now[2] == 40 and now[1] not in (1, 40)
        assert point.calls == [(1, now[1]), (2, 40)]
    with threaded({1: 40}), destination([w(1, tmp_path / "f"), dup(2, 1)]):
        now = current()
        assert now[1] == now[2]


def test_in_a_thread_a_dup_of_an_absent_fd_is_the_process_fd() -> None:
    with threaded() as point, destination([dup(2, 1)]):
        assert current() == {2: 1}
        assert point.calls == [(2, 1)]


def test_in_a_thread_w_truncates_and_a_appends(tmp_path: Path) -> None:
    target = tmp_path / "f"
    target.write_text("old\n")
    with threaded(), destination([Redirect(1, "a", str(target))]):
        os.write(current()[1], b"new\n")
    assert target.read_text() == "old\nnew\n"
    with threaded(), destination([w(1, target)]):
        os.write(current()[1], b"x\n")
    assert target.read_text() == "x\n"


def test_in_a_thread_a_file_is_read_on_fd_0(tmp_path: Path) -> None:
    source = tmp_path / "in"
    source.write_text("data\n")
    with threaded(), destination([Redirect(0, "r", str(source))]):
        assert os.read(current()[0], 10) == b"data\n"


def test_in_a_thread_the_state_is_restored_after_an_exception(tmp_path: Path) -> None:
    def open_descriptors() -> int:
        return len(os.listdir("/dev/fd"))

    before = open_descriptors()
    with threaded({1: 40}) as point:
        with pytest.raises(RuntimeError), destination([w(1, tmp_path / "f")]):
            raise RuntimeError("boom")
        assert current() == {1: 40}
        assert point.undone == [1]
    assert THREADED.get() is None
    assert open_descriptors() == before


def test_in_a_thread_a_missing_directory_is_a_redirect_error(tmp_path: Path) -> None:
    with threaded() as point:
        with (
            pytest.raises(RedirectError, match="missing/x: No such file"),
            destination([w(1, tmp_path / "ok"), w(2, tmp_path / "missing" / "x")]),
        ):
            pytest.fail("the body must not run")
        assert current() == {} and point.calls == []
