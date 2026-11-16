"""Errors at run time are reported at the xoxo source (A§11, E5)."""

from pathlib import Path

import pytest

from tests.fakes import FakeBackend
from xoxo.runtime import Session
from xoxo.runtime.types import RedirectError
from xoxo.shell.execute import run_source
from xoxo.syntax import SourceFile


def run(
    text: str,
    *,
    interactive: bool = False,
    backend: FakeBackend | None = None,
) -> tuple[int, list[str]]:
    """The status and the lines on stderr (captured by the caller's ``capsys``)."""
    backend = backend or FakeBackend()
    backend.env["HOME"] = "/h"
    session = Session(backend, {})
    session.namespace["__xoxo__"] = session.ops
    status = run_source(session, SourceFile("<xoxo-1>", text), interactive=interactive)
    return status, []


def errors(capsys: pytest.CaptureFixture[str], text: str, **kw: object) -> list[str]:
    run(text, **kw)  # type: ignore[arg-type]
    return capsys.readouterr().err.splitlines()


def test_an_unset_variable_has_carets_under_the_word(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert errors(capsys, "echo ok\necho a $NOPE_XOXO b") == [
        '  File "<xoxo-1>", line 2',
        "    echo a $NOPE_XOXO b",
        "           ^^^^^^^^^^",
        "xoxo: $NOPE_XOXO is not set",
    ]


def test_no_glob_match(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    assert errors(capsys, "ls *.zzz") == [
        '  File "<xoxo-1>", line 1',
        "    ls *.zzz",
        "       ^^^^^",
        "xoxo: no match for '*.zzz'",
    ]


def test_a_redirect_that_cannot_be_opened(capsys: pytest.CaptureFixture[str]) -> None:
    backend = FakeBackend()

    def refuse(*args: object, **kwargs: object) -> None:
        raise RedirectError("/nonexistent/x: no such file or directory")

    backend.start = refuse  # type: ignore[method-assign,assignment]
    assert errors(capsys, "echo hi > /nonexistent/x", backend=backend) == [
        '  File "<xoxo-1>", line 1',
        "    echo hi > /nonexistent/x",
        "    ^^^^^^^^^^^^^^^^^^^^^^^^",
        "xoxo: /nonexistent/x: no such file or directory",
    ]


def test_a_failed_capture_in_a_script(capsys: pytest.CaptureFixture[str]) -> None:
    backend = FakeBackend([(0,), (2,)])
    assert errors(capsys, "echo ok\n@ x = $(make -j8)", backend=backend) == [
        '  File "<xoxo-1>", line 2',
        "    @ x = $(make -j8)",
        "          ^^^^^^^^^^^",
        "xoxo: make -j8: exit status 2",
    ]


def test_a_failed_capture_at_the_interactive_top_level_is_one_line(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend = FakeBackend([(2,)])
    assert errors(capsys, "@ x = $(make -j8)", interactive=True, backend=backend) == [
        "xoxo: make -j8: exit status 2"
    ]


def test_a_failed_capture_in_a_function_has_its_line_even_when_interactive(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend = FakeBackend([(2,)])
    text = "def build():\n    return $(make)\n@ build()"
    assert errors(capsys, text, interactive=True, backend=backend) == [
        '  File "<xoxo-1>", line 2',
        "        return $(make)",
        "               ^^^^^^^",
        "xoxo: make: exit status 2",
    ]


def test_a_failed_capture_has_the_status_1(capsys: pytest.CaptureFixture[str]) -> None:
    status, _ = run("@ x = $(false)", backend=FakeBackend([(1,)]))
    assert status == 1


def test_a_name_error_in_a_function_shows_both_xoxo_frames(
    capsys: pytest.CaptureFixture[str],
) -> None:
    text = "def f():\n    return undefined_name + 1\n\n@ f()\n"
    lines = errors(capsys, text)
    assert lines[0] == "Traceback (most recent call last):"
    assert '  File "<xoxo-1>", line 4, in <module>' in lines
    assert "    @ f()" in lines
    assert '  File "<xoxo-1>", line 2, in f' in lines
    assert "    return undefined_name + 1" in lines
    assert lines[-1] == "NameError: name 'undefined_name' is not defined"


def test_the_caret_is_under_the_name_after_a_capture_and_a_multibyte_name(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """E5, without value pipes."""
    backend = FakeBackend(stdout=[b"a\n"])
    lines = errors(capsys, "@ x = $(echo a) + undefined_é", backend=backend)
    source_line = lines.index("    @ x = $(echo a) + undefined_é")
    carets = lines[source_line + 1]
    assert carets.index("^") == source_line_column("@ x = $(echo a) + ")
    assert carets.count("^") == len("undefined_é")
    assert lines[-1] == "NameError: name 'undefined_é' is not defined"


def source_line_column(prefix: str) -> int:
    """The column in the printed line: four spaces of indent, then the characters."""
    return 4 + len(prefix)
