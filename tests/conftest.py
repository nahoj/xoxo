"""Shared pytest configuration and fixtures."""

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from xoxo.runtime.xonsh_backend import XonshBackend

# Variables that tell xonsh (and XDG-aware tools) where to read and write. They all
# point into a temp dir, so no test touches the user's xonsh or xoxo configuration.
STATE_VARS = (
    "HOME",
    "XONSH_CONFIG_DIR",
    "XONSH_DATA_DIR",
    "XONSH_CACHE_DIR",
    "XDG_CONFIG_HOME",
    "XDG_DATA_HOME",
    "XDG_CACHE_HOME",
    "XDG_STATE_HOME",
)


def pytest_configure(config: pytest.Config) -> None:
    """Register the markers used by the suite."""
    config.addinivalue_line("markers", "e2e: runs xoxo as a subprocess")
    config.addinivalue_line("markers", "perf: latency budget, run with -m perf")


@pytest.fixture(scope="session", autouse=True)
def private_temp_dir(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """Point ``tempfile`` at a pytest temp dir, so that the temp directories of the
    sessions that tests make (A§10.1) do not pile up in /tmp."""
    directory = tmp_path_factory.mktemp("tempdir")
    saved = tempfile.tempdir
    tempfile.tempdir = str(directory)
    try:
        yield directory
    finally:
        tempfile.tempdir = saved


@pytest.fixture(scope="session")
def isolated_home(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """A temp dir standing in for HOME and every xonsh/XDG directory."""
    home = tmp_path_factory.mktemp("home")
    with pytest.MonkeyPatch.context() as patch:
        for name in STATE_VARS:
            patch.setenv(name, str(home / name.lower()))
        patch.setenv("HOME", str(home))
        yield home


@pytest.fixture(scope="session")
def xonsh_session(isolated_home: Path) -> "XonshBackend":
    """The process's one xonsh session, booted once (about 0.4 s)."""
    from xoxo.runtime.xonsh_backend import XonshBackend

    assert os.environ["HOME"] == str(isolated_home)
    return XonshBackend({"__name__": "__main__"})


@pytest.fixture(autouse=True)
def isolated_history(tmp_path: Path) -> Iterator[Path]:
    """``config.history_path`` in a temp dir for every test: a ``Repl`` never touches
    the user's history file. Restored after."""
    from xoxo.config import config

    saved = config.history_path
    config.history_path = tmp_path / "state" / "history"
    try:
        yield config.history_path
    finally:
        config.history_path = saved
