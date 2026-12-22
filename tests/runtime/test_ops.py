import os
import subprocess
import sys
from collections.abc import Iterator, Sequence
from dataclasses import replace
from pathlib import Path

import pytest

from tests.fakes import FakeBackend, FakeProc
from xoxo.runtime import Session, ops, semantics
from xoxo.runtime.types import (
    Command,
    CommandError,
    ExpansionError,
    NotCapturedError,
    Redirect,
    RedirectError,
    Result,
)

SESSIONS: list[Session] = []


@pytest.fixture(autouse=True)
def close_sessions() -> Iterator[None]:
    """Remove the temp directories that the sessions of a test made."""
    yield
    while SESSIONS:
        SESSIONS.pop().close()


def make(
    *statuses: tuple[int, ...],
    stdout: Sequence[bytes] = (),
    stderr: Sequence[bytes] = (),
) -> tuple[FakeBackend, Session]:
    backend = FakeBackend(statuses, stdout=stdout, stderr=stderr)
    session = Session(backend, {})
    SESSIONS.append(session)
    return backend, session


def test_cmd_builds_a_command_from_constant_words() -> None:
    _, session = make()
    assert session.ops.cmd(["ls", "-la"]) == Command(("ls", "-la"))


# --- redirections --------------------------------------------------------------------

# (fd, op, target, redirects)
REDIRS = [
    (0, "<", "in", [Redirect(0, "r", "in")]),
    (1, ">", "out", [Redirect(1, "w", "out")]),
    (1, ">>", "out", [Redirect(1, "a", "out")]),
    (2, ">", "err", [Redirect(2, "w", "err")]),
    (2, ">>", "err", [Redirect(2, "a", "err")]),
    (1, "&>", "both", [Redirect(1, "w", "both"), Redirect(2, "dup", 1)]),
    (1, "&>>", "both", [Redirect(1, "a", "both"), Redirect(2, "dup", 1)]),
    (2, "dup", 1, [Redirect(2, "dup", 1)]),
    (1, "dup", 2, [Redirect(1, "dup", 2)]),
    (1, ">", ["one"], [Redirect(1, "w", "one")]),  # a word that expanded to a list
]


@pytest.mark.parametrize(("fd", "op", "target", "expected"), REDIRS)
def test_redir(
    fd: int, op: str, target: str | list[str] | int, expected: list[Redirect]
) -> None:
    _, session = make()
    assert session.ops.redir(fd, op, target) == expected


@pytest.mark.parametrize("target", [[], ["a", "b"]])
def test_a_redirection_target_is_exactly_one_string(target: list[str]) -> None:
    _, session = make()
    with pytest.raises(ExpansionError, match=f"expands to {len(target)} words"):
        session.ops.redir(1, ">", target)


def test_a_here_string_is_not_written_by_redir() -> None:
    _, session = make()
    assert session.ops.redir(0, "<<<", "a b") == [Redirect(0, "here", "a b")]
    assert session.temp._path is None  # no file, no directory


def test_run_gives_a_here_string_to_stdin_as_a_file_with_a_newline() -> None:
    backend, session = make()
    o = session.ops
    o.run([o.cmd(["cat"], redirects=[o.redir(0, "<<<", "a b")])])
    (redirect,) = backend.started[0][0].redirects
    assert (redirect.fd, redirect.mode) == (0, "r")
    assert backend.stdin_seen == [b"a b\n"]
    assert not Path(str(redirect.target)).exists()  # removed after the run


def test_a_here_string_file_is_removed_when_the_wait_is_interrupted() -> None:
    class Interrupted(FakeProc):
        def wait(self) -> tuple[int, ...]:
            raise KeyboardInterrupt

    class Backend(FakeBackend):
        def start(self, commands: Sequence[Command], *, background: bool) -> FakeProc:
            super().start(commands, background=background)
            return Interrupted((0,))

    backend = Backend()
    session = Session(backend, {})
    SESSIONS.append(session)
    o = session.ops
    with pytest.raises(KeyboardInterrupt):
        o.run([o.cmd(["cat"], redirects=[o.redir(0, "<<<", "x")])])
    assert not any(f.exists() for f in temp_files(backend))


def test_cmd_collects_redirections_in_the_order_written() -> None:
    o = make()[1].ops
    command = o.cmd(
        ["sort"],
        redirects=[o.redir(0, "<", "f"), o.redir(1, ">", "g"), o.redir(2, ">>", "e")],
    )
    assert command.redirects == (
        Redirect(0, "r", "f"),
        Redirect(1, "w", "g"),
        Redirect(2, "a", "e"),
    )


def test_cmd_flattens_list_words() -> None:
    _, session = make()
    command = session.ops.cmd(["ls", ["a", "b"], "c", [], ["d"]])
    assert command == Command(("ls", "a", "b", "c", "d"))


def test_a_command_must_have_a_word() -> None:
    _, session = make()
    with pytest.raises(ExpansionError, match="no word"):
        session.ops.cmd([[]])


def test_cmd_env_prefixes() -> None:
    _, session = make()
    command = session.ops.cmd(["git"], env=[("EDITOR", "vim"), ("A", ["b"])])
    assert command == Command(("git",), env={"EDITOR": "vim", "A": "b"})


@pytest.mark.parametrize("value", [[], ["a", "b"]])
def test_an_env_value_is_exactly_one_string(value: list[str]) -> None:
    _, session = make()
    with pytest.raises(ExpansionError, match=f"A=: expands to {len(value)} words"):
        session.ops.cmd(["x"], env=[("A", value)])


# (statuses scripted, commands, joins, expected returncode, expected pipestatus, expected cmd)
RUNS = [
    ((), [["ls"]], (), 0, (0,), "ls"),
    (((3,),), [["sh", "-c", "exit 3"]], (), 3, (3,), "sh -c 'exit 3'"),
    (((0, 1),), [["ls", "-la"], ["grep", "py"]], ("|",), 1, (0, 1), "ls -la | grep py"),
    (((2, 0, 5),), [["a"], ["b"], ["c"]], ("|", "|"), 5, (2, 0, 5), "a | b | c"),
    (((127,),), [["nope"]], (), 127, (127,), "nope"),
]  # fmt: skip


@pytest.mark.parametrize(
    ("scripted", "cmds", "joins", "returncode", "pipestatus", "display"), RUNS
)
def test_run(
    scripted: tuple[tuple[int, ...], ...],
    cmds: list[list[str]],
    joins: tuple[str, ...],
    returncode: int,
    pipestatus: tuple[int, ...],
    display: str,
) -> None:
    backend, session = make(*scripted)
    commands = [session.ops.cmd(argv) for argv in cmds]
    result = session.ops.run(commands, joins=joins)  # type: ignore[arg-type]
    assert backend.started == [tuple(commands)]
    assert backend.background == [False]
    assert result == Result(returncode, pipestatus, cmd=display)
    assert getattr(result, "out", None) is None
    assert session.last_result is result


def test_last_is_updated_by_every_run() -> None:
    _, session = make((1,), (0,))
    o = session.ops
    assert repr(o.last()) == "<returncode=0>"
    first = o.run([o.cmd(["false"])])
    assert o.last() is first
    assert not o.last()
    second = o.run([o.cmd(["true"])])
    assert o.last() is second
    assert o.last()


def test_stdout_is_flushed_before_the_pipeline_starts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend, session = make()
    monkeypatch.setattr(semantics, "flush_std", lambda: backend.events.append("flush"))
    session.ops.run([session.ops.cmd(["ls"])])
    assert backend.events == ["flush", "start"]


# --- captures, stdin values, `|&` and `!` -------------------------------------------


def temp_files(backend: FakeBackend) -> list[Path]:
    """Every temp file that the pipelines of a test were wired to."""
    return [
        Path(str(r.target))
        for commands in backend.started
        for command in commands
        for r in command.redirects
        if r.mode != "dup"
    ]


def test_capture_out_goes_to_the_last_command() -> None:
    backend, session = make(stdout=[b"a\nb\n"])
    o = session.ops
    result = o.run([o.cmd(["ls"]), o.cmd(["sort"])], joins=("|",), capture="out")
    first, last = backend.started[0]
    assert first.redirects == ()
    (redirect,) = last.redirects
    assert (redirect.fd, redirect.mode) == (1, "w")
    assert (getattr(result, "out", None), getattr(result, "err", None)) == (
        "a\nb\n",
        None,
    )  # decoded, not stripped
    assert result.returncode == 0
    assert not Path(str(redirect.target)).exists()  # deleted


def test_capture_err_is_appended_by_every_command() -> None:
    backend, session = make(stderr=[b"e1\ne2\n"])
    o = session.ops
    cmds = [o.cmd(["a"]), o.cmd(["b"]), o.cmd(["c"])]
    result = o.run(cmds, joins=("|", "|"), capture="err")
    targets = {r.target for c in backend.started[0] for r in c.redirects}
    assert len(targets) == 1  # one file, appended to by all three
    assert all(c.redirects[0].mode == "a" for c in backend.started[0])
    assert all(c.redirects[0].fd == 2 for c in backend.started[0])
    assert (getattr(result, "out", None), getattr(result, "err", None)) == (
        None,
        "e1\ne2\n",
    )


def test_capture_both_uses_two_files() -> None:
    backend, session = make(stdout=[b"out\n"], stderr=[b"err\n"])
    o = session.ops
    result = o.run([o.cmd(["x"])], capture="both")
    assert (result.out, result.err) == ("out\n", "err\n")
    (command,) = backend.started[0]
    assert sorted((r.fd, r.mode) for r in command.redirects) == [(1, "w"), (2, "a")]
    assert len({r.target for r in command.redirects}) == 2


def test_no_capture_leaves_out_and_err_none() -> None:
    _, session = make()
    result = session.ops.run([session.ops.cmd(["x"])])
    assert (getattr(result, "out", None), getattr(result, "err", None)) == (None, None)


def test_undecodable_output_survives() -> None:
    _, session = make(stdout=[b"a\xffb"])
    result = session.ops.run([session.ops.cmd(["x"])], capture="out")
    assert result.out is not None
    assert os.fsencode(result.out) == b"a\xffb"


@pytest.mark.parametrize(
    ("value", "written"),
    [
        ("a b", b"a b\n"),
        ("a\n", b"a\n"),
        ("", b""),
        (b"raw", b"raw"),
        (["x", "y"], b"x\ny\n"),
        ([], b""),
    ],
)
def test_stdin_value_is_written_to_a_file_for_the_first_command(
    value: object, written: bytes
) -> None:
    backend, session = make()
    o = session.ops
    o.run([o.cmd(["wc"]), o.cmd(["cat"])], joins=("|",), stdin=value)
    first, second = backend.started[0]
    (redirect,) = first.redirects
    assert (redirect.fd, redirect.mode) == (0, "r")
    assert second.redirects == ()
    assert backend.stdin_seen == [written]
    assert not Path(str(redirect.target)).exists()


class _Unprintable:
    def __str__(self) -> str:
        raise ValueError("no text")


def test_a_stdin_value_that_fails_to_convert_runs_nothing() -> None:
    backend, session = make()
    with pytest.raises(ValueError, match="no text"):
        session.ops.run([session.ops.cmd(["x"])], stdin=_Unprintable())
    assert backend.started == []  # nothing ran, nothing was left behind


def test_pipe_and_redirects_stderr_of_the_left_command() -> None:
    backend, session = make()
    o = session.ops
    result = o.run([o.cmd(["make"]), o.cmd(["tee", "log"])], joins=("|&",))
    first, second = backend.started[0]
    assert first.redirects == (Redirect(2, "dup", 1),)
    assert second.redirects == ()
    assert result.cmd == "make |& tee log"


def test_pipe_and_with_a_stderr_capture() -> None:
    backend, session = make(stderr=[b"e\n"])
    o = session.ops
    result = o.run(
        [o.cmd(["a"]), o.cmd(["b"]), o.cmd(["c"])], joins=("|&", "|"), capture="err"
    )
    first, second, third = backend.started[0]
    assert first.redirects == (Redirect(2, "dup", 1),)  # its stderr is in the pipe
    assert [r.fd for r in second.redirects] == [2]
    assert [r.fd for r in third.redirects] == [2]
    assert result.err == "e\n"


def test_wiring_comes_after_the_commands_own_redirections() -> None:
    backend, session = make()
    o = session.ops
    own = Redirect(2, "w", "/dev/null")
    command = replace(o.cmd(["x"]), redirects=(own,))
    o.run([command], capture="out", stdin="in")
    redirects = backend.started[0][0].redirects
    assert redirects[0] == own
    assert [(r.fd, r.mode) for r in redirects[1:]] == [(0, "r"), (1, "w")]


def test_pipe_and_leaves_a_stderr_that_the_command_redirects_itself(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)  # `a` is not found: its message goes to `f`
    backend, session = make()
    o = session.ops
    own = o.redir(2, ">", "f")
    o.run([o.cmd(["a"], redirects=[own]), o.cmd(["b"])], joins=("|&",))
    first, _ = backend.started[0]
    assert first.redirects == (Redirect(2, "w", "f"),)  # no second one for stderr


def test_a_capture_leaves_the_fds_that_a_command_redirects_itself() -> None:
    backend, session = make(stderr=[b"e\n"])
    o = session.ops
    quiet = o.cmd(["a"], redirects=[o.redir(2, ">", "/dev/null")])
    result = o.run([quiet, o.cmd(["b"])], joins=("|",), capture="err")
    first, second = backend.started[0]
    assert first.redirects == (Redirect(2, "w", "/dev/null"),)
    assert [(r.fd, r.mode) for r in second.redirects] == [(2, "a")]
    assert result.err == "e\n"


def test_a_stdin_value_leaves_a_stdin_that_the_command_redirects_itself(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "f").touch()  # `< f` is opened before the command starts
    backend, session = make()
    o = session.ops
    o.run([o.cmd(["a"], redirects=[o.redir(0, "<", "f")])], stdin="x")
    assert backend.started[0][0].redirects == (Redirect(0, "r", "f"),)


def test_bang_inverts_the_result_before_it_becomes_last() -> None:
    _, session = make((1,), (0,))
    o = session.ops
    failed = o.run([o.cmd(["false"])], bang=True)
    assert failed.returncode == 0
    assert bool(o.last()) is True  # `! false` succeeded: $? is 0
    succeeded = o.run([o.cmd(["true"])], bang=True)
    assert succeeded.returncode == 1
    assert o.last() is succeeded


def test_temp_files_are_removed_when_the_backend_fails() -> None:
    class Failing(FakeBackend):
        def start(self, commands: Sequence[Command], *, background: bool) -> FakeProc:
            self.started.append(tuple(commands))
            raise RedirectError("/nonexistent/x: no such file or directory")

    backend = Failing()
    session = Session(backend, {})
    SESSIONS.append(session)
    with pytest.raises(RedirectError):
        session.ops.run([session.ops.cmd(["x"])], capture="both", stdin="in")
    files = temp_files(backend)
    assert len(files) == 3
    assert not any(f.exists() for f in files)
    assert session.last_result == Result(0)  # unchanged


def test_one_temp_directory_per_session_removed_by_close() -> None:
    backend, session = make()
    o = session.ops
    o.run([o.cmd(["x"])], capture="out")
    o.run([o.cmd(["y"])], capture="err")
    directories = {f.parent for f in temp_files(backend)}
    assert len(directories) == 1
    (directory,) = directories
    assert directory.name.startswith("xoxo-")
    assert list(directory.iterdir()) == []  # no file left in it
    session.close()
    assert not directory.exists()


def test_a_session_that_needs_no_temp_file_makes_no_directory() -> None:
    _, session = make()
    session.ops.run([session.ops.cmd(["x"])])
    assert session.temp._path is None


def test_exit_still_raises_after_a_capture() -> None:
    backend, session = make((3,))
    backend.exit_status = 3
    with pytest.raises(SystemExit):
        session.ops.run([session.ops.cmd(["exit", "3"])], capture="out")


@pytest.mark.parametrize(("count", "joins"), [(0, ()), (1, ("|",)), (2, ())])
def test_run_checks_the_joins(count: int, joins: tuple[str, ...]) -> None:
    _, session = make()
    cmds = [session.ops.cmd(["a"])] * count
    with pytest.raises(ValueError, match="join"):
        session.ops.run(cmds, joins=joins)  # type: ignore[arg-type]


def test_env_writes_to_the_backends_and_reads_the_globals() -> None:
    backend, session = make()
    session.ops.env["X"] = "1"
    assert backend.env["X"] == "1"
    assert backend.env["LAST_RETURN_CODE"] == 0
    session.namespace["g"] = [1]
    assert session.ops.env["g"] == [1] and "g" in session.ops.env
    assert "g" not in backend.env and "g" not in list(session.ops.env)
    del session.ops.env["g"]
    assert "g" not in session.namespace
    with pytest.raises(KeyError):
        session.ops.env["dir"]  # builtins are no variables


def test_exit_raises_system_exit_after_setting_last() -> None:
    backend, session = make((3,))
    backend.exit_status = 3
    with pytest.raises(SystemExit) as info:
        session.ops.run([session.ops.cmd(["exit", "3"])])
    assert info.value.code == 3
    assert session.last_result.returncode == 3
    assert backend.take_exit() is None  # cleared, the session stays usable


# --- `$(L)`: capture ---------------------------------------------------------------


def test_capture_gives_the_output_without_trailing_newlines() -> None:
    _, session = make(stdout=[b"3\n\n"])
    o = session.ops
    assert o.capture(lambda: o.run([o.cmd(["printf"])])) == "3"


def test_capture_in_the_current_context_keeps_the_directory(tmp_path: Path) -> None:
    """`${ cd d; pwd }`: no subshell, so the `cd` stays and `exit` is not caught."""
    backend, session = make(stdout=[b"x\n"])
    o = session.ops
    before = Path.cwd()
    try:

        def inside() -> Result:
            backend.chdir(str(tmp_path))
            return o.run([o.cmd(["pwd"])])

        assert o.capture(inside, subshell=False) == "x"
        assert Path.cwd() == tmp_path
    finally:
        backend.chdir(str(before))
    with pytest.raises(SystemExit):
        o.capture(lambda: sys.exit(3), subshell=False)


def test_capture_keeps_inner_whitespace_and_decodes() -> None:
    _, session = make(stdout=["a  b\nc é\n".encode()])
    o = session.ops
    assert o.capture(lambda: o.run([o.cmd(["x"])])) == "a  b\nc é"


def test_capture_of_a_failed_command_raises_with_the_result() -> None:
    _, session = make((2,), stdout=[b"partial\n"])
    o = session.ops
    with pytest.raises(CommandError) as info:
        o.capture(lambda: o.run([o.cmd(["make", "-j8"])]))
    assert info.value.result.returncode == 2
    assert str(info.value) == "make -j8: exit status 2"


def test_a_failed_capture_keeps_the_text_it_read() -> None:
    """`e.output` holds the captured text; `$?` is the pipeline's own."""
    _, session = make((3,), stdout=[b"x\n"])
    o = session.ops
    with pytest.raises(CommandError) as info:
        o.capture(lambda: o.run([o.cmd(["x"])]))
    error = info.value
    assert (error.output, error.stderr, error.returncode) == ("x\n", None, 3)
    assert session.last_result.returncode == 3
    assert str(error) == "x: exit status 3"


def test_a_failed_merged_capture_holds_both_streams_in_order() -> None:
    _, session = make((1,))
    o = session.ops

    def both() -> Result:
        os.write(1, b"out\n")
        os.write(2, b"err\n")
        return o.run([o.cmd(["x"])])

    with pytest.raises(CommandError) as info:
        o.capture(both, streams="both")
    assert (info.value.output, info.value.stderr) == ("out\nerr\n", None)


def test_a_failed_stderr_capture_holds_stderr() -> None:
    _, session = make((1,))
    o = session.ops

    def err() -> Result:
        os.write(2, b"err\n")
        return o.run([o.cmd(["x"])])

    with pytest.raises(CommandError) as info:
        o.capture(err, streams="err")
    assert (info.value.output, info.value.stderr) == (None, "err\n")


def test_only_the_last_list_decides_whether_a_capture_fails() -> None:
    _, session = make((1,), (0,), stdout=[b"a\n", b"b\n"])
    o = session.ops
    value = o.capture(lambda: o.run([o.cmd(["a"])]), lambda: o.run([o.cmd(["b"])]))
    assert value == "a\nb"
    _, session = make((0,), (1,))
    o = session.ops
    with pytest.raises(CommandError):
        o.capture(lambda: o.run([o.cmd(["a"])]), lambda: o.run([o.cmd(["b"])]))


def test_capture_collects_the_output_of_every_list() -> None:
    _, session = make(stdout=[b"a\n", b"b\n"])
    o = session.ops
    assert (
        o.capture(lambda: o.run([o.cmd(["a"])]), lambda: o.run([o.cmd(["b"])]))
        == "a\nb"
    )


def test_capture_of_a_value_that_is_not_a_result_is_an_error() -> None:
    """`$(…)` ends in a command, the parser sees to it."""
    _, session = make()
    with pytest.raises(TypeError, match="must end in a command, not int"):
        session.ops.capture(lambda: 42)


def test_exit_inside_a_capture_fails_it() -> None:
    backend, session = make((3,))
    o = session.ops
    backend.exit_status = 3
    with pytest.raises(CommandError) as info:
        o.capture(lambda: o.run([o.cmd(["exit", "3"])]))
    assert info.value.result.returncode == 3


def test_exit_zero_inside_a_capture_is_an_empty_text() -> None:
    backend, session = make((0,))
    o = session.ops
    backend.exit_status = 0
    assert o.capture(lambda: o.run([o.cmd(["exit"])])) == ""


def test_the_directory_and_the_environment_are_restored(tmp_path: Path) -> None:
    backend, session = make()
    o = session.ops
    before = Path.cwd()
    backend.env["A"] = "1"

    def inside() -> Result:
        backend.chdir(str(tmp_path))
        backend.env["A"] = "2"
        backend.env["NEW"] = "x"
        return Result(0)

    o.capture(inside)
    assert Path.cwd() == before
    assert (
        dict(backend.env) == {"A": "1", "PWD": backend.env.get("PWD")}
        or "NEW" not in backend.env
    )
    assert backend.env["A"] == "1"


def test_nothing_is_left_behind_and_stdout_is_back() -> None:
    _, session = make(stdout=[b"x\n"])
    o = session.ops
    before = os.fstat(1)
    o.capture(lambda: o.run([o.cmd(["x"])]))
    after = os.fstat(1)
    assert (before.st_dev, before.st_ino) == (after.st_dev, after.st_ino)
    assert list(session.temp._path.iterdir()) == []  # type: ignore[union-attr]


def test_nothing_is_left_behind_after_an_error() -> None:
    _, session = make((1,))
    o = session.ops
    with pytest.raises(CommandError):
        o.capture(lambda: o.run([o.cmd(["false"])]))
    assert list(session.temp._path.iterdir()) == []  # type: ignore[union-attr]


def test_a_capture_inside_a_word_runs_before_the_outer_pipeline() -> None:
    backend, session = make(stdout=[b"inner\n"])
    o = session.ops
    o.run(
        [
            o.cmd(
                [
                    "echo",
                    o.word(("value", o.capture(lambda: o.run([o.cmd(["date"])])))),
                ]
            )
        ]
    )
    assert backend.started == [
        (Command(("date",)),),
        (Command(("echo", "inner")),),
    ]


# --- `( L ; M )`: subshell ----------------------------------------------------------


def test_subshell_gives_the_value_of_the_last_thunk() -> None:
    _, session = make()
    assert session.ops.subshell(lambda: 1, lambda: 2) == 2


def test_subshell_restores_the_directory_and_the_environment(tmp_path: Path) -> None:
    backend, session = make()
    before = Path.cwd()

    def inside() -> None:
        backend.chdir(str(tmp_path))
        backend.env["NEW"] = "x"

    session.ops.subshell(inside)
    assert Path.cwd() == before
    assert "NEW" not in backend.env


def test_block_runs_in_the_current_context(tmp_path: Path) -> None:
    """`{ cd d; X=1 }`: what a group does, without saving the context."""
    backend, session = make()
    before = Path.cwd()

    def inside() -> int:
        backend.chdir(str(tmp_path))
        backend.env["NEW"] = "x"
        return 2

    try:
        assert session.ops.block(lambda: 1, inside) == 2
        assert Path.cwd() == tmp_path
        assert backend.env["NEW"] == "x"
    finally:
        backend.chdir(str(before))


def test_block_does_not_catch_exit() -> None:
    _, session = make()
    with pytest.raises(SystemExit):
        session.ops.block(lambda: sys.exit(3))


def test_block_sends_the_output_of_every_list_to_the_redirection(
    tmp_path: Path,
) -> None:
    _, session = make(stdout=[b"a\n", b"b\n"])
    o = session.ops
    target = tmp_path / "log"
    o.block(
        lambda: o.run([o.cmd(["a"])]),
        lambda: o.run([o.cmd(["b"])]),
        redirects=[o.redir(1, ">", str(target))],
    )
    assert target.read_text() == "a\nb\n"


def test_subshell_turns_exit_into_a_result_without_raising() -> None:
    backend, session = make((3,))
    o = session.ops
    backend.exit_status = 3
    value = o.subshell(lambda: o.run([o.cmd(["exit", "3"])]), lambda: "not reached")
    assert isinstance(value, Result)
    assert (value.returncode, bool(value)) == (3, False)
    assert session.last_result.returncode == 3  # `$?`
    assert backend.take_exit() is None


def test_subshell_sends_the_output_to_the_redirection(tmp_path: Path) -> None:
    _, session = make(stdout=[b"a\n", b"b\n"])
    o = session.ops
    target = tmp_path / "log"
    o.subshell(
        lambda: o.run([o.cmd(["a"])]),
        lambda: o.run([o.cmd(["b"])]),
        redirects=[o.redir(1, ">", str(target))],
    )
    assert target.read_text() == "a\nb\n"


def test_subshell_appends(tmp_path: Path) -> None:
    _, session = make(stdout=[b"new\n"])
    o = session.ops
    target = tmp_path / "log"
    target.write_text("old\n")
    o.subshell(lambda: o.run([o.cmd(["a"])]), redirects=[o.redir(1, ">>", str(target))])
    assert target.read_text() == "old\nnew\n"


def test_subshell_reads_its_stdin_from_a_file_or_a_here_string(tmp_path: Path) -> None:
    _, session = make()
    o = session.ops
    source = tmp_path / "in"
    source.write_text("from a file\n")
    assert o.subshell(
        lambda: os.read(0, 100), redirects=[o.redir(0, "<", str(source))]
    ) == (b"from a file\n")
    value = o.subshell(lambda: os.read(0, 100), redirects=[o.redir(0, "<<<", "here")])
    assert value == b"here\n"


def test_subshell_reads_a_stdin_value_from_a_temp_file_that_is_removed() -> None:
    _, session = make()
    o = session.ops
    value = o.subshell(lambda: os.read(0, 100), stdin="hi")
    assert value == b"hi\n"  # the bytes of a str (language reference, Conversions)
    assert list(session.temp._path.iterdir()) == []  # type: ignore[union-attr]


def test_a_stdin_value_comes_ahead_of_the_redirections_of_the_subshell(
    tmp_path: Path,
) -> None:
    _, session = make()
    o = session.ops
    source = tmp_path / "in"
    source.write_text("from a file\n")
    value = o.subshell(
        lambda: os.read(0, 100), stdin="hi", redirects=[o.redir(0, "<", str(source))]
    )
    assert value == b"from a file\n"  # the written redirection wins


def test_subshell_captures_the_output_of_every_list() -> None:
    _, session = make((0,), (0,), stdout=[b"a\n", b"b\n"])
    o = session.ops
    value = o.subshell(
        lambda: o.run([o.cmd(["a"])]), lambda: o.run([o.cmd(["b"])]), capture="out"
    )
    assert isinstance(value, Result)
    assert value.out == "a\nb\n"
    with pytest.raises(NotCapturedError):
        _ = value.err


def test_subshell_without_capture_gives_a_result_that_did_not_capture() -> None:
    _, session = make((0,), stdout=[b"a\n"])
    o = session.ops
    value = o.subshell(lambda: o.run([o.cmd(["a"])]))
    with pytest.raises(NotCapturedError):
        _ = value.out  # type: ignore[attr-defined]


def test_a_cd_inside_a_captured_subshell_does_not_stay(tmp_path: Path) -> None:
    backend, session = make()
    o = session.ops
    before = Path.cwd()
    o.subshell(lambda: backend.chdir(str(tmp_path)), capture="out")
    assert Path.cwd() == before


def test_subshell_redirections_apply_in_the_written_order(tmp_path: Path) -> None:
    """`2>&1 > f`: the dup takes stdout as it is when the dup is applied."""
    _, session = make()
    o = session.ops
    target = tmp_path / "out"

    def write_to_both() -> None:
        os.write(1, b"o")
        os.write(2, b"e")

    with_dup_last = [o.redir(1, ">", str(target)), o.redir(2, "dup", 1)]
    o.subshell(write_to_both, redirects=with_dup_last)
    assert sorted(target.read_text()) == ["e", "o"]


def test_nothing_is_left_behind_by_a_subshell_that_fails() -> None:
    _, session = make()
    o = session.ops

    def boom() -> None:
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        o.subshell(boom, redirects=[o.redir(0, "<<<", "x")])
    assert list(session.temp._path.iterdir()) == []  # type: ignore[union-attr]


def test_a_redirection_that_cannot_be_opened_is_a_redirect_error(
    tmp_path: Path,
) -> None:
    _, session = make()
    o = session.ops
    with pytest.raises(RedirectError, match="missing"):
        o.subshell(
            lambda: pytest.fail("the body must not run"),
            redirects=[o.redir(1, ">", str(tmp_path / "missing" / "x"))],
        )


def test_pwd_is_synced_when_read_or_before_a_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Decision 143: a bare `os.chdir` is seen by words, `Ops.env` and children."""
    backend, session = make((0,), (0,), (0,))
    o = session.ops
    (tmp_path / "d").mkdir()
    monkeypatch.chdir(tmp_path)
    backend.env["PWD"] = str(tmp_path)
    os.chdir(tmp_path / "d")
    assert o.word(("env", "PWD")) == [str(tmp_path / "d")]
    os.chdir(tmp_path)
    assert o.env["PWD"] == str(tmp_path)
    os.chdir(tmp_path / "d")
    calls = backend.sync_pwd_calls
    o.run([o.cmd(["true"])])
    assert backend.sync_pwd_calls == calls + 1
    assert backend.env["PWD"] == str(tmp_path / "d")
    os.chdir(tmp_path)
    o.start([o.cmd(["true"])])
    assert backend.env["PWD"] == str(tmp_path)


def test_an_assignment_to_pwd_lasts_until_the_next_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Decision 143: the sync runs before the write, so the write is stored; the next
    read syncs again and `$PWD` names the real directory (bash keeps `/x` until `cd`)."""
    backend, session = make()
    monkeypatch.chdir(tmp_path)
    backend.env["PWD"] = str(tmp_path)
    session.ops.env["PWD"] = "/x"
    assert backend.env["PWD"] == "/x"
    assert session.ops.env["PWD"] == str(tmp_path)


# --- words, expanded against the session -------------------------------------------


def test_word_reads_the_backends_environment_and_the_last_status() -> None:
    backend, session = make((3,))
    backend.env["NAME"] = "x y"
    o = session.ops
    assert o.word(("lit", "a"), ("env", "NAME")) == ["ax y"]
    assert o.word(("env_default", "NOPE", "d")) == ["d"]
    o.run([o.cmd(["false"])])
    assert o.word(("status",)) == ["3"]
    assert o.word(("value", ["p", "q"]), ("bare", ".txt")) == ["p.txt", "q.txt"]


def test_word_errors() -> None:
    _, session = make()
    with pytest.raises(ExpansionError, match=r"\$NOPE"):
        session.ops.word(("env", "NOPE"))


def test_word_without_glob(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a.py").write_text("")
    _, session = make()
    assert session.ops.word(("bare", "*.py")) == ["a.py"]
    assert session.ops.word(("bare", "*.py"), glob=False) == ["*.py"]


# --- `check`: what a statement that must not fail is wrapped in ----------------------


def test_check_returns_what_it_is_given() -> None:
    _, session = make((0,))
    ok = session.ops.run([session.ops.cmd(["a"])])
    for value in (ok, 5, None, "x", Result(0)):
        assert session.ops.check(value) is value


def test_check_raises_the_failed_result() -> None:
    _, session = make((2,))
    failed = session.ops.run([session.ops.cmd(["make", "-j8"])])
    with pytest.raises(CommandError, match=r"make -j8: exit status 2") as raised:
        session.ops.check(failed)
    assert raised.value.result is failed
    assert session.last_result is failed  # `$?` stays what `run` made


def test_check_does_not_raise_for_an_inverted_success() -> None:
    _, session = make((1,))
    inverted = session.ops.run([session.ops.cmd(["false"])], bang=True)
    assert session.ops.check(inverted) is inverted


# --- `p |> f`: text ----------------------------------------------------------------


def test_text_is_the_captured_output_without_trailing_newlines() -> None:
    _, session = make(stdout=[b"a b\n\n"])
    o = session.ops
    assert o.text(o.run([o.cmd(["echo"])], capture="out")) == "a b"


def test_text_raises_when_the_pipeline_failed() -> None:
    _, session = make((2,), stdout=[b"partial\n"])
    o = session.ops
    with pytest.raises(CommandError) as info:
        o.text(o.run([o.cmd(["make"])], capture="out"))
    assert info.value.result.returncode == 2


# --- `v |$ p`: feed ----------------------------------------------------------------


def test_feed_is_run_with_the_value_as_stdin() -> None:
    backend, session = make((0,))
    o = session.ops
    result = o.feed(["a", "b"], [o.cmd(["wc", "-l"])])
    assert result.returncode == 0
    assert backend.stdin_seen == [b"a\nb\n"]
    assert session.last_result is result


def test_feed_passes_the_options_of_run() -> None:
    _, session = make((0,), stdout=[b"2\n"])
    o = session.ops
    result = o.feed("x", [o.cmd(["wc"])], capture="out")
    assert result.out == "2\n"


# --- `![L]`, `![L |-oe]`: result; `$(L |-e)`: capture flags --------------------------


def echo(o: ops.Ops, *words: str) -> Result:
    return o.run([o.cmd(["echo", *words])])


def test_result_without_capture_is_the_value_of_the_thunk() -> None:
    _, session = make((0,))
    o = session.ops
    value = o.result(lambda: echo(o, "hi"))
    assert isinstance(value, Result)
    assert session.last_result is value


def test_a_result_captures_stdout_into_out() -> None:
    _, session = make((0,), stdout=[b"hi\n"])
    o = session.ops
    value = o.result(lambda: echo(o, "hi"), capture="out")
    assert isinstance(value, Result)
    assert value.out == "hi\n"  # not stripped
    assert getattr(value, "err", None) is None
    assert value.returncode == 0


def test_a_result_captures_stderr_into_err() -> None:
    _, session = make((0,), stderr=[b"warn\n"])
    o = session.ops
    value = o.result(lambda: echo(o, "hi"), capture="err")
    assert isinstance(value, Result)
    assert value.err == "warn\n"
    assert getattr(value, "out", None) is None


def test_a_result_keeps_both_streams_apart() -> None:
    _, session = make((0,), stdout=[b"o\n"], stderr=[b"e\n"])
    o = session.ops
    value = o.result(lambda: echo(o, "hi"), capture="both")
    assert isinstance(value, Result)
    assert (value.out, value.err) == ("o\n", "e\n")


def test_a_result_of_a_list_holds_the_output_of_every_command() -> None:
    """`![a && b |-o].out`: the commands of the list write to the same capture."""
    _, session = make((0,), (0,), stdout=[b"a\n", b"b\n"])
    o = session.ops
    value = o.result(
        lambda: o.run([o.cmd(["a"])]) and o.run([o.cmd(["b"])]), capture="out"
    )
    assert isinstance(value, Result)
    assert value.out == "a\nb\n"


def test_a_result_of_lists_runs_them_in_turn_and_is_the_last_one() -> None:
    """`![a; b |-o]`: the capture covers both lists; the status is the last one's."""
    _, session = make((3,), (0,), stdout=[b"a\n", b"b\n"])
    o = session.ops
    value = o.result(
        lambda: o.run([o.cmd(["a"])]), lambda: o.run([o.cmd(["b"])]), capture="out"
    )
    assert isinstance(value, Result)
    assert (value.returncode, value.out) == (0, "a\nb\n")


def test_a_failed_result_does_not_raise_and_sets_the_status() -> None:
    _, session = make((3,), stdout=[b"partial\n"])
    o = session.ops
    value = o.result(lambda: o.run([o.cmd(["make"])]), capture="out")
    assert isinstance(value, Result)
    assert (value.returncode, value.out) == (3, "partial\n")
    assert session.last_result.returncode == 3  # `$?` is the last pipeline's


def test_a_result_is_not_a_subshell(tmp_path: Path) -> None:
    backend, session = make()
    before = Path.cwd()

    def inside() -> Result:
        backend.chdir(str(tmp_path))
        return Result(0)

    try:
        session.ops.result(inside)
        assert Path.cwd() == tmp_path  # a `cd` inside `![…]` stays
    finally:
        os.chdir(before)


def test_a_result_without_the_flag_says_which_one_to_write() -> None:
    _, session = make((0,))
    o = session.ops
    value = o.result(lambda: echo(o, "hi"))
    assert isinstance(value, Result)
    with pytest.raises(NotCapturedError, match=r"!\[… \|-o\]"):
        _ = value.out
    with pytest.raises(NotCapturedError, match=r"!\[… \|-e\]"):
        _ = value.err


def test_the_stream_that_was_not_captured_reaches_the_destination(
    capfd: pytest.CaptureFixture[str],
) -> None:
    _, session = make((0,), stdout=[b"shown\n"], stderr=[b"kept\n"])
    o = session.ops
    value = o.result(lambda: echo(o, "hi"), capture="err")
    assert isinstance(value, Result)
    assert value.err == "kept\n"
    assert capfd.readouterr().out == "shown\n"


def test_temp_files_of_a_result_are_removed() -> None:
    _, session = make((0,), stdout=[b"x\n"], stderr=[b"y\n"])
    o = session.ops
    o.result(lambda: echo(o, "x"), capture="both")
    temp = session.temp
    assert temp._path is None or not list(temp._path.iterdir())


# --- `$[L]`: uncaptured ----------------------------------------------


def own_streams(session: Session, tmp_path: Path) -> tuple[Path, Path]:
    """Give the session two files as its own stdout and stderr (closed with it)."""
    out, err = tmp_path / "own.out", tmp_path / "own.err"
    flags = os.O_WRONLY | os.O_CREAT
    session.own_streams = (os.open(out, flags), os.open(err, flags))
    return out, err


def test_uncaptured_inside_a_capture_writes_to_the_own_streams(tmp_path: Path) -> None:
    _, session = make(
        (0,), (0,), stdout=[b"seen\n", b"kept\n"], stderr=[b"warn\n", b""]
    )
    out, err = own_streams(session, tmp_path)
    o = session.ops
    text = o.capture(
        lambda: o.uncaptured(lambda: echo(o, "seen")) and echo(o, "kept"),
        streams="both",
    )
    assert text == "kept"
    assert (out.read_text(), err.read_text()) == ("seen\n", "warn\n")


def test_uncaptured_beats_a_redirection_around_it(tmp_path: Path) -> None:
    _, session = make((0,), stdout=[b"seen\n"])
    out, _ = own_streams(session, tmp_path)
    o = session.ops
    target = tmp_path / "elsewhere"
    value = o.subshell(
        lambda: o.uncaptured(lambda: echo(o, "seen")),
        redirects=[[Redirect(1, "w", str(target))]],
    )
    assert isinstance(value, Result)
    assert out.read_text() == "seen\n"
    assert target.read_text() == ""


def test_uncaptured_is_the_result_of_the_last_list_and_never_raises(
    tmp_path: Path,
) -> None:
    _, session = make((0,), (3,))
    own_streams(session, tmp_path)
    o = session.ops
    value = o.uncaptured(lambda: echo(o, "a"), lambda: echo(o, "b"))
    assert isinstance(value, Result)
    assert value.returncode == 3
    assert session.last_result.returncode == 3


def test_uncaptured_leaves_the_descriptors_as_they_were(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    _, session = make((0,), (0,), stdout=[b"own\n", b"here\n"])
    out, _ = own_streams(session, tmp_path)
    o = session.ops
    o.uncaptured(lambda: echo(o, "own"))
    echo(o, "here")  # back on the current stdout
    assert out.read_text() == "own\n"
    assert capfd.readouterr().out == "here\n"


def test_uncaptured_leaves_stdin_alone(tmp_path: Path) -> None:
    _, session = make()
    own_streams(session, tmp_path)
    inside: list[os.stat_result] = []

    def look() -> Result:
        inside.append(os.fstat(0))
        return Result(0)

    before = os.fstat(0)
    session.ops.uncaptured(look)
    assert inside == [before]


def test_uncaptured_without_own_streams_runs_as_a_result_does(
    capfd: pytest.CaptureFixture[str],
) -> None:
    _, session = make((0,), stdout=[b"shown\n"])
    o = session.ops
    value = o.uncaptured(lambda: echo(o, "x"))
    assert isinstance(value, Result)
    assert capfd.readouterr().out == "shown\n"


def test_closing_the_session_closes_its_own_streams(tmp_path: Path) -> None:
    _, session = make()
    own_streams(session, tmp_path)
    assert session.own_streams is not None
    fds = session.own_streams
    session.close()
    assert session.own_streams is None
    for fd in fds:
        with pytest.raises(OSError):
            os.fstat(fd)


def test_capture_err_alone_leaves_stdout_to_the_destination(
    capfd: pytest.CaptureFixture[str],
) -> None:
    """`$(L |-eO)`: stderr is the value, stdout goes where it would have gone."""
    _, session = make((0,), stdout=[b"out\n"], stderr=[b"err\n"])
    o = session.ops
    text = o.capture(lambda: echo(o, "x"), streams="err")
    assert text == "err"
    assert capfd.readouterr().out == "out\n"


def test_capture_both_is_one_text() -> None:
    _, session = make((0,), stdout=[b"out\n"], stderr=[b"err\n"])
    o = session.ops
    text = o.capture(lambda: echo(o, "x"), streams="both")
    assert text == "out\nerr"


def test_a_failed_capture_with_flags_raises() -> None:
    _, session = make((2,), stderr=[b"boom\n"])
    o = session.ops
    with pytest.raises(CommandError) as info:
        o.capture(lambda: o.run([o.cmd(["make"])]), streams="both")
    assert info.value.result.returncode == 2


# --- `p &`, `!(p)`: start -----------------------------------------------------------


def test_start_runs_in_the_background_and_does_not_wait() -> None:
    backend, session = make((0,))
    o = session.ops
    job = o.start([o.cmd(["sleep", "1"])])
    assert backend.background == [True]
    assert backend.started == [(Command(("sleep", "1")),)]
    assert job.cmd == "sleep 1"
    assert (
        session.last_result.returncode == 0
    )  # untouched: `$?` is set by wait, not start
    assert repr(session.last_result) == "<returncode=0>"


def test_start_leaves_last_alone_until_wait() -> None:
    _, session = make((3,))
    o = session.ops
    job = o.start([o.cmd(["make"])])
    assert session.last_result.returncode == 0
    result = job.wait()
    assert (result.returncode, result.cmd) == (3, "make")
    assert session.last_result is result


def test_wait_is_idempotent_and_sets_status_once() -> None:
    _, session = make((2,), (0,))
    o = session.ops
    job = o.start([o.cmd(["make"])])
    first = job.wait()
    o.run([o.cmd(["true"])])  # `$?` moves on
    assert job.wait() is first
    assert session.last_result.returncode == 0  # a second wait does not set it again


def test_a_job_with_a_pipeline_has_its_statuses() -> None:
    _, session = make((1, 0))
    o = session.ops
    job = o.start([o.cmd(["a"]), o.cmd(["b"])], joins=("|",))
    result = job.wait()
    assert (result.returncode, result.pipestatus, result.cmd) == (0, (1, 0), "a | b")


def test_the_pid_of_a_job_is_its_last_process() -> None:
    backend, session = make((0, 0))
    o = session.ops
    job = o.start([o.cmd(["a"]), o.cmd(["b"])], joins=("|",))
    assert job.pid == backend.procs[0].pids[-1] == 1001


def test_the_streams_of_a_job_are_read_by_wait() -> None:
    backend, session = make((0,), stdout=[b"hi\n"], stderr=[b"w\n"])
    o = session.ops
    job = o.start([o.cmd(["x"])], capture="both")
    files = temp_files(backend)
    assert files and all(f.exists() for f in files)  # they exist until wait
    result = job.wait()
    assert (result.out, result.err) == ("hi\n", "w\n")
    assert not any(f.exists() for f in files)


def test_a_job_without_capture_has_no_streams() -> None:
    _, session = make((0,))
    o = session.ops
    result = o.start([o.cmd(["x"])]).wait()
    assert (getattr(result, "out", None), getattr(result, "err", None)) == (None, None)


def test_done_follows_the_process() -> None:
    _, session = make((0,))
    o = session.ops
    job = o.start([o.cmd(["x"])])
    assert job.done  # the fake process is already over
    job.wait()
    assert job.done


def test_start_removes_its_temp_files_when_the_backend_refuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend, session = make()

    def refuse(commands: object, *, background: bool) -> None:
        raise RedirectError("cannot open")

    monkeypatch.setattr(backend, "start", refuse)
    o = session.ops
    with pytest.raises(RedirectError):
        o.start([o.cmd(["x"])], capture="out")
    directory = session.temp._path
    assert directory is None or list(directory.iterdir()) == []


def test_start_checks_the_joins() -> None:
    _, session = make()
    o = session.ops
    with pytest.raises(ValueError, match="one join"):
        o.start([o.cmd(["a"]), o.cmd(["b"])])


def test_a_job_keeps_the_destination_it_started_with(tmp_path: Path) -> None:
    """The descriptors are inherited at start: the redirections of the command are
    the ones the backend received, whatever happens to the destination later."""
    backend, session = make((0,))
    o = session.ops
    target = tmp_path / "log"
    job = o.start([o.cmd(["x"], redirects=[o.redir(1, ">", str(target))])])
    (command,) = backend.started[0]
    assert [(r.fd, r.mode, r.target) for r in command.redirects] == [
        (1, "w", str(target))
    ]
    job.wait()


# --- `$LAST_RETURN_CODE` ----------------------------------------------


def test_last_return_code_follows_the_last_result() -> None:
    backend, session = make((1,), (0, 2))
    o = session.ops
    assert backend.env["LAST_RETURN_CODE"] == 0  # set at creation
    o.run([o.cmd(["false"])])
    assert backend.env["LAST_RETURN_CODE"] == 1
    o.run([o.cmd(["a"]), o.cmd(["b"])], joins=("|",))
    assert backend.env["LAST_RETURN_CODE"] == 2


def test_a_failed_capture_leaves_last_return_code_at_its_status() -> None:
    backend, session = make((1,))
    o = session.ops
    with pytest.raises(CommandError):
        o.capture(lambda: o.run([o.cmd(["false"])]))
    assert backend.env["LAST_RETURN_CODE"] == 1  # the subshell did not restore it
    assert session.last_result.returncode == 1


def test_a_failed_subshell_leaves_last_return_code_at_its_status() -> None:
    backend, session = make((1,))
    o = session.ops
    o.subshell(lambda: o.run([o.cmd(["false"])]))
    assert backend.env["LAST_RETURN_CODE"] == 1


def test_a_job_sets_last_return_code_when_it_is_waited_for() -> None:
    backend, session = make((4,))
    o = session.ops
    job = o.start([o.cmd(["make"])])
    assert backend.env["LAST_RETURN_CODE"] == 0
    job.wait()
    assert backend.env["LAST_RETURN_CODE"] == 4


def test_the_exit_status_of_a_failed_capture_is_the_error_status() -> None:
    _, session = make((3,))
    o = session.ops
    with pytest.raises(subprocess.CalledProcessError) as info:
        o.capture(lambda: o.run([o.cmd(["sh", "-c", "echo x; exit 3"])]), streams="err")
    error = info.value
    assert (error.returncode, error.cmd, error.output) == (
        3,
        "sh -c 'echo x; exit 3'",
        None,
    )


# --- announced background jobs ------------------------------------------


def test_announce_prints_the_number_and_the_last_pid_on_an_interactive_session(
    capfd: pytest.CaptureFixture[str],
) -> None:
    _, session = make((0, 0))
    session.interactive = True
    o = session.ops
    o.start([o.cmd(["a"]), o.cmd(["b"])], joins=("|",), announce=True)
    assert capfd.readouterr().err == "[1] 1001\n"


@pytest.mark.parametrize(("interactive", "announce"), [(False, True), (True, False)])
def test_nothing_is_announced_otherwise(
    capfd: pytest.CaptureFixture[str], interactive: bool, announce: bool
) -> None:
    _, session = make((0,))
    session.interactive = interactive
    o = session.ops
    o.start([o.cmd(["a"])], announce=announce)
    assert capfd.readouterr().err == ""
    assert session.background.reap(session.backend) == []


def test_reaping_gives_one_line_per_ended_job_and_leaves_status_alone() -> None:
    backend, session = make((0,), (2,), (137,), (0,))
    session.interactive = True
    o = session.ops
    for name in ("one", "two", "three", "four"):
        o.start([o.cmd([name, "x"])], announce=True)
    backend.procs[3].finished = False  # `four` still runs
    before = session.last_result
    lines = session.background.reap(backend)
    assert lines == [
        "[1]+  Done                    one x",
        "[2]+  Exit 2                  two x",
        "[3]+  Killed                  three x",
    ]
    assert session.last_result is before
    assert session.background.reap(backend) == []  # reported once
    backend.procs[3].finished = True
    assert session.background.reap(backend) == ["[4]+  Done                    four x"]


def test_marks_come_from_the_backend() -> None:
    backend, session = make((0,))
    session.interactive = True
    backend.marks[1] = "-"
    o = session.ops
    o.start([o.cmd(["a"])], announce=True)
    assert session.background.reap(backend) == ["[1]-  Done                    a"]


# (status, text)
STATUS_TEXT = [(0, "Done"), (1, "Exit 1"), (130, "Interrupt"), (143, "Terminated"),
               (137, "Killed"), (129, "Hangup"), (200, "Exit 200")]  # fmt: skip


@pytest.mark.parametrize(("code", "text"), STATUS_TEXT)
def test_status_text(code: int, text: str) -> None:
    from xoxo.runtime.jobs import status_text

    assert status_text(code) == text


def test_status_text_drops_the_number_macos_adds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import signal

    from xoxo.runtime.jobs import status_text

    monkeypatch.setattr(signal, "strsignal", lambda n: f"Killed: {n}")
    assert status_text(137) == "Killed"


# --- command not found: where the line goes ----------------------------

LINE = "xoxo: nosuch: command not found\n"


def not_found_run(
    capfd: pytest.CaptureFixture[str],
    *commands: Command,
    joins: tuple[str, ...] = (),
    capture: str = "",
) -> tuple[Result, str, str]:
    backend, session = make()
    backend.missing = {"nosuch"}
    result = session.ops.run(commands, joins=joins, capture=capture)  # type: ignore[arg-type]
    captured = capfd.readouterr()
    return result, captured.out, captured.err


def nosuch(*redirects: Redirect) -> Command:
    return Command(("nosuch",), redirects)


def test_not_found_goes_to_the_current_stderr(
    capfd: pytest.CaptureFixture[str],
) -> None:
    result, out, err = not_found_run(capfd, nosuch())
    assert (result.returncode, out, err) == (127, "", LINE)


def test_not_found_follows_a_stderr_redirection(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    f = tmp_path / "f"
    result, out, err = not_found_run(capfd, nosuch(Redirect(2, "w", str(f))))
    assert (result.returncode, out, err) == (127, "", "")
    assert f.read_text() == LINE


def test_not_found_appends_with_2_double_greater(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    f = tmp_path / "f"
    f.write_text("before\n")
    not_found_run(capfd, nosuch(Redirect(2, "a", str(f))))
    assert f.read_text() == "before\n" + LINE


def test_not_found_follows_ampersand_greater(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    f = tmp_path / "f"
    redirects = (Redirect(1, "w", str(f)), Redirect(2, "dup", 1))
    _, _, err = not_found_run(capfd, nosuch(*redirects))
    assert (f.read_text(), err) == (LINE, "")


def test_not_found_follows_stdout_whatever_the_order_of_2_dup_1(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """`2>&1 > f` sends stderr where stdout goes."""
    f = tmp_path / "f"
    redirects = (Redirect(2, "dup", 1), Redirect(1, "w", str(f)))
    _, _, err = not_found_run(capfd, nosuch(*redirects))
    assert (f.read_text(), err) == (LINE, "")


def test_not_found_with_2_dup_1_into_a_pipe_goes_to_stderr(
    capfd: pytest.CaptureFixture[str],
) -> None:
    _, out, err = not_found_run(
        capfd, nosuch(Redirect(2, "dup", 1)), Command(("cat",)), joins=("|",)
    )
    assert (out, err) == ("", LINE)


def test_not_found_is_in_the_capture(capfd: pytest.CaptureFixture[str]) -> None:
    result, out, err = not_found_run(capfd, nosuch(), capture="err")
    assert (result.err, out, err) == (LINE, "", "")
    result, out, err = not_found_run(capfd, nosuch(), capture="both")
    assert (result.out, result.err, err) == ("", LINE, "")


def test_not_found_in_a_capture_of_stdout_goes_to_stderr(
    capfd: pytest.CaptureFixture[str],
) -> None:
    result, _, err = not_found_run(capfd, nosuch(), capture="out")
    assert (result.out, err) == ("", LINE)


def test_not_found_falls_back_to_stderr_when_the_file_cannot_open(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    redirects = (Redirect(2, "w", str(tmp_path / "no" / "f")),)
    _, _, err = not_found_run(capfd, nosuch(*redirects))
    assert err == LINE


def test_not_found_in_the_background_writes_the_line_and_no_job(
    capfd: pytest.CaptureFixture[str],
) -> None:
    backend, session = make()
    backend.missing = {"nosuch"}
    session.interactive = True
    job = session.ops.start([nosuch()], announce=True)
    err = capfd.readouterr().err
    assert err == LINE  # no `[1] PID` line
    assert job.wait().returncode == 127


# --- text aliases (T21.3) -------------------------------------------------------


def with_aliases(backend: FakeBackend) -> None:
    from xoxo.runtime.aliases import TextAlias, word_alias

    backend.aliases["ll"] = word_alias("ll", ["ls", "-la"], "ls -la")

    def build(args: list[str]) -> tuple[list[Command], tuple[str, ...]]:
        return [Command(("ps", "aux")), Command(("grep", *args))], ("|",)

    backend.aliases["psg"] = TextAlias("psg", "ps aux | grep", "pipeline", build)  # type: ignore[arg-type]


def test_run_expands_a_command_alias() -> None:
    backend, session = make()
    with_aliases(backend)
    result = session.ops.run([session.ops.cmd(["ll", "x"])])
    assert backend.started == [(Command(("ls", "-la", "x")),)]
    assert result.cmd == "ls -la x"


def test_run_splices_a_pipeline_alias_into_the_pipeline() -> None:
    backend, session = make()
    with_aliases(backend)
    cmds = [session.ops.cmd(["psg", "ssh"]), session.ops.cmd(["wc", "-l"])]
    session.ops.run(cmds, joins=("|",))
    assert [c.argv for c in backend.started[0]] == [
        ("ps", "aux"),
        ("grep", "ssh"),
        ("wc", "-l"),
    ]


def test_start_and_feed_expand_aliases_too() -> None:
    backend, session = make()
    with_aliases(backend)
    session.ops.start([session.ops.cmd(["ll"])]).wait()
    session.ops.feed("in", [session.ops.cmd(["ll", "y"])])
    assert [c[0].argv for c in backend.started] == [("ls", "-la"), ("ls", "-la", "y")]


def test_a_loop_of_aliases_does_not_hang_run() -> None:
    from xoxo.runtime.aliases import word_alias

    backend, session = make()
    backend.aliases["a"] = word_alias("a", ["b"], "b")
    backend.aliases["b"] = word_alias("b", ["a"], "a")
    session.ops.run([session.ops.cmd(["a"])])
    assert backend.started == [(Command(("a",)),)]
