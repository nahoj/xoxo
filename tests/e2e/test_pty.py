"""The REPL in a real pty, as a user's terminal runs it."""

import contextlib
import os
import pty
import re
import select
import signal
import sys
import time
from pathlib import Path

import pytest

from tests.conftest import STATE_VARS

pytestmark = pytest.mark.e2e

ANSI = re.compile(rb"\x1b(\[[0-?]*[ -/]*[@-~]|\][^\x07]*\x07|.)")


def test_ctrl_d_during_the_warm_up_exits_and_leaves_no_temp_dir(tmp_path: Path) -> None:
    """T9.0c: ^D 0.3 s after the first prompt, with an empty jedi cache (so the warm-up
    is running), ends the process with status 0 within 10 s."""
    state = tmp_path / "home"
    temp = tmp_path / "tmp"
    temp.mkdir()
    env = {**os.environ, **{n: str(state / n.lower()) for n in STATE_VARS}}
    env.update(HOME=str(state), TMPDIR=str(temp), TERM="xterm-256color")
    state.mkdir()
    pid, fd = pty.fork()
    if pid == 0:  # pragma: no cover - the child
        os.chdir(state)
        os.execve(sys.executable, [sys.executable, "-m", "xoxo"], env)
    try:
        deadline = time.monotonic() + 30
        seen, sent = b"", False
        while time.monotonic() < deadline and not sent:
            ready, _, _ = select.select([fd], [], [], 0.05)
            if not ready:
                continue
            data = os.read(fd, 65536)
            seen += data
            if b"\x1b[6n" in data:
                os.write(fd, b"\x1b[1;1R")  # the cursor position ptk asks for
            if b"xoxo$" in ANSI.sub(b"", seen):
                time.sleep(0.3)
                os.write(fd, b"\x04")
                sent = True
        assert sent, "no prompt in 30 s"
        deadline = time.monotonic() + 10
        status = None
        while time.monotonic() < deadline and status is None:
            with_output, _, _ = select.select([fd], [], [], 0.05)
            if with_output:
                with contextlib.suppress(OSError):
                    os.read(fd, 65536)  # keep the pty drained
            done, raw = os.waitpid(pid, os.WNOHANG)
            if done:
                status = os.waitstatus_to_exitcode(raw)
        assert status == 0, "the shell did not exit within 10 s of ^D"
        assert list(temp.iterdir()) == []
    finally:
        try:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        except (ProcessLookupError, ChildProcessError):
            pass
        os.close(fd)
