"""The guards of tests/conftest.py."""

import os
from pathlib import Path

from tests.conftest import STATE_VARS, _snapshot


def test_every_state_variable_points_into_the_temp_home(isolated_home: Path) -> None:
    for name in STATE_VARS:
        assert Path(os.environ[name]).is_relative_to(isolated_home), name


def test_a_snapshot_reads_without_creating_anything(tmp_path: Path) -> None:
    missing = tmp_path / "absent"
    assert _snapshot(missing) is None
    assert not missing.exists()


def test_a_snapshot_sees_a_change_under_the_directory(tmp_path: Path) -> None:
    (tmp_path / "d").mkdir()
    before = _snapshot(tmp_path / "d")
    (tmp_path / "d" / "history").write_text("x")
    assert _snapshot(tmp_path / "d") != before
