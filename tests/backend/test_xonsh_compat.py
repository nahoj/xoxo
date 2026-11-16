"""Every xonsh internal that XonshBackend relies on; fails loudly when one changes."""

import inspect
import os
import tempfile

import pytest

from xoxo.runtime.types import Command
from xoxo.runtime.xonsh_backend import XonshBackend


def test_xonsh_version_range(xonsh_session: XonshBackend) -> None:
    import xonsh

    assert xonsh.__version__.startswith("0.25."), xonsh.__version__


def test_run_subproc_signature(xonsh_session: XonshBackend) -> None:
    from xonsh.procs.specs import run_subproc

    params = list(inspect.signature(run_subproc).parameters)
    assert params[:3] == ["cmds", "captured", "envs"]


def test_command_pipeline_attributes(xonsh_session: XonshBackend) -> None:
    from xonsh.procs.specs import run_subproc

    pipeline = run_subproc(
        [["true"], "|", ["true"]], captured="hiddenobject", envs=[None] * 3
    )
    pipeline.end()
    assert pipeline.ended is True
    assert pipeline.proc is pipeline.procs[-1]
    assert pipeline.pipestatus == [0, 0]
    assert pipeline.returncode == 0
    assert [p.pid for p in pipeline.procs]


def test_session_attributes(xonsh_session: XonshBackend) -> None:
    from xonsh.built_ins import XSH
    from xonsh.dirstack import DIRSTACK
    from xonsh.main import _setup_controlling_terminal
    from xonsh.procs.jobs import ignore_sigtstp

    assert hasattr(XSH, "exit")
    assert isinstance(DIRSTACK, list)
    assert callable(_setup_controlling_terminal)
    assert callable(ignore_sigtstp)
    assert len(XSH.commands_cache.all_commands) > 0
    assert hasattr(XSH.env, "get_detyped")
    assert XSH.env["XONSH_SUBPROC_CMD_RAISE_ERROR"] is False
    assert XSH.env["XONSH_CAPTURE_ALWAYS"] is False


def test_uncaptured_last_command_writes_to_fd_1(xonsh_session: XonshBackend) -> None:
    """A hiddenobject pipeline inherits fd 1, so a dup2-swapped fd 1 receives it."""
    command = Command(("sh", "-c", "echo to-fd-1"))
    with tempfile.TemporaryFile() as target:
        saved = os.dup(1)
        try:
            os.dup2(target.fileno(), 1)
            xonsh_session.start([command], background=False).wait()
        finally:
            os.dup2(saved, 1)
            os.close(saved)
        target.seek(0)
        assert target.read() == b"to-fd-1\n"


def test_isolated_from_the_user_configuration(
    xonsh_session: XonshBackend, isolated_home: object
) -> None:
    for name in ("XONSH_CONFIG_DIR", "XONSH_DATA_DIR", "HOME"):
        assert str(isolated_home) in os.environ[name]


@pytest.mark.parametrize(
    "name", ["XONSH_SUBPROC_CMD_RAISE_ERROR", "XONSH_CAPTURE_ALWAYS"]
)
def test_pins(xonsh_session: XonshBackend, name: str) -> None:
    assert xonsh_session.env[name] is False
