"""Shared pytest configuration and fixtures."""

import os
import pwd
import signal
import sys
import tempfile
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any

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

# Settings of the default `rc.xo` (set or suggested there). A xoxo session exports them
# to the tests it starts, where they would change results that CI sees without them.
RC_VARS = ("AUTO_CD", "AUTO_PUSHD", "CARAPACE_BRIDGES", "CDPATH", "PUSHD_SILENT")


def pytest_configure(config: pytest.Config) -> None:
    """Register the markers used by the suite."""
    config.addinivalue_line("markers", "e2e: runs xoxo as a subprocess")
    config.addinivalue_line("markers", "perf: latency budget, run with -m perf")
    _refuse_perf_under_xdist(config)


def _refuse_perf_under_xdist(config: pytest.Config) -> None:
    """The latency budgets are timing-sensitive: other workers' load would make them
    fail (or pass) on noise. ``-n`` with ``-m perf`` is refused (T9.4c); run them
    serially. Only the controller checks (workers get the same options)."""
    workers = getattr(config.option, "numprocesses", None)
    expression = (getattr(config.option, "markexpr", "") or "").replace("not perf", "")
    if workers and "perf" in expression and not hasattr(config, "workerinput"):
        raise pytest.UsageError(
            "the perf budgets are timing-sensitive: run them serially, "
            "`uv run pytest -m perf` (without -n)"
        )


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    """Backstop of the above (``-m`` forms the check does not parse): a worker never
    runs a perf test."""
    if hasattr(config, "workerinput") and any(
        item.get_closest_marker("perf") for item in items
    ):
        raise pytest.UsageError(
            "perf tests selected under xdist: run them serially, "
            "`uv run pytest -m perf` (without -n)"
        )


@pytest.fixture(scope="session", autouse=True)
def private_temp_dir(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """Point ``tempfile`` at a pytest temp dir, so that the temp directories of the
    sessions that tests make do not pile up in /tmp."""
    directory = tmp_path_factory.mktemp("tempdir")
    saved = tempfile.tempdir
    tempfile.tempdir = str(directory)
    try:
        yield directory
    finally:
        tempfile.tempdir = saved


@pytest.fixture(scope="session", autouse=True)
def a_key_binding_that_raises_ends_the_prompt() -> Iterator[None]:
    """An exception in prompt_toolkit's event loop ends the prompt with it. Its own
    handler asks to press ENTER on the input, which in a test is a pipe: that fails and
    is handled the same way, without end, at about 60 MB/s per worker (2026-12-14)."""
    from asyncio import AbstractEventLoop

    from prompt_toolkit.application import Application

    def end_the_prompt(
        app: Application[Any], loop: AbstractEventLoop, context: dict[str, Any]
    ) -> None:
        error = context.get("exception") or RuntimeError(context.get("message"))
        if app.future is not None and not app.future.done():
            app.exit(exception=error)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Application, "_handle_exception", end_the_prompt)
        yield


# What a run must never change: xoxo's directories under the real home.
_REAL_XOXO_DIRS = (".local/state/xoxo", ".config/xoxo", ".cache/xoxo")


def _snapshot(root: Path) -> tuple[int, int] | None:
    """(entries, latest mtime in ns) of ``root`` and everything under it; None when it
    does not exist. Reads only: it never creates the directory."""
    try:
        # The PO's login shell is xoxo: its history file changes all the time.
        entries = [e for e in (root, *root.rglob("*")) if e.name != "history"]
        return len(entries), max(e.lstat().st_mtime_ns for e in entries)
    except FileNotFoundError:
        return None


@pytest.fixture(scope="session", autouse=True)
def real_home_is_left_alone() -> Iterator[None]:
    """Fails the session if a test changed xoxo's directories under the real home
    (the T7.3 incident: a run wrote the PO's history file). Created before
    ``isolated_home`` (fixtures that depend on nothing run first, in name order).
    Not under ``tools/test.py``: the real home is out of reach there, and the PO's
    own xoxo session writes its history meanwhile."""
    if os.environ.get("XOXO_TEST_SANDBOX"):
        yield
        return
    real = Path(pwd.getpwuid(os.getuid()).pw_dir)
    before = {d: _snapshot(real / d) for d in _REAL_XOXO_DIRS}
    yield
    changed = [
        str(real / d) for d, snap in before.items() if _snapshot(real / d) != snap
    ]
    assert not changed, f"the test run changed the real home's xoxo files: {changed}"


@pytest.fixture(scope="session", autouse=True)
def isolated_home(
    tmp_path_factory: pytest.TempPathFactory, real_home_is_left_alone: None
) -> Iterator[Path]:
    """A temp dir standing in for HOME and every xonsh/XDG directory, for every test
    and every process a test starts (they inherit the environment), which gets none of
    ``RC_VARS`` either."""
    home = tmp_path_factory.mktemp("home")
    with pytest.MonkeyPatch.context() as patch:
        for name in STATE_VARS:
            patch.setenv(name, str(home / name.lower()))
        patch.setenv("HOME", str(home))
        for name in RC_VARS:
            patch.delenv(name, raising=False)
        # An empty rc: an interactive shell would otherwise create one from the default.
        rc = home / "xdg_config_home" / "xoxo" / "rc.xo"
        rc.parent.mkdir(parents=True)
        rc.touch()
        yield home


@pytest.fixture(scope="session")
def xonsh_session(isolated_home: Path) -> "XonshBackend":
    """The process's one xonsh session, booted once (about 0.4 s)."""
    from xoxo.runtime.jobs import BackgroundJobs
    from xoxo.runtime.xonsh_backend import XonshBackend

    assert os.environ["HOME"] == str(isolated_home)
    from xoxo.interpreter.builtins import define_backend_builtins

    backend = XonshBackend({"__name__": "__main__"})
    define_backend_builtins(backend, BackgroundJobs())  # `jobs`, `fg`, `bg`, `command`
    return backend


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


@pytest.fixture(autouse=True)
def no_session_globals_outlive_their_test() -> Iterator[None]:
    """A test's ``Session`` on xonsh's environment leaves its globals part of it."""
    yield
    module = sys.modules.get("xoxo.runtime.xonsh_env")
    if module is not None:
        module.bind(None, None)


@pytest.fixture(autouse=True)
def no_jedi_job_outlives_its_test() -> Iterator[None]:
    """After the test, waits for the REPL's warm-up threads, then for the jedi worker's
    pending jobs (T13.0a, T14.0b). A job that a test's timeout left running goes on in
    the ``xoxo-jedi`` thread while the next test of the same xdist worker runs:
    measured, it changes the process's open descriptors (4 to 5) and its recursion limit
    (1000 to 3000, jedi's ``higher_recursion_limit``), which failed
    ``test_no_descriptor_leaks`` once and made Hypothesis warn. A REPL's ``xoxo-warm``
    thread (``LazyCompleter._warm_up``) may still be importing the provider when its
    test ends: its import, then its ``jedi.warm_up`` job, would run beside the next
    test, so the threads are joined first (the module is then fully imported, or its
    import failed). Does nothing when no such thread or job exists."""
    yield
    for thread in threading.enumerate():
        if thread.name == "xoxo-warm":
            thread.join(30.0)
            if thread.is_alive():
                pytest.fail("the REPL's xoxo-warm thread is still running 30 s after")
    module = sys.modules.get("xoxo.completion.providers.jedi")
    drain = getattr(module, "drain", None)
    if drain is not None and not drain(30.0):
        pytest.fail("a jedi job is still running 30 s after this test ended")


_TEST_TIMEOUT = 240  # seconds; the slowest test takes well under a minute


@pytest.fixture(autouse=True)
def no_test_hangs_forever(request: pytest.FixtureRequest) -> Iterator[None]:
    """Fails a test that runs for more than ``_TEST_TIMEOUT`` s, with where it was.
    A blocked read (a pty whose slave a child still holds open) would otherwise hang
    the worker for ever, and with xdist the whole run, because the tests queued on that
    worker never start. SIGALRM runs in the main thread, which is the test's."""
    if not hasattr(signal, "SIGALRM"):
        yield
        return

    def expired(signum: int, frame: object) -> None:
        pytest.fail(
            f"{request.node.nodeid} ran for more than {_TEST_TIMEOUT} s "
            "(a read or a wait with no timeout?)",
            pytrace=True,
        )

    previous = signal.signal(signal.SIGALRM, expired)
    signal.alarm(_TEST_TIMEOUT)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)
