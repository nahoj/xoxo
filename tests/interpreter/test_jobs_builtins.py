"""`jobs`, `fg`, `bg`, `disown` and `command -v` over the fake backend."""

import pytest

from tests.fakes import FakeBackend
from xoxo.interpreter.builtins.command import command_builtin_run, kind_of
from xoxo.interpreter.builtins.jobs import (
    bg_builtin,
    disown_builtin,
    fg_builtin,
    jobs_builtin,
)
from xoxo.runtime.definitions import Definition
from xoxo.runtime.jobs import BackgroundJobs, JobRow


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
        assert fg_builtin(backend, BackgroundJobs(), args) == 1
        assert capsys.readouterr().err == message + "\n"
    else:
        assert bg_builtin(backend, args) == (None, message, 1)
    assert backend.resumed == []


def test_fg_prints_the_command_and_resumes_the_current_job(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend = two_jobs()
    backend.resume_status = 148
    assert fg_builtin(backend, BackgroundJobs(), []) == 148
    assert capsys.readouterr().out == "vim f\n"
    assert backend.resumed == [(2, True)]


def test_fg_takes_a_job_spec_and_drops_the_ampersand(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend = two_jobs()
    assert fg_builtin(backend, BackgroundJobs(), ["%1"]) == 0
    assert capsys.readouterr().out == "sleep 30\n"
    assert backend.resumed == [(1, True)]


def test_bg_prints_the_job_line_and_resumes_in_the_background(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend = two_jobs()
    assert bg_builtin(backend, []) == (None, None, 0)
    assert capsys.readouterr().out == "[2]+ vim f &\n"
    assert backend.resumed == [(2, False)]


def test_bg_on_a_running_job_says_so_and_leaves_the_current_one(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend = two_jobs()
    said = "bg: job 1 already in background\n"
    assert bg_builtin(backend, ["%1"]) == (None, said, 0)
    assert capsys.readouterr().out == ""
    assert backend.resumed == []


class _Ended:
    """A job's handle that has ended."""

    pids: tuple[int, ...] = ()
    job_number = 1
    done = True
    not_found = None
    not_found_name = None

    def __init__(self) -> None:
        self.waited = 0

    def wait(self) -> tuple[int, ...]:
        self.waited += 1
        return (0,)


# (the job's row after `fg`, status, what `fg` prints, the job is forgotten)
THREAD_JOBS = [
    pytest.param([], 0, "( … )\n", True, id="ends"),
    pytest.param(
        [JobRow(1, "+", "Running", "( … ) &", thread=True)],
        148,
        "( … )\n[1]+ ( … ) &\n",
        False,
        id="left",
    ),
]


@pytest.mark.parametrize(("after", "status", "printed", "forgotten"), THREAD_JOBS)
def test_fg_on_a_job_that_is_threads(
    after: list[JobRow],
    status: int,
    printed: str,
    forgotten: bool,
    capsys: pytest.CaptureFixture[str],
) -> None:
    class Resumed(FakeBackend):
        def resume(self, number: int, foreground: bool) -> int:
            self.job_rows = after
            return super().resume(number, foreground)

    backend = Resumed()
    backend.job_rows = [JobRow(1, "+", "Running", "( … ) &", thread=True)]
    backend.resume_status = status
    proc = _Ended()
    background = BackgroundJobs()
    background.add(1, proc, "( … )")
    assert fg_builtin(backend, background, []) == status
    assert capsys.readouterr().out == printed
    assert backend.resumed == [(1, True)]
    assert proc.waited == forgotten
    assert len(background.reap(backend)) == (not forgotten)


_THREAD = "runs in the shell: leaving xoxo still waits for it\n"

# (args, jobs disowned, stderr, status); jobs: 3 threads (current), 2 stopped
# (previous), 1 running
DISOWNS = [
    ([], [3], f"disown: warning: job 3 {_THREAD}", 0),
    (["%1"], [1], None, 0),
    (
        ["2"],
        [2],
        "disown: warning: job 2 is stopped; kill -CONT -4321 continues it\n",
        0,
    ),
    # all the names are read first: `-` stays job 2 after `+` has gone
    (
        ["%+", "-", "%2"],
        [3, 2],
        f"disown: warning: job 3 {_THREAD}"
        "disown: warning: job 2 is stopped; kill -CONT -4321 continues it\n",
        0,
    ),
    (["%9", "1"], [1], "disown: %9: no such job\n", 1),
    (["-h"], [], "disown: -h: invalid option\n", 2),
    (["1", "-a"], [], "disown: -a: invalid option\n", 2),
]


@pytest.mark.parametrize(("args", "disowned", "said", "status"), DISOWNS)
def test_disown(
    args: list[str], disowned: list[int], said: str | None, status: int
) -> None:
    backend = FakeBackend()
    backend.job_rows = [
        JobRow(3, "+", "Running", "( … ) &", thread=True),
        JobRow(2, "-", "Stopped", "vim f"),
        JobRow(1, " ", "Running", "sleep 30 &"),
    ]
    out, err, code = disown_builtin(backend, BackgroundJobs(), args)
    assert (out, code, backend.disowned) == (None, status, disowned)
    assert err == said


def test_disown_with_no_job() -> None:
    said = "disown: no current job\n"
    assert disown_builtin(FakeBackend(), BackgroundJobs(), []) == (None, said, 1)


def test_a_disowned_job_is_not_reported_but_is_waited_for_once_ended() -> None:
    backend = two_jobs()
    background = BackgroundJobs()
    proc = _Ended()
    proc.done = False
    background.add(1, proc, "sleep 30")
    disown_builtin(backend, background, ["%1"])
    assert (background.reap(backend), proc.waited) == ([], 0)
    proc.done = True
    assert (background.reap(backend), proc.waited) == ([], 1)
    background.reap(backend)
    assert proc.waited == 1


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
