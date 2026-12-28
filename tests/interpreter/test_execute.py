import sys
from pathlib import Path

import pytest

from tests.fakes import FakeBackend
from xoxo.interpreter.builtins.source import source_file, source_xoxo
from xoxo.interpreter.execute import run_file, run_source
from xoxo.runtime import Session
from xoxo.runtime.convert import exit_status
from xoxo.runtime.types import Command
from xoxo.syntax import SourceFile


def make(*statuses: tuple[int, ...]) -> tuple[FakeBackend, Session]:
    backend = FakeBackend(statuses)
    session = Session(backend, {})
    session.namespace["__xoxo__"] = session.ops
    return backend, session


def run(session: Session, text: str) -> int:
    return run_source(session, SourceFile("<test>", text), interactive=False)


def test_status_is_the_last_result() -> None:
    backend, session = make((0,), (0,), (0, 2))
    assert run(session, "a\nb\nc | d") == 2
    assert [c[0].argv for c in backend.started] == [("a",), ("b",), ("c",)]
    assert backend.started[2][1].argv == ("d",)


def test_empty_source_succeeds() -> None:
    _, session = make()
    assert run(session, "") == 0


def test_exit_status() -> None:
    backend, session = make((3,), (0,))
    backend.exit_status = 3
    with pytest.raises(SystemExit) as info:
        run(session, "exit 3\nnever")
    assert exit_status(info.value) == 3
    assert len(backend.started) == 1


def test_syntax_error_is_reported(capsys: pytest.CaptureFixture[str]) -> None:
    backend, session = make()
    assert run(session, "ok\necho >(a)") == 1
    assert backend.started == []
    err = capsys.readouterr().err
    assert err.startswith('  File "<test>", line 2\n    echo >(a)\n')
    assert err.endswith("xoxo: process substitution `>(…)`: not implemented yet\n")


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
    assert "interpreter/execute.py" not in err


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


# --- `$?` after an error at the prompt (interim) -------------------------


def at_prompt(session: Session, text: str) -> int:
    return run_source(session, SourceFile("<test>", text), interactive=True)


# (statements, repr of `$?` after them): FakeBackend statuses 1 for the first command
AFTER_ERRORS = [
    (["@ 1/0"], "<returncode=1>"),  # a run-time error that is not a command's
    (["true", "@ 1/0"], "<returncode=1>"),
    (["true", "echo $UNSET_XOXO_VARIABLE"], "<returncode=1>"),  # an expansion error
    (["true", "echo >(a)"], "<returncode=0>"),  # a syntax error ran nothing
    (["@ import nosuchmodule_xoxo"], "<returncode=1>"),
]


@pytest.mark.parametrize(("statements", "shown"), AFTER_ERRORS)
def test_status_after_a_reported_error(
    statements: list[str], shown: str, capsys: pytest.CaptureFixture[str]
) -> None:
    _, session = make()
    for statement in statements:
        at_prompt(session, statement)
    assert repr(session.last_result) == shown
    assert session.backend.env["LAST_RETURN_CODE"] == session.last_result.returncode


# (statements, `$?` after them, with the first command failing): T21.11. A P statement
# that ends normally resets `$?`, after it ran; a statement of commands (U) keeps it.
AFTER_P_STATEMENT = [
    (["false", "x = 1"], 0),
    (["false", "x = 1", "print($?)"], 0),
    (["false", "print($?)"], 0),  # the reset follows the statement, not precedes it
    (["false", "if True: pass"], 0),
    (["false", "def f(): pass"], 0),
    (
        ["false", "$ false && @ x"],
        1,
    ),  # a list is U: its own status; `@ x` is not reached
    (["x = $(false)"], 1),  # `$(…)` raises: the exception keeps the failure
    (["false", "x = $(false)"], 1),
    (["r = ![false]"], 0),  # no exception: a P statement that ends normally resets
    (["false"], 1),
    (["false", "x = 1", "false"], 1),
]


@pytest.mark.parametrize(("statements", "status"), AFTER_P_STATEMENT)
def test_a_p_statement_that_ends_resets_status(
    statements: list[str], status: int, capsys: pytest.CaptureFixture[str]
) -> None:
    backend, session = make((1,), (1,))
    for statement in statements:
        at_prompt(session, statement)
    assert session.last_result.returncode == status
    assert backend.env["LAST_RETURN_CODE"] == status


def test_print_status_shows_the_failure_before_the_reset(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _, session = make((1,))
    for statement in ("false", "print($?)", "print($?)"):
        at_prompt(session, statement)
    assert capsys.readouterr().out == "<returncode=1>\n<returncode=0>\n"


def test_a_script_ending_in_a_p_statement_exits_0() -> None:
    _, session = make((1,))
    assert run(session, "r = ![false]\nx = 1") == 0
    _, session = make((1,))
    assert run(session, "x = 1\n![false]") == 1


def test_status_after_a_failed_command_is_that_command(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend, session = make((3,))
    at_prompt(session, "@ x = $(false)")
    assert session.last_result.returncode == 3
    assert backend.started != []


def test_a_script_does_not_set_status_for_an_error() -> None:
    """Only the interactive top level: a script ends with the error's own status."""
    _, session = make((0,))
    run(session, "true\n@ 1/0")
    assert session.last_result.returncode == 0


# --- one-line nested blocks: failure rules ------------------------------------


def test_a_nested_line_runs_its_body_per_item() -> None:
    backend, session = make((0,), (0,))
    assert run(session, 'for f in ["a", "b"]: if f: $ touch @(f)') == 0
    assert [c[0].argv for c in backend.started] == [("touch", "a"), ("touch", "b")]


# --- `source FILE` (T11.5) -------------------------------------------


def test_source_defines_names_in_the_session(tmp_path: Path) -> None:
    _, session = make()
    (tmp_path / "f.xo").write_text("Y = 3\n")
    assert source_file(session, [str(tmp_path / "f.xo")]) == 0
    assert session.namespace["Y"] == 3


def test_source_runs_several_xoxo_files_in_order(tmp_path: Path) -> None:
    _, session = make()
    (tmp_path / "a.xo").write_text("Y = 1\n")
    (tmp_path / "b.xo").write_text("Y = Y + 1\n")
    saved = list(sys.argv)
    assert source_file(session, [str(tmp_path / "a.xo"), str(tmp_path / "b.xo")]) == 0
    assert session.namespace["Y"] == 2
    assert sys.argv == saved


def test_source_stops_at_the_first_failing_file(tmp_path: Path) -> None:
    backend, session = make((4,))
    (tmp_path / "a.xo").write_text("a\n")
    (tmp_path / "b.xo").write_text("b\n")
    assert source_file(session, [str(tmp_path / "a.xo"), str(tmp_path / "b.xo")]) == 4
    assert [c[0].argv for c in backend.started] == [("a",)]


def test_source_runs_nothing_when_a_file_is_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    backend, session = make()
    (tmp_path / "a.xo").write_text("a\n")
    assert source_file(session, [str(tmp_path / "a.xo"), "/nonexistent/b.xo"]) == 1
    assert backend.started == []
    assert "No such file" in capsys.readouterr().err


def test_source_alone_asks_for_a_file(capsys: pytest.CaptureFixture[str]) -> None:
    _, session = make()
    assert source_file(session, []) == 2
    assert capsys.readouterr().err == "source: filename argument required\n"


def test_source_a_missing_file(capsys: pytest.CaptureFixture[str]) -> None:
    _, session = make()
    assert source_file(session, ["/nonexistent/f.xo"]) == 1
    assert capsys.readouterr().err == (
        "xoxo: /nonexistent/f.xo: No such file or directory\n"
    )


def test_source_stops_at_a_failed_command(tmp_path: Path) -> None:
    backend, session = make((0,), (3,), (0,))
    (tmp_path / "f.xo").write_text("a\nb\nc\n")
    assert source_file(session, [str(tmp_path / "f.xo")]) == 3
    assert [c[0].argv for c in backend.started] == [("a",), ("b",)]


def test_source_a_bash_file_gets_a_hint(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    backend, session = make()
    path = str(tmp_path / "activate")
    (tmp_path / "activate").write_text("deactivate () {\n  echo x\n}\n")
    assert source_file(session, [path]) == 1
    assert backend.started == []
    lines = capsys.readouterr().err.splitlines()
    assert lines[-1] == (
        f"hint: `source-bash {path}` runs a bash file, `source-xonsh {path}` a xonsh one"
    )


def test_source_a_xo_file_with_a_syntax_error_has_no_hint(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, session = make()
    (tmp_path / "f.xo").write_text("echo >(a)\n")
    assert source_file(session, [str(tmp_path / "f.xo")]) == 1
    assert "hint:" not in capsys.readouterr().err


# --- `source` picks the language, `source-xoxo` ----------------------


@pytest.mark.parametrize(
    ("name", "text", "argv0"),
    [
        ("f.sh", "export A=1\n", ("source-sh", "--show-output")),
        ("f.sh", "#!/bin/sh\nA=1\n", ("source-sh", "--show-output")),
        ("f.sh", "#!/usr/bin/env zsh\nA=1\n", ("source-zsh", "--show-output")),
        ("f.bash", "#!/bin/sh\nA=1\n", ("source-bash", "--show-output")),
        (".bashrc", "A=1\n", ("source-bash", "--show-output")),
        ("f.xsh", "$A = 1\n", ("source-xonsh", "-e")),
        ("f.py", "A = 1\n", ("source-xonsh", "-e")),
        ("f", "#!/usr/bin/env -S xonsh --no-rc\n$A = 1\n", ("source-xonsh", "-e")),
        ("f", "#!/bin/bash\nA=1\n", ("source-bash", "--show-output")),
        ("f.sh", "#!/usr/bin/env osh\nA=1\n", ("source-bash", "--show-output")),
        (".profile", "export A=1\n", ("source-sh", "--show-output")),
        ("f.conf", "#!/usr/bin/python3.12\nA = 1\n", ("source-xonsh", "-e")),
    ],
)
def test_source_hands_a_foreign_file_to_xonsh(
    tmp_path: Path, name: str, text: str, argv0: tuple[str, ...]
) -> None:
    backend, session = make((5,))
    (tmp_path / name).write_text(text)
    path = str(tmp_path / name)
    assert source_file(session, [path]) == 5
    assert backend.started == [(Command((*argv0, path)),)]


def test_source_hands_several_files_of_one_language_to_xonsh(tmp_path: Path) -> None:
    backend, session = make()
    for name in ("a.sh", "b.sh"):
        (tmp_path / name).write_text("A=1\n")
    a, b = str(tmp_path / "a.sh"), str(tmp_path / "b.sh")
    assert source_file(session, [a, b]) == 0
    assert backend.started == [(Command(("source-sh", "--show-output", a, b)),)]


def test_source_of_files_in_different_languages_runs_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    backend, session = make()
    (tmp_path / "a.sh").write_text("A=1\n")
    (tmp_path / "b.xo").write_text("Y = 1\n")
    a, b = str(tmp_path / "a.sh"), str(tmp_path / "b.xo")
    assert source_file(session, [a, b]) == 2
    assert backend.started == []
    assert "Y" not in session.namespace
    assert capsys.readouterr().err == (
        f"source: files in different languages: {a} (sh), {b} (xoxo)\n"
    )


@pytest.mark.parametrize(
    ("name", "text"),
    [("f.xo", "#!/bin/bash\nY = 3\n"), ("f", "#!/usr/bin/env xoxo\nY = 3\n")],
)
def test_source_runs_a_xoxo_file_by_extension_or_shebang(
    tmp_path: Path, name: str, text: str
) -> None:
    backend, session = make()
    (tmp_path / name).write_text(text)
    assert source_file(session, [str(tmp_path / name)]) == 0
    assert session.namespace["Y"] == 3
    assert backend.started == []


def test_source_of_a_directory(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, session = make()
    assert source_file(session, [str(tmp_path)]) == 1
    assert capsys.readouterr().err == f"xoxo: {tmp_path}: Is a directory\n"


def test_source_xoxo_runs_a_sh_file_as_xoxo_with_no_hint(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    backend, session = make()
    (tmp_path / "f.sh").write_text("Y = 3\n")
    assert source_xoxo(session, [str(tmp_path / "f.sh")]) == 0
    assert session.namespace["Y"] == 3
    (tmp_path / "g").write_text("echo >(a)\n")
    assert source_xoxo(session, [str(tmp_path / "g")]) == 1
    assert "hint:" not in capsys.readouterr().err
    assert backend.started == []


def test_source_xoxo_alone_asks_for_a_file(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _, session = make()
    assert source_xoxo(session, []) == 2
    assert capsys.readouterr().err == "source-xoxo: filename argument required\n"


@pytest.mark.parametrize("name", ["s.xo", "link.xo"])
def test_file_is_the_absolute_path_of_the_script(
    name: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "s.xo").write_text(
        "import os\nos.chdir('/')\necho @(__file__) $__file__\n"
    )
    (tmp_path / "link.xo").symlink_to("s.xo")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["unchanged"])
    backend, session = make((0,))
    assert run_file(session, name, []) == 0
    path = str(tmp_path / name)
    assert backend.started[0][0].argv == ("echo", path, path)
    assert "__file__" not in session.namespace


def test_a_refused_status_of_an_earlier_line_is_the_status_at_the_prompt() -> None:
    _, session = make((2,))
    for text, status in (("r = ![false]", 0), ("r.check_returncode(ok=(0, 1))", 2)):
        assert run_source(session, SourceFile("<test>", text), interactive=True) == (
            status
        )
        assert session.last_result.returncode == status


def test_a_refused_success_is_a_failure_at_the_prompt() -> None:
    _, session = make((0,))
    text = "r = ![true]\nr.check_returncode(ok=(1,))"
    assert run_source(session, SourceFile("<test>", text), interactive=True) == 1
    assert session.last_result.returncode == 1
