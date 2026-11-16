from pathlib import Path

import pytest

from tests.fakes import FakeBackend
from xoxo.runtime import Session, ops
from xoxo.runtime.types import Command, ExpansionError, Result


def make(*statuses: tuple[int, ...]) -> tuple[FakeBackend, Session]:
    backend = FakeBackend(statuses)
    return backend, Session(backend, {})


def test_cmd_builds_a_command_from_constant_words() -> None:
    _, session = make()
    assert session.ops.cmd(["ls", "-la"]) == Command(("ls", "-la"))


def test_cmd_rejects_redirections_until_t3_9() -> None:
    _, session = make()
    with pytest.raises(NotImplementedError, match="M3"):
        session.ops.cmd(["ls"], redirects=[object()])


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


# (statuses scripted, commands, joins, expected rc, expected rcs, expected cmd)
RUNS = [
    ((), [["ls"]], (), 0, (0,), "ls"),
    (((3,),), [["sh", "-c", "exit 3"]], (), 3, (3,), "sh -c 'exit 3'"),
    (((0, 1),), [["ls", "-la"], ["grep", "py"]], ("|",), 1, (0, 1), "ls -la | grep py"),
    (((2, 0, 5),), [["a"], ["b"], ["c"]], ("|", "|"), 5, (2, 0, 5), "a | b | c"),
    (((127,),), [["nope"]], (), 127, (127,), "nope"),
]  # fmt: skip


@pytest.mark.parametrize(("scripted", "cmds", "joins", "rc", "rcs", "display"), RUNS)
def test_run(
    scripted: tuple[tuple[int, ...], ...],
    cmds: list[list[str]],
    joins: tuple[str, ...],
    rc: int,
    rcs: tuple[int, ...],
    display: str,
) -> None:
    backend, session = make(*scripted)
    commands = [session.ops.cmd(argv) for argv in cmds]
    result = session.ops.run(commands, joins=joins)  # type: ignore[arg-type]
    assert backend.started == [tuple(commands)]
    assert backend.background == [False]
    assert result == Result(rc, rcs, cmd=display)
    assert result.out is None
    assert session.last_result is result


def test_last_is_updated_by_every_run() -> None:
    _, session = make((1,), (0,))
    o = session.ops
    assert repr(o.last()) == "<rc=0>"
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
    monkeypatch.setattr(ops, "flush_std", lambda: backend.events.append("flush"))
    session.ops.run([session.ops.cmd(["ls"])])
    assert backend.events == ["flush", "start"]


@pytest.mark.parametrize(
    "kwargs",
    [{"capture": "out"}, {"stdin": "x"}, {"stdin": None}, {"bang": True}],
)
def test_run_options_of_later_milestones(kwargs: dict[str, object]) -> None:
    backend, session = make()
    with pytest.raises(NotImplementedError, match="not implemented yet"):
        session.ops.run([session.ops.cmd(["ls"])], **kwargs)  # type: ignore[arg-type]
    assert backend.started == []


def test_pipe_and_is_not_implemented() -> None:
    _, session = make()
    cmds = [session.ops.cmd(["a"]), session.ops.cmd(["b"])]
    with pytest.raises(NotImplementedError, match="M3"):
        session.ops.run(cmds, joins=("|&",))


@pytest.mark.parametrize(("count", "joins"), [(0, ()), (1, ("|",)), (2, ())])
def test_run_checks_the_joins(count: int, joins: tuple[str, ...]) -> None:
    _, session = make()
    cmds = [session.ops.cmd(["a"])] * count
    with pytest.raises(ValueError, match="join"):
        session.ops.run(cmds, joins=joins)  # type: ignore[arg-type]


def test_env_is_the_backends() -> None:
    backend, session = make()
    session.ops.env["X"] = "1"
    assert backend.env == {"X": "1"}


def test_exit_raises_system_exit_after_setting_last() -> None:
    backend, session = make((3,))
    backend.exit_status = 3
    with pytest.raises(SystemExit) as info:
        session.ops.run([session.ops.cmd(["exit", "3"])])
    assert info.value.code == 3
    assert session.last_result.rc == 3
    assert backend.take_exit() is None  # cleared, the session stays usable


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
