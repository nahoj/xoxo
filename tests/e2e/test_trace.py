"""``trace on`` and `set -x`: a script file (xonsh's tracer, which prints each line as a
list of pygments tokens: it used to be printed as that list), and the sources that are
not files (``interpreter.line_trace``)."""

from pathlib import Path

import pytest

from tests.e2e.test_repl import CTRL_D, ENTER, repl, session  # noqa: F401
from xoxo.interpreter import line_trace
from xoxo.interpreter.builtins import define_builtins
from xoxo.runtime import Session

pytestmark = pytest.mark.e2e


def test_trace_prints_text_not_a_token_list(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    script = tmp_path / "s.xo"
    script.write_text("trace on\ntrace color true\necho hi\n")
    done = xoxo(str(script))
    assert done.returncode == 0, done.stderr
    # Not a terminal: no escape sequences, whatever `trace color` says.
    assert done.stderr == "s.xo:2:trace color true\ns.xo:3:echo hi\n"
    assert done.stdout == "hi\n"


# (id, source of `xoxo -c`, stdout, stderr: the trace)
SOURCES = [
    (
        "set -x, a loop, set +x",
        'echo a\nset -x\nfor v in ["b", "c"]:\n    $ echo $v\nset +x\necho d\n',
        "a\nb\nc\nd\n",
        '<string>:3:for v in ["b", "c"]:\n<string>:4:    $ echo $v\n'
        '<string>:3:for v in ["b", "c"]:\n<string>:4:    $ echo $v\n'
        '<string>:3:for v in ["b", "c"]:\n<string>:4:    $ echo $v\n'
        "<string>:5:set +x\n",
    ),
    (
        "trace on and trace off alone",
        "trace on\necho a\ntrace off\necho b\n",
        "a\nb\n",
        "<string>:2:echo a\n<string>:3:trace off\n",
    ),
    (
        "a function defined before, on one line too",
        "def f():\n    $ echo f\ndef g(): $ echo g\nset -x\nf()\ng()\n",
        "f\ng\n",
        "<string>:5:f()\n<string>:2:    $ echo f\n"
        "<string>:6:g()\n<string>:3:def g(): $ echo g\n",
    ),
]


@pytest.mark.parametrize(
    ("source", "out", "err"),
    [row[1:] for row in SOURCES],
    ids=[row[0] for row in SOURCES],
)
def test_trace_of_a_command_string(xoxo, source: str, out: str, err: str) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", source)
    assert (done.returncode, done.stdout, done.stderr) == (0, out, err)


@pytest.mark.parametrize("name", ["<string>", "s.xo"], ids=["-c", "a file"])
def test_the_value_of_a_capture_has_no_trace(xoxo, tmp_path: Path, name: str) -> None:  # type: ignore[no-untyped-def]
    source = "set -x\ny = $(\n    echo a\n    echo b\n)\nprint(repr(y))\n"
    (tmp_path / "s.xo").write_text(source)
    done = xoxo("-c", source) if name == "<string>" else xoxo(name)
    assert (done.returncode, done.stdout) == (0, "'a\\nb'\n")
    assert f"{name}:3:    echo a\n" in done.stderr


def test_the_lines_of_a_subshell_stage_are_traced(xoxo) -> None:  # type: ignore[no-untyped-def]
    # each line of it is a lambda, run in the stage's thread: its trace does not go
    # down the pipe
    done = xoxo("-c", "set -x\n(\n  echo a\n  echo b\n) | cat\n")
    assert (done.returncode, done.stdout) == (0, "a\nb\n")
    assert "<string>:3:  echo a\n<string>:4:  echo b\n" in done.stderr


def test_code_that_python_makes_under_the_same_name_is_not_traced(xoxo) -> None:  # type: ignore[no-untyped-def]
    # `dataclasses` compiles the methods as `<string>`, with its own line numbers
    done = xoxo(
        "-c",
        "from dataclasses import dataclass\nset -x\n@dataclass\nclass A:\n"
        "    x: int = 1\nprint(A() == A())\n",
    )
    assert (done.returncode, done.stdout) == (0, "True\n")
    traced = done.stderr.splitlines()
    assert traced[-1] == "<string>:6:print(A() == A())"
    lines = {line.split(":")[1] for line in traced}
    assert lines == {"3", "4", "5", "6"}


def test_the_functions_of_a_file_are_not_traced(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    # as a prompt function of rc.xo, which would print at each prompt
    (tmp_path / "f.xo").write_text("def f():\n    $ echo f\n")
    done = xoxo("-c", "source-xoxo f.xo\nset -x\nf()\n")
    assert (done.returncode, done.stdout, done.stderr) == (0, "f\n", "<string>:3:f()\n")


def test_trace_stays_on_at_the_prompt_until_set_plus_x(
    repl,  # noqa: F811
    session: Session,  # noqa: F811
    capfd: pytest.CaptureFixture[str],
) -> None:  # type: ignore[no-untyped-def]
    define_builtins(session, session.backend)
    shell, pipe = repl
    inputs = ["def f(): $ echo f", "set -x", "echo a", "f()", "set +x", "echo b"]
    pipe.send_text("".join(f"{text}{ENTER}" for text in inputs) + CTRL_D)
    try:
        shell.run()
    finally:
        line_trace.switch(False)
    captured = capfd.readouterr()
    assert captured.out == "a\nf\nb\n"
    assert captured.err == (
        "<xoxo-3>:1:echo a\n"
        "<xoxo-4>:1:f()\n<xoxo-1>:1:def f(): $ echo f\n"
        "<xoxo-5>:1:set +x\n"
    )
