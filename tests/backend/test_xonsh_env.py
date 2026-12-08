"""``xonsh_env``: the pattern lookup gives xonsh's answer for every key (T25.2)."""

import threading
from typing import Any

import pytest
from xonsh.environ import Env, VarPattern

import xoxo.runtime.xonsh_env  # noqa: F401  (the patch)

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
    """T35.2, decision 195: `$PATH = "$PATH"` was a RecursionError at the next read."""
    env = Env({"HOME": "/h", "PATH": "/a:/b"})
    env["PATH"] = value
    assert list(env["PATH"]._l) == expected
    assert len(env["PATH"]) == len(expected)
