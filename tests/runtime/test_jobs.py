"""bash's job lines and `fg`/`bg` arguments (decision 74); the pure part."""

import re

import pytest

from xoxo.runtime.jobs import JobError, job_line, notice_line, resolve_job

# (number, mark, state, cmd, line); the state is padded to bash's column (24)
LINES = [
    (1, "+", "Running", "sleep 30 &", "[1]+  Running                 sleep 30 &"),
    (2, "-", "Stopped", "vim f", "[2]-  Stopped                 vim f"),
    (3, " ", "Done", "make", "[3]   Done                    make"),
    (10, "+", "Exit 3", "false", "[10]+  Exit 3                  false"),
    (1, "+", "Terminated", "x", "[1]+  Terminated              x"),
]


@pytest.mark.parametrize(("number", "mark", "state", "cmd", "line"), LINES)
def test_job_line(number: int, mark: str, state: str, cmd: str, line: str) -> None:
    assert job_line(number, mark, state, cmd) == line


def test_notice_line_is_a_job_line_with_the_text_of_the_status() -> None:
    assert notice_line(1, "+", 0, "sleep 1") == job_line(1, "+", "Done", "sleep 1")
    assert notice_line(2, "-", 143, "x") == job_line(2, "-", "Terminated", "x")


# (args, live jobs, the job): the current job comes first
FOUND = [
    ([], [3, 1], 3),
    (["+"], [3, 1], 3),
    (["%+"], [3, 1], 3),
    (["%%"], [3, 1], 3),
    (["%"], [3, 1], 3),
    (["-"], [3, 1], 1),
    (["%-"], [3, 1], 1),
    (["1"], [3, 1], 1),
    (["%3"], [3, 1], 3),
]


@pytest.mark.parametrize(("args", "live", "number"), FOUND)
def test_resolve_job(args: list[str], live: list[int], number: int) -> None:
    assert resolve_job("fg", args, live) == number


# (args, live jobs, the message)
MISSING = [
    ([], [], "fg: no current job"),
    (["+"], [], "fg: no current job"),
    (["-"], [4], "fg: no previous job"),
    (["%9"], [1], "fg: %9: no such job"),
    (["9"], [1], "fg: 9: no such job"),
    (["%x"], [1], "fg: %x: no such job"),
    (["abc"], [1], "fg: abc: no such job"),
    (["1", "2"], [1, 2], "fg: too many arguments"),
]


@pytest.mark.parametrize(("args", "live", "message"), MISSING)
def test_resolve_job_errors_in_bashs_words(
    args: list[str], live: list[int], message: str
) -> None:
    with pytest.raises(JobError, match=f"^{re.escape(message)}$"):
        resolve_job("fg", args, live)


def test_the_name_in_the_message_is_the_commands() -> None:
    with pytest.raises(JobError, match=r"^bg: no current job$"):
        resolve_job("bg", [], [])
