"""`jobs`, `fg`, `bg` and `command -v` over the fake backend."""

import pytest

from tests.fakes import FakeBackend
from xoxo.interpreter.builtins.command import command_builtin_run, kind_of
from xoxo.interpreter.builtins.jobs import bg_builtin, fg_builtin, jobs_builtin
from xoxo.runtime.definitions import Definition
from xoxo.runtime.jobs import JobRow


def two_jobs() -> FakeBackend:
    backend = FakeBackend()
    # the current job first, as `Backend.jobs` gives them
    backend.job_rows = [
        JobRow(2, "+", "Stopped", "vim f"),
        JobRow(1, "-", "Running", "sleep 30 &"),
    ]
    return backend


def test_jobs_with_no_job_prints_nothing() -> None:
    assert jobs_builtin(FakeBackend(), []) == ("", None, 0)


def test_jobs_lists_oldest_first_with_marks() -> None:
    out, err, status = jobs_builtin(two_jobs(), [])
    assert out == (
        "[1]-  Running                 sleep 30 &\n"
        "[2]+  Stopped                 vim f\n"
    )
    assert (err, status) == (None, 0)


# (builtin, args, stderr)
ERRORS = [
    ("fg", [], "fg: no current job"),
    ("fg", ["%9"], "fg: %9: no such job"),
    ("bg", [], "bg: no current job\n"),
    ("bg", ["%9"], "bg: %9: no such job\n"),
]


@pytest.mark.parametrize(("name", "args", "message"), ERRORS)
def test_no_such_job(
    name: str, args: list[str], message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    backend = FakeBackend()
    if name == "fg":
        assert fg_builtin(backend, args) == 1
        assert capsys.readouterr().err == message + "\n"
    else:
        assert bg_builtin(backend, args) == (None, message, 1)
    assert backend.resumed == []


def test_fg_prints_the_command_and_resumes_the_current_job(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend = two_jobs()
    backend.resume_status = 148
    assert fg_builtin(backend, []) == 148
    assert capsys.readouterr().out == "vim f\n"
    assert backend.resumed == [(2, True)]


def test_fg_takes_a_job_spec_and_drops_the_ampersand(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend = two_jobs()
    assert fg_builtin(backend, ["%1"]) == 0
    assert capsys.readouterr().out == "sleep 30\n"
    assert backend.resumed == [(1, True)]


def test_bg_prints_the_job_line_and_resumes_in_the_background(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend = two_jobs()
    assert bg_builtin(backend, []) == (None, None, 0)
    assert capsys.readouterr().out == "[2]+ vim f &\n"
    assert backend.resumed == [(2, False)]


# (definitions, kind)
KINDS = [
    ([], None),
    ([Definition("builtin", "cd")], ("builtin", "cd")),
    ([Definition("alias", "ls -l"), Definition("file", "/bin/ll")], ("alias", "ls -l")),
    ([Definition("function", "/x.py:3")], ("builtin", "mine")),
    ([Definition("file", "/usr/bin/git")], ("file", "/usr/bin/git")),
]


@pytest.mark.parametrize(("definitions", "expected"), KINDS)
def test_kind_of_is_the_first_definition(
    definitions: list[Definition], expected: tuple[str, str] | None
) -> None:
    name = "mine" if expected == ("builtin", "mine") else "cd"
    assert kind_of(name, definitions) == expected


def test_command_v_answers_from_the_definitions() -> None:
    backend = FakeBackend()
    backend.defined["ll"] = [Definition("alias", "ls -l")]
    backend.defined["git"] = [Definition("file", "/usr/bin/git")]
    assert command_builtin_run(backend, ["-v", "ll", "git"]) == (
        "alias ll='ls -l'\n/usr/bin/git\n",
        None,
        0,
    )
    assert command_builtin_run(backend, ["-V", "nosuch"]) == (
        None,
        "command: nosuch: not found\n",
        1,
    )
