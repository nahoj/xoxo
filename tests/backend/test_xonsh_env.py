"""``xonsh_env``: the pattern lookup gives xonsh's answer for every key (T25.2), and
xoxo's layers are part of the environment (decision 207)."""

import locale
import os
import threading
import time
from collections.abc import Iterator
from contextvars import copy_context
from pathlib import Path
from types import CellType
from typing import Any

import pytest
from xonsh.built_ins import XSH
from xonsh.environ import Env, VarPattern

from tests.syntax.test_scanner_perf import p99_ms
from xoxo.runtime.types import Command, Redirect
from xoxo.runtime.variables import Layer, Variables, pushed
from xoxo.runtime.xonsh_backend import XonshBackend
from xoxo.runtime.xonsh_env import bind  # and the patch

KEYS = [
    "PATH",
    "MYPATH",
    "XDG_DATA_DIRS",
    "JUPYTER_PLATFORM_DIRS",
    "HOME",
    "FOO",
    "FOOBAR",
    "ZED_LIST",
    "XONSH_ENV_PATTERN_PATH",
]


def _answers(env: Env) -> list[Any]:
    out = []
    for key in KEYS:
        mine = env._find_var_pattern(key)
        theirs = env._xonsh_find_var_pattern(key)  # type: ignore[attr-defined]
        assert mine == theirs, key
        out.append(None if mine is None else mine.validate.__qualname__)
    return out


def test_the_default_patterns_match_what_xonsh_matches() -> None:
    env = Env({"HOME": "/h"})
    answers = _answers(env)
    assert dict(zip(KEYS, answers, strict=True))["MYPATH"] is not None
    assert dict(zip(KEYS, answers, strict=True))["XDG_DATA_DIRS"] is not None
    assert dict(zip(KEYS, answers, strict=True))["JUPYTER_PLATFORM_DIRS"] is None
    assert dict(zip(KEYS, answers, strict=True))["FOO"] is None


def test_a_user_pattern_is_found_first_and_its_exclusion_holds() -> None:
    env = Env({"HOME": "/h"})
    env["MY_RULE"] = VarPattern(r"^FOO", "env_path", exclude=["FOOBAR"])
    answers = dict(zip(KEYS, _answers(env), strict=True))
    assert answers["FOO"] is not None
    assert answers["FOOBAR"] is None
    env["MY_RULE"].exclude.append("FOO")  # a pattern that changes in place
    assert env._find_var_pattern("FOO") is None
    _answers(env)


def test_a_pattern_set_to_none_disables_the_default() -> None:
    env = Env({"HOME": "/h"})
    assert env._find_var_pattern("MYPATH") is not None
    env["XONSH_ENV_PATTERN_PATH"] = None
    assert env._find_var_pattern("MYPATH") is None
    _answers(env)
    del env["XONSH_ENV_PATTERN_PATH"]
    assert env._find_var_pattern("MYPATH") is not None
    _answers(env)


def test_a_pattern_stored_by_any_way_is_seen() -> None:
    pattern = VarPattern(r"^ZED", "env_path")
    env = Env({"HOME": "/h"})
    env._d.set_locally("A_RULE", pattern)  # thread-local
    assert env._find_var_pattern("ZED_LIST") is not None
    env._d.del_locally("A_RULE")
    env2 = Env({"HOME": "/h"})
    env2._d.set_local_overrides({"A_RULE": pattern})
    assert env2._find_var_pattern("ZED_LIST") is not None
    env3 = Env({"HOME": "/h"})
    env3._d |= {"A_RULE": pattern}
    assert env3._find_var_pattern("ZED_LIST") is not None
    env4 = Env({"HOME": "/h"})
    env4._d |= iter([("A_RULE", pattern)])
    assert env4._find_var_pattern("ZED_LIST") is not None
    for e in (env, env2, env3, env4):
        _answers(e)


def test_a_pattern_stored_in_a_thread_is_seen_from_another() -> None:
    env = Env({"HOME": "/h"})
    done = threading.Event()

    def worker() -> None:
        env["T_RULE"] = VarPattern(r"^ZED", "env_path")
        done.set()

    t = threading.Thread(target=worker)
    t.start()
    t.join()
    assert done.is_set()
    assert env._find_var_pattern("ZED_LIST") is not None
    _answers(env)


def test_a_default_added_or_removed_after_the_first_lookup_is_seen() -> None:
    env = Env({"HOME": "/h"})
    assert env._find_var_pattern("ZED_LIST") is None
    env.register("ZED_RULE", default=VarPattern(r"^ZED", "env_path"))
    assert env._find_var_pattern("ZED_LIST") is not None
    _answers(env)
    env.deregister("ZED_RULE")
    assert env._find_var_pattern("ZED_LIST") is None
    env._vars["Q"] = env._vars["PATH"]._replace(default=VarPattern("^ZED", "env_path"))
    assert env._find_var_pattern("ZED_LIST") is not None
    _answers(env)


@pytest.mark.parametrize("key", ["MYPATH", "XDG_DATA_DIRS", "FOO"])
def test_a_variable_outside_the_defaults_is_typed_by_its_pattern(key: str) -> None:
    env = Env({"HOME": "/h"})
    env[key] = "/a:/b"
    assert type(env[key]).__name__ == ("str" if key == "FOO" else "EnvPath")


def test_the_backend_installs_the_patch_in_a_fresh_process() -> None:
    import subprocess
    import sys

    code = (
        "import xoxo.runtime.xonsh_backend; from xonsh.environ import Env; "
        "assert hasattr(Env, '_xonsh_find_var_pattern')"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("$PATH", ["/a", "/b"]),
        ("${PATH}", ["/a", "/b"]),
        ("/x:$PATH", ["/x", "/a", "/b"]),
        (["/x", "$PATH", "/y"], ["/x", "/a", "/b", "/y"]),
        ("/x:/y", ["/x", "/y"]),
        ("$HOME/bin", ["$HOME/bin"]),
    ],
)
def test_a_path_assigned_a_reference_to_itself_keeps_its_old_entries(
    value: str | list[str], expected: list[str]
) -> None:
    """T35.2: `$PATH = "$PATH"` was a RecursionError at the next read."""
    env = Env({"HOME": "/h", "PATH": "/a:/b"})
    env["PATH"] = value
    assert list(env["PATH"]._l) == expected
    assert len(env["PATH"]) == len(expected)


# --- xoxo's layers (decision 207) -----------------------------------------------

NAME = "XOXO_LAYERED"


@pytest.fixture
def env(xonsh_session: XonshBackend) -> Iterator[Env]:
    """The session's environment, without ``NAME`` before and after."""
    found: Env = XSH.env
    found.pop(NAME, None)
    yield found
    found.pop(NAME, None)


def _layer(subshell: bool = False, **values: object) -> Layer:
    return Layer({name: CellType(value) for name, value in values.items()}, subshell)


def _child(backend: XonshBackend, tmp_path: Path, **assigned: str) -> str | None:
    """``NAME`` as a command gets it, or None when it gets none."""
    out = tmp_path / "out"
    script = f'printf %s "${{{NAME}-unset}}"'
    command = Command(("sh", "-c", script), (Redirect(1, "w", str(out)),), assigned)
    assert backend.start([command], background=False).wait() == (0,)
    text = out.read_text()
    return None if text == "unset" else text


def test_an_export_is_read_as_a_variable_and_given_to_children(
    env: Env, xonsh_session: XonshBackend, tmp_path: Path
) -> None:
    env.detype()  # a copy of the global variables is there
    with pushed(_layer(XOXO_LAYERED=7)):
        assert env[NAME] == 7 and env.get(NAME) == 7 and NAME in env
        assert NAME in list(env) and dict(env)[NAME] == 7
        assert env.detype()[NAME] == "7"
        assert xonsh_session.env_str(NAME) == "7"
        assert xonsh_session.env_strings()[NAME] == "7"
        assert _child(xonsh_session, tmp_path) == "7"
    assert NAME not in env and NAME not in list(env)
    assert env.detype().get(NAME) is None and xonsh_session.env_str(NAME) is None
    assert _child(xonsh_session, tmp_path) is None


def test_a_write_reaches_the_cell_and_a_delete_drops_it(env: Env) -> None:
    env[NAME] = "global"
    layer = _layer(XOXO_LAYERED="export")
    with pushed(layer):
        env[NAME] = "written"
        assert layer.cells[NAME].cell_contents == "written"
        del env[NAME]
        assert env[NAME] == "global"
    assert env[NAME] == "global"


@pytest.mark.parametrize("how", ["del", "pop", "DELETE_VAR"])
def test_a_name_removed_in_a_subshell_is_unset_there_only(
    env: Env, xonsh_session: XonshBackend, tmp_path: Path, how: str
) -> None:
    env[NAME] = "global"
    with pushed(_layer(subshell=True)):
        if how == "del":
            del env[NAME]
        elif how == "pop":
            assert env.pop(NAME) == "global"
        else:
            env[NAME] = env.DELETE_VAR
        assert NAME not in env and NAME not in list(env)
        assert env.pop(NAME, "none") == "none"
        with pytest.raises(KeyError):
            env[NAME]
        assert NAME not in env.detype() and xonsh_session.env_str(NAME) is None
        assert _child(xonsh_session, tmp_path) is None
    assert env[NAME] == "global" and env.detype()[NAME] == "global"


def test_a_value_a_child_cannot_get_hides_the_one_under_it(env: Env) -> None:
    env[NAME] = "global"
    env.register("XOXO_LAYERED", detype=lambda value: None, validate=lambda v: True)
    try:
        with pushed(_layer(XOXO_LAYERED="export")):
            assert NAME not in env.detype()
    finally:
        env.deregister("XOXO_LAYERED")


def test_a_commands_assignment_wins_over_an_export_and_nothing_stays(
    env: Env, xonsh_session: XonshBackend, tmp_path: Path
) -> None:
    env[NAME] = "global"
    with pushed(_layer(XOXO_LAYERED="export")):
        assert _child(xonsh_session, tmp_path, XOXO_LAYERED="assigned") == "assigned"
        with env.swap(XOXO_LAYERED="swapped"):
            env[NAME] = "written"  # the thread-local value, not the cell
            assert env[NAME] == "written"
        assert env[NAME] == "export"
        assert NAME not in env.get_swapped_values()
        assert _child(xonsh_session, tmp_path) == "export"
    assert NAME not in env.get_swapped_values()


def test_a_swap_inside_another_restores_the_outer_value(env: Env) -> None:
    with env.swap({NAME: "outer"}):
        with env.swap(XOXO_LAYERED="inner"):
            assert env[NAME] == "inner"
        assert env[NAME] == "outer"
    assert NAME not in env and NAME not in env.get_swapped_values()


def test_a_swap_of_a_deprecated_name_pins_neither(env: Env) -> None:
    deprecated, current = "RAISE_SUBPROC_ERROR", "XONSH_SUBPROC_CMD_RAISE_ERROR"
    before = env[current]
    with pytest.warns(DeprecationWarning), env.swap({deprecated: True}):
        assert env[current] is True
    assert env[current] == before
    assert not {deprecated, current} & set(env.get_swapped_values())


def test_cd_in_a_subshell_sets_its_own_pwd(
    env: Env, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "sub").mkdir()
    before = env["PWD"]
    own = _layer(subshell=True)
    try:
        with pushed(own):
            run_cd = XSH.aliases["cd"]
            run_cd.func([str(tmp_path / "sub")])
            assert env["PWD"] == str(tmp_path / "sub")
        assert own.cells["PWD"].cell_contents == str(tmp_path / "sub")
        assert env["PWD"] == before
    finally:
        os.chdir(tmp_path)


def test_another_thread_does_not_see_the_layers_unless_it_copies_the_context(
    env: Env, xonsh_session: XonshBackend
) -> None:
    seen: list[str | None] = []

    def read() -> None:
        seen.append(xonsh_session.env_str(NAME))

    with pushed(_layer(XOXO_LAYERED="export")):
        for thread in (
            threading.Thread(target=read),
            threading.Thread(target=copy_context().run, args=(read,)),
        ):
            thread.start()
            thread.join(10)
    assert seen == [None, "export"]


def test_the_status_of_a_command_outlives_a_subshell(
    env: Env, xonsh_session: XonshBackend
) -> None:
    saved = env.get("LAST_RETURN_CODE", 0)
    try:
        with pushed(_layer(subshell=True)):
            xonsh_session.set_global_env("LAST_RETURN_CODE", 3)
        assert env["LAST_RETURN_CODE"] == 3
        assert env.detype()["LAST_RETURN_CODE"] == "3"
    finally:
        xonsh_session.set_global_env("LAST_RETURN_CODE", saved)


@pytest.mark.perf
def test_detyping_with_an_export_costs_little_while_the_copy_is_there(
    env: Env,
) -> None:
    env.detype()
    with pushed(_layer(XOXO_LAYERED="export")):
        assert p99_ms(env.detype) <= 1.0


@pytest.fixture
def bound(env: Env, xonsh_session: XonshBackend) -> Iterator[Env]:
    """``env`` bound to a session, as in the shell."""
    xonsh_session.bind_variables(Variables({}, xonsh_session))
    yield env
    bind(env, None)


@pytest.mark.parametrize("how", ["swap", "layer"])
def test_a_value_that_is_not_the_shells_own_leaves_the_process_alone(
    bound: Env, how: str
) -> None:
    """xonsh's converter of an `LC_…` variable calls ``setlocale``: not ours."""
    env = bound
    before = locale.setlocale(locale.LC_NUMERIC), os.environ.get("LC_NUMERIC")
    other = "C" if before[0] != "C" else "C.UTF-8"
    scope = (
        env.swap(LC_NUMERIC=other)
        if how == "swap"
        else pushed(_layer(subshell=True, LC_NUMERIC="old"))
    )
    with scope:
        env["LC_NUMERIC"] = other
        assert env["LC_NUMERIC"] == other
        assert env.detype()["LC_NUMERIC"] == other
        now = locale.setlocale(locale.LC_NUMERIC), os.environ.get("LC_NUMERIC")
        assert now == before


@pytest.fixture
def process_state() -> Iterator[None]:
    """The process's time zone and locale, put back afterwards."""
    before = dict(os.environ)
    saved = locale.setlocale(locale.LC_ALL)
    yield
    os.environ.clear()
    os.environ.update(before)
    locale.setlocale(locale.LC_ALL, saved)
    time.tzset()


@pytest.mark.parametrize("how", ["del", "pop"])
def test_the_shells_own_process_variable_reaches_the_process(
    bound: Env, process_state: None, how: str
) -> None:
    env = bound
    store = env._d._global
    saved = store.get("TZ")
    try:
        env["TZ"] = "Asia/Tokyo"
        assert os.environ["TZ"] == "Asia/Tokyo" and time.tzname[0] == "JST"
        if how == "del":
            del env["TZ"]
        else:
            env.pop("TZ")
        assert "TZ" not in os.environ and "TZ" not in env
    finally:
        if saved is not None:
            env["TZ"] = saved


def test_a_locale_that_cannot_be_set_warns_and_stays(
    bound: Env, process_state: None, capsys: pytest.CaptureFixture[str]
) -> None:
    env = bound
    try:
        env["LC_ALL"] = "xx"
        assert env["LC_ALL"] == "xx" and os.environ["LC_ALL"] == "xx"
        warned = "xoxo: warning: LC_ALL: cannot change locale (xx)\n"
        assert capsys.readouterr().err == warned
    finally:
        del env["LC_ALL"]
