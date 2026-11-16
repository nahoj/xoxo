"""``destination``: file descriptors 0, 1 and 2 swapped for a ``with`` (E4).

pytest captures fd 1 and replaces ``sys.stdout`` with its own file, so the tests give
``print`` a stream on the real descriptor and read the targets, not ``capfd``.
"""

import os
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from xoxo.runtime.streams import destination, flush_std
from xoxo.runtime.types import RedirectError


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


def sh(script: str) -> None:
    subprocess.run(["sh", "-c", script], check=True)


def identity(fd: int) -> tuple[int, int]:
    """What the descriptor refers to."""
    stat = os.fstat(fd)
    return stat.st_dev, stat.st_ino


def test_a_child_writes_to_the_target(tmp_path: Path) -> None:
    target = tmp_path / "out"
    before = identity(1)
    with destination({1: target}):
        sh("echo x")
    assert target.read_text() == "x\n"
    assert identity(1) == before


def test_print_follows_the_destination(tmp_path: Path) -> None:
    target = tmp_path / "out"
    with streams_on_the_descriptors(), destination({1: target}):
        print("from python")  # no flush by hand: the exit flushes
    assert target.read_text() == "from python\n"


def test_python_and_children_keep_their_order(tmp_path: Path) -> None:
    target = tmp_path / "out"
    with streams_on_the_descriptors(), destination({1: target}):
        print("1")
        flush_std()
        sh("echo 2")
        print("3")
    assert target.read_text() == "1\n2\n3\n"


def test_stderr_is_a_destination_too(tmp_path: Path) -> None:
    err, out = tmp_path / "err", tmp_path / "out"
    with streams_on_the_descriptors(), destination({2: err}):
        sh("echo e >&2; echo o")
        print("e2", file=sys.stderr)
    assert err.read_text() == "e\ne2\n"
    assert not out.exists()


def test_several_descriptors_at_once(tmp_path: Path) -> None:
    out, err = tmp_path / "out", tmp_path / "err"
    with destination({1: out, 2: err}):
        sh("echo o; echo e >&2")
    assert (out.read_text(), err.read_text()) == ("o\n", "e\n")


def test_stdin_is_read_from_the_target(tmp_path: Path) -> None:
    source, out = tmp_path / "in", tmp_path / "out"
    source.write_text("from the file\n")
    before = identity(0)
    with destination({0: source, 1: out}):
        sh("cat")
    assert out.read_text() == "from the file\n"
    assert identity(0) == before


def test_nested_destinations_restore_in_order(tmp_path: Path) -> None:
    outer, inner = tmp_path / "outer", tmp_path / "inner"
    with destination({1: outer}):
        sh("echo 1")
        with destination({1: inner}):
            sh("echo 2")
        sh("echo 3")
    assert (outer.read_text(), inner.read_text()) == ("1\n3\n", "2\n")


def test_the_descriptors_are_restored_after_an_exception(tmp_path: Path) -> None:
    before = identity(1)
    with pytest.raises(RuntimeError), destination({1: tmp_path / "out"}):
        raise RuntimeError("boom")
    assert identity(1) == before


def test_a_target_that_cannot_be_opened_restores_what_was_swapped(
    tmp_path: Path,
) -> None:
    before = identity(1)
    with (
        pytest.raises(RedirectError, match="missing/x: No such file"),
        destination({1: tmp_path / "ok", 2: tmp_path / "missing" / "x"}),
    ):
        pytest.fail("the body must not run")
    assert identity(1) == before


def test_no_descriptor_leaks(tmp_path: Path) -> None:
    def open_descriptors() -> int:
        return len(os.listdir("/proc/self/fd"))

    before = open_descriptors()
    for _ in range(3):
        with destination({1: tmp_path / "out", 2: tmp_path / "err"}):
            pass
    assert open_descriptors() == before


def test_a_child_inherits_the_swapped_descriptor_but_not_the_saved_one(
    tmp_path: Path,
) -> None:
    target = tmp_path / "out"
    with destination({1: target}):
        # the child lists its open descriptors: 0, 1, 2 and nothing more
        sh("ls /proc/self/fd | sort -n | tr '\\n' ' '; echo")
    assert set(target.read_text().split()) - {"0", "1", "2", "3"} == set()
