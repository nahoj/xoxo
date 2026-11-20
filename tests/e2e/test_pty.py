"""The REPL in a real pty, as a user's terminal runs it."""

import contextlib
import os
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


def spawn_on_a_pty(cwd: Path, env: dict[str, str]) -> tuple[int, int]:
    """Start ``python -m xoxo`` in ``cwd`` as a session leader whose controlling
    terminal is a new pty; returns (pid, the master's fd). Not ``pty.fork()``: the test
    process has threads, and Python code would run in the forked child (Python warns).
    ``setsid`` comes before the file actions, so opening the slave makes it the child's
    controlling terminal; ``sh`` only changes directory and execs. Where ``posix_spawn``
    has no ``setsid`` (uv's 3.13 build), ``setsid --ctty`` stands in."""
    master, slave = os.openpty()
    try:
        name = os.ttyname(slave)
        actions = [
            (os.POSIX_SPAWN_OPEN, 0, name, os.O_RDWR, 0),
            (os.POSIX_SPAWN_DUP2, 0, 1),
            (os.POSIX_SPAWN_DUP2, 0, 2),
        ]
        script = [
            "sh",
            "-c",
            'cd "$1" && exec "$2" -m xoxo',
            "sh",
            str(cwd),
            sys.executable,
        ]
        try:
            pid = os.posix_spawn(
                "/bin/sh", script, env, file_actions=actions, setsid=True
            )
        except (
            NotImplementedError
        ):  # some 3.13 builds: util-linux's setsid, then TIOCSCTTY on fd 0
            pid = os.posix_spawn(
                "/usr/bin/setsid",
                ["setsid", "--ctty", *script],
                env,
                file_actions=actions,
            )
    except BaseException:
        os.close(master)
        raise
    finally:
        os.close(slave)
    return pid, master


def test_ctrl_d_during_the_warm_up_exits_and_leaves_no_temp_dir(tmp_path: Path) -> None:
    """T9.0c: ^D 0.3 s after the first prompt, with an empty jedi cache (so the warm-up
    is running), ends the process with status 0 within 10 s."""
    state = tmp_path / "home"
    temp = tmp_path / "tmp"
    temp.mkdir()
    env = {**os.environ, **{n: str(state / n.lower()) for n in STATE_VARS}}
    env.update(HOME=str(state), TMPDIR=str(temp), TERM="xterm-256color")
    state.mkdir()
    pid, fd = spawn_on_a_pty(state, env)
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


def test_the_child_has_the_pty_as_its_controlling_terminal(tmp_path: Path) -> None:
    """T11.6: the shell is its terminal's foreground process group (job control works)."""
    state = tmp_path / "home"
    state.mkdir()
    env = {**os.environ, **{n: str(state / n.lower()) for n in STATE_VARS}}
    env.update(HOME=str(state), TMPDIR=str(tmp_path), TERM="xterm-256color")
    pid, fd = spawn_on_a_pty(state, env)
    try:
        deadline = time.monotonic() + 30
        seen, sent = b"", False
        while time.monotonic() < deadline:
            ready, _, _ = select.select([fd], [], [], 0.05)
            if not ready:
                continue
            data = os.read(fd, 65536)
            seen += data
            if b"\x1b[6n" in data:
                os.write(fd, b"\x1b[1;1R")
            text = ANSI.sub(b"", seen)
            if not sent and b"xoxo$" in text:
                time.sleep(0.3)
                os.write(
                    fd,
                    b'@ __import__("os").tcgetpgrp(0) == __import__("os").getpgrp()\r',
                )
                sent = True
            if sent and b"True" in text.split(b"getpgrp()", 1)[-1]:
                break
        else:
            pytest.fail(f"no `True` in 30 s: {ANSI.sub(b'', seen)!r}")
    finally:
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)


def _at_prompt(seen: bytes) -> bool:
    """The screen ends with a prompt. Not merely shows one: the echo of the line being
    typed (`xoxo$ false`) contains it too, and input sent while the command still runs
    is flushed when ptk next sets the terminal mode (a lost ^D: the shell then never
    exits)."""
    return ANSI.sub(b"", seen).rstrip(b" \t\r\n\x08").endswith(b"xoxo$")


def _drain(fd: int) -> None:
    """Read what the pty has, without ever blocking: ``os.read`` on a master blocks
    for as long as some process holds the slave open (a child of the shell, say), even
    when the shell is gone and nothing more will come."""
    ready, _, _ = select.select([fd], [], [], 0)
    if ready:
        with contextlib.suppress(OSError):
            os.read(fd, 65536)


def _drive(fd: int, steps: list[bytes]) -> None:
    """Send each step once the screen shows a prompt and has been quiet for 0.5 s."""
    deadline = time.monotonic() + 60
    seen, done, last = b"", 0, time.monotonic()
    while time.monotonic() < deadline and done < len(steps):
        ready, _, _ = select.select([fd], [], [], 0.05)
        if ready:
            data = os.read(fd, 65536)
            seen += data
            last = time.monotonic()
            if b"\x1b[6n" in data:
                os.write(fd, b"\x1b[1;1R")  # the cursor position ptk asks for
        elif _at_prompt(seen) and time.monotonic() - last > 0.5:
            os.write(fd, steps[done])
            done += 1
            seen = b""
    assert done == len(steps), f"stuck after {done} steps: {ANSI.sub(b'', seen)!r}"


def test_atuin_records_each_input_with_its_status(tmp_path: Path) -> None:
    """T13.6: with ``config.atuin = True`` in the rc file, ``echo one`` and ``false``
    reach the real atuin's database (temp home) with statuses 0 and 1."""
    import shutil
    import subprocess

    atuin = shutil.which("atuin")
    if atuin is None:
        pytest.skip("atuin is not installed")
    state = tmp_path / "home"
    temp = tmp_path / "tmp"
    for d in (state, temp):
        d.mkdir()
    env = {**os.environ, **{n: str(state / n.lower()) for n in STATE_VARS}}
    env.update(HOME=str(state), TMPDIR=str(temp), TERM="xterm-256color")
    rc = Path(env["XDG_CONFIG_HOME"]) / "xoxo" / "rc.xo"
    rc.parent.mkdir(parents=True)
    rc.write_text("from xoxo.config import config\nconfig.atuin = True\n")
    pid, fd = spawn_on_a_pty(state, env)
    try:
        _drive(fd, [b"echo one\r", b"false\r", b"\x04"])
        rows: set[str] = set()
        deadline = time.monotonic() + 5  # `history end` runs in the background
        while time.monotonic() < deadline and not {"0\techo one", "1\tfalse"} <= rows:
            _drain(fd)
            out = subprocess.run(
                [atuin, "search", "--format", "{exit}\t{command}"],
                env={**env, "ATUIN_SESSION": "0" * 32},  # `search` fails without one
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
                timeout=20,
            ).stdout
            rows = set(out.splitlines())
            time.sleep(0.2)
        assert {"0\techo one", "1\tfalse"} <= rows, rows
    finally:
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)


def _typed(tmp_path: Path, lines: list[bytes]) -> str:
    """Type each line at a prompt, then ^D; everything the terminal showed, ANSI
    removed."""
    state = tmp_path / "home"
    temp = tmp_path / "tmp"
    for d in (state, temp):
        d.mkdir()
    env = {**os.environ, **{n: str(state / n.lower()) for n in STATE_VARS}}
    env.update(HOME=str(state), TMPDIR=str(temp), TERM="xterm-256color")
    pid, fd = spawn_on_a_pty(state, env)
    steps = [*lines, b"\x04"]
    shown, since, sent = b"", b"", 0
    try:
        deadline = time.monotonic() + 60
        last = time.monotonic()
        while time.monotonic() < deadline:
            ready, _, _ = select.select([fd], [], [], 0.05)
            if sent == len(steps) and not ready and time.monotonic() - last > 1:
                break  # ^D was sent and nothing more came
            if ready:
                try:
                    data = os.read(fd, 65536)
                except OSError:
                    break
                shown += data
                since += data
                last = time.monotonic()
                if b"\x1b[6n" in data:
                    os.write(fd, b"\x1b[1;1R")
            elif (
                sent < len(steps)
                and _at_prompt(since)
                and time.monotonic() - last > 0.5
            ):
                os.write(fd, steps[sent])
                sent += 1
                since = b""
        assert sent == len(steps), f"stuck after {sent} steps: {ANSI.sub(b'', shown)!r}"
    finally:
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)
    return ANSI.sub(b"", shown).decode(errors="replace").replace("\r", "")


def test_a_bash_if_gets_its_message_and_hint_then_the_next_prompt(
    tmp_path: Path,
) -> None:
    """T14.3: Enter accepts the line, the report names the form, a prompt follows."""
    shown = _typed(tmp_path, [b"if [ -f x ]; then echo y; fi\r", b"echo after\r"])
    assert "xoxo: bash's `if … then … fi` is not xoxo" in shown
    assert "hint: if $ test -f x: …" in shown
    assert shown.index("hint: if $ test -f x") < shown.index("after\n")


def test_arithmetic_gets_its_hint_at_the_prompt(tmp_path: Path) -> None:
    """T14.3: ``$((1+2))`` is a subshell running a command ``1+2``; say why."""
    shown = _typed(tmp_path, [b"echo $((1+2))\r"])
    assert "xoxo: 1+2: command not found" in shown
    assert "hint: arithmetic is Python's: `@(1+2)`" in shown
