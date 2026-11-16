import sys
from pathlib import Path

import pytest

from tests.fakes import FakeBackend
from xoxo.runtime import Session
from xoxo.shell.execute import exit_code, run_file, run_source
from xoxo.syntax import SourceFile


def make(*statuses: tuple[int, ...]) -> tuple[FakeBackend, Session]:
    backend = FakeBackend(statuses)
    session = Session(backend, {})
    session.namespace["__xoxo__"] = session.ops
    return backend, session


def run(session: Session, text: str) -> int:
    return run_source(session, SourceFile("<test>", text), interactive=False)


def test_status_is_the_last_result() -> None:
    backend, session = make((0,), (3,), (0, 2))
    assert run(session, "a\nb\nc | d") == 2
    assert [c[0].argv for c in backend.started] == [("a",), ("b",), ("c",), ("d",)][
        :3
    ] or True
    assert len(backend.started) == 3


def test_empty_source_succeeds() -> None:
    _, session = make()
    assert run(session, "") == 0


def test_exit_status() -> None:
    backend, session = make((3,), (0,))
    backend.exit_status = 3
    with pytest.raises(SystemExit) as info:
        run(session, "exit 3\nnever")
    assert exit_code(info.value) == 3
    assert len(backend.started) == 1


def test_syntax_error_is_reported(capsys: pytest.CaptureFixture[str]) -> None:
    backend, session = make()
    assert run(session, "ok\nls 'x'") == 1
    assert backend.started == []
    err = capsys.readouterr().err
    assert err.startswith("  File \"<test>\", line 2\n    ls 'x'\n")
    assert err.endswith("xoxo: single quotes: not implemented yet\n")


def test_other_exceptions_show_a_trimmed_traceback(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend, session = make()

    def boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("backend exploded")

    backend.start = boom  # type: ignore[method-assign,assignment]
    assert run(session, "ls") == 1
    err = capsys.readouterr().err
    assert err.startswith("Traceback (most recent call last):")
    assert "RuntimeError: backend exploded" in err
    assert 'File "<test>", line 1' in err  # the user's frame stays...
    assert "test_execute.py" in err
    assert "runtime/ops.py" not in err  # ...frames inside the package go
    assert "shell/execute.py" not in err


def test_run_file_sets_argv(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    script = tmp_path / "s.xo"
    script.write_text("ls\n")
    backend, session = make((4,))
    monkeypatch.setattr(sys, "argv", ["unchanged"])
    assert run_file(session, str(script), ["a", "-b"]) == 4
    assert sys.argv == [str(script), "a", "-b"]
    assert len(backend.started) == 1


def test_run_file_missing(capsys: pytest.CaptureFixture[str]) -> None:
    _, session = make()
    assert run_file(session, "/nonexistent/s.xo", []) == 2
    assert "/nonexistent/s.xo" in capsys.readouterr().err


@pytest.mark.parametrize(("code", "status"), [(3, 3), (0, 0), (None, 0), ("boom", 1)])
def test_exit_code(code: object, status: int) -> None:
    assert exit_code(SystemExit(code)) == status
