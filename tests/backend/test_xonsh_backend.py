import gc
import os
import shutil
import signal
import threading
import time
from collections.abc import Iterator, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any, Literal

import pytest
from xonsh.built_ins import XSH

from xoxo.compiler import compile_xoxo
from xoxo.runtime import Session
from xoxo.runtime.aliases import (
    FunctionAlias,
    TextAlias,
    Unaliased,
    resolve,
    word_alias,
)
from xoxo.runtime.definitions import Definition
from xoxo.runtime.types import Command, CommandError, Redirect, RedirectError
from xoxo.runtime.xonsh_aliases import MAIN_THREAD_BUILTINS
from xoxo.runtime.xonsh_backend import XonshBackend
from xoxo.syntax import SourceFile


def sh(script: str, **env: str) -> Command:
    return Command(("sh", "-c", script), env=env)


def run(backend: XonshBackend, *commands: Command) -> tuple[int, ...]:
    return backend.start(commands, background=False).wait()


# (commands, expected statuses)
STATUSES = [
    ([sh("exit 0")], (0,)),
    ([sh("exit 3")], (3,)),
    ([sh("exit 2"), Command(("cat",)), sh("exit 5")], (2, 0, 5)),
    ([Command(("xoxo-no-such-command",))], (127,)),
    ([Command(("echo", "a")), Command(("xoxo-no-such-command",))], (127, 127)),
    ([sh("kill -TERM $$")], (143,)),
    ([sh("kill -KILL $$")], (137,)),
]


@pytest.mark.parametrize(("commands", "statuses"), STATUSES)
def test_statuses(
    xonsh_session: XonshBackend,
    commands: list[Command],
    statuses: tuple[int, ...],
) -> None:
    assert run(xonsh_session, *commands) == statuses


def test_pids(xonsh_session: XonshBackend) -> None:
    proc = xonsh_session.start([sh("exit 0"), Command(("cat",))], background=False)
    assert len(proc.pids) == 2
    proc.wait()
    assert proc.done


def test_an_unthreadable_alias_gives_no_pid(xonsh_session: XonshBackend) -> None:
    """xonsh's `ProcProxy` has the shell's pid: it is not the job's."""
    from xonsh.tools import unthreadable

    XSH.aliases["xoxo-test-unthreadable"] = unthreadable(lambda: 0)
    try:
        proc = xonsh_session.start(
            [Command(("xoxo-test-unthreadable",))], background=False
        )
        proc.wait()
    finally:
        del XSH.aliases["xoxo-test-unthreadable"]
    assert proc.pids == ()


def test_the_kernel_runs_a_shebang_script(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Not xonsh's rewrite: the process keeps the script's name (a terminal tab
    shows it); without `#!`, `sh` runs the file."""
    shebang = tmp_path / "my-script"
    shebang.write_text("#!/bin/sh -u\nps -p $$ -o comm= | sed 's|.*/||'\n")
    plain = tmp_path / "plain"
    plain.write_text("echo plain\n")
    for script in (shebang, plain):
        script.chmod(0o755)
        assert run(xonsh_session, Command((str(script),))) == (0,)
    assert capfd.readouterr().out.splitlines() == ["my-script", "plain"]


def test_redirect_character_stays_an_argument(
    xonsh_session: XonshBackend,
    capfd: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    assert run(xonsh_session, Command(("echo", ">", "x"))) == (0,)
    assert capfd.readouterr().out == "> x\n"
    assert not (tmp_path / "x").exists()


def test_uncaptured_output_goes_to_fd_1(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    run(xonsh_session, sh("echo out; echo err >&2"))
    captured = capfd.readouterr()
    assert (captured.out, captured.err) == ("out\n", "err\n")


def test_per_command_env(xonsh_session: XonshBackend, tmp_path: Path) -> None:
    out = tmp_path / "out"
    command = Command(
        ("sh", "-c", 'echo "$A-$B"'),
        redirects=(Redirect(1, "w", str(out)),),
        env={"A": "1", "B": "two words"},
    )
    other = sh('echo "[$A]"', B="x")
    assert run(xonsh_session, command) == (0,)
    assert out.read_text() == "1-two words\n"
    assert run(xonsh_session, other) == (0,)  # the prefix did not leak
    assert "A" not in xonsh_session.env


def test_env_only_applies_to_its_own_command(
    xonsh_session: XonshBackend, tmp_path: Path
) -> None:
    out = tmp_path / "out"
    first = sh('echo "${A-unset}"; exit 0', A="1")
    second = Command(
        ("sh", "-c", 'echo "${A-unset}"'), redirects=(Redirect(1, "w", str(out)),)
    )
    run(xonsh_session, first, second)
    assert out.read_text() == "unset\n"


# (script, redirections as (fd, mode, target); "T" is the temp file, expected content)
REDIRECTS = [
    ("echo hi", [(1, "w", "T")], "hi\n"),
    ("echo hi; echo e >&2", [(1, "w", "T"), (2, "dup", 1)], "hi\ne\n"),
    ("echo e >&2", [(2, "w", "T")], "e\n"),
    ("echo o; echo e >&2", [(2, "a", "T")], "e\n"),
    ("echo o; echo e >&2", [(1, "w", "T"), (2, "a", "T")], "o\ne\n"),
]


@pytest.mark.parametrize(("script", "specs", "expected"), REDIRECTS)
def test_redirections_to_paths(
    xonsh_session: XonshBackend,
    tmp_path: Path,
    script: str,
    specs: list[tuple[int, Literal["r", "w", "a", "dup"], str | int]],
    expected: str,
) -> None:
    target = tmp_path / "t"
    redirects = tuple(
        Redirect(fd, mode, str(target) if t == "T" else t) for fd, mode, t in specs
    )
    assert run(xonsh_session, Command(("sh", "-c", script), redirects)) == (0,)
    assert target.read_text() == expected


def test_append_and_input_redirections(
    xonsh_session: XonshBackend, tmp_path: Path
) -> None:
    data, out = tmp_path / "in", tmp_path / "out"
    data.write_text("abc\n")
    out.write_text("old\n")
    command = Command(
        ("tr", "a-z", "A-Z"),
        redirects=(Redirect(0, "r", str(data)), Redirect(1, "a", str(out))),
    )
    assert run(xonsh_session, command) == (0,)
    assert out.read_text() == "old\nABC\n"


def test_stderr_append(xonsh_session: XonshBackend, tmp_path: Path) -> None:
    err = tmp_path / "err"
    err.write_text("old\n")
    command = Command(
        ("sh", "-c", "echo new >&2"), redirects=(Redirect(2, "a", str(err)),)
    )
    assert run(xonsh_session, command) == (0,)
    assert err.read_text() == "old\nnew\n"


def test_stdout_to_stderr(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    command = Command(("echo", "o"), redirects=(Redirect(1, "dup", 2),))
    assert run(xonsh_session, command) == (0,)
    captured = capfd.readouterr()
    assert (captured.out, captured.err) == ("", "o\n")


def test_stdin_and_stdout_redirects_in_a_pipeline(
    xonsh_session: XonshBackend, tmp_path: Path
) -> None:
    data, out = tmp_path / "in", tmp_path / "out"
    data.write_text("b\na\n")
    first = Command(("sort",), redirects=(Redirect(0, "r", str(data)),))
    last = Command(("head", "-1"), redirects=(Redirect(1, "w", str(out)),))
    assert run(xonsh_session, first, last) == (0, 0)
    assert out.read_text() == "a\n"


# What xonsh cannot open: a missing directory, a directory, a file without permission.
@pytest.mark.parametrize(
    ("fd", "mode"), [(0, "r"), (1, "w"), (1, "a"), (2, "w"), (2, "a")]
)
def test_missing_directory_is_a_redirect_error(
    xonsh_session: XonshBackend, fd: int, mode: Literal["r", "w", "a"]
) -> None:
    command = Command(("true",), redirects=(Redirect(fd, mode, "/nonexistent/dir/x"),))
    with pytest.raises(RedirectError, match="/nonexistent/dir/x"):
        xonsh_session.start([command], background=False)


def test_a_directory_is_a_redirect_error(
    xonsh_session: XonshBackend, tmp_path: Path
) -> None:
    command = Command(("true",), redirects=(Redirect(1, "w", str(tmp_path)),))
    with pytest.raises(RedirectError, match=str(tmp_path)):
        xonsh_session.start([command], background=False)


@pytest.mark.skipif(os.geteuid() == 0, reason="root can open anything")
def test_a_forbidden_file_is_a_redirect_error(
    xonsh_session: XonshBackend, tmp_path: Path
) -> None:
    target = tmp_path / "locked"
    target.write_text("")
    target.chmod(0o444)
    command = Command(("true",), redirects=(Redirect(1, "w", str(target)),))
    with pytest.raises(RedirectError, match="locked"):
        xonsh_session.start([command], background=False)


def test_the_message_names_the_path_without_xonsh_noise(
    xonsh_session: XonshBackend,
) -> None:
    command = Command(("true",), redirects=(Redirect(1, "w", "/nonexistent/x"),))
    with pytest.raises(RedirectError) as info:
        xonsh_session.start([command], background=False)
    assert str(info.value) == "/nonexistent/x: no such file or directory"


def test_the_session_is_usable_after_a_redirect_error(
    xonsh_session: XonshBackend,
) -> None:
    command = Command(("true",), redirects=(Redirect(1, "w", "/nonexistent/x"),))
    with pytest.raises(RedirectError):
        xonsh_session.start([command], background=False)
    assert run(xonsh_session, sh("exit 0")) == (0,)


def test_exit_is_reported_through_take_exit(xonsh_session: XonshBackend) -> None:
    assert xonsh_session.take_exit() is None
    assert run(xonsh_session, Command(("exit", "3"))) == (3,)
    assert xonsh_session.take_exit() == 3
    assert xonsh_session.take_exit() is None
    assert run(xonsh_session, sh("exit 0")) == (0,)  # the session is usable again


def test_env_and_env_str(xonsh_session: XonshBackend) -> None:
    xonsh_session.env["XOXO_TEST_VAR"] = "v"
    assert xonsh_session.env_str("XOXO_TEST_VAR") == "v"
    assert xonsh_session.env_str("XOXO_TEST_UNSET") is None
    assert xonsh_session.env_str("PATH") == os.environ["PATH"]  # detyped string


def test_a_variable_set_while_another_thread_reads_the_environment_is_seen(
    xonsh_session: XonshBackend, monkeypatch: pytest.MonkeyPatch
) -> None:
    """xonsh caches one detyped copy for all threads; a thread that builds it while a
    variable is set must not store it after the write dropped it (T17.0f: the REPL's
    warm-up thread did, and `echo $X` after a `source` that set `$X` said it was unset)."""
    env = XSH.env
    env["XOXO_TEST_SLOW"] = "1"
    inside, release = threading.Event(), threading.Event()
    real = type(env).get_detyper

    def get_detyper(self: Any, key: str) -> Any:
        if key == "XOXO_TEST_SLOW" and threading.current_thread().name == "reader":
            inside.set()  # the snapshot of the variables is taken, the write is not in it
            assert release.wait(10)
        return real(self, key)

    monkeypatch.setattr(type(env), "get_detyper", get_detyper)
    reader = threading.Thread(
        target=xonsh_session.env_strings, name="reader", daemon=True
    )
    reader.start()
    assert inside.wait(10)
    env["XOXO_TEST_LATE"] = "late"
    release.set()
    reader.join(10)
    assert not reader.is_alive()
    assert xonsh_session.env_str("XOXO_TEST_LATE") == "late"
    assert xonsh_session.env_strings()["XOXO_TEST_LATE"] == "late"
    del env["XOXO_TEST_SLOW"], env["XOXO_TEST_LATE"]


def _in_thread(fn: Any) -> Any:
    out: list[Any] = []
    thread = threading.Thread(target=lambda: out.append(fn()), daemon=True)
    thread.start()
    thread.join(10)
    assert not thread.is_alive()
    return out[0]


def test_a_thread_reads_xonshs_copy_when_it_is_built(
    xonsh_session: XonshBackend, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T18.0a: a thread that is not the main one does not detype the environment again
    while the cached copy is there, and sees a write of the main thread. One variable
    is read by itself (T51)."""
    env = XSH.env
    xonsh_session.env_strings()  # builds the copy in the main thread
    calls: list[str] = []
    real = type(env).get_detyper

    def get_detyper(self: Any, key: str) -> Any:
        if threading.current_thread() is not threading.main_thread():
            calls.append(key)
        return real(self, key)

    monkeypatch.setattr(type(env), "get_detyper", get_detyper)
    assert _in_thread(xonsh_session.env_strings)["PATH"] == os.environ["PATH"]
    assert calls == []
    assert _in_thread(lambda: xonsh_session.env_str("PATH")) == os.environ["PATH"]
    assert calls == ["PATH"]
    env["XOXO_T18"] = "x"  # drops the copy
    assert _in_thread(lambda: xonsh_session.env_str("XOXO_T18")) == "x"
    del env["XOXO_T18"]


def test_env_strings_are_what_a_child_sees(xonsh_session: XonshBackend) -> None:
    xonsh_session.env["XOXO_TEST_VAR"] = "v"
    strings = xonsh_session.env_strings()
    assert strings["XOXO_TEST_VAR"] == "v"
    assert strings["PATH"] == os.environ["PATH"]
    assert all(isinstance(v, str) for v in strings.values())


def test_chdir_updates_pwd_and_oldpwd(
    xonsh_session: XonshBackend, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = os.getcwd()
    monkeypatch.chdir(before)  # restores the cwd afterwards
    xonsh_session.chdir(str(tmp_path))
    assert os.getcwd() == str(tmp_path)
    assert xonsh_session.env["PWD"] == str(tmp_path)
    assert xonsh_session.env["OLDPWD"] == before


def test_cd_alias_changes_directory(
    xonsh_session: XonshBackend, tmp_path: Path
) -> None:
    before = os.getcwd()
    try:
        assert run(xonsh_session, Command(("cd", str(tmp_path)))) == (0,)
        assert os.getcwd() == str(tmp_path)
    finally:
        os.chdir(before)


def test_dirstack_is_mutable_list(xonsh_session: XonshBackend) -> None:
    assert isinstance(xonsh_session.dirstack, list)


def test_command_names(xonsh_session: XonshBackend) -> None:
    names = xonsh_session.command_names()
    assert names["cd"] == "alias"
    assert names["sh"] == "executable"


def test_no_alias_name_starts_with_an_at(xonsh_session: XonshBackend) -> None:
    """Xonsh's decorator aliases are removed from the alias table."""
    assert not [name for name in XSH.aliases if str(name).startswith("@")]
    names = xonsh_session.command_names()
    # not the executables: WSL's Windows `$PATH` holds `@AppHelpToast.png` and the like
    assert not [n for n, kind in names.items() if kind == "alias" and n.startswith("@")]


def test_there_is_no_history_alias(xonsh_session: XonshBackend) -> None:
    """xonsh's `history` alias is removed."""
    assert "history" not in XSH.aliases
    assert "history" not in xonsh_session.command_names()
    assert run(xonsh_session, Command(("history",))) == (127,)


def test_a_removed_decorator_alias_is_a_command_not_found(
    xonsh_session: XonshBackend,
) -> None:
    assert run(xonsh_session, Command(("@thread", "echo", "hi"))) == (127,)


# --- Ops.run over real processes (captures, stdin values, `|&`) ---------------------


@pytest.fixture
def session(xonsh_session: XonshBackend) -> Iterator[Session]:
    session = Session(xonsh_session, {})
    yield session
    session.close()


def leftovers(session: Session) -> list[Path]:
    directory = session.temp._path
    return [] if directory is None else list(directory.iterdir())


def test_capture_out_of_a_real_command(session: Session) -> None:
    o = session.ops
    result = o.run([o.cmd(["printf", "a\nb"])], capture="out")
    assert (result.out, getattr(result, "err", None), result.returncode) == (
        "a\nb",
        None,
        0,
    )
    assert leftovers(session) == []


def test_capture_out_comes_from_the_last_command(session: Session) -> None:
    o = session.ops
    cmds = [o.cmd(["printf", "b\na\n"]), o.cmd(["sort"])]
    result = o.run(cmds, joins=("|",), capture="out")
    assert result.out == "a\nb\n"


def test_capture_err_of_a_three_command_pipeline(session: Session) -> None:
    o = session.ops
    cmds = [
        o.cmd(["sh", "-c", "echo e1 >&2; echo data"]),
        o.cmd(["sh", "-c", "cat; echo e2 >&2"]),  # waits for the end of its input
        o.cmd(["cat"]),
    ]
    result = o.run(cmds, joins=("|", "|"), capture="err")
    assert (getattr(result, "out", None), result.err) == (None, "e1\ne2\n")
    assert leftovers(session) == []


def test_capture_both(session: Session) -> None:
    o = session.ops
    result = o.run([o.cmd(["sh", "-c", "echo o; echo e >&2"])], capture="both")
    assert (result.out, result.err) == ("o\n", "e\n")


def test_a_stdin_value_through_wc(session: Session) -> None:
    o = session.ops
    result = o.run([o.cmd(["wc", "-l"])], stdin="a\nb\nc", capture="out")
    assert result.out is not None
    assert result.out.strip() == "3"  # the newline rule: the last line counts
    out = o.run([o.cmd(["wc", "-c"])], stdin=b"\xff\xfe", capture="out").out
    assert out is not None and out.strip() == "2"  # macOS pads
    out = o.run([o.cmd(["wc", "-l"])], stdin=["x", "y"], capture="out").out
    assert out is not None and out.strip() == "2"
    assert leftovers(session) == []


def test_pipe_and_merges_the_stderr_of_the_left_command(session: Session) -> None:
    o = session.ops
    cmds = [o.cmd(["sh", "-c", "echo e >&2"]), o.cmd(["tr", "a-z", "A-Z"])]
    result = o.run(cmds, joins=("|&",), capture="out")
    assert result.out == "E\n"
    assert result.cmd == "sh -c 'echo e >&2' |& tr a-z A-Z"


def test_pipe_and_after_a_stderr_redirection_of_its_own(
    session: Session, tmp_path: Path
) -> None:
    o = session.ops
    errors = tmp_path / "f"
    first = o.cmd(["sh", "-c", "echo e >&2"], redirects=[o.redir(2, ">", str(errors))])
    result = o.run([first, o.cmd(["cat"])], joins=("|&",), capture="out")
    assert (result.returncode, result.out, errors.read_text()) == (0, "", "e\n")


def test_a_here_string_reaches_stdin_of_a_real_command(session: Session) -> None:
    o = session.ops
    command = o.cmd(["cat"], redirects=[o.redir(0, "<<<", "a b")])
    assert o.run([command], capture="out").out == "a b\n"
    assert leftovers(session) == []


def test_a_redirect_error_leaves_no_temp_file(session: Session) -> None:
    o = session.ops
    command = replace(o.cmd(["true"]), redirects=(Redirect(2, "w", "/nonexistent/x"),))
    with pytest.raises(RedirectError, match="/nonexistent/x"):
        o.run([command], capture="both", stdin="in")
    assert leftovers(session) == []


def test_bang_and_a_failing_pipeline(session: Session) -> None:
    o = session.ops
    assert o.run([o.cmd(["false"])], bang=True).returncode == 0
    assert o.last().returncode == 0
    assert o.run([o.cmd(["true"])], bang=True).returncode == 1


def test_env_doc_of_a_documented_variable(xonsh_session: XonshBackend) -> None:
    doc = xonsh_session.env_doc("XONSH_SHOW_TRACEBACK")
    assert doc is not None
    assert doc.startswith("Controls if a traceback is shown")
    assert xonsh_session.env_doc("XOXO_UNDOCUMENTED_VARIABLE") is None


def test_command_names_wait_for_the_cache_to_be_rebuilt(
    xonsh_session: XonshBackend, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """xonsh records the new `$PATH` before it builds the new index: a second caller
    meanwhile must wait for it, not get the old, empty one."""
    program = tmp_path / "xoxo-new-command"
    program.write_text("#!/bin/sh\n")
    program.chmod(0o755)
    cache = XSH.commands_cache
    inside, release = threading.Event(), threading.Event()
    real = cache._iter_binaries

    def slow_binaries(paths: object) -> Iterator[tuple[str, str]]:
        inside.set()
        release.wait(5)
        yield from real(paths)

    monkeypatch.setattr(cache, "_iter_binaries", slow_binaries)
    monkeypatch.setitem(XSH.env, "PATH", [str(tmp_path)])
    answers: dict[str, object] = {}

    def ask(who: str) -> None:
        answers[who] = xonsh_session.command_names()

    first = threading.Thread(target=ask, args=("first",))
    first.start()
    assert inside.wait(5)
    second = threading.Thread(target=ask, args=("second",))
    second.start()
    second.join(0.3)
    release.set()
    first.join(5)
    second.join(5)
    assert "xoxo-new-command" in answers["first"]  # type: ignore[operator]
    assert "xoxo-new-command" in answers["second"]  # type: ignore[operator]


# --- capture forms with real processes (T6.9) --------------------------------------

INTERLEAVED = sh("echo a; echo b >&2; echo c")


def test_capture_both_keeps_the_order_of_the_writes(session: Session) -> None:
    """`$(L |-e)`: one file, so the interleaving is exact."""
    o = session.ops
    assert o.capture(lambda: o.run([INTERLEAVED]), streams="both") == "a\nb\nc"


def test_capture_err_alone_leaves_stdout_to_the_destination(
    session: Session, capfd: pytest.CaptureFixture[str]
) -> None:
    """`$(L |-eO)`: stderr is the value; stdout reaches the destination."""
    o = session.ops
    assert o.capture(lambda: o.run([INTERLEAVED]), streams="err") == "b"
    assert capfd.readouterr().out == "a\nc\n"


def test_a_result_with_both_streams_keeps_them_apart(session: Session) -> None:
    o = session.ops
    value = o.result(lambda: o.run([INTERLEAVED]), capture="both")
    assert (value.out, value.err, value.returncode) == ("a\nc\n", "b\n", 0)  # type: ignore[attr-defined]
    assert leftovers(session) == []


def test_a_failed_result_with_a_stream_does_not_raise(session: Session) -> None:
    o = session.ops
    value = o.result(lambda: o.run([sh("echo bad >&2; exit 4")]), capture="err")
    assert (value.returncode, value.err) == (4, "bad\n")  # type: ignore[attr-defined]
    assert o.last().returncode == 4


def test_a_result_without_flags_lets_the_streams_through(
    session: Session, capfd: pytest.CaptureFixture[str]
) -> None:
    o = session.ops
    value = o.result(lambda: o.run([INTERLEAVED]))
    assert value.returncode == 0  # type: ignore[attr-defined]
    seen = capfd.readouterr()
    assert (seen.out, seen.err) == ("a\nc\n", "b\n")


def open_descriptors() -> int:
    gc.collect()  # what other tests left to be closed
    return len(os.listdir("/dev/fd"))


def test_many_captures_leave_no_descriptor_open(session: Session) -> None:
    o = session.ops
    bad = replace(o.cmd(["true"]), redirects=(Redirect(2, "w", "/nonexistent/x"),))

    def captures() -> None:
        o.capture(lambda: o.run([INTERLEAVED]), streams="both")
        o.result(lambda: o.run([INTERLEAVED]), capture="both")
        o.run([INTERLEAVED, o.cmd(["cat"])], joins=("|",), capture="both")
        with pytest.raises(CommandError):
            o.capture(lambda: o.run([sh("exit 1")]))
        with pytest.raises(RedirectError):
            o.result(lambda: o.run([bad]), capture="both")

    captures()  # what is opened once
    before = open_descriptors()
    for _ in range(20):
        captures()
    assert open_descriptors() == before


def test_many_jobs_leave_no_descriptor_open(session: Session) -> None:
    """Read in each way, discarded, or failed to start: a copy of a write end would
    also keep a ``wait`` from returning."""
    o = session.ops
    bad = replace(o.cmd(["true"]), redirects=(Redirect(2, "w", "/nonexistent/x"),))

    def jobs() -> None:
        o.start([INTERLEAVED], capture="both").wait()
        o.start([INTERLEAVED, o.cmd(["cat"])], joins=("|",), capture="both").wait()
        list(o.start([INTERLEAVED], capture="both").lines())
        chunks = o.start([sh("yes")], capture="out").chunks()
        next(chunks)
        chunks.close()
        with pytest.raises(RedirectError):
            o.start([bad], capture="both")
        discarded = o.start([o.cmd(["true"])], capture="both")
        while not discarded.done:
            time.sleep(0.01)

    def settled() -> int:
        # the next job's start closes the pipes of a discarded one that has ended
        o.start([o.cmd(["true"])], capture="both").wait()
        return open_descriptors()

    jobs()  # what is opened once
    before = settled()
    for _ in range(10):
        jobs()
    assert settled() == before


# --- background jobs with real processes (T6.10) ------------------------------------


def test_a_real_background_job_is_waited_for(session: Session) -> None:
    o = session.ops
    job = o.start([o.cmd(["sleep", "0.1"])])
    assert not job.done  # `sleep` has not finished yet
    result = job.wait()
    assert result.returncode == 0
    assert job.done
    assert o.last() is result


def test_a_real_job_captures_its_stdout_until_wait(session: Session) -> None:
    o = session.ops
    job = o.start([sh("sleep 0.1; echo late")], capture="out")
    assert job.wait().out == "late\n"
    assert leftovers(session) == []  # a pipe, not a file


def test_a_real_job_reports_its_status(session: Session) -> None:
    o = session.ops
    assert o.start([sh("exit 5")]).wait().returncode == 5


def test_source_xonsh_is_xonshs_source(
    xonsh_session: XonshBackend, tmp_path: Path
) -> None:
    """`source-xonsh` runs a xonsh file."""
    script = tmp_path / "f.xsh"
    script.write_text("$XOXO_SOURCED = 'yes'\n")
    assert run(xonsh_session, Command(("source-xonsh", str(script)))) == (0,)
    assert XSH.env["XOXO_SOURCED"] == "yes"


def test_a_failed_xonsh_alias_prints_one_line(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    """T29.5: xonsh's `Exception in {'cls': 'ProcProxy', …}` repr and its traceback
    line give way to `xoxo: NAME: Type: message`."""
    assert run(xonsh_session, Command(("source-xonsh", "/nonexistent"))) == (1,)
    assert capfd.readouterr().err == (
        "xoxo: source-xonsh: RuntimeError: "
        "must source at least one file, '/nonexistent' does not exist.\n"
    )


def test_xonsh_debug_brings_back_xonshs_report(
    xonsh_session: XonshBackend,
    capfd: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(XSH.env, "XONSH_DEBUG", 1)
    run(xonsh_session, Command(("source-xonsh", "/nonexistent")))
    err = capfd.readouterr().err
    assert "Exception in {" in err
    assert "must source at least one file" in err


@pytest.fixture
def undefine(xonsh_session: XonshBackend) -> Iterator[None]:
    """Undoes the test's `define_*`: the session is shared, and `help`'s test checks
    that every name it defines has a section."""
    own = xonsh_session._own
    names = own.names
    try:
        yield
    finally:
        for name in own.names - names:
            XSH.aliases.pop(name, None)
        own.names = names


@pytest.mark.usefixtures("undefine")
def test_define_source_makes_name_call_the_runner(
    xonsh_session: XonshBackend,
) -> None:
    """`NAME ARGS` is xoxo's: the runner gets ARGS, its status is
    the command's, and `command NAME` runs it."""
    seen: list[list[str]] = []

    def runner(args: Sequence[str]) -> int:
        seen.append(list(args))
        return 7

    xonsh_session.define_source("source-test", runner)
    assert run(xonsh_session, Command(("source-test", "f.xo", "a"))) == (7,)
    assert run(xonsh_session, Command(("command", "source-test", "g"))) == (7,)
    assert seen == [["f.xo", "a"], ["g"]]


@pytest.mark.usefixtures("undefine")
def test_define_builtin_answers_and_is_a_builtin_for_command(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    seen: list[list[str]] = []

    def answer(args: Sequence[str]) -> tuple[str | None, str | None, int]:
        seen.append(list(args))
        return "out\n", "err\n", 3

    xonsh_session.define_builtin("xoxo-test-builtin", answer)
    assert run(xonsh_session, Command(("command", "xoxo-test-builtin", "a"))) == (3,)
    # Alone, `Ops` runs it as this function, without xonsh's pipeline.
    builtin = xonsh_session.alias("xoxo-test-builtin")
    assert isinstance(builtin, FunctionAlias)
    assert builtin.call(["b"], False) == 3
    assert seen == [["a"], ["b"]]
    captured = capfd.readouterr()
    assert (captured.out, captured.err) == ("out\nout\n", "err\nerr\n")
    XSH.aliases["xoxo-test-builtin"] = ["echo", "x"]  # the user's entry replaces it
    assert isinstance(xonsh_session.alias("xoxo-test-builtin"), TextAlias)


# --- background jobs (T7.5) -----------------------------------------------------------


def test_a_background_start_prints_nothing_of_xonshs_even_when_interactive(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    XSH.env["XONSH_INTERACTIVE"] = True
    try:
        proc = xonsh_session.start([Command(("sleep", "0.1"))], background=True)
        assert proc.wait() == (0,)
    finally:
        XSH.env["XONSH_INTERACTIVE"] = False
    assert capfd.readouterr().out == ""


def test_the_job_number_is_xonshs_and_jobs_still_prints_the_table(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    from xonsh.procs import jobs as xonsh_jobs

    proc = xonsh_session.start([Command(("sleep", "5"))], background=True)
    try:
        assert proc.job_number is not None
        assert xonsh_jobs.get_jobs()[proc.job_number]["pids"] == list(proc.pids)
        assert xonsh_session.job_mark(proc.job_number) == "+"
        assert not proc.done
        capfd.readouterr()
        xonsh_jobs.jobs([], stdout=__import__("sys").stdout)
        assert f"'num': {proc.job_number}" in capfd.readouterr().out  # not silenced
    finally:
        os.kill(proc.pids[-1], 15)
        proc.wait()
    assert run(xonsh_session, Command(("true",))) == (0,)
    assert (
        xonsh_session.start([Command(("true",))], background=False).job_number is None
    )


# --- `cd -` prints the directory (T8.0c) --------------------------------


def test_cd_prints_nothing_but_cd_dash_prints_the_directory_it_went_to(
    xonsh_session: XonshBackend,
    capfd: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    start = tmp_path / "start"
    other = tmp_path / "other"
    start.mkdir()
    other.mkdir()
    monkeypatch.chdir(start)
    xonsh_session.chdir(str(start))
    capfd.readouterr()
    assert run(xonsh_session, Command(("cd", str(other)))) == (0,)
    assert capfd.readouterr().out == ""
    assert run(xonsh_session, Command(("cd", "-"))) == (0,)
    assert capfd.readouterr().out == f"{start}\n"
    assert os.getcwd() == str(start)


def test_sync_pwd_follows_the_real_directory(
    xonsh_session: XonshBackend,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T21.10: a bare `os.chdir` is followed; a `$PWD` through a symlink stays; a
    removed cwd leaves `$PWD` as it is."""
    real = tmp_path / "real"
    (real / "sub").mkdir(parents=True)
    (tmp_path / "link").symlink_to(real)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setitem(XSH.env, "PWD", str(tmp_path / "link"))
    os.chdir(tmp_path / "link")
    xonsh_session.sync_pwd()
    assert XSH.env["PWD"] == str(tmp_path / "link")  # same directory: kept
    os.chdir(real / "sub")
    xonsh_session.sync_pwd()
    assert XSH.env["PWD"] == str(real / "sub")
    gone = tmp_path / "gone"
    gone.mkdir()
    os.chdir(gone)
    xonsh_session.sync_pwd()
    gone.rmdir()
    xonsh_session.sync_pwd()
    assert XSH.env["PWD"] == str(gone)
    assert run(xonsh_session, Command(("cd", str(tmp_path)))) == (0,)


def test_the_cd_wrapper_passes_a_failure_through_unchanged() -> None:
    """xonsh's message and status stay (its "no previous directory" case)."""
    from xoxo.runtime.xonsh_builtins import wrap_cd

    failure = ("", "cd: no previous directory stored\n", 1)
    cd = wrap_cd(lambda args, stdin=None: failure)
    assert cd(["-"]) == failure


@pytest.mark.parametrize("oldpwd", [None, "", "."])
def test_cd_dash_before_any_cd_is_an_error_like_bashs(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str], oldpwd: str | None
) -> None:
    """`$OLDPWD` unset, empty or `.` (xonsh's start value): `cd: OLDPWD not set`, 1."""
    saved = XSH.env.pop("OLDPWD", None)
    if oldpwd is not None:
        XSH.env["OLDPWD"] = oldpwd
    before = os.getcwd()
    capfd.readouterr()
    try:
        assert run(xonsh_session, Command(("cd", "-"))) == (1,)
    finally:
        XSH.env.pop("OLDPWD", None)
        if saved is not None:
            XSH.env["OLDPWD"] = saved
    captured = capfd.readouterr()
    assert (captured.out, captured.err) == ("", "cd: OLDPWD not set\n")
    assert os.getcwd() == before


# --- `jobs`, `fg`, `bg` in bash's words (T8.0b) ---------------------------


def test_jobs_prints_bashs_lines_in_increasing_number(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    first = xonsh_session.start([Command(("sleep", "5"))], background=True)
    second = xonsh_session.start(
        [Command(("sleep", "4")), Command(("cat",))], background=True
    )
    try:
        capfd.readouterr()
        assert run(xonsh_session, Command(("jobs",))) == (0,)
        one, two = first.job_number, second.job_number
        assert capfd.readouterr().out == (
            f"[{one}]-  Running                 sleep 5 &\n"
            f"[{two}]+  Running                 sleep 4 | cat &\n"
        )
    finally:
        for proc in (first, second):
            for pid in proc.pids:
                os.kill(pid, 9)
            proc.wait()


def test_jobs_shows_a_stopped_job_without_the_ampersand(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    from xonsh.procs import jobs as xonsh_jobs

    proc = xonsh_session.start([sh("sleep 5")], background=True)
    assert proc.job_number is not None
    job = xonsh_jobs.get_jobs()[proc.job_number]
    job["status"] = "stopped"
    try:
        capfd.readouterr()
        run(xonsh_session, Command(("jobs",)))
        assert capfd.readouterr().out == (
            f"[{proc.job_number}]+  Stopped                 sh -c 'sleep 5'\n"
        )
    finally:
        os.kill(proc.pids[-1], 9)
        proc.wait()


# (background source, its line in `jobs`)
JOB_LINES = [
    (
        'sleep 0.2 > "a b" 2>&1 < /dev/null &',
        "sleep 0.2 > 'a b' 2>&1 < /dev/null &",
    ),
    ('true "<" | sleep 0.2 &', "true '<' | sleep 0.2 &"),
    ("sleep 0.2 | cat > f &", "sleep 0.2 | cat > f &"),
    ("( sleep 0.2 ) > f &", "( … ) > f &"),
    ("j = !(sleep 0.2 |-o)", "sleep 0.2 &"),
]


@pytest.mark.parametrize(("source", "line"), JOB_LINES)
def test_jobs_lists_the_redirections_as_typed(
    session: Session,
    capfd: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    source: str,
    line: str,
) -> None:
    from xonsh.procs import jobs as xonsh_jobs

    monkeypatch.chdir(tmp_path)
    code = compile_xoxo(SourceFile("<job>", source), interactive=False)
    namespace: dict[str, Any] = {"__xoxo__": session.ops}
    exec(code, namespace)
    try:
        capfd.readouterr()
        run(session.backend, Command(("jobs",)))
        assert f"  Running                 {line}\n" in capfd.readouterr().out
    finally:
        for job in list(xonsh_jobs.get_jobs().values()):
            job["pipeline"].end()  # waits: a `| cat &` stays listed until then
        if "j" in namespace:
            namespace["j"].wait()


def test_jobs_with_no_job_prints_nothing(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    capfd.readouterr()
    assert run(xonsh_session, Command(("jobs",))) == (0,)
    assert capfd.readouterr().out == ""


def test_jobs_output_goes_through_a_pipe(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    proc = xonsh_session.start([Command(("sleep", "5"))], background=True)
    try:
        capfd.readouterr()
        run(xonsh_session, Command(("jobs",)), Command(("wc", "-l")))
        assert capfd.readouterr().out.strip() == "1"
    finally:
        os.kill(proc.pids[-1], 9)
        proc.wait()


def test_jobs_does_not_count_its_own_foreground_pipeline(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    """xonsh adds `jobs | wc -l` to its table after it started it, so `jobs` may or may
    not find the pipeline there (CI, Python 3.13: 2 lines instead of 1). Here it is
    always there, running in the foreground, as in the unlucky order."""
    from xonsh.procs import jobs as xonsh_jobs

    class Running:
        def poll(self) -> None:
            return None

    proc = xonsh_session.start([Command(("sleep", "5"))], background=True)
    table, tasks = xonsh_jobs.get_jobs(), xonsh_jobs.get_tasks()
    own = 900
    table[own] = {
        "cmds": [["jobs"], "|", ["wc", "-l"]],
        "pids": [],
        "status": "running",
        "obj": Running(),
        "bg": False,
        "pipeline": None,
    }
    tasks.appendleft(own)
    try:
        capfd.readouterr()
        run(xonsh_session, Command(("jobs",)))
        assert capfd.readouterr().out == (
            f"[{proc.job_number}]+  Running                 sleep 5 &\n"
        )
    finally:
        tasks.remove(own)
        del table[own]
        os.kill(proc.pids[-1], 9)
        proc.wait()


def test_fg_prints_the_command_and_gives_the_status_of_the_job(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    proc = xonsh_session.start([sh("sleep 0.2; exit 3")], background=True)
    capfd.readouterr()
    assert run(xonsh_session, Command(("fg", f"%{proc.job_number}"))) == (3,)
    captured = capfd.readouterr()
    assert (captured.out, captured.err) == ("sh -c 'sleep 0.2; exit 3'\n", "")


def test_fg_without_argument_takes_the_current_job(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    first = xonsh_session.start([Command(("sleep", "5"))], background=True)
    xonsh_session.start([sh("sleep 0.2; exit 2")], background=True)
    try:
        capfd.readouterr()
        assert run(xonsh_session, Command(("fg",))) == (2,)
        assert capfd.readouterr().out == "sh -c 'sleep 0.2; exit 2'\n"
    finally:
        os.kill(first.pids[-1], 9)
        first.wait()


def test_fg_and_bg_errors_are_bashs_with_status_1(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    capfd.readouterr()
    for name in ("fg", "bg"):
        assert run(xonsh_session, Command((name,))) == (1,)
        assert capfd.readouterr().err == f"{name}: no current job\n"
        assert run(xonsh_session, Command((name, "%9"))) == (1,)
        assert capfd.readouterr().err == f"{name}: %9: no such job\n"


def test_bg_prints_the_job_and_returns_0(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    from xonsh.procs import jobs as xonsh_jobs

    proc = xonsh_session.start([Command(("sleep", "0.2"))], background=True)
    number = proc.job_number
    assert number is not None
    capfd.readouterr()
    assert run(xonsh_session, Command(("bg", f"%{number}"))) == (0,)
    assert capfd.readouterr().err == f"bg: job {number} already in background\n"
    xonsh_jobs.get_jobs()[number]["status"] = "stopped"
    assert run(xonsh_session, Command(("bg", f"%{number}"))) == (0,)
    assert capfd.readouterr().out == f"[{number}]+ sleep 0.2 &\n"
    proc.wait()


def test_bg_continues_a_job_that_a_signal_stopped(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    before = xonsh_session.stopped_jobs()
    proc = xonsh_session.start([Command(("sleep", "5"))], background=True)
    number = proc.job_number
    try:
        os.kill(proc.pids[-1], signal.SIGSTOP)
        os.waitid(os.P_PID, proc.pids[-1], os.WSTOPPED | os.WNOWAIT)  # it arrived
        assert xonsh_session.stopped_jobs() == before + 1
        capfd.readouterr()
        run(xonsh_session, Command(("jobs",)))
        assert capfd.readouterr().out == (
            f"[{number}]+  Stopped                 sleep 5\n"
        )
        assert run(xonsh_session, Command(("bg",))) == (0,)
        assert capfd.readouterr().out == f"[{number}]+ sleep 5 &\n"
        os.waitid(os.P_PID, proc.pids[-1], os.WCONTINUED | os.WNOWAIT)
        run(xonsh_session, Command(("jobs",)))
        assert capfd.readouterr().out == (
            f"[{number}]+  Running                 sleep 5 &\n"
        )
    finally:
        os.kill(proc.pids[-1], 9)
        proc.wait()


def test_stopped_jobs_counts_suspended_ones(xonsh_session: XonshBackend) -> None:
    from xonsh.procs import jobs as xonsh_jobs

    before = xonsh_session.stopped_jobs()
    jobs = xonsh_jobs.get_jobs()
    jobs[998] = {"status": "suspended", "pipeline": None}
    jobs[999] = {"status": "stopped", "pipeline": None}
    jobs[997] = {"status": "running", "pipeline": None}
    try:
        assert xonsh_session.stopped_jobs() == before + 2
    finally:
        for number in (997, 998, 999):
            del jobs[number]


# --- command not found ---------------------------------------------------


def test_not_found_writes_nothing_and_reports_the_index(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    """The backend decides, `Ops` says it (see test_ops.py)."""
    proc = xonsh_session.start((Command(("nosuch-xoxo",)),), background=False)
    assert (proc.wait(), proc.not_found) == ((127,), 0)
    captured = capfd.readouterr()
    assert (captured.out, captured.err) == ("", "")


def test_not_found_in_a_pipeline_starts_nothing(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    marker = tmp_path / "ran"
    left = Command(("touch", str(marker)))
    for commands, index in (
        ((left, Command(("nosuch-xoxo",))), 1),
        ((Command(("nosuch-xoxo",)), Command(("cat",))), 0),
    ):
        proc = xonsh_session.start(commands, background=False)
        assert (proc.wait(), proc.not_found) == ((127, 127), index)
    assert not marker.exists()
    assert capfd.readouterr().err == ""


def test_a_started_pipeline_has_no_not_found(xonsh_session: XonshBackend) -> None:
    proc = xonsh_session.start((Command(("true",)),), background=False)
    proc.wait()
    assert proc.not_found is None


# --- command ------------------------------------------------------------------


@pytest.fixture
def an_alias(xonsh_session: XonshBackend) -> Iterator[str]:
    """`ls` as an alias that shadows the executable; the xonsh default comes back."""
    assert xonsh_session is not None
    original = XSH.aliases["ls"]
    XSH.aliases["ls"] = ["echo", "ALIAS"]
    try:
        yield "ls"
    finally:
        XSH.aliases["ls"] = original


def captured(capfd: pytest.CaptureFixture[str]) -> tuple[str, str]:
    out = capfd.readouterr()
    return out.out, out.err


def test_command_skips_an_alias(
    xonsh_session: XonshBackend, an_alias: str, capfd: pytest.CaptureFixture[str]
) -> None:
    # xoxo expands text aliases before the backend (`Ops`); one left names a program
    cmds, _ = resolve([Command(("ls", "/dev/null"))], [], xonsh_session.alias)
    assert run(xonsh_session, *cmds) == (0,)
    assert captured(capfd) == ("ALIAS /dev/null\n", "")
    assert run(xonsh_session, Command((Unaliased("ls"), "/dev/null"))) == (0,)
    assert captured(capfd) == ("/dev/null\n", "")
    assert run(xonsh_session, Command(("command", "ls", "/dev/null"))) == (0,)
    assert captured(capfd) == ("/dev/null\n", "")
    assert run(xonsh_session, Command(("command", "--", "ls", "/dev/null"))) == (0,)
    assert captured(capfd) == ("/dev/null\n", "")


def test_command_runs_a_builtin_by_its_name(
    xonsh_session: XonshBackend, tmp_path: Path
) -> None:
    before = os.getcwd()
    try:
        assert run(xonsh_session, Command(("command", "cd", str(tmp_path)))) == (0,)
        assert os.getcwd() == str(tmp_path.resolve())
    finally:
        os.chdir(before)


def test_command_works_in_a_pipeline(
    xonsh_session: XonshBackend, an_alias: str, capfd: pytest.CaptureFixture[str]
) -> None:
    commands = (Command(("command", "ls", "/dev/null")), Command(("cat",)))
    assert run(xonsh_session, *commands) == (0, 0)
    assert captured(capfd) == ("/dev/null\n", "")


def test_command_of_an_alias_with_no_file_is_not_found(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    """An alias is skipped even when nothing else has its name; the line names NAME."""
    XSH.aliases["xoxo-only-alias"] = ["echo", "ran"]
    try:
        proc = xonsh_session.start(
            (Command(("command", "xoxo-only-alias")),), background=False
        )
        assert (proc.wait(), proc.not_found, proc.not_found_name) == (
            (127,),
            0,
            "xoxo-only-alias",
        )
        assert captured(capfd) == ("", "")
    finally:
        del XSH.aliases["xoxo-only-alias"]


def test_a_plain_not_found_has_no_other_name(xonsh_session: XonshBackend) -> None:
    proc = xonsh_session.start((Command(("nosuch-xoxo",)),), background=False)
    assert (proc.not_found, proc.not_found_name) == (0, None)


COMMAND_V = [
    # (arguments, stdout, stderr, status): bash's words
    (("-v", "cd"), "cd\n", "", 0),
    (("-v", "sh"), "{sh}\n", "", 0),
    (("-v", "xoxo-no-such"), "", "", 1),
    (("-v", "cd", "xoxo-no-such"), "cd\n", "", 0),
    (("-v",), "", "", 0),
    ((), "", "", 0),
    (("-V", "cd"), "cd is a shell builtin\n", "", 0),
    (("-V", "sh"), "sh is {sh}\n", "", 0),
    (("-V", "xoxo-no-such"), "", "command: xoxo-no-such: not found\n", 1),
    (("-p", "ls"), "", "command: -p: option not supported\n", 2),
]


@pytest.mark.parametrize(("args", "out", "err", "status"), COMMAND_V)
def test_command_v_and_capital_v(
    xonsh_session: XonshBackend,
    capfd: pytest.CaptureFixture[str],
    args: tuple[str, ...],
    out: str,
    err: str,
    status: int,
) -> None:
    path = next(
        str(Path(d) / "sh")
        for d in os.environ["PATH"].split(":")
        if (Path(d) / "sh").exists()
    )
    assert run(xonsh_session, Command(("command", *args))) == (status,)
    assert captured(capfd) == (out.format(sh=path), err)


def test_command_v_says_what_an_alias_is(
    xonsh_session: XonshBackend, an_alias: str, capfd: pytest.CaptureFixture[str]
) -> None:
    run(xonsh_session, Command(("command", "-v", "ls")))
    run(xonsh_session, Command(("command", "-V", "ls")))
    assert captured(capfd) == (
        "alias ls='echo ALIAS'\nls is aliased to `echo ALIAS'\n",
        "",
    )


def test_what_exists_runs_as_before(
    xonsh_session: XonshBackend,
    capfd: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    script = tmp_path / "xoxo-added-command"
    script.write_text("#!/bin/sh\nexit 7\n")
    script.chmod(0o755)
    assert run(xonsh_session, Command(("cd", "."))) == (0,)  # an alias
    assert run(xonsh_session, Command((shutil.which("true") or "true",))) == (
        0,
    )  # an absolute path
    monkeypatch.chdir(tmp_path)
    assert run(xonsh_session, Command(("./xoxo-added-command",))) == (7,)  # ./x
    # a directory added to $PATH during the session
    monkeypatch.setitem(os.environ, "PATH", f"{tmp_path}:{os.environ['PATH']}")
    path = XSH.env["PATH"]
    XSH.env["PATH"] = [str(tmp_path), *path]
    try:
        assert run(xonsh_session, Command(("xoxo-added-command",))) == (7,)
    finally:
        XSH.env["PATH"] = path
    assert capfd.readouterr().err == ""


def test_a_path_that_exists_but_cannot_run_is_xonshs_message_without_the_hint(
    xonsh_session: XonshBackend,
    capfd: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "plain").write_text("")
    (tmp_path / "adir").mkdir()
    for name in ("./adir",):
        assert run(xonsh_session, Command((name,))) == (127,)
        err = capfd.readouterr().err
        assert "permission denied" in err and "For full traceback" not in err
    with pytest.raises(RedirectError, match="permission denied"):  # as today
        run(xonsh_session, Command(("./plain",)))
    # a bare name never means a file of the current directory (no `$PATH` entry)
    assert run(xonsh_session, Command(("plain",))) == (127,)
    assert capfd.readouterr().err == ""


# T12.0a: xonsh reaps a pipeline's last process twice; our branch of it (decision 212)
# holds the Popen's lock so a concurrent poll() cannot see ECHILD.
def test_untraced_waitpid_excludes_a_concurrent_poll(
    xonsh_session: XonshBackend, monkeypatch: pytest.MonkeyPatch
) -> None:
    import subprocess

    from xonsh.procs import jobs

    proc = subprocess.Popen(["sh", "-c", "exit 5"])
    os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOWAIT)
    real_waitpid = os.waitpid
    reaped = threading.Event()
    release = threading.Event()

    def slow_waitpid(pid: int, options: int) -> tuple[int, int]:
        result = real_waitpid(pid, options)
        reaped.set()
        release.wait(10)
        return result

    monkeypatch.setattr(os, "waitpid", slow_waitpid)
    thread = threading.Thread(target=jobs.proc_untraced_waitpid, args=(proc, True))
    thread.start()
    try:
        assert reaped.wait(10)
        assert proc.poll() is None
    finally:
        release.set()
        thread.join(10)
    assert proc.returncode == 5


REMOVED = ("completer", "source-cmd", "timeit", "xonfig", "xreset", "xxonsh")


@pytest.mark.parametrize("name", REMOVED)
def test_the_removed_xonsh_aliases_are_not_commands(
    xonsh_session: XonshBackend, name: str
) -> None:
    assert name not in XSH.aliases
    assert name not in xonsh_session.command_names()
    assert run(xonsh_session, Command((name,))) == (127,)


def test_the_removed_python_names_are_gone_but_xonsh_still_has_them(
    xonsh_session: XonshBackend, tmp_path: Path
) -> None:
    """PROBATIONAL removal of `execx`, `evalx`, `compilex` from `builtins`. xonsh's
    `source-xonsh` reaches `execx` through `XSH.builtins`, which is unaffected."""
    import builtins

    for name in ("execx", "evalx", "compilex"):
        assert not hasattr(builtins, name)
        assert name not in xonsh_session.runtime_builtins()
        assert callable(getattr(XSH.builtins, name))
    script = tmp_path / "s.xsh"
    script.write_text("x = 1\n")
    assert run(xonsh_session, Command(("source-xonsh", str(script)))) == (0,)


# --- aliases (T21.3) -----------------------------------------------------------


@pytest.fixture
def alias_table(xonsh_session: XonshBackend) -> Iterator[Any]:
    """The table of the process's one xonsh session, with a compile hook that makes
    a command alias of the text's words; the names a test adds are removed after."""

    def compile_text(name: str, text: str) -> Any:
        return word_alias(name, text.split(), text)

    xonsh_session.set_alias_hooks(compile_text, lambda exc, file: None)
    before = set(XSH.aliases)
    yield XSH.aliases
    for name in set(XSH.aliases) - before:
        del XSH.aliases[name]
    xonsh_session._aliases._compile = None  # the state of a session with no hooks


def test_a_string_alias_is_compiled_by_the_hook(alias_table: Any) -> None:
    alias_table["xoxo-t-ll"] = "echo -n x"
    view = alias_table.view("xoxo-t-ll")
    assert view is not None
    assert (view.kind, str(view)) == ("command", "echo -n x")
    assert alias_table["xoxo-t-ll"] is view


def test_the_dict_form_keeps_its_doc(alias_table: Any) -> None:
    alias_table["xoxo-t-d"] = {"alias": "echo x", "doc": "says x"}
    assert alias_table.view("xoxo-t-d") is not None
    assert alias_table.get_doc("xoxo-t-d") == "says x"


def test_a_string_alias_without_hooks_is_refused(xonsh_session: XonshBackend) -> None:
    xonsh_session._aliases._compile = None
    with pytest.raises(TypeError):
        XSH.aliases["xoxo-t-nohook"] = "echo x"
    assert "xoxo-t-nohook" not in XSH.aliases


def test_a_list_alias_is_seen_as_a_command_alias_with_literal_words(
    alias_table: Any,
) -> None:
    alias_table["xoxo-t-list"] = ["echo", "$HOME", "a b"]
    view = alias_table.view("xoxo-t-list")
    assert view is not None
    assert view.kind == "command"
    cmds, joins = view.build(["x"])
    assert [c.argv for c in cmds] == [("echo", "$HOME", "a b", "x")]
    assert joins == ()


def test_builtins_and_functions_are_no_text_alias(alias_table: Any) -> None:
    assert alias_table.view("fg") is None
    assert alias_table.view("xoxo-t-nothing") is None


def test_the_main_thread_builtins_are_function_aliases_while_the_table_holds_them(
    alias_table: Any,
) -> None:
    """Decision 145: each name is still xonsh's builtin (a rename in a new xonsh
    would silently send it back to the pipeline); the user's entry replaces it."""
    for name in MAIN_THREAD_BUILTINS:
        assert isinstance(alias_table.view(name), FunctionAlias), name
    system_cd = alias_table._system["cd"]
    alias_table["cd"] = ["echo", "x"]
    try:
        assert isinstance(alias_table.view("cd"), TextAlias)
    finally:
        alias_table["cd"] = system_cd  # later tests read `cd` as the builtin


def test_a_name_left_marked_runs_the_program_not_the_alias(
    xonsh_session: XonshBackend, alias_table: Any, tmp_path: Path
) -> None:
    """`Ops` expanded the text aliases already: one left at the head of a command
    (`alias echo='false'` after its expansion) names the program."""
    alias_table["echo"] = "false"
    try:
        out = tmp_path / "out"
        command = Command((Unaliased("echo"), "program"), (Redirect(1, "w", str(out)),))
        assert run(xonsh_session, command) == (0,)
        assert out.read_text() == "program\n"
        assert alias_table.get(Unaliased("echo"), "dflt") == "dflt"
    finally:
        del alias_table["echo"]


def test_a_replaced_builtin_is_reached_through_an_unaliased_name(
    xonsh_session: XonshBackend, alias_table: Any
) -> None:
    """`get` of an `Unaliased` name answers what xonsh answers for the entry that xoxo
    installed (the user replaced `cd`); a replaced list alias stays gone; a name with
    no system entry is no alias."""
    system_cd = alias_table._system["cd"]
    user_cd = lambda args: (None, None, 0)  # noqa: E731
    alias_table["cd"] = user_cd
    alias_table["xoxo-t-fn"] = user_cd
    try:
        assert alias_table.replaced_builtin("cd")
        found = alias_table.get([Unaliased("cd"), "/x"], "dflt")
        assert found[0] is system_cd
        assert found[1:] == ["/x"]
        assert alias_table.get(Unaliased("xoxo-t-fn"), "dflt") == "dflt"
        assert not alias_table.replaced_builtin("xoxo-t-fn")
    finally:
        alias_table["cd"] = system_cd
        del alias_table["xoxo-t-fn"]
    assert alias_table.get([Unaliased("cd")], "dflt")[0] is system_cd


def test_a_missing_program_behind_an_alias_name_is_not_found(
    xonsh_session: XonshBackend, alias_table: Any
) -> None:
    alias_table["xoxo-t-nowhere"] = "xoxo-t-nowhere -x"
    proc = xonsh_session.start(
        [Command((Unaliased("xoxo-t-nowhere"), "-x"))], background=False
    )
    assert (proc.not_found, proc.wait()) == (0, (127,))


def test_a_merge_compiles_the_strings_it_adds(
    xonsh_session: XonshBackend, alias_table: Any
) -> None:
    """`aliases | {…}` and `{…} | aliases` read a new string as xoxo does (T22.0d),
    not with xonsh's lexer; a dict-form entry keeps its doc, and the table is not
    changed."""
    from xoxo.runtime.aliases import TextAlias
    from xoxo.syntax import Diagnostic, SourceFile, Span, XoxoSyntaxError

    alias_table["xoxo-t-old"] = {"alias": "echo old", "doc": "the old one"}
    merged = alias_table | {
        "xoxo-t-z": "echo z",
        "xoxo-t-d": {"alias": "echo d", "doc": "d"},
    }
    assert isinstance(merged["xoxo-t-z"], TextAlias)
    assert merged["xoxo-t-z"].kind == "command"
    assert merged.get_doc("xoxo-t-d") == "d"
    assert merged.get_doc("xoxo-t-old") == "the old one"
    assert "xoxo-t-z" not in alias_table
    assert type(merged) is type(alias_table)

    def compile_text(name: str, text: str) -> Any:
        if ")" in text:
            raise XoxoSyntaxError(
                Diagnostic(Span(0, 1), "unexpected `)`"), SourceFile(name, text)
            )
        return alias_table.view("xoxo-t-old")

    xonsh_session.set_alias_hooks(compile_text, lambda exc, file: None)
    with pytest.raises(XoxoSyntaxError):
        {"xoxo-t-bad": "ls )"} | alias_table


def test_a_background_function_alias_prints_while_the_job_runs(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    """T22.0e: xonsh reads a callable alias's pipe only in `end()`, which a background
    job reaches at `wait`."""

    def f(args: list[str], stdout: Any) -> str:
        print("s", file=stdout, flush=True)
        time.sleep(1.5)
        return "r\n"

    XSH.aliases["f"] = f
    proc = xonsh_session.start([Command(("f",))], background=True)
    try:
        time.sleep(0.7)
        assert not proc.done
        assert capfd.readouterr().out == "s\n"
        assert proc.wait() == (0,)
        assert capfd.readouterr().out == "r\n"
    finally:
        del XSH.aliases["f"]


def test_source_foreign_keeps_the_text_of_the_aliases_it_splits(
    xonsh_session: XonshBackend,
) -> None:
    import xonsh.foreign_shells as foreign_shells

    from xoxo.runtime.xonsh_aliases import ForeignWords

    output = (
        "__XONSH_ALIAS_BEG__\n"
        "alias l='ls | wc -l'\n"
        "alias q='echo '\\''$X'\\'''\n"
        "alias s='echo `date`'\n"
        "__XONSH_ALIAS_END__\n"
    )
    parsed = foreign_shells.parse_aliases(output, "bash")
    assert isinstance(parsed["l"], ForeignWords)
    assert (parsed["l"], parsed["l"].text) == (["ls", "|", "wc", "-l"], "ls | wc -l")
    assert parsed["q"].text == "echo '$X'"
    assert not isinstance(parsed["s"], list)  # run by the shell, as xonsh does
    # dash: no `alias` word, and a value may span lines
    output = "__XONSH_ALIAS_BEG__\nl='ls | wc -l'\nm='a\nb'\n__XONSH_ALIAS_END__\n"
    parsed = foreign_shells.parse_aliases(output, "sh")
    assert (parsed["l"], parsed["l"].text) == (["ls", "|", "wc", "-l"], "ls | wc -l")
    assert parsed["m"].text == "a\nb"


def test_foreign_words_are_compiled_from_their_text_else_kept(
    alias_table: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    from xoxo.runtime.xonsh_aliases import ForeignWords

    def compile_text(name: str, text: str) -> Any:
        if "!" in text or text.startswith("pass"):
            raise ValueError("not xoxo")
        return word_alias(name, ["compiled", text], text)

    alias_table._compile = compile_text
    alias_table["xoxo-t-fw"] = ForeignWords(["ls", "|", "wc"], "ls | wc")
    assert alias_table.view("xoxo-t-fw").build([])[0][0].argv == ("compiled", "ls | wc")
    # a command whose name is a Python keyword: compiled as `$ TEXT`
    alias_table["xoxo-t-fw1"] = ForeignWords(["pass", "show"], "pass show")
    assert str(alias_table.view("xoxo-t-fw1")) == "$ pass show"
    alias_table["xoxo-t-fw2"] = ForeignWords(["a", "!"], "a !")
    assert alias_table["xoxo-t-fw2"] == ["a", "!"]
    assert (
        capsys.readouterr().err == "xoxo: alias xoxo-t-fw2: not xoxo; kept as words\n"
    )


# --- definitions (T33.4) --------------------------------------------------------


def _kinds(backend: XonshBackend, name: str) -> list[str]:
    return [d.kind for d in backend.definitions(name)]


def test_definitions_of_a_string_alias_and_a_list_alias(
    xonsh_session: XonshBackend, alias_table: Any
) -> None:
    alias_table["xoxo-t-s"] = "echo -n x"
    alias_table["xoxo-t-l"] = ["echo", "a b"]
    assert xonsh_session.definitions("xoxo-t-s") == [Definition("alias", "echo -n x")]
    assert xonsh_session.definitions("xoxo-t-l") == [Definition("alias", "echo a b")]


def test_definitions_of_a_builtin_with_a_parser(xonsh_session: XonshBackend) -> None:
    (definition,) = xonsh_session.definitions("pushd")
    assert (definition.kind, definition.detail) == ("builtin", "pushd")
    assert definition.doc is not None and definition.doc.startswith("usage:")


def test_definitions_of_a_builtin_without_one_has_no_class_docstring(
    xonsh_session: XonshBackend,
) -> None:
    (definition,) = xonsh_session.definitions("cd")
    assert (definition.kind, definition.doc) == ("builtin", None)


def test_definitions_of_a_users_function(
    xonsh_session: XonshBackend, alias_table: Any
) -> None:
    def mine(args: list[str]) -> None:
        """Does mine."""

    alias_table["xoxo-t-f"] = mine
    (definition,) = xonsh_session.definitions("xoxo-t-f")
    assert definition.kind == "function"
    assert definition.detail == f"{__file__}:{mine.__code__.co_firstlineno}"
    assert definition.doc == "Does mine."


def test_a_function_that_replaced_a_builtin_is_a_function(
    xonsh_session: XonshBackend,
) -> None:
    original = XSH.aliases.raw("cd")
    XSH.aliases["cd"] = lambda args: None
    try:
        assert _kinds(xonsh_session, "cd") == ["function"]
    finally:
        XSH.aliases["cd"] = original
    assert _kinds(xonsh_session, "cd") == ["builtin"]


def test_an_alias_comes_before_the_file(
    xonsh_session: XonshBackend, alias_table: Any
) -> None:
    alias_table["cat"] = "cat -n"
    try:
        assert _kinds(xonsh_session, "cat") == ["alias", "file"]
    finally:
        del alias_table["cat"]
    assert _kinds(xonsh_session, "cat") == ["file"]
    assert xonsh_session.definitions("xoxo-no-such-name") == []
