"""``subshell``: directory, environment, directory stack and umask restored."""

import os
from pathlib import Path

import pytest

from tests.fakes import FakeBackend
from xoxo.runtime.subshell import subshell


@pytest.fixture
def backend(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeBackend:
    monkeypatch.chdir(tmp_path)
    fake = FakeBackend()
    fake.env.update(
        {"A": "1", "B": "2", "PATH": ["/bin", "/usr/bin"], "PWD": str(tmp_path)}
    )
    fake.dirstack.extend(["/x"])
    return fake


def test_the_directory_is_restored(backend: FakeBackend, tmp_path: Path) -> None:
    (tmp_path / "sub").mkdir()
    with subshell(backend):
        backend.chdir(str(tmp_path / "sub"))
        assert Path.cwd() == tmp_path / "sub"
    assert Path.cwd() == tmp_path
    assert backend.env["PWD"] == str(tmp_path)
    assert "OLDPWD" not in backend.env  # it was not set before


def test_a_changed_and_an_added_variable(backend: FakeBackend) -> None:
    env = backend.env
    with subshell(backend):
        env["A"] = "changed"
        env["NEW"] = "x"
        del env["B"]
    assert dict(env) == {
        "A": "1",
        "B": "2",
        "PATH": ["/bin", "/usr/bin"],
        "PWD": env["PWD"],
    }


def test_a_list_changed_in_place_is_restored(backend: FakeBackend) -> None:
    path = backend.env["PATH"]
    with subshell(backend):
        path.append("/opt/bin")  # type: ignore[attr-defined]
    assert backend.env["PATH"] == ["/bin", "/usr/bin"]


def test_a_dict_changed_in_place_is_restored(backend: FakeBackend) -> None:
    backend.env["CONF"] = {"a": 1}
    with subshell(backend):
        backend.env["CONF"]["a"] = 2  # type: ignore[index]
    assert backend.env["CONF"] == {"a": 1}


def test_a_container_that_cannot_be_copied_is_kept(backend: FakeBackend) -> None:
    class Stubborn(list[str]):
        def __copy__(self) -> "Stubborn":
            raise TypeError("no")

    backend.env["S"] = value = Stubborn(["a"])
    with subshell(backend):
        pass
    assert backend.env["S"] is value


def test_the_mapping_is_restored_in_place(backend: FakeBackend) -> None:
    mapping = backend.env
    with subshell(backend):
        backend.env["A"] = "x"
    assert backend.env is mapping


def test_the_directory_stack(backend: FakeBackend) -> None:
    stack = backend.dirstack
    with subshell(backend):
        stack.insert(0, "/pushed")
        stack.append("/more")
    assert stack == ["/x"] and backend.dirstack is stack


def test_the_umask(backend: FakeBackend) -> None:
    before = os.umask(0o022)
    try:
        with subshell(backend):
            os.umask(0o077)
        assert os.umask(0o022) == 0o022
    finally:
        os.umask(before)


def test_everything_is_restored_after_an_exception(
    backend: FakeBackend, tmp_path: Path
) -> None:
    with pytest.raises(RuntimeError), subshell(backend):
        backend.env["A"] = "x"
        backend.chdir("/")
        raise RuntimeError("boom")
    assert (backend.env["A"], Path.cwd()) == ("1", tmp_path)


def test_everything_is_restored_after_exit(
    backend: FakeBackend, tmp_path: Path
) -> None:
    """`exit N` inside raises ``SystemExit`` out of the body; the caller catches it."""
    with pytest.raises(SystemExit), subshell(backend):
        backend.env["A"] = "x"
        backend.chdir("/")
        raise SystemExit(3)
    assert (backend.env["A"], Path.cwd()) == ("1", tmp_path)


def test_with_xonsh(
    xonsh_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:  # type: ignore[no-untyped-def]
    """xonsh's `Env` holds `$PATH` as a list object and `cd` goes through `chdir`."""
    monkeypatch.chdir(tmp_path)
    env = xonsh_session.env
    before_path = list(env["PATH"])
    with subshell(xonsh_session):
        env["PATH"].append("/xoxo/nowhere")
        env["XOXO_SUBSHELL_TEST"] = "x"
        xonsh_session.chdir("/")
    assert list(env["PATH"]) == before_path
    assert "XOXO_SUBSHELL_TEST" not in env
    assert Path.cwd() == tmp_path
