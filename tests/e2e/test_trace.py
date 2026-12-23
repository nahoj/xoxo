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
    assert done.stdout == "s.xo:2:trace color true\ns.xo:3:echo hi\nhi\n"


# (id, source of `xoxo -c`, stdout)
SOURCES = [
    (
        "set -x, a loop, set +x",
        'echo a\nset -x\nfor v in ["b", "c"]:\n    $ echo $v\nset +x\necho d\n',
        'a\n<string>:3:for v in ["b", "c"]:\n<string>:4:    $ echo $v\nb\n'
        '<string>:3:for v in ["b", "c"]:\n<string>:4:    $ echo $v\nc\n'
        '<string>:3:for v in ["b", "c"]:\n<string>:4:    $ echo $v\n'
        "<string>:5:set +x\nd\n",
    ),
    (
        "trace on and trace off alone",
        "trace on\necho a\ntrace off\necho b\n",
        "<string>:2:echo a\na\n<string>:3:trace off\nb\n",
    ),
    (
        "a function defined before, on one line too",
        "def f():\n    $ echo f\ndef g(): $ echo g\nset -x\nf()\ng()\n",
        "<string>:5:f()\n<string>:2:    $ echo f\nf\n"
        "<string>:6:g()\n<string>:3:def g(): $ echo g\ng\n",
    ),
]


@pytest.mark.parametrize(
    ("source", "out"), [row[1:] for row in SOURCES], ids=[row[0] for row in SOURCES]
)
def test_trace_of_a_command_string(xoxo, source: str, out: str) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", source)
    assert (done.returncode, done.stderr, done.stdout) == (0, "", out)


def test_the_lines_of_a_subshell_stage_are_traced(xoxo) -> None:  # type: ignore[no-untyped-def]
    # each line of it is a lambda, run in the stage's thread: its trace goes to the
    # stage's output
    done = xoxo("-c", "set -x\n(\n  echo a\n  echo b\n) | cat\n")
    assert (done.returncode, done.stderr) == (0, "")
    assert "<string>:3:  echo a\na\n<string>:4:  echo b\nb\n" in done.stdout


def test_code_that_python_makes_under_the_same_name_is_not_traced(xoxo) -> None:  # type: ignore[no-untyped-def]
    # `dataclasses` compiles the methods as `<string>`, with its own line numbers
    done = xoxo(
        "-c",
        "from dataclasses import dataclass\nset -x\n@dataclass\nclass A:\n"
        "    x: int = 1\nprint(A() == A())\n",
    )
    assert (done.returncode, done.stderr) == (0, "")
    traced = done.stdout.splitlines()
    assert traced[-2:] == ["<string>:6:print(A() == A())", "True"]
    lines = {line.split(":")[1] for line in traced[:-1]}
    assert lines == {"3", "4", "5", "6"}


def test_the_functions_of_a_file_are_not_traced(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    # as a prompt function of rc.xo, which would print at each prompt
    (tmp_path / "f.xo").write_text("def f():\n    $ echo f\n")
    done = xoxo("-c", "source-xoxo f.xo\nset -x\nf()\n")
    assert (done.returncode, done.stderr, done.stdout) == (0, "", "<string>:3:f()\nf\n")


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
    assert capfd.readouterr().out == (
        "<xoxo-3>:1:echo a\na\n"
        "<xoxo-4>:1:f()\n<xoxo-1>:1:def f(): $ echo f\nf\n"
        "<xoxo-5>:1:set +x\nb\n"
    )
