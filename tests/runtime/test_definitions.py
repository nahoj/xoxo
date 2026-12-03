"""``files_on``: the executable files of a name over a temp `$PATH`."""

import os
from pathlib import Path

from xoxo.runtime.definitions import files_on


def _exe(path: Path, mode: int = 0o755) -> None:
    path.write_text("#!/bin/sh\n")
    path.chmod(mode)


def test_files_on_keeps_the_order_and_skips_what_is_not_executable(
    tmp_path: Path,
) -> None:
    a, b, c, d = (tmp_path / n for n in "abcd")
    for directory in (a, b, c, d):
        directory.mkdir()
    _exe(a / "x")
    _exe(b / "x", 0o644)  # not executable
    (c / "x").mkdir()  # a directory
    _exe(d / "x")
    dirs = [str(p) for p in (a, b, c, d, tmp_path / "missing")]
    assert files_on("x", dirs) == [str(a / "x"), str(d / "x")]


def test_a_directory_reached_twice_gives_one_path(tmp_path: Path) -> None:
    real = tmp_path / "real"
    real.mkdir()
    _exe(real / "x")
    link = tmp_path / "link"
    os.symlink(real, link)
    assert files_on("x", [str(real), str(link)]) == [str(real / "x")]


def test_a_name_with_a_slash_gives_none(tmp_path: Path) -> None:
    _exe(tmp_path / "x")
    assert files_on("./x", [str(tmp_path)]) == []
    assert files_on("", [str(tmp_path)]) == []
