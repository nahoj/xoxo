"""Errors at run time are reported at the xoxo source (E5)."""

import types
from pathlib import Path

import pytest

from tests.fakes import FakeBackend
from xoxo.interpreter.errors import _innermost_source_position
from xoxo.interpreter.execute import run_source
from xoxo.runtime import Session
from xoxo.runtime.session import DefaultOptions
from xoxo.runtime.types import RedirectError
from xoxo.syntax import SourceFile


def run(
    text: str,
    *,
    interactive: bool = False,
    backend: FakeBackend | None = None,
    failglob: bool = True,
) -> int:
    """The status; stderr is captured by the caller's ``capsys``."""
    backend = backend or FakeBackend()
    backend.env["HOME"] = "/h"
    session = Session(backend, {})
    session.options = DefaultOptions(failglob=failglob)
    session.namespace["__xoxo__"] = session.ops
    return run_source(session, SourceFile("<xoxo-1>", text), interactive=interactive)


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


def test_a_failed_capture_at_the_interactive_top_level_is_silent(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend = FakeBackend([(2,)])
    assert errors(capsys, "@ x = $(make -j8)", interactive=True, backend=backend) == []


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
    status = run("@ x = $(false)", backend=FakeBackend([(1,)]))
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


def test_a_traceback_entry_without_an_instruction_gives_its_whole_line() -> None:
    """`tb_lasti` is -1 when no instruction was recorded: its line is all there is."""
    session = Session(FakeBackend(), {})
    session.namespace["__xoxo__"] = session.ops
    src = SourceFile("<xoxo-1>", "@ import sys\n@ frame = sys._getframe()\n")
    run_source(session, src, interactive=False)
    frame = session.namespace["frame"]
    entry = types.TracebackType(None, frame, -1, 2)  # type: ignore[arg-type]
    where = _innermost_source_position(entry)
    assert where is not None
    assert (src.line_col(where.span.start)[0], where.span.start, where.span.end) == (
        2,
        src.offset(2, 0),
        src.offset(2, len("@ frame = sys._getframe()")),
    )


def test_a_failed_command_in_a_script_has_its_line_and_carets(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend = FakeBackend([(0,), (1,)])
    assert errors(capsys, "echo ok\nfalse\necho after", backend=backend) == [
        '  File "<xoxo-1>", line 2',
        "    false",
        "    ^^^^^",
        "xoxo: false: exit status 1",
    ]
    assert len(backend.started) == 2  # `echo after` did not run


def test_a_script_gives_the_status_of_the_failed_command() -> None:
    assert run("make", backend=FakeBackend([(2,)])) == 2


def test_a_failed_last_operand_is_the_failure(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend = FakeBackend([(0,), (3,)])
    lines = errors(capsys, "a && b -x", backend=backend)
    assert lines == [
        '  File "<xoxo-1>", line 1',
        "    a && b -x",
        "         ^^^^",
        "xoxo: b -x: exit status 3",
    ]


def test_a_failed_command_at_the_interactive_top_level_is_silent(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert errors(capsys, "false", interactive=True, backend=FakeBackend([(1,)])) == []


def test_a_failed_command_in_a_block_at_the_prompt_is_silent(
    capsys: pytest.CaptureFixture[str],
) -> None:
    text = "if True: ![false]"
    assert errors(capsys, text, interactive=True, backend=FakeBackend([(1,)])) == []


def test_a_failed_command_in_a_function_at_the_prompt_keeps_its_message(
    capsys: pytest.CaptureFixture[str],
) -> None:
    text = "def f():\n    ![false]\n@ f()"
    lines = errors(capsys, text, interactive=True, backend=FakeBackend([(1,)]))
    assert lines[-1] == "xoxo: false: exit status 1"
    assert len(lines) > 1


def test_only_xonshs_alias_module_is_plumbing_among_its_frames() -> None:
    import xonsh.aliases
    import xonsh.tools

    from xoxo.interpreter.errors import _plumbing

    assert _plumbing(xonsh.aliases.__file__)
    assert not _plumbing(xonsh.tools.__file__)  # a user calling xonsh's API keeps it


def test_a_body_with_python_is_a_lambda_in_the_traceback(
    capsys: pytest.CaptureFixture[str],
) -> None:
    lines = errors(capsys, "![ x = 1\n  nope(x) ]")
    assert lines[-4:-1] == [
        '  File "<xoxo-1>", line 2, in <lambda>',
        "    nope(x) ]",
        "    ^^^^",
    ]
    assert lines[-1].startswith("NameError: name 'nope' is not defined")


UNBOUND_HINT = (
    "hint: `x` is assigned in this subshell, so it has no value before; "
    "`$x = …` changes the inherited one"
)


@pytest.mark.parametrize(
    ("text", "hinted"),
    [
        ("x=1\n( x=$x:b; echo $x )", True),
        ("x=1\necho $( x=${x}b; echo $x )", True),
        ("def f():\n    $ y=$y:b\nf()", False),  # Python's own rule, no subshell
    ],
)
def test_an_unbound_local_of_a_subshell_has_a_hint(
    capsys: pytest.CaptureFixture[str], text: str, hinted: bool
) -> None:
    lines = errors(capsys, text)
    assert any("UnboundLocalError" in line for line in lines)
    assert (UNBOUND_HINT in lines) is hinted
