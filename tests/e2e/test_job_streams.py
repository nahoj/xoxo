"""A background job that is a thread (a subshell, a function alias) keeps the streams
it started with: what its commands write, and what they read."""

import pytest

pytestmark = pytest.mark.e2e


def _until(name: str) -> str:
    """A command that ends when the file ``name`` exists."""
    return f"sh -c 'until [ -e {name} ]; do sleep .01; done'"


# The job waits for `go`, which the capture creates: it writes while fd 1 is the
# capture's file.
_DURING_A_CAPTURE = f"x = $(touch go; {_until('done')})\n@ print(repr(x))"


@pytest.mark.parametrize(
    "job",
    [
        pytest.param(
            f"( {_until('go')}; echo a; touch done ) &", id="a subshell, a command"
        ),
        pytest.param(
            "@ import os, subprocess, time\n"
            "@ def f(args):\n"
            "    while not os.path.exists('go'):\n"
            "        time.sleep(.01)\n"
            "    $ echo a\n"
            "    $ touch done\n"
            "@ aliases['f'] = f\n"
            "f &",
            id="a function alias, a command",
        ),
    ],
)
def test_a_job_does_not_write_into_a_later_capture(xoxo, job: str) -> None:  # type: ignore[no-untyped-def]
    result = xoxo("-c", f"{job}\n{_DURING_A_CAPTURE}")

    assert (result.stdout, result.stderr, result.returncode) == ("a\n''\n", "", 0)


def test_a_job_does_not_read_the_shells_stdin(xoxo) -> None:  # type: ignore[no-untyped-def]
    code = f"( cat; touch done ) &\n{_until('done')}\necho then\ncat"
    result = xoxo("-c", code, stdin="typed\n")

    assert (result.stdout, result.returncode) == ("then\ntyped\n", 0)


def test_a_redirection_of_the_jobs_stdin_is_kept(xoxo) -> None:  # type: ignore[no-untyped-def]
    code = f"echo in > f\n( cat; touch done ) < f &\n{_until('done')}"
    result = xoxo("-c", code)

    assert (result.stdout, result.returncode) == ("in\n", 0)


# The job writes before the shell does: each at its own offset, the shell's line
# would cover the job's.
_JOB_THEN_SHELL = f"( echo job; touch done ) &\n{_until('done')}\necho shell\n"


def test_a_job_and_the_shell_share_a_file_that_is_stdout(xoxo, tmp_path) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "s.xo").write_text(_JOB_THEN_SHELL)
    result = xoxo("-c", "@ import sys\n@(sys.executable) -m xoxo s.xo > log\ncat log")

    assert (result.stdout, result.returncode) == ("job\nshell\n", 0)


def test_a_job_starts_when_stdout_is_a_socket(xoxo, tmp_path) -> None:  # type: ignore[no-untyped-def]
    """A socket cannot be opened by its `/dev/fd` path."""
    (tmp_path / "s.xo").write_text(_JOB_THEN_SHELL)
    code = (
        "@ import socket, subprocess, sys\n"
        "@ ours, theirs = socket.socketpair()\n"
        "@ subprocess.run([sys.executable, '-m', 'xoxo', 's.xo'], stdout=theirs,"
        " check=True)\n"
        "@ theirs.close()\n"
        "@ print(ours.makefile().read(), end='')"
    )
    result = xoxo("-c", code)

    assert (result.stdout, result.stderr, result.returncode) == ("job\nshell\n", "", 0)


def test_ten_jobs_leave_no_descriptor_open(xoxo) -> None:  # type: ignore[no-untyped-def]
    jobs = "".join(f"( touch done{i} ) &\n{_until(f'done{i}')}\n" for i in range(10))
    code = (
        "@ import os, threading, time\n"
        "@ def settle():\n"
        "    while threading.active_count() > 1:\n"
        "        time.sleep(.01)\n"
        "@ def count(): return len(os.listdir('/dev/fd'))\n"
        f"( touch first ) &\n{_until('first')}\n"
        "@ settle()\n"
        "@ before = count()\n"
        f"{jobs}"
        "@ settle()\n"
        # Xonsh may still hold the files of one ended job: a leak is one per job or more.
        "@ print(count() - before <= 3)"
    )
    result = xoxo("-c", code)

    assert (result.stdout, result.returncode) == ("True\n", 0), result.stderr


def test_a_background_pipeline_ends_while_nothing_polls_it(xoxo) -> None:  # type: ignore[no-untyped-def]
    result = xoxo("-c", "sleep 0.2 | cat &\nsleep 1\njobs")

    assert (result.stdout, result.stderr, result.returncode) == ("", "", 0)
