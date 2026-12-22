"""``subshell``: its own variables, and the directory, directory stack and umask
restored."""

import os
from collections.abc import Iterator
from pathlib import Path
from types import CellType
from typing import Any

import pytest
from xonsh.built_ins import XSH
from xonsh.environ import Env

from xoxo.runtime.subshell import subshell
from xoxo.runtime.variables import Layer, Variables, inherit, pushed, unset
from xoxo.runtime.xonsh_backend import XonshBackend
from xoxo.runtime.xonsh_env import bind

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
