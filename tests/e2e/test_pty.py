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
from tests.real_tools import real_binary

ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.e2e

ANSI = re.compile(rb"\x1b(\[[0-?]*[ -/]*[@-~]|\][^\x07]*\x07|.)")


def spawn_on_a_pty(
    cwd: Path, env: dict[str, str], *, under_a_shell: bool = False
) -> tuple[int, int]:
    """Start ``python -m xoxo`` in ``cwd`` as a session leader whose controlling
    terminal is a new pty; returns (pid, the master's fd). Not ``pty.fork()``: the test
    process has threads, and Python code would run in the forked child (Python warns).
    ``setsid`` comes before the file actions, so opening the slave makes it the child's
    controlling terminal; ``sh`` only changes directory and execs. Where ``posix_spawn``
    has no ``setsid`` (uv's 3.13 build), ``setsid --ctty`` stands in.

    With ``under_a_shell`` the pid is that of a bash with job control, which runs
    xoxo in a process group of its own, as a terminal's shell does. Without it xoxo's
    group is orphaned: the kernel then drops the terminal's ^Z for its processes."""
    master, slave = os.openpty()
    try:
        name = os.ttyname(slave)
        actions = [
            (os.POSIX_SPAWN_OPEN, 0, name, os.O_RDWR, 0),
            (os.POSIX_SPAWN_DUP2, 0, 1),
            (os.POSIX_SPAWN_DUP2, 0, 2),
        ]
        script = [
            *(["bash", "--norc", "-m"] if under_a_shell else ["sh"]),
            "-c",
            'cd "$1" && "$2" -m xoxo; exit'
            if under_a_shell
            else 'cd "$1" && exec "$2" -m xoxo',
            "sh",
            str(cwd),
            sys.executable,
        ]
        try:
            pid = os.posix_spawnp(
                script[0], script, env, file_actions=actions, setsid=True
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


ATUIN = real_binary("atuin")  # at import: before the tests swap HOME (mise shims)


def _pty_env(tmp_path: Path) -> tuple[Path, dict[str, str]]:
    """The temp home (also the shell's cwd) and the environment of a pty row: every
    state variable, ``HOME``, ``TMPDIR`` (``tmp_path/tmp``) and ``TERM`` point into
    ``tmp_path``. The rc file is empty: a row writes its own."""
    state = tmp_path / "home"
    temp = tmp_path / "tmp"
    for d in (state, temp):
        d.mkdir()
    env = {**os.environ, **{n: str(state / n.lower()) for n in STATE_VARS}}
    env.update(HOME=str(state), TMPDIR=str(temp), TERM="xterm-256color")
    rc = Path(env["XDG_CONFIG_HOME"]) / "xoxo" / "rc.xo"
    rc.parent.mkdir(parents=True)
    rc.touch()
    return state, env


def test_ctrl_d_during_the_warm_up_exits_and_leaves_no_temp_dir(tmp_path: Path) -> None:
    """T9.0c: ^D 0.3 s after the first prompt, with an empty jedi cache (so the warm-up
    is running), ends the process with status 0 within 10 s."""
    state, env = _pty_env(tmp_path)
    temp = Path(env["TMPDIR"])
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
            if b"xoxo$$" in ANSI.sub(b"", seen):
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
    state, env = _pty_env(tmp_path)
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
            if not sent and b"xoxo$$" in text:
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
    typed (`xoxo$$ false`) contains it too, and input sent while the command still runs
    is flushed when ptk next sets the terminal mode (a lost ^D: the shell then never
    exits)."""
    return ANSI.sub(b"", seen).rstrip(b" \t\r\n\x08").endswith(b"xoxo$$")


def _drain(fd: int) -> None:
    """Read what the pty has, without ever blocking: ``os.read`` on a master blocks
    for as long as some process holds the slave open (a child of the shell, say), even
    when the shell is gone and nothing more will come."""
    ready, _, _ = select.select([fd], [], [], 0)
    if ready:
        with contextlib.suppress(OSError):
            os.read(fd, 65536)


def _drive(fd: int, steps: list[bytes], *, drain_after: float = 0.0) -> str:
    """Send each step once the screen shows a prompt and has been quiet for 0.5 s.
    Returns everything shown, ANSI removed. With ``drain_after`` it then keeps reading
    until the terminal has been quiet that long (or closed): the end of a row whose
    last step is ^D."""
    deadline = time.monotonic() + 60
    shown, since, done, last = b"", b"", 0, time.monotonic()
    while time.monotonic() < deadline:
        ready, _, _ = select.select([fd], [], [], 0.05)
        if done == len(steps) and (
            not drain_after or (not ready and time.monotonic() - last > drain_after)
        ):
            break
        if ready:
            try:
                data = os.read(fd, 65536)
            except OSError:
                break
            shown += data
            since += data
            last = time.monotonic()
            if b"\x1b[6n" in data:
                os.write(fd, b"\x1b[1;1R")  # the cursor position ptk asks for
        elif done < len(steps) and _at_prompt(since) and time.monotonic() - last > 0.5:
            os.write(fd, steps[done])
            done += 1
            since = b""
    assert done == len(steps), f"stuck after {done} steps: {ANSI.sub(b'', since)!r}"
    return ANSI.sub(b"", shown).decode(errors="replace").replace("\r", "")


def test_atuin_records_each_input_with_its_status(tmp_path: Path) -> None:
    """T13.6, T18.1: with the rc lines of ``docs/interactive.md`` ("atuin"), which are
    the default rc file's, ``echo one`` and ``false`` reach the real atuin's database
    (temp home) with statuses 0 and 1."""
    import subprocess

    atuin = ATUIN
    if atuin is None:
        pytest.skip("atuin is not installed")
    state, env = _pty_env(tmp_path)
    env["PATH"] = os.pathsep.join([str(Path(atuin).parent), env.get("PATH", "")])
    rc = Path(env["XDG_CONFIG_HOME"]) / "xoxo" / "rc.xo"
    page = (ROOT / "docs/interactive.md").read_text(encoding="utf-8")
    lines = page.split("### atuin\n")[1].split("```xoxo\n")[1].split("```")[0]
    default_rc = (ROOT / "src/xoxo/data/rc.xo").read_text(encoding="utf-8")
    assert lines.removeprefix("import shutil\n") in default_rc
    rc.write_text(lines, encoding="utf-8")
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
    state, env = _pty_env(tmp_path)
    pid, fd = spawn_on_a_pty(state, env)
    try:
        return _drive(fd, [*lines, b"\x04"], drain_after=1.0)
    finally:
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)


def test_a_bash_if_gets_its_message_and_hint_then_the_next_prompt(
    tmp_path: Path,
) -> None:
    """T14.3: Enter accepts the line, the report names the form, a prompt follows."""
    shown = _typed(tmp_path, [b"if [ -f x ]; then echo y; fi\r", b"echo after\r"])
    assert "xoxo: bash's `if … then … fi` is not xoxo" in shown
    assert "hint: if $ test -f x: …" in shown
    assert shown.index("hint: if $ test -f x") < shown.index("after\n")


def test_arithmetic_gets_its_hint_at_the_prompt(tmp_path: Path) -> None:
    """``$((1+2))`` is an error that names Python's form."""
    shown = _typed(tmp_path, [b"echo $((1+2))\r"])
    assert "xoxo: `$((…))` is bash's arithmetic" in shown
    assert "hint: write arithmetic as `@(n + 1)`" in shown


def test_a_value_with_no_text_form_leaves_the_prompt_working(tmp_path: Path) -> None:
    """Decision 213: refused where it is assigned, not by each command after,
    those of the prompt included."""
    state, env = _pty_env(tmp_path)
    rc = Path(env["XDG_CONFIG_HOME"]) / "xoxo" / "rc.xo"
    rc.write_text(
        "from xoxo.config import config\nconfig.prompt = lambda: $(echo xoxo) + '$$ '\n"
    )
    pid, fd = spawn_on_a_pty(state, env)
    try:
        shown = _drive(
            fd,
            [
                b"from zoneinfo import ZoneInfo\r",
                b'TZ = ZoneInfo("Europe/Paris")\r',
                b"echo hi\r",
                b"\x04",
            ],
            drain_after=1.0,
        )
    finally:
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)
    assert shown.count("xoxo: $TZ: a ZoneInfo has no text form") == 1, shown
    assert "xoxo: prompt:" not in shown, shown
    assert "hi\n" in shown.replace("\r", ""), shown


def test_a_function_alias_alone_has_the_terminal(tmp_path: Path) -> None:
    """T21.6: it runs on the main thread, so a program it starts gets the tty (in
    xonsh's thread its stdin is /dev/null)."""
    state, env = _pty_env(tmp_path)
    rc = Path(env["XDG_CONFIG_HOME"]) / "xoxo" / "rc.xo"
    rc.write_text(
        "def tty(args): $ sh -c 'test -t 0 && test -t 1 && echo is-a-tty'\n"
        'aliases["tty"] = tty\n'
    )
    pid, fd = spawn_on_a_pty(state, env)
    try:
        shown = _drive(fd, [b"tty\r", b"\x04"], drain_after=1.0)
    finally:
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)
    assert "is-a-tty" in shown.replace("tty\n", "", 1)


def test_the_default_rc_runs_cleanly(tmp_path: Path) -> None:
    """A missing rc is created from the default and runs with no error: its string
    aliases are compiled."""
    state, env = _pty_env(tmp_path)
    (Path(env["XDG_CONFIG_HOME"]) / "xoxo" / "rc.xo").unlink()
    # With starship the rc changes the prompt, which `_drive` waits for.
    dirs = env["PATH"].split(os.pathsep)
    env["PATH"] = os.pathsep.join(d for d in dirs if not Path(d, "starship").exists())
    pid, fd = spawn_on_a_pty(state, env)
    try:
        shown = _drive(fd, [b"alias rg\r", b"\x04"], drain_after=1.0)
    finally:
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)
    assert "from the default\n" in shown, shown
    assert "Traceback" not in shown and "Error" not in shown, shown
    assert "rg --smart-case" in shown, shown


def test_a_capture_with_stderr_merged_still_gives_the_terminal(tmp_path: Path) -> None:
    """T31.4: `|-e` makes fd 2 a file, so xonsh's tcsetpgrp failed and
    `bash -ic` stopped itself (status 148)."""
    shown = _typed(
        tmp_path,
        [
            b"print(![bash -ic 'echo hi' |-e].returncode)\r",
            b"x = $(bash -ic 'exit 3' |-e)\r",
            b"print($?.returncode)\r",
        ],
    )
    assert re.search(r"hi\n0\n", shown.replace("\r", "")), shown
    assert "\n3\n" in shown.replace("\r", ""), shown


def test_enter_typed_while_the_prompt_is_computed_is_not_echoed(
    tmp_path: Path,
) -> None:
    """T31.6, T32.1, decision 179: between two prompts the terminal was in
    cooked mode and the kernel echoed each Enter typed meanwhile (a bare `\\r\\n`;
    prompt_toolkit's own newlines come out as `\\r\\r\\n`), giving blank lines among
    the prompts. The gap included prompt_toolkit's exit, which restores ECHO."""
    state, env = _pty_env(tmp_path)
    rc = Path(env["XDG_CONFIG_HOME"]) / "xoxo" / "rc.xo"
    rc.write_text(
        "import time\n"
        "from xoxo.config import config\n"
        "def _p():\n"
        '    time.sleep(0.3); return "P> "\n'
        "config.prompt = _p\n"
    )
    pid, fd = spawn_on_a_pty(state, env)
    try:
        shown, last, sent_at = b"", time.monotonic(), None
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            ready, _, _ = select.select([fd], [], [], 0.05)
            if ready:
                try:
                    data = os.read(fd, 65536)
                except OSError:
                    break
                shown += data
                last = time.monotonic()
                if b"\x1b[6n" in data:
                    os.write(fd, b"\x1b[1;1R")
            elif time.monotonic() - last > 1.0:
                if sent_at is not None:
                    break
                if ANSI.sub(b"", shown).rstrip(b" \x08\r\n").endswith(b"P>"):
                    sent_at = len(shown)
                    for _ in range(5):  # one Enter per 0.12 s: held, as by repeat
                        os.write(fd, b"\r")
                        time.sleep(0.12)
    finally:
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)
    assert sent_at is not None, shown
    after = shown[sent_at:]
    assert after.count(b"P>") >= 5, after
    assert not re.search(rb"(?<!\r)\r\n", after), after


def test_commands_and_exit_have_echo_on(tmp_path: Path) -> None:
    """T32.1, decision 179: ECHO is off between commands, on while one runs (also
    after an empty input) and when the shell leaves."""
    import termios

    state, env = _pty_env(tmp_path)
    pid, fd = spawn_on_a_pty(state, env)
    try:
        shown = _drive(fd, [b"\r", b"stty -a\r", b"\x04"], drain_after=1.0)
        deadline = time.monotonic() + 10  # the shell's last restore, not a quiet gap
        while time.monotonic() < deadline and not os.waitpid(pid, os.WNOHANG)[0]:
            time.sleep(0.05)
        at_exit = termios.tcgetattr(fd)[3] & termios.ECHO
    finally:
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)
    assert at_exit, "ECHO is off after the shell left"
    assert re.search(r"(?<![-\w])echo(?![\w])", shown), shown
    assert not re.search(r"-echo(?![\w])", shown), shown


def _read_for(fd: int, seconds: float) -> bytes:
    """What the terminal shows within ``seconds``."""
    shown, end = b"", time.monotonic() + seconds
    while time.monotonic() < end:
        if select.select([fd], [], [], 0.05)[0]:
            try:
                data = os.read(fd, 65536)
            except OSError:
                break
            shown += data
            if b"\x1b[6n" in data:
                os.write(fd, b"\x1b[1;1R")
    return shown


@pytest.mark.parametrize("stage", ["subshell", "alias", "last"])
def test_ctrl_c_ends_the_commands_a_thread_stage_started(
    tmp_path: Path, stage: str
) -> None:
    """R2: the stage's commands run in xoxo's process group, not the pipeline's, so
    the terminal's ^C does not reach them: the backend sends them SIGINT. T55: when the
    stage is last and the processes before it have ended, xoxo has the terminal back,
    else ^C would reach nothing."""
    import subprocess

    state, env = _pty_env(tmp_path)
    marker = f"sleep 30.{ {'subshell': 5, 'alias': 6, 'last': 8}[stage] }"
    rc = Path(env["XDG_CONFIG_HOME"]) / "xoxo" / "rc.xo"
    rc.write_text(
        f"def f():\n    $ {marker}\n    $ echo no\naliases['f'] = f\n"
        if stage == "alias"
        else ""
    )
    subshell = f"({marker}; echo no)"
    lines = {
        "subshell": f"{subshell} | cat",
        "alias": "f | cat",
        "last": f"echo a | {subshell}",
    }
    line = f"{lines[stage]}\r".encode()
    pid, fd = spawn_on_a_pty(state, env)
    try:
        _drive(fd, [b"echo ready\r"])
        os.write(fd, line)
        echoed = b""
        for _ in range(20):  # up to 5 s for the stage's command to start
            echoed += _read_for(fd, 0.25)
            running = subprocess.run(
                ["pgrep", "-fx", marker], capture_output=True
            ).stdout
            if running.strip():
                break
        assert running.strip(), (
            f"the stage's command did not start: {ANSI.sub(b'', echoed)!r}"
        )
        os.write(fd, b"\x03")
        t0 = time.monotonic()
        shown = b""
        while not _at_prompt(shown) and time.monotonic() - t0 < 2:
            shown += _read_for(fd, 0.1)
        assert _at_prompt(shown), ANSI.sub(b"", shown)
        left = subprocess.run(["pgrep", "-fx", marker], capture_output=True).stdout
        assert not left.strip(), left
        shown += _read_for(fd, 1.0)
        assert b"no\r\n" not in shown
    finally:
        subprocess.run(["pkill", "-fx", marker])
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)


def test_ctrl_z_stops_a_command_after_a_xonsh_capture(tmp_path: Path) -> None:
    """T73.2: a xonsh ``$(…)`` run for the input (atuin's ``on_precommand`` handler)
    left the terminal's suspend key disabled until the line ended."""
    import subprocess

    state, env = _pty_env(tmp_path)
    handler = state / "precommand.xsh"
    handler.write_text(
        "@events.on_precommand\ndef _capture(cmd, **kw):\n    $FOO = $(echo hi)\n"
    )
    rc = Path(env["XDG_CONFIG_HOME"]) / "xoxo" / "rc.xo"
    rc.write_text(f"source-xonsh {handler}\n")
    marker = "sleep 9.732"
    pid, fd = spawn_on_a_pty(state, env)
    try:
        _drive(fd, [b"echo ready\r"])
        os.write(fd, f"{marker}\r".encode())
        for _ in range(20):
            _read_for(fd, 0.25)
            running = subprocess.run(["pgrep", "-fx", marker], capture_output=True)
            if running.stdout.strip():
                break
        assert running.stdout.strip(), "the command did not start"
        os.write(fd, b"\x1a")
        shown = _to_the_prompt(fd, 3)
        assert b"Stopped" in ANSI.sub(b"", shown)
        os.write(fd, b"jobs\r")
        listed = ANSI.sub(b"", _read_for(fd, 2)).decode().replace("\r", "")
        assert re.search(rf"\[1\]\+ +Stopped +{re.escape(marker)}", listed), listed
    finally:
        subprocess.run(["pkill", "-KILL", "-fx", marker])
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)


# `spin` loops in Python. `tick` also does, and sleeps: a busy thread in the background
# would slow every input of the row.
SPIN = """
import threading
import time
def spin():
    while True:
        pass
def tick():
    while True:
        time.sleep(0.01)
def g():
    pass
aliases['spin'] = spin
aliases['tick'] = tick
aliases['g'] = g
"""
# one statement: a Python statement sets `$?` when it ends
AFTER = (
    b"@ print('stages:', sum(type(t).__name__ == 'ProcProxyThread' "
    b"for t in threading.enumerate()), $?.pipestatus)\r"
)


def _to_the_prompt(fd: int, seconds: float) -> bytes:
    """What is shown until the prompt is back, within ``seconds``."""
    t0 = time.monotonic()
    shown = b""
    while not _at_prompt(shown) and time.monotonic() - t0 < seconds:
        shown += _read_for(fd, 0.1)
    assert _at_prompt(shown), ANSI.sub(b"", shown)
    return shown


def _ctrl_c_to_the_prompt(fd: int) -> bytes:
    """Send ^C, and give what is shown until the prompt is back, within 2 s."""
    os.write(fd, b"\x03")
    return _to_the_prompt(fd, 2)


@pytest.mark.parametrize(
    "line",
    [
        "spin | cat",
        "echo a | spin",
        "sleep 30 | spin",
        "spin | spin",
        "spin | true",
        "{ while True: pass } | cat",
    ],
)
def test_ctrl_c_stops_the_python_loop_of_a_thread_stage(
    tmp_path: Path, line: str
) -> None:
    """T55: ^C raises ``KeyboardInterrupt`` in the threads of the foreground pipeline,
    silently and with status 130, and not in that of the job `tick &` started before."""
    state, env = _pty_env(tmp_path)
    (Path(env["XDG_CONFIG_HOME"]) / "xoxo" / "rc.xo").write_text(SPIN)
    pid, fd = spawn_on_a_pty(state, env)
    try:
        _drive(fd, [b"tick &\r", line.encode() + b"\r"])
        # the pipeline has started: a ^C while it does can be lost
        _read_for(fd, 2.0)
        shown = _ctrl_c_to_the_prompt(fd)
        assert b"KeyboardInterrupt" not in shown and b"Exception" not in shown
        if line != "spin | true":  # its last stage is no thread: `spin` is left
            assert b"^C\r\nxoxo$$" in ANSI.sub(b"", shown)
        os.write(fd, AFTER)
        answer = re.compile(rb"stages: (\d+) (\([\d, ]*\))")
        after, t0 = b"", time.monotonic()
        while not (found := answer.search(ANSI.sub(b"", after))):
            assert time.monotonic() - t0 < 20, ANSI.sub(b"", after)
            after += _read_for(fd, 0.1)
        assert found[1] == b"1" and b"130" in found[2], found[0]
    finally:
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)


@pytest.mark.parametrize(
    "lines", [["echo a | g", "spin"], ["spin | cat", "spin"], ["tick &", "spin"]]
)
def test_ctrl_c_stops_python_code_after_a_stage_in_a_thread(
    tmp_path: Path, lines: list[str]
) -> None:
    """A stage's thread installs its own SIGINT handler: it must not stay, else ^C
    no longer stops the Python code of the main thread."""
    state, env = _pty_env(tmp_path)
    (Path(env["XDG_CONFIG_HOME"]) / "xoxo" / "rc.xo").write_text(SPIN)
    pid, fd = spawn_on_a_pty(state, env)
    try:
        _drive(fd, [b"echo ready\r"])
        _to_the_prompt(fd, 30)
        for line in lines:
            os.write(fd, line.encode() + b"\r")
            if "spin" in line:
                _read_for(fd, 2.0)  # it has started
                _ctrl_c_to_the_prompt(fd)
            else:
                _to_the_prompt(fd, 30)
    finally:
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)


def test_ctrl_c_spares_what_a_background_job_starts(tmp_path: Path) -> None:
    """T55: a command that an older job starts while a pipeline runs is not one of the
    pipeline's."""
    import subprocess

    def running(command: str) -> bool:
        found = subprocess.run(["pgrep", "-fx", command], capture_output=True)
        return bool(found.stdout.strip())

    state, env = _pty_env(tmp_path)
    job, front = "sleep 30.71", "sleep 30.72"
    (Path(env["XDG_CONFIG_HOME"]) / "xoxo" / "rc.xo").write_text(
        f"def f():\n    $ sleep 1.5\n    $ {job}\naliases['f'] = f\n"
    )
    pid, fd = spawn_on_a_pty(state, env)
    try:
        _drive(fd, [b"f &\r", f"{front} | cat\r".encode()])
        t0 = time.monotonic()
        while not (running(job) and running(front)):
            assert time.monotonic() - t0 < 10
            _read_for(fd, 0.1)
        _ctrl_c_to_the_prompt(fd)
        _read_for(fd, 0.5)
        assert running(job) and not running(front)
    finally:
        subprocess.run(["pkill", "-fx", job])
        subprocess.run(["pkill", "-fx", front])
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)


def _running(command: str) -> bool:
    import subprocess

    found = subprocess.run(["pgrep", "-fx", command], capture_output=True)
    return bool(found.stdout.strip())


def _until_running(fd: int, command: str) -> None:
    t0 = time.monotonic()
    while not _running(command):
        assert time.monotonic() - t0 < 10, f"{command!r} did not start"
        _read_for(fd, 0.1)


def _until_in_the_foreground(fd: int, shell: int, stages: int) -> None:
    """Until ``stages`` processes have the terminal and run: a ^Z that comes between
    the start of two stages, or before `fg` has continued them, stops some or none, and
    the pipeline goes on."""
    import subprocess

    t0 = time.monotonic()
    while True:
        group = os.tcgetpgrp(fd)
        command = ["pgrep", "-g", str(group), "-r", "R,S"]
        found = subprocess.run(command, capture_output=True).stdout.split()
        if group != shell and len(found) == stages:
            return
        assert time.monotonic() - t0 < 10, (group, found)
        _read_for(fd, 0.05)


def _answer(fd: int) -> "re.Match[bytes]":
    """What ``AFTER`` prints."""
    os.write(fd, AFTER)
    pattern = re.compile(rb"stages: (\d+) (\([\d, ]*\))")
    shown, t0 = b"", time.monotonic()
    while not (found := pattern.search(ANSI.sub(b"", shown))):
        assert time.monotonic() - t0 < 20, ANSI.sub(b"", shown)
        shown += _read_for(fd, 0.1)
    return found


def test_ctrl_z_and_fg_of_a_pipeline_whose_first_stage_runs(tmp_path: Path) -> None:
    """T73.3: ^Z does not wait 3 s for the first stage, and `fg` ends the pipeline."""
    import subprocess

    state, env = _pty_env(tmp_path)
    (Path(env["XDG_CONFIG_HOME"]) / "xoxo" / "rc.xo").write_text(SPIN)
    marker = "sleep 20.737"
    pid, fd = spawn_on_a_pty(state, env)
    try:
        _drive(fd, [b"echo ready\r"])
        os.write(fd, f"{marker} | cat\r".encode())
        _until_running(fd, marker)
        for line in (None, b"fg\r"):
            if line:
                os.write(fd, line)
            _until_in_the_foreground(fd, pid, 2)
            os.write(fd, b"\x1a")
            assert b"Stopped" in ANSI.sub(b"", _to_the_prompt(fd, 2))
        os.write(fd, b"fg\r")
        _until_in_the_foreground(fd, pid, 2)
        _ctrl_c_to_the_prompt(fd)
        assert not _running(marker)
        found = _answer(fd)
        assert found[1] == b"0" and b"130" in found[2], found[0]
    finally:
        subprocess.run(["pkill", "-KILL", "-fx", marker])
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)


def test_ctrl_c_on_fg_of_a_job_ends_its_thread_stage(tmp_path: Path) -> None:
    """T73.3: the stage's thread of a job is one of what ^C reaches after `fg`."""
    import subprocess

    state, env = _pty_env(tmp_path)
    (Path(env["XDG_CONFIG_HOME"]) / "xoxo" / "rc.xo").write_text(SPIN)
    marker = "sleep 50.737"
    pid, fd = spawn_on_a_pty(state, env)
    try:
        _drive(fd, [b"echo ready\r", f"tick | {marker} &\r".encode()])
        _until_running(fd, marker)
        os.write(fd, b"fg\r")
        _read_for(fd, 2.0)  # it is in the foreground
        _ctrl_c_to_the_prompt(fd)
        assert not _running(marker)
        assert _answer(fd)[1] == b"0"
    finally:
        subprocess.run(["pkill", "-KILL", "-fx", marker])
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)


@contextlib.contextmanager
def _shell(tmp_path: Path, *markers: str):  # type: ignore[no-untyped-def]
    """A shell at its first prompt, under a bash: (the bash's pid, the master's fd).
    At the end its session is killed, and the processes of ``markers``."""
    import subprocess

    state, env = _pty_env(tmp_path)
    (state / "ask737.sh").write_text("read x < /dev/tty\necho got $x\n")
    pid, fd = spawn_on_a_pty(state, env, under_a_shell=True)
    try:
        _drive(fd, [b"echo ready\r"])
        _to_the_prompt(fd, 30)
        yield pid, fd
    finally:
        for marker in markers:
            subprocess.run(["pkill", "-KILL", "-fx", marker])
        subprocess.run(["pkill", "-KILL", "-s", str(pid)])  # xoxo too
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)


def _until_shown(fd: int, text: bytes) -> bytes:
    """What is shown until ``text`` is."""
    shown, t0 = b"", time.monotonic()
    while text not in ANSI.sub(b"", shown):
        assert time.monotonic() - t0 < 10, ANSI.sub(b"", shown)
        shown += _read_for(fd, 0.1)
    return ANSI.sub(b"", shown)


def _until_prompt_after(fd: int, text: bytes) -> bytes:
    """What is shown until ``text`` is, with a prompt at the end: a late redraw of the
    prompt before it is not taken for the next one."""
    shown, t0 = b"", time.monotonic()
    while not (text in ANSI.sub(b"", shown) and _at_prompt(shown)):
        assert time.monotonic() - t0 < 10, ANSI.sub(b"", shown)
        shown += _read_for(fd, 0.1)
    return ANSI.sub(b"", shown)


@pytest.mark.parametrize(
    ("command", "mark", "from_terminal"),
    [
        pytest.param("{}", "741", True, id="program"),
        # xonsh waits for it in a thread of its own, and it has a child
        pytest.param("sh -c '{}; true'", "742", True, id="sh"),
        # SIGTSTP to the command alone: what is left when the SIGCONT that continues
        # it discards xoxo's own before its handler has run
        pytest.param("{}", "747", False, id="only-the-command-stopped"),
    ],
)
def test_ctrl_z_under_fg_of_a_thread_job_leaves_it_running(
    tmp_path: Path, command: str, mark: str, from_terminal: bool
) -> None:
    """The terminal stops the job's command too: it is continued, not taken as ended."""
    import subprocess

    first, second = f"sleep 2.{mark}", f"sleep 3.{mark}"  # rows run at once
    job = f"( {first}; {command.format(second)}; echo fin @($?.returncode) ) &\r"
    with _shell(tmp_path, first, second) as (_, fd):
        os.write(fd, job.encode())
        _to_the_prompt(fd, 10)
        os.write(fd, b"fg\r")
        _until_shown(fd, b"( \xe2\x80\xa6 )")
        _until_running(fd, second)
        _read_for(fd, 0.5)  # `fg` waits
        if from_terminal:
            os.write(fd, b"\x1a")
        else:
            subprocess.run(["pkill", "-TSTP", "-fx", second], check=True)
        _until_prompt_after(fd, b"[1]+ ( \xe2\x80\xa6 ) &")
        os.write(fd, b"echo status $?\r")
        _until_prompt_after(fd, b"status 148")
        os.write(fd, b"jobs\r")
        _until_prompt_after(fd, b"Running")
        os.write(fd, b"fg\r")
        assert b"fin 0" in _until_shown(fd, b"fin ")


def test_ctrl_z_of_other_code_does_not_stop_a_thread_job(tmp_path: Path) -> None:
    """^Z while Python code runs at the prompt also reaches the job's command."""
    first, second = "sleep 2.739", "sleep 3.739"
    job = f"( {first}; {second}; echo fin @($?.returncode) ) &\r"
    with _shell(tmp_path, first, second) as (_, fd):
        os.write(fd, job.encode())
        _to_the_prompt(fd, 10)
        os.write(fd, b"@ print('py', 'on'); __import__('time').sleep(8)\r")
        _until_shown(fd, b"py on\r")  # the Python code runs
        _until_running(fd, second)
        os.write(fd, b"\x1a")
        assert b"fin 0" in _until_shown(fd, b"fin ")


def test_ctrl_c_under_fg_of_a_thread_job_interrupts_it(tmp_path: Path) -> None:
    marker = "sleep 30.737"
    with _shell(tmp_path, marker) as (_, fd):
        os.write(fd, f"( {marker}; echo no ) &\r".encode())
        _to_the_prompt(fd, 10)
        os.write(fd, b"fg\r")
        _until_shown(fd, b"( \xe2\x80\xa6 )")
        _until_running(fd, marker)
        _read_for(fd, 0.5)  # `fg` waits
        _ctrl_c_to_the_prompt(fd)
        assert not _running(marker)
        os.write(fd, b"echo status $?\r")
        shown = _until_prompt_after(fd, b"status 130")
        os.write(fd, b"jobs; echo @(6 * 7)\r")
        shown += _until_shown(fd, b"42\r")
        assert b"Interrupt" not in shown and b"[1]" not in shown, shown


def test_a_second_ctrl_c_leaves_a_thread_job_that_does_not_hear_it(
    tmp_path: Path,
) -> None:
    marker = "sleep 40.737"
    line = (
        f"( __import__('subprocess').Popen('{marker}'.split()); "
        "__import__('time').sleep(30); echo fin ) &\r"
    )
    with _shell(tmp_path, marker) as (_, fd):
        os.write(fd, line.encode())
        _to_the_prompt(fd, 10)
        _until_running(fd, marker)
        os.write(fd, b"fg\r")
        _until_shown(fd, b"( \xe2\x80\xa6 )")
        _read_for(fd, 0.5)  # `fg` waits
        os.write(fd, b"\x03")
        t0 = time.monotonic()
        while _running(marker):  # the first one arrived
            assert time.monotonic() - t0 < 10
            _read_for(fd, 0.1)
        # xoxo may hear it after the marker does: two pending SIGINT are one
        _read_for(fd, 1.0)
        _ctrl_c_to_the_prompt(fd)
        os.write(fd, b"jobs\r")
        _until_prompt_after(fd, b"Running")


def test_a_command_of_a_thread_job_reads_the_terminal_under_fg(tmp_path: Path) -> None:
    before, asking = "sleep 2.738", "sh ask737.sh"
    with _shell(tmp_path, before, asking) as (_, fd):
        os.write(fd, f"( {before}; {asking} ) &\r".encode())
        _to_the_prompt(fd, 10)
        os.write(fd, b"fg\r")
        _until_running(fd, asking)
        os.write(fd, b"hello\r")
        assert b"got hello" in _until_shown(fd, b"got hello")


def _screen(shown: bytes) -> str:
    return ANSI.sub(b"", shown).decode(errors="replace").replace("\r", "")


def test_bg_of_a_job_stopped_by_ctrl_z_gives_the_prompt_back(tmp_path: Path) -> None:
    marker = "sleep 20.743"
    with _shell(tmp_path, marker) as (_, fd):
        os.write(fd, f"{marker}\r".encode())
        _until_running(fd, marker)
        _read_for(fd, 0.5)  # it has the terminal
        os.write(fd, b"\x1a")
        _until_prompt_after(fd, b"Stopped")
        os.write(fd, b"bg\r")
        shown = _screen(_until_prompt_after(fd, f"[1]+ {marker} &".encode()))
        os.write(fd, b"jobs\r")
        shown += _screen(_until_prompt_after(fd, b"Running"))
        assert "Stopped" not in shown, shown


def test_bg_of_a_job_stopped_by_sigstop_lets_it_end(tmp_path: Path) -> None:
    import subprocess

    marker = "sleep 4.744"
    with _shell(tmp_path, marker) as (_, fd):
        os.write(fd, f"{marker} &\r".encode())
        _to_the_prompt(fd, 10)
        _until_running(fd, marker)
        subprocess.run(["pkill", "-STOP", "-fx", marker], check=True)
        os.write(fd, b"jobs\r")
        _until_prompt_after(fd, b"Stopped")
        os.write(fd, b"bg\r")
        shown = _screen(_until_prompt_after(fd, f"[1]+ {marker} &".encode()))
        os.write(fd, b"jobs\r")
        shown += _screen(_until_prompt_after(fd, b"Running"))
        assert "Stopped" not in shown, shown
        t0 = time.monotonic()
        while _running(marker):
            assert time.monotonic() - t0 < 10
            _read_for(fd, 0.1)
        os.write(fd, b"\r")  # the notice comes before a prompt
        _until_shown(fd, b"[1]+  Done")


def test_bg_of_a_pipeline_that_ends_in_a_command_does_not_wait_for_it(
    tmp_path: Path,
) -> None:
    marker = "sleep 3.745"
    with _shell(tmp_path, marker) as (_, fd):
        os.write(fd, f"( sh -c '{marker}; echo fi\"\"ni' ) | cat\r".encode())
        _until_running(fd, marker)
        _read_for(fd, 0.5)  # both have the terminal
        os.write(fd, b"\x1a")
        _until_prompt_after(fd, b"Stopped")
        os.write(fd, b"bg\r")
        shown = _screen(_until_prompt_after(fd, b" &"))
        assert "fini\n" not in shown and "Stopped" not in shown, shown
        assert "fini\n" in _screen(_until_shown(fd, b"fini\r"))


def test_ctrl_z_of_a_thread_job_that_caught_a_ctrl_c_leaves_it_running(
    tmp_path: Path,
) -> None:
    marker = "sleep 3.746"
    # ^C must not kill the command: it could end, and fail `f`, before the
    # ``KeyboardInterrupt`` is there
    command = f"sh -c 'trap \"\" INT; exec {marker}'"
    state_rc = (
        f"def f():\n    while True:\n        try:\n            $ {command}\n"
        "        except KeyboardInterrupt:\n            $ echo caught\n"
        "aliases['f'] = f\n"
    )
    with _shell(tmp_path, marker) as (_, fd):
        (tmp_path / "home" / "f.xo").write_text(state_rc)
        os.write(fd, b"source f.xo\r")
        _to_the_prompt(fd, 10)
        os.write(fd, b"f &\r")
        _to_the_prompt(fd, 10)
        _until_running(fd, marker)
        os.write(fd, b"fg\r")
        _until_shown(fd, b"f\r\n")
        _read_for(fd, 0.5)  # `fg` waits
        os.write(fd, b"\x03")
        _until_shown(fd, b"caught\r")
        _until_running(fd, marker)
        _read_for(fd, 0.5)
        os.write(fd, b"\x1a")
        _until_prompt_after(fd, b"[1]+ f &")
        os.write(fd, b"jobs\r")
        _until_prompt_after(fd, b"Running")


@pytest.mark.parametrize(
    "line",
    [
        pytest.param("x = $(@ later(); $ echo a)", id="capture"),
        pytest.param("r = ![sh -c '{} & echo a' |-o]", id="result"),
        pytest.param("(@ x = $(@ later(); $ echo a)) | cat", id="stage"),
    ],
)
def test_ctrl_c_ends_the_wait_of_a_capture_for_a_background_command(
    tmp_path: Path, line: str
) -> None:
    """The capture waits for what holds its pipe, a command that ^C does not reach."""
    import subprocess

    state, env = _pty_env(tmp_path)
    marker = f"sleep 30.77{len(line)}"  # rows run at once
    rc = Path(env["XDG_CONFIG_HOME"]) / "xoxo" / "rc.xo"
    rc.write_text(f"def later(): $ {marker} &\n")
    pid, fd = spawn_on_a_pty(state, env)
    try:
        _drive(fd, [b"echo ready\r"])
        os.write(fd, f"{line.format(marker)}\r".encode())
        _until_running(fd, marker)
        assert not _at_prompt(_read_for(fd, 1.0)), "the capture did not wait"
        _ctrl_c_to_the_prompt(fd)
        os.write(fd, b"print('status', $?.returncode)\r")
        _until_prompt_after(fd, b"status 130")
    finally:
        subprocess.run(["pkill", "-fx", marker])
        with contextlib.suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)


@pytest.mark.parametrize(
    ("line", "then", "shown", "mark"),
    [
        pytest.param("x = $({})", "1", b"1", "1", id="capture"),
        pytest.param(
            "r = ![{} |-o]",
            "r.returncode, repr(r.out)",
            b"148 'a\\n'",
            "2",
            id="result",
        ),
    ],
)
def test_ctrl_z_in_a_capture_gives_the_prompt_back_and_fg_lets_it_end(
    tmp_path: Path, line: str, then: str, shown: bytes, mark: str
) -> None:
    """The stopped command keeps the pipe: the capture does not wait for it, and the
    pipe is read on, so that it does not get SIGPIPE."""
    marker = f"sleep 2.77{mark}"  # rows run at once
    command = f"sh -c 'echo a; {marker}; echo b; exit 7'"
    with _shell(tmp_path, marker) as (_, fd):
        os.write(fd, f"{line.format(command)}\r".encode())
        _until_running(fd, marker)
        os.write(fd, b"\x1a")
        _to_the_prompt(fd, 5)
        os.write(fd, f"print({then})\r".encode())
        _until_prompt_after(fd, shown)
        os.write(fd, b"fg\r")
        _until_prompt_after(fd, b"exit 7'")
        os.write(fd, b"print('status', $?.returncode)\r")
        _until_prompt_after(fd, b"status 7")


def test_ctrl_z_at_the_prompt_does_not_end_the_wait_of_a_jobs_capture(
    tmp_path: Path,
) -> None:
    later = b"sh -c 'while [ ! -e go ]; do sleep 0.05; done; echo late' &"
    with _shell(tmp_path, "sleep 30.776") as (_, fd):
        os.write(fd, b"def later(): $ " + later + b"\r")
        _to_the_prompt(fd, 5)
        job = b"( x = $(@ later(); $ echo a; $ touch in); print('got', repr(x)) ) &\r"
        os.write(fd, job)
        _to_the_prompt(fd, 5)
        t0 = time.monotonic()
        # no command of the job's may start once `sleep` has the terminal
        while not (tmp_path / "home" / "in").exists():
            assert time.monotonic() - t0 < 10, "the job did not get to its capture"
            _read_for(fd, 0.1)
        os.write(fd, b"sleep 30.776\r")
        _until_running(fd, "sleep 30.776")
        _read_for(fd, 0.5)  # it has the terminal
        os.write(fd, b"\x1a")
        _until_shown(fd, b"Stopped")
        _read_for(fd, 0.5)  # the capture still waits
        (tmp_path / "home" / "go").touch()
        _until_shown(fd, b"got 'a\\nlate'")


def test_ctrl_c_ends_the_wait_of_a_job_which_goes_on(tmp_path: Path) -> None:
    marker = "sleep 30.781"
    with _shell(tmp_path, marker) as (_, fd):
        os.write(fd, f"j = !({marker})\r".encode())
        _to_the_prompt(fd, 5)
        os.write(fd, b"j.wait()\r")
        _until_running(fd, marker)
        assert not _at_prompt(_read_for(fd, 1.0)), "did not wait"
        _ctrl_c_to_the_prompt(fd)
        os.write(fd, b"print('done is', j.done)\r")
        _until_prompt_after(fd, b"done is False")


def test_exit_does_not_wait_for_an_unread_job_in_a_thread(tmp_path: Path) -> None:
    """The function writes without end: its pipes are closed, so it ends."""
    with _shell(tmp_path) as (pid, fd):
        os.write(fd, b"def f(args): while True: print('y')\r")
        _to_the_prompt(fd, 5)
        os.write(fd, b"aliases['f'] = f\r")
        _to_the_prompt(fd, 5)
        os.write(fd, b"j = !(f)\r")
        _to_the_prompt(fd, 5)
        os.write(fd, b"exit\r")
        t0 = time.monotonic()
        while os.waitpid(pid, os.WNOHANG) == (0, 0):  # the bash ends after xoxo
            assert time.monotonic() - t0 < 10, "xoxo did not leave"
            _read_for(fd, 0.1)


def test_the_warning_of_a_blocked_job_goes_above_the_line_being_typed(
    tmp_path: Path,
) -> None:
    marker = "yes warned.782"
    with _shell(tmp_path, marker) as (_, fd):
        os.write(fd, b"import xoxo.runtime.job_pipes as p; p.BLOCKED_AFTER = 1\r")
        _to_the_prompt(fd, 5)
        os.write(fd, f"j = !({marker})\r".encode())
        _to_the_prompt(fd, 5)
        os.write(fd, b"echo typ")
        shown = _until_shown(fd, b"(call .wait() or .lines())")
        after = shown.partition(b".lines())")[2]
        t0 = time.monotonic()
        while b"echo typ" not in after:  # the line, drawn again
            assert time.monotonic() - t0 < 10, after
            after += ANSI.sub(b"", _read_for(fd, 0.1))
        os.write(fd, b"ed\r")
        _until_prompt_after(fd, b"\r\ntyped\r\n")
