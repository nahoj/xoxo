"""``subshell``: its own variables, and the directory, directory stack and umask
restored. ``Fork``: the same for a thread of its own."""

import os
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from types import CellType
from typing import Any

import pytest
from xonsh.built_ins import XSH
from xonsh.environ import Env

from xoxo.runtime import subshell as subshells
from xoxo.runtime.aliases import THREADED, Threaded
from xoxo.runtime.subshell import Fork, own_cwd, subshell
from xoxo.runtime.types import Command
from xoxo.runtime.variables import Layer, Variables, inherit, pushed, unset
from xoxo.runtime.xonsh_backend import XonshBackend
from xoxo.runtime.xonsh_env import bind
from xoxo.runtime.xonsh_jobtable import THREAD_PROCS

A, B, NEW = "XOXO_SUB_A", "XOXO_SUB_B", "XOXO_SUB_NEW"
# A variable with a mutable value that is no shell name, typed by its suffix.
DIRS = "XOXO_SUB_DIRS"


@pytest.fixture
def env(
    xonsh_session: XonshBackend, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Env]:
    monkeypatch.chdir(tmp_path)
    found: Env = XSH.env
    names = (A, B, NEW, DIRS)
    saved = list(found["PATH"]), found.get("PWD")
    for name in names:
        found.pop(name, None)
    found.update({A: "1", B: "2", DIRS: ["/a"], "PWD": str(tmp_path)})
    yield found
    bind(found, None)
    for name in names:
        found.pop(name, None)
    found["PATH"], found["PWD"] = saved


def _session(backend: XonshBackend, **namespace: object) -> Variables:
    session = Variables(dict(namespace), backend)
    backend.bind_variables(session)
    return session


def _seen(env: Env) -> tuple[object, ...]:
    detyped = env.detype()
    return tuple(detyped.get(name) for name in (A, B, NEW))


def test_the_directory_is_restored_without_a_write_to_pwd(
    env: Env, xonsh_session: XonshBackend, tmp_path: Path
) -> None:
    (tmp_path / "sub").mkdir()
    old = env.get("OLDPWD")
    with subshell(xonsh_session):
        xonsh_session.chdir(str(tmp_path / "sub"))
        assert env["PWD"] == str(tmp_path / "sub")
    assert Path.cwd() == tmp_path
    assert (env["PWD"], env.get("OLDPWD")) == (str(tmp_path), old)


def test_what_is_written_stays_inside(env: Env, xonsh_session: XonshBackend) -> None:
    with subshell(xonsh_session):
        env[A] = "changed"
        env[NEW] = "x"
        del env[B]
        assert _seen(env) == ("changed", None, "x") and B not in env
    assert _seen(env) == ("1", "2", None)


@pytest.mark.parametrize("name", ["PATH", DIRS])
def test_a_list_changed_in_place_stays_inside(
    env: Env, xonsh_session: XonshBackend, name: str
) -> None:
    _session(xonsh_session)
    before = list(env[name])
    with subshell(xonsh_session):
        env[name].append("/xoxo/nowhere")
        assert list(env[name]) == [*before, "/xoxo/nowhere"]
        assert "/xoxo/nowhere" in env.detype()[name]
    assert list(env[name]) == before


def test_an_exported_global_changed_in_place_stays_inside(
    env: Env, xonsh_session: XonshBackend
) -> None:
    session = _session(xonsh_session, XOXO_SUB_DIRS="/g")
    session.flagged.add(DIRS)
    with subshell(xonsh_session):
        env[DIRS].append("/h")
        assert list(env[DIRS]) == ["/g", "/h"]
    assert session.namespace[DIRS] == "/g"


def test_what_a_subshell_does_to_a_global_stays_inside(
    env: Env, xonsh_session: XonshBackend
) -> None:
    """Assigned, deleted or exported through the environment."""
    session = _session(xonsh_session, XOXO_SUB_A="global", XOXO_SUB_NEW="n")
    with subshell(xonsh_session):
        session.export(NEW)
        assert env.detype()[NEW] == "n"
        env[A] = "written"
        del session[NEW]
        assert NEW not in session and env.detype().get(NEW) is None
    assert session.namespace == {A: "global", NEW: "n"} and not session.flagged


def test_nested_subshells(env: Env, xonsh_session: XonshBackend) -> None:
    with subshell(xonsh_session):
        env[A] = "outer"
        with subshell(xonsh_session):
            assert env[A] == "outer"
            env[A] = "inner"
            del env[B]
        assert (env[A], env[B]) == ("outer", "2")
    assert env[A] == "1"


def test_an_inherited_local_says_nothing_until_it_is_assigned(
    env: Env, xonsh_session: XonshBackend
) -> None:
    cell = CellType()
    with subshell(xonsh_session):
        inherit(A, cell)
        assert env[A] == "1" and env.detype()[A] == "1"
        with subshell(xonsh_session):
            assert env[A] == "1"
        env[A] = "a callee's"
        assert env[A] == "a callee's"
        cell.cell_contents = "assigned"
        assert env.detype()[A] == "assigned"
        del cell.cell_contents
        unset(A)
        assert A not in env
    assert env[A] == "1"


@pytest.mark.parametrize("leaving", [RuntimeError("boom"), SystemExit(3)])
def test_everything_is_restored_after_an_exception(
    env: Env,
    xonsh_session: XonshBackend,
    tmp_path: Path,
    leaving: BaseException,
) -> None:
    """`exit N` inside raises ``SystemExit`` out of the body; the caller catches it."""
    with pytest.raises(type(leaving)), subshell(xonsh_session):
        env[A] = "x"
        xonsh_session.chdir("/")
        raise leaving
    assert (env[A], Path.cwd()) == ("1", tmp_path)


def test_a_block_left_inside_a_subshell_is_gone_after_it(
    env: Env, xonsh_session: XonshBackend
) -> None:
    """A generator that opened a `swap` outside may close it inside."""
    block: Any = pushed(Layer({NEW: CellType("swapped")}))
    block.__enter__()
    with subshell(xonsh_session):
        block.__exit__(None, None, None)
    assert NEW not in env


def test_the_directory_stack(env: Env, xonsh_session: XonshBackend) -> None:
    stack = xonsh_session.dirstack
    before = list(stack)
    with subshell(xonsh_session):
        stack.insert(0, "/pushed")
        stack.append("/more")
    assert stack == before and xonsh_session.dirstack is stack


def test_the_umask(env: Env, xonsh_session: XonshBackend) -> None:
    before = os.umask(0o022)
    try:
        with subshell(xonsh_session):
            os.umask(0o077)
        assert os.umask(0o022) == 0o022
    finally:
        os.umask(before)


def _in_a_thread[T](body: Callable[[], T]) -> T:
    found: list[T] = []
    thread = threading.Thread(target=lambda: found.append(body()))
    thread.start()
    thread.join()
    return found[0]


def test_a_fork_starts_with_the_callers_variables_and_directory_of_then(
    env: Env, xonsh_session: XonshBackend, tmp_path: Path
) -> None:
    (tmp_path / "sub").mkdir()
    with pushed(Layer({NEW: CellType("then")}, call=True)) as call:
        fork = Fork(xonsh_session)
        call.cells[NEW].cell_contents = "later"
        os.chdir(tmp_path / "sub")

        def body() -> tuple[object, str, bool]:
            seen = env[NEW]
            env[NEW] = "inside"
            return seen, os.getcwd(), own_cwd()

        assert _in_a_thread(lambda: fork.run(body)) == ("then", str(tmp_path), True)
        assert env[NEW] == "later"
    assert Path.cwd() == tmp_path / "sub"


def test_a_fork_restores_the_directory_stack(
    env: Env, xonsh_session: XonshBackend
) -> None:
    before = list(xonsh_session.dirstack)
    fork = Fork(xonsh_session)
    _in_a_thread(lambda: fork.run(lambda: xonsh_session.dirstack.append("/more")))
    assert xonsh_session.dirstack == before


def test_a_thread_without_a_directory_of_its_own(
    env: Env,
    xonsh_session: XonshBackend,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Another system, or a sandbox that refuses `unshare`."""
    monkeypatch.setattr(subshells, "_unshare_cwd", lambda: False)
    fork = Fork(xonsh_session)

    def body() -> str:
        with pytest.raises(OSError, match="cannot change directory"):
            xonsh_session.chdir("/")
        here = os.getcwd()
        with subshell(xonsh_session):
            os.chdir("/")  # as the shell's own `cd` meanwhile
        assert os.getcwd() == "/"  # not put back over it
        return here

    assert _in_a_thread(lambda: fork.run(body)) == str(tmp_path)
    assert own_cwd()  # the thread's answer, not the process's


def test_a_threads_pipeline_leaves_the_main_threads_interrupt_alone(
    env: Env, xonsh_session: XonshBackend
) -> None:
    def body() -> None:
        THREADED.set(Threaded("job", {}, lambda fd, n: lambda: None))
        xonsh_session.start([Command(("true",))], background=False).wait()

    fork = Fork(xonsh_session)
    THREAD_PROCS.reached = reached = THREAD_PROCS.from_now()
    try:
        _in_a_thread(lambda: fork.run(body))
        assert THREAD_PROCS.reached is reached
    finally:
        THREAD_PROCS.reached = None


@pytest.mark.parametrize("name", ["cd", "pushd", "popd"])
def test_the_directory_commands_refuse_without_a_directory_of_their_own(
    env: Env,
    xonsh_session: XonshBackend,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    name: str,
) -> None:
    monkeypatch.setattr(subshells, "own_cwd", lambda: False)
    alias = XSH.aliases.raw(name)
    out, err, status = getattr(alias, "func", alias)(["/"])
    assert (out, status) == ("", 1)
    assert err == (
        f"{name}: a pipeline stage cannot change directory on this system\n"
        "hint: put `( cd DIR; … )` alone, or use `git -C DIR`\n"
    )
    assert Path.cwd() == tmp_path


def test_exit_in_a_threads_subshell_is_the_threads(
    env: Env, xonsh_session: XonshBackend
) -> None:
    """Not the process's ``XSH.exit``, which the main thread reads."""

    def body() -> tuple[object, int | None]:
        THREADED.set(Threaded("job", {}, lambda fd, n: lambda: None))
        xonsh_session.start([Command(("exit", "3"))], background=False).wait()
        return XSH.exit, xonsh_session.take_exit()

    fork = Fork(xonsh_session)
    assert _in_a_thread(lambda: fork.run(body)) == (None, 3)
    assert xonsh_session.take_exit() is None
