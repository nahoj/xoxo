"""The object behind `@.`: `env`, `imp`, `lastcmd`, nothing else."""

import inspect
import sys
import types
from pathlib import Path

import pytest

from tests.fakes import FakeBackend
from xoxo.runtime.at_session import ATTRIBUTES, AtSession
from xoxo.runtime.types import Result
from xoxo.runtime.variables import Variables


def make(**env: object) -> tuple[AtSession, FakeBackend, list[Result]]:
    backend = FakeBackend()
    backend.env.update(env)
    last = [Result(0)]
    variables = Variables({}, backend)
    return AtSession(backend, variables, lambda: last[-1]), backend, last


def test_env_is_a_view_of_the_backends_environment() -> None:
    at, backend, _ = make(HOME="/h")
    assert at.env["HOME"] == "/h"
    assert at.env.get("HOME") == "/h"
    assert at.env.get("NOPE") is None
    assert at.env.get("NOPE", 3) == 3
    assert "HOME" in at.env
    assert "NOPE" not in at.env
    at.env["X"] = "1"
    assert backend.env["X"] == "1"
    del at.env["X"]
    assert "X" not in backend.env
    with pytest.raises(KeyError):
        at.env["X"]
    assert sorted(at.env) == ["HOME"]


class _OwnKeyError(KeyError):
    pass


class _MessyEnv(dict[str, object]):
    """An environment whose missing-name error has its own type and message."""

    def __getitem__(self, name: str) -> object:
        if name not in self:
            raise _OwnKeyError(f"Unknown environment variable: ${name}")
        return super().__getitem__(name)

    def __delitem__(self, name: str) -> None:
        if name not in self:
            raise _OwnKeyError(f"Unknown environment variable: ${name}")
        super().__delitem__(name)


def test_an_unset_name_is_xoxos_key_error_not_the_backends() -> None:
    at, backend, _ = make()
    backend.env = _MessyEnv()
    with pytest.raises(KeyError) as got:
        at.env["NOPE"]
    assert type(got.value) is KeyError
    assert got.value.args == ("NOPE",)
    assert got.value.__suppress_context__
    with pytest.raises(KeyError) as got:
        del at.env["NOPE"]
    assert type(got.value) is KeyError
    assert got.value.args == ("NOPE",)
    assert got.value.__suppress_context__
    assert at.env.get("NOPE", 3) == 3
    assert "NOPE" not in at.env


def test_swap_sets_then_restores_set_and_unset_names() -> None:
    at, backend, _ = make(A="old")
    with at.env.swap(A="new", B="made") as inside:
        assert (backend.env["A"], backend.env["B"]) == ("new", "made")
        assert inside is at.env
    assert backend.env["A"] == "old"
    assert "B" not in backend.env


def test_swap_restores_on_an_exception() -> None:
    at, backend, _ = make(A="old")
    with pytest.raises(RuntimeError), at.env.swap(A="new", B="made"):
        raise RuntimeError
    assert backend.env == {"A": "old"}


def test_swap_restores_a_name_the_block_removed() -> None:
    at, backend, _ = make(A="old")
    with at.env.swap(A="new"):
        del at.env["A"]
    assert backend.env["A"] == "old"


def test_help_prints_the_backends_doc(capsys: pytest.CaptureFixture[str]) -> None:
    at, backend, _ = make()
    backend.env_docs["PATH"] = "where to look"
    at.env.help("PATH")
    at.env.help("ZZ")
    assert capsys.readouterr().out == "where to look\n$ZZ: no documentation\n"


def test_imp_imports_a_module_and_its_submodules() -> None:
    at, _, _ = make()
    assert at.imp.json.dumps({"a": 1}) == '{"a": 1}'
    assert at.imp.os.path.join("a", "b") == "a/b"
    assert at.imp.xml.etree.ElementTree.fromstring("<a/>").tag == "a"
    assert at.imp.importlib.util.find_spec("json") is not None


def test_imp_module_attributes_are_set_and_deleted_on_the_module() -> None:
    at, _, _ = make()
    at.imp.sys.xoxo_t17 = 1
    try:
        assert sys.xoxo_t17 == 1  # type: ignore[attr-defined]
        del at.imp.sys.xoxo_t17
        assert not hasattr(sys, "xoxo_t17")
    finally:
        sys.__dict__.pop("xoxo_t17", None)


def test_imp_module_passes_for_a_module() -> None:
    at, _, _ = make()
    assert isinstance(at.imp.os, types.ModuleType)
    assert inspect.ismodule(at.imp.json)
    source = inspect.getsource(at.imp.json)
    assert isinstance(source, str) and source.strip()


def test_imp_imports_a_submodule_the_package_does_not_import(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    package = tmp_path / "pkg_t17"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "sub.py").write_text("VALUE = 7\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    for name in ("pkg_t17", "pkg_t17.sub"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    at, _, _ = make()
    try:
        assert at.imp.pkg_t17.sub.VALUE == 7
    finally:
        sys.modules.pop("pkg_t17", None)
        sys.modules.pop("pkg_t17.sub", None)


def test_imp_refuses_a_module_that_does_not_exist() -> None:
    at, _, _ = make()
    with pytest.raises(AttributeError, match="no_such_module_zz"):
        _ = at.imp.no_such_module_zz
    with pytest.raises(AttributeError, match="no_such_member"):
        _ = at.imp.json.no_such_member


def test_imp_does_not_hide_an_import_error_inside_a_module(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "broken_zz.py").write_text("import not_there_either_zz\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    at, _, _ = make()
    with pytest.raises(ModuleNotFoundError, match="not_there_either_zz"):
        _ = at.imp.broken_zz


def test_lastcmd_follows_the_session() -> None:
    at, _, last = make()
    assert at.lastcmd is last[-1]
    last.append(Result(3))
    assert at.lastcmd.returncode == 3


@pytest.mark.parametrize(
    "name",
    ["ctx", "shell", "execer", "history", "aliases", "builtins", "commands_cache"],
)
def test_xonsh_names_are_refused_with_a_message_that_says_why(name: str) -> None:
    at, _, _ = make()
    with pytest.raises(AttributeError) as error:
        getattr(at, name)
    assert "does not expose xonsh's session" in str(error.value)
    assert "`env`, `imp` and `lastcmd`" in str(error.value)


@pytest.mark.parametrize("name", ["foo", "subproc_captured_stdout"])
def test_other_names_are_refused_naming_the_three(name: str) -> None:
    at, _, _ = make()
    with pytest.raises(AttributeError) as error:
        getattr(at, name)
    assert "`env`, `imp` and `lastcmd`" in str(error.value)


def test_nothing_can_be_set_and_dir_lists_the_three() -> None:
    at, _, _ = make()
    with pytest.raises(AttributeError):
        at.env = None  # type: ignore[misc,assignment]
    with pytest.raises(AttributeError):
        at.foo = 1  # type: ignore[attr-defined]
    assert dir(at) == list(ATTRIBUTES) == ["env", "imp", "lastcmd"]
