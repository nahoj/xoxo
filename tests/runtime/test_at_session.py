"""The object behind `@.`: `env`, `imp`, `lastcmd`, nothing else."""

from pathlib import Path

import pytest

from tests.fakes import FakeBackend
from xoxo.runtime.at_session import ATTRIBUTES, AtSession
from xoxo.runtime.types import Result


def make(**env: object) -> tuple[AtSession, FakeBackend, list[Result]]:
    backend = FakeBackend()
    backend.env.update(env)
    last = [Result(0)]
    return AtSession(backend, lambda: last[-1]), backend, last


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
