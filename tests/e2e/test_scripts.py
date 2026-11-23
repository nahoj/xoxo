"""`xoxo -c` and `xoxo FILE` as subprocesses with real commands."""

import contextlib
import os
import re
import select
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests.cases import PURE_U
from tests.conftest import STATE_VARS

pytestmark = pytest.mark.e2e


# a function alias that says which thread runs it (T21.6)
FUNC_THREAD = (
    "import threading\n"
    'def f(args): return str(threading.current_thread() is threading.main_thread()) + "\\n"\n'
    'aliases["f"] = f\n'
)


# (code, expected stdout, expected exit status)
COMMANDS = [
    ("echo hi | tr a-z A-Z", "HI\n", 0),
    ("echo a; echo b | cat", "a\nb\n", 0),
    ("echo one\n\n# comment\necho two # trailing", "one\ntwo\n", 0),
    ("true", "", 0),
    ("false", "", 1),
    ("true; false", "", 1),
    ("false; echo not-reached", "", 1),  # a failed command stops a script
    ("false || true", "", 0),
    ("false && echo not-reached", "", 1),
    ("sh -c 'exit 7'; echo not-reached", "", 7),
    ("exit 3", "", 3),
    ("exit 3; echo not-reached", "", 3),
    ("echo before; exit 4", "before\n", 4),
    ("echo a | grep b", "", 1),
    ('if $ test -d /: print("yes")', "yes\n", 0),
    ("echo $(echo a b)", "a b\n", 0),
    ("n = $(printf '3\\n\\n')\n@ print(n * 2)", "33\n", 0),
    ('echo "[$(echo x; echo y)]"', "[x\ny]\n", 0),
    (
        'if $ test -d /nope: print("yes")\nelse: print("no")',
        "no\n",
        0,
    ),  # T21.11: the `if` ended normally
    ('@ x = "hi" |$ (cat; echo z) |> .split()\n@ print(x)', "['hi', 'z']\n", 0),
    ("x = $(false)", "", 1),  # `$(…)` raises: the script stops with its status
    ("![false]\necho $LAST_RETURN_CODE", "1\n", 0),  # `![…]` never raises
    (
        "r = ![-o echo a; false\n  echo b]\n@ print(repr(r.out), r.returncode)",
        "'a\\nb\\n' 0\n",
        0,
    ),
    ("r = ![cd /; false]\n@ print(r.returncode)\npwd", "1\n/\n", 0),  # no subshell
    # `{ L }` and `${ L }` (2026-11-22): the current context
    ("{ cd /; echo a\n  echo b } > /dev/null; pwd; (cd /tmp); pwd", "/\n/\n", 0),
    ("{ echo a; false; }; echo not-reached", "a\n", 1),  # checked as a group is
    ("{ exit 4; }; echo not-reached", "", 4),
    (
        'x = ${ cd /; pwd; }\n@ print(repr(x))\npwd\necho "<${ echo a; }>" ${ echo b }/c',
        "'/'\n/\n<a> b/c\n",
        0,
    ),
    ('@ print(${ printf "a\\nb" }.splitlines())', "['a', 'b']\n", 0),
    ('@ v = "hi" |$ { cat; echo z } |> .split()\n@ print(v)', "['hi', 'z']\n", 0),
    (
        "import subprocess\ntry:\n    x = $(-e sh -c 'echo x; exit 3')\n"
        "except subprocess.CalledProcessError as e:\n"
        "    print(e.returncode, e.cmd, e.output, $LAST_RETURN_CODE)",
        "3 sh -c 'echo x; exit 3' x\n 3\n",  # `e.output` holds the text
        0,  # T21.11: the `try` ended normally, a P statement: `$?` is reset
    ),
    ('print(1, 2, sep = "-")', "1-2\n", 0),  # a keyword argument is no assignment
    ('print("hi")', "hi\n", 0),  # a first word with `(` is Python
    ("import os; print(os.sep)", "/\n", 0),
    ("@ x = 3; print(x)", "3\n", 0),
    ("@ if True: $ echo hi", "hi\n", 0),  # `@ ` before a compound header (S§2)
    ("if True: @ if True: print(1)", "1\n", 0),
    ('@ for f in ["a"]: $ echo @(f)', "a\n", 0),
    ("x = 0; match: int = 1; print(match)", "1\n", 0),  # a name (M10 review)
    ("echo a; echo b", "a\nb\n", 0),
    ("x = 2; print(x * 2); echo ok", "", 1),  # `echo ok` is Python after `;`: an error
    ("$ @thread echo hi", "", 127),  # xonsh's alias is removed
    ("@thread echo hi", "", 1),  # an error with a hint
    ("echo e> f", "", 1),
    ("(false; echo in) || echo not-reached", "in\n", 0),
    ("echo a && (false; echo not-reached)", "a\n", 1),
    # string aliases are xoxo U (T21.3, S§13.1)
    ('aliases["ll"] = "echo a b"\nll c', "a b c\n", 0),
    ('aliases["g"] = "echo x | tr x y"\ng | tr y z', "z\n", 0),
    ('aliases["g"] = "echo x | tr x y"\ng q 2> /dev/null', "", 1),  # bash's reading
    ('n = 3\naliases["e"] = "echo @(n)"\ne', "3\n", 0),  # the top level's `n`
    ('aliases["bad"] = "ls )"', "", 1),
    ('aliases["h"] = "echo ${HOME:-x}"\nh | wc -l', "1\n", 0),
    ('aliases["l"] = "command ls -d /"\nl', "/\n", 0),
    ('aliases["x"] = ["echo", "$HOME"]\nx', "$HOME\n", 0),  # list words are literal
    ('aliases["ls"] = "ls -d"\nls /', "/\n", 0),  # no recursion
    (
        'aliases["ll"] = "echo a b"\nll &\n@ print(!(ll).wait().returncode)',
        "a b\na b\n0\n",
        0,
    ),
    ('aliases["ll"] = "echo a b"\nx = $(ll)\n@ print(x)', "a b\n", 0),
    ('aliases["g2"] = "tr a b"\n@ "abc" |$ g2', "bbc\n", 0),
    ('aliases["ll"] = "echo a b"\ncommand -v ll', "alias ll='echo a b'\n", 0),
    # xonsh's `which` joins the items of a non-callable entry (T22.0b)
    ("alias ll='ls -la'\nwhich ll", "ls -la\n", 0),
    ("alias psg='ps aux | grep'\nwhich psg", "ps aux | grep\n", 0),
    ("alias ll='ls -la'\nwhich -s ll 2> /dev/null", "", 1),
    (
        'aliases["ll"] = "echo a b"\n@ print(type(aliases["ll"]).__name__, aliases["ll"])',
        "TextAlias echo a b\n",
        0,
    ),
    ('aliases["foo"] = "foo -x"\nfoo 2> /dev/null', "", 127),
    ('aliases["v"] = "A=1 env"\nB=2 v | grep "^[AB]="', "A=1\nB=2\n", 0),
    # an alias of several commands runs as a group `{ L }` (T21.4)
    ('aliases["up"] = "cd / && pwd"\nup\npwd', "/\n/\n", 0),
    ('aliases["ab"] = "echo a && echo b"\nab > f\ncat f', "a\nb\n", 0),
    ('aliases["up"] = "cd / && pwd"\nx = $(up)\n@ print(x)', "/\n", 0),
    ('aliases["up"] = "cd / && pwd"\n@ print(![-o up].out)', "/\n\n", 0),
    (
        'aliases["up"] = "cd / && ls"\nup -d x 2> /dev/null',
        "",
        2,
    ),  # `ls -d x`: no such file
    ('aliases["t"] = "(echo a)"\nt x 2> /dev/null', "", 2),  # takes no words
    ('aliases["up"] = "cd / && pwd"\nup | cat 2> /dev/null', "", 2),
    ('aliases["up"] = "cd / && pwd"\nup 2> /dev/null &', "", 2),
    ('aliases["up"] = "cd / && pwd"\n@ print(!(up))\n', "", 2),
    (
        'aliases["t2"] = "printenv X; printenv X"\nX=1 t2\nprintenv X || echo unset',
        "1\n1\nunset\n",
        0,
    ),
    ('aliases["ls"] = "ls -d / && echo ok"\nls', "/\nok\n", 0),
    ('aliases["q"] = "exit 3"\nq\necho not-reached', "", 3),
    ('aliases["f"] = "false && true"\nf\necho after', "", 1),
    ('aliases["a"] = "echo 1; echo 2"\naliases["b"] = "a"\nb', "1\n2\n", 0),
    # function aliases alone run on the main thread (T21.6, decision 137)
    (FUNC_THREAD + "f", "True\n", 0),
    (FUNC_THREAD + "x = $(f)\n@ print(x)", "True\n", 0),
    (FUNC_THREAD + "f > o\ncat o", "True\n", 0),
    (FUNC_THREAD + '@ "x" |$ f', "True\n", 0),
    (FUNC_THREAD + "f | cat", "False\n", 0),
    (FUNC_THREAD + "x = $(f | cat)\n@ print(x)", "False\n", 0),
    (
        'def f(args): $ sh -c "readlink /proc/self/fd/1"\naliases["f"] = f\nf > o\n'
        "basename $(cat o)",
        "o\n",
        0,
    ),  # the commands it runs follow its redirections (the file's own name)
    (
        "import os\ndef mkcd(args): os.makedirs(args[0]); os.chdir(args[0])\n"
        'aliases["mkcd"] = mkcd\nmkcd d/e\nbasename $(pwd)',
        "e\n",
        0,
    ),
    (
        'import os\nos.makedirs("d/sub")\nos.chdir("d")\ncd sub\n'
        "basename $PWD\nbasename $(dirname $PWD)",
        "sub\nd\n",
        0,
    ),  # T21.10: `cd` after a bare os.chdir
    (
        "import os\ndef mkcd(args): os.makedirs(args[0]); os.chdir(args[0])\n"
        'aliases["mkcd"] = mkcd\nmkcd d\nmkdir sub\ncd sub\n'
        "basename $(dirname $PWD)",
        "d\n",
        0,
    ),
    (
        "mkdir r\nln -s r l\ncd l\n( cd / )\nbasename $PWD\nx = $(cd /)\nbasename $PWD",
        "l\nl\n",
        0,
    ),  # the subshell restores the logical path
    ('import os\nos.makedirs("d")\nos.chdir("d")\nbasename $PWD', "d\n", 0),
    (
        'import os\n$PWD = "/"\n@ print($PWD == os.getcwd())',
        "True\n",
        0,
    ),  # decision 143: the next read of `$PWD` syncs it back
    (
        'import os\nos.makedirs("d")\nos.chdir("d")\n@ print(os.path.basename($PWD))',
        "d\n",
        0,
    ),
    (
        'import os\nos.makedirs("d")\nos.chdir("d")\nprintenv PWD | xargs basename',
        "d\n",
        0,
    ),  # T23.0b: a child gets the real `$PWD`
    (
        'import os\nfor n in ["a", "b"]: os.makedirs(n); os.chdir(n); $ basename $PWD',
        "a\nb\n",
        0,
    ),
    ("![false]\nx = 1", "", 0),  # T21.11: a P statement resets `$?`
    ("x = 1\n![false]", "", 1),
    ("![false]\nprint($?)\nprint($?)", "<returncode=1>\n<returncode=0>\n", 0),
    ('def f(args): return None\naliases["f"] = f\nf', "", 0),
    ('def f(args): return 3\naliases["f"] = f\nf', "", 3),
    ('def f(args): return "out\\n"\naliases["f"] = f\nf', "out\n", 0),
    (
        'def f(args): return ("o\\n", "e\\n")\naliases["f"] = f\nf 2> /dev/null',
        "o\n",
        0,
    ),
    (
        'def f(args): return ("o\\n", "e\\n", 4)\naliases["f"] = f\nf 2> /dev/null',
        "o\n",
        4,
    ),
    ('def f(args, stdin): return repr(stdin)\naliases["f"] = f\nf', "None", 0),
    (
        'def f(args, stdin): return stdin.read()\naliases["f"] = f\necho hi > i\nf < i',
        "hi\n",
        0,
    ),
    (
        'def f(args, stdin): return stdin.read()\naliases["f"] = f\n@ "yo" |$ f',
        "yo\n",
        0,
    ),
    ('def f(args, stack): return repr(stack)\naliases["f"] = f\nf', "None", 0),
    (
        'def f(args): raise ValueError("bad")\naliases["f"] = f\n'
        "f 2> /dev/null\necho not-reached",
        "",
        1,
    ),
    (
        'def f(args): raise ValueError("bad")\naliases["f"] = f\n'
        "f 2>&1 | grep -c 'Exception in thread'",
        "0\n",
        1,
    ),
    (
        'def f(args): raise ValueError("bad")\naliases["f"] = f\n'
        "f 2>&1 | grep -c '^ValueError: bad'",
        "1\n",
        0,
    ),
    (
        'def myls(args):\n    print("hi", args)\n    $ ls -d @(args)\naliases["ls"] = myls\nls /',
        "hi ['/']\n/\n",
        0,
    ),
    (
        'def myls(args):\n    print("hi", args)\n    $ ls -d @(args)\naliases["ls"] = myls\nls / | cat',
        "hi ['/']\n/\n",
        0,
    ),
    (
        'def myls(args):\n    print("hi", args)\n    $ ls -d @(args)\naliases["ls"] = myls\nx = !(ls /)\nx.wait()',
        "hi ['/']\n/\n",
        0,
    ),
    (
        "import os\nos.makedirs($HOME, exist_ok=True)\n"
        'def myls(args):\n    open($HOME + "/n", "a").write("x")\n    $ ls -d @(args)\n'
        'aliases["ls"] = myls\nls / &\nsleep 1\nprint(open($HOME + "/n").read())',
        "/\nx\n",
        0,
    ),
    (
        'def mycd(args):\n    print("mycd")\n    $ cd @(args)\naliases["cd"] = mycd\ncd /tmp; pwd',
        "mycd\n/tmp\n",
        0,
    ),
    (
        'def mycd(args):\n    print("mycd")\n    $ command cd @(args)\naliases["cd"] = mycd\ncd /tmp; pwd',
        "mycd\n/tmp\n",
        0,
    ),
    ("alias cd='cd /tmp && pwd'\ncd", "/tmp\n", 0),
    ('def cd(args): print("mine", args)\naliases["cd"] = cd\ncd x', "mine ['x']\n", 0),
    ('def f(args): $ false\naliases["f"] = f\nf 2> /dev/null\necho no', "", 1),
    (
        'def f(args): print(args)\naliases["f"] = f\naliases["g"] = "f 1"\ng 2',
        "['1', '2']\n",
        0,
    ),
]


@pytest.mark.parametrize(("code", "stdout", "status"), COMMANDS)
def test_dash_c(xoxo, code: str, stdout: str, status: int) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", code)
    assert (done.stdout, done.returncode) == (stdout, status), done.stderr


def test_home_and_variables(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    home = str(tmp_path / "home")
    assert xoxo("-c", "echo $HOME").stdout == f"{home}\n"
    assert xoxo("-c", 'echo "$HOME/x" ~ ~/x').stdout == f"{home}/x {home} {home}/x\n"
    assert xoxo("-c", "echo ${NOPE_XOXO:-dflt}").stdout == "dflt\n"
    assert xoxo("-c", 'false || echo $? "rc=$?"').stdout == "1 rc=1\n"
    assert xoxo("-c", "echo --prefix=~/x a=~").stdout == f"--prefix={home}/x a={home}\n"


# (code, stdout): quoting and escapes reach the program as written
QUOTING = [
    ("echo 'a  b' \"c  d\" e\\ \\ f", "a  b c  d e  f\n"),
    ("echo a'b'\"c\"d", "abcd\n"),
    ('echo "" x', " x\n"),
    ("printf '[%s]' ''; echo", "[]\n"),
    ("echo '$HOME' \\$HOME \"\\$HOME\"", "$HOME $HOME $HOME\n"),
    ("echo '*' \\* \"*\" \\~x", "* * * ~x\n"),
    ("echo a\\\nb", "ab\n"),
    ("echo '''a\nb'''", "a\nb\n"),
    ("echo user@host HEAD~3", "user@host HEAD~3\n"),
    ("sh -c 'echo $0' 'x y'", "x y\n"),
]


@pytest.mark.parametrize(("code", "stdout"), QUOTING)
def test_quoting(xoxo, code: str, stdout: str) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", code)
    assert (done.stdout, done.returncode) == (stdout, 0), done.stderr


def test_env_prefix(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "FOO=bar sh -c 'echo $FOO'; A=1 B=\"x y\" sh -c 'echo $A $B'")
    assert (done.stdout, done.returncode) == ("bar\n1 x y\n", 0), done.stderr
    done = xoxo("-c", "FOO=bar true; sh -c 'echo [$FOO]'")
    assert done.stdout == "[]\n"  # the prefix is for that command only
    done = xoxo("-c", "FOO=~/*.zzz sh -c 'echo $FOO'")
    assert done.stdout == f"{tmp_path / 'home'}/*.zzz\n"  # a tilde, but no glob


def test_glob(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    for name in ("b.py", "a.py", "c.txt", ".h.py"):
        (tmp_path / name).write_text("")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "d.py").write_text("")
    assert xoxo("-c", "echo *.py").stdout == "a.py b.py\n"
    assert xoxo("-c", "echo */*.py **/*.py").stdout == "sub/d.py a.py b.py sub/d.py\n"
    assert xoxo("-c", "echo '*.py' \"*.py\"").stdout == "*.py *.py\n"
    assert xoxo("-c", "echo [ab].py ?.txt").stdout == "a.py b.py c.txt\n"


def test_expansion_errors_are_one_line_with_status_1(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "echo *.zzz; echo not-reached")
    assert (done.stdout, done.returncode) == ("", 1)
    assert done.stderr.splitlines() == [
        '  File "<string>", line 1',
        "    echo *.zzz; echo not-reached",
        "         ^^^^^",
        "xoxo: no match for '*.zzz'",
    ]
    done = xoxo("-c", "echo $NOPE_XOXO")
    assert done.stdout == ""
    assert done.stderr.splitlines()[-1] == "xoxo: $NOPE_XOXO is not set"
    assert done.returncode == 1


def test_output_redirections(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "home").mkdir()
    done = xoxo("-c", "echo one > out; echo two >> out; echo three > 'a b'; cat out")
    assert (done.stdout, done.returncode) == ("one\ntwo\n", 0), done.stderr
    assert (tmp_path / "a b").read_text() == "three\n"
    done = xoxo("-c", "echo x > $HOME/h; echo y >> ~/h; cat ~/h")
    assert done.stdout == "x\ny\n", done.stderr


def test_error_and_both_redirections(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    both = "sh -c 'echo o; echo e >&2'"
    done = xoxo("-c", f"{both} 2> err; {both} 2>> err; {both} &> all; {both} &>> all")
    assert done.stdout == "o\no\n"  # stderr went to the file, stdout to the terminal
    assert (tmp_path / "err").read_text() == "e\ne\n"
    assert (tmp_path / "all").read_text().splitlines().count("o") == 2
    assert (tmp_path / "all").read_text().splitlines().count("e") == 2


def test_stderr_merged_into_a_pipe(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "sh -c 'echo o; echo e >&2' 2>&1 | tr a-z A-Z")
    assert (done.stdout, done.returncode) == ("O\nE\n", 0), done.stderr
    done = xoxo("-c", "sh -c 'echo o' 1>&2")
    assert (done.stdout, done.stderr) == ("", "o\n")


def test_input_redirections(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "in").write_text("b\na\n")
    done = xoxo("-c", 'sort < in > sorted; cat sorted; cat <<< "a b"; wc -l < in')
    assert (done.stdout, done.returncode) == ("a\nb\na b\n2\n", 0), done.stderr
    done = xoxo("-c", "tr a-z A-Z <<< $HOME/x | tr -d /")
    assert done.stdout.endswith("X\n")


def test_redirection_errors_are_one_line_with_status_1(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "a.log").write_text("")
    (tmp_path / "b.log").write_text("")
    done = xoxo("-c", "echo hi > *.log; echo not-reached")
    assert (done.stdout, done.returncode) == ("", 1)
    assert done.stderr.splitlines()[-1] == (
        "xoxo: redirection target: expands to 2 words, expected one"
    )
    done = xoxo("-c", "echo hi > /nonexistent/x")
    assert done.stderr.splitlines()[-1] == (
        "xoxo: /nonexistent/x: no such file or directory"
    )
    assert done.returncode == 1
    done = xoxo("-c", "cat < nope")
    assert done.stderr.splitlines()[-1] == "xoxo: nope: no such file or directory"
    assert done.returncode == 1


def test_bang_inverts_the_status(xoxo) -> None:  # type: ignore[no-untyped-def]
    assert xoxo("-c", "! false; echo $?").stdout == "0\n"
    assert xoxo("-c", "! true; echo $?").stdout == "1\n"
    done = xoxo("-c", "! false")
    assert (done.stdout, done.returncode) == ("", 0)
    done = xoxo("-c", "! true")
    assert done.returncode == 1
    assert xoxo("-c", "! grep -q x /dev/null; echo $?").stdout == "0\n"
    assert xoxo("-c", "! echo hi | cat").stdout == "hi\n"


def test_pipe_and(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "sh -c 'echo e >&2' |& tr a-z A-Z")
    assert (done.stdout, done.stderr, done.returncode) == ("E\n", "", 0)
    done = xoxo("-c", "sh -c 'echo o; echo e >&2' |& sort")
    assert done.stdout == "e\no\n"
    done = xoxo("-c", "sh -c 'echo e >&2' | cat")  # a plain pipe leaves stderr alone
    assert (done.stdout, done.stderr) == ("", "e\n")


def test_a_glob_cannot_be_a_command(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "*.py")
    assert done.returncode == 1
    assert done.stderr.splitlines()[-1] == "xoxo: a glob cannot be a command name"


def test_a_command_in_a_block_gets_the_dollar_hint(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "for i in range(2): echo hi")
    assert done.returncode == 1
    assert "invalid syntax" in done.stderr
    assert "hint: prefix with `$ ` to run it as a command" in done.stderr


def test_listing_pipeline(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    for name in ("a.py", "b.py", "c.txt"):
        (tmp_path / name).write_text("")
    done = xoxo("-c", "ls -la | grep py")
    assert done.returncode == 0
    lines = done.stdout.splitlines()
    assert [line.split()[-1] for line in lines] == ["a.py", "b.py"]


def test_command_not_found(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "xoxo-no-such-command")
    assert done.returncode == 127
    assert "xoxo-no-such-command" in done.stderr


def test_bash_arithmetic_is_a_syntax_error_with_the_python_form(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "echo $((1+2))")
    assert done.returncode == 1
    assert "xoxo: `$((…))` is bash's arithmetic" in done.stderr
    assert "hint: arithmetic is Python's: `@(n + 1)`" in done.stderr


def test_a_name_that_reads_as_arithmetic_still_gets_a_hint(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "$ 1+2")
    assert done.returncode == 127
    lines = done.stderr.splitlines()
    assert lines[0] == "xoxo: 1+2: command not found"
    assert lines[1] == "hint: arithmetic is Python's: `@(1+2)`"


def test_a_capture_runs_in_a_subshell(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "echo $(cd /; pwd) $(pwd) $(FOO=1 env | grep FOO)")
    assert done.stdout == f"/ {tmp_path.resolve()} FOO=1\n", done.stderr


def test_the_e2e_scenario_of_e5(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "echo ok\n@ x = $(echo a) + undefined_é")
    assert done.returncode == 1
    lines = done.stderr.splitlines()
    assert "    @ x = $(echo a) + undefined_é" in lines
    caret = lines[lines.index("    @ x = $(echo a) + undefined_é") + 1]
    assert (caret.index("^"), caret.count("^")) == (4 + len("@ x = $(echo a) + "), 11)


def test_a_failed_capture_is_an_error(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "echo before\n@ x = $(false)\necho not-reached")
    assert (done.stdout, done.returncode) == ("before\n", 1)
    assert "exit status 1" in done.stderr


def test_syntax_error_is_rendered(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "echo ok\n! (a)")
    assert done.returncode == 1
    assert done.stdout == ""  # nothing runs when the source does not compile
    assert done.stderr.splitlines() == [
        '  File "<string>", line 2',
        "    ! (a)",
        "      ^",
        "xoxo: `! ( … )`: not implemented yet",
    ]


def test_brace_expansion(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "echo f{,.bak} {1..3} {a,b}{1,2}; x = $(echo {a,b}); print(x)")
    assert (done.stdout, done.returncode) == (
        "f f.bak 1 2 3 a1 a2 b1 b2\na b\n",
        0,
    ), done.stderr


# (source, stdout): in a directory holding a.py and b.py, HOME another directory.
# echo prints the words on one line.
BRACE_RUNS = [
    ("echo f{,.bak} {1..3} {a,b}{1,2}", "f f.bak 1 2 3 a1 a2 b1 b2\n"),
    ("echo {a,b{c,d}}", "a bc bd\n"),
    ("echo {a,'b,c'}", "a b,c\n"),
    ('echo {a,"x}"}', "a x}\n"),
    ("echo \\{a,b\\} \"{a,b}\" '{a,b}'", "{a,b} {a,b} {a,b}\n"),
    ("echo a\\b{x,y}", "a\\bx a\\by\n"),
    ("echo {a,b}\\} x\\{", "a} b} x{\n"),  # an unmatched brace is escaped (2026-11-22)
    ("echo \\{a,b", "{a,b\n"),
    ("echo a\\}b {} {x} HEAD@{1}", "a}b {} {x} HEAD@{1}\n"),
    ("echo find . -exec rm {} \\;", "find . -exec rm {} ;\n"),
    ("echo {$HOME,y}", "{home} y\n"),
    ("echo {a,$(echo b,c)}", "a b,c\n"),
    ("@ xs = ['p', 'q']\necho @(xs){a,b}", "pa qa pb qb\n"),
    ("echo ~/{a,b}", "{home}/a {home}/b\n"),
    ("echo {~,/tmp}/x", "{home}/x /tmp/x\n"),
    ("echo --prefix={~/a,b}", "--prefix={home}/a --prefix=b\n"),
    ("echo {*.py,README}", "a.py b.py README\n"),
    ("echo *.{py,md}", "a.py b.py\n"),  # a miss is dropped
    ("echo *.{md,py}", "a.py b.py\n"),
    ("from xoxo.config import config; config.failglob = False\necho *.{py,md}", "a.py b.py *.md\n"),  # without failglob, literal
    ("from xoxo.config import config; config.failglob = False\necho *.{zz,yy} {*.md,plain}", "*.zz *.yy *.md plain\n"),
    ("shopt -u failglob\necho *.{zz,yy} *.md", "*.zz *.yy *.md\n"),  # shopt is the same switch
    ("echo *.{py,md} {*.md,plain,*.py}", "a.py b.py plain a.py b.py\n"),
    ("touch Q1 q2; echo [[:upper:]]*", "Q1\n"),  # bash's classes (decision 138)
    ("touch Q1 q2; echo [^a]*.py [[:alpha:]]*.py", "b.py a.py b.py\n"),
    ("touch Q1 q2; shopt -s nocaseglob; echo [[:upper:]]?", "Q1 q2\n"),
    ("touch .zz; shopt -s dotglob; echo .z*; echo *z", ".zz\n.zz\n"),
    ("mkdir a; touch a/x.py; echo {a,b}/*.{py,md}", "a/x.py\n"),
    ("echo {01..10}", "01 02 03 04 05 06 07 08 09 10\n"),
    ("echo {10..1..3} {-2..2} {a..e} {e..a..2}", "10 7 4 1 -2 -1 0 1 2 a b c d e e c a\n"),
    ("echo {1..a}", "{1..a}\n"),
    ("X={a,b} env | grep '^X='", "X={a,b}\n"),
    ("d = {1: 2}; print(d)", "{1: 2}\n"),
    ("a = 1; b = 2; s = {a, b}; print(sorted(s))", "[1, 2]\n"),
    ('x = 3; print(f"{x}")', "3\n"),
    ('@ x = 3; y = 4\necho @(f"{x},{y}")', "3,4\n"),
    ("echo @({1, 2})", "1 2\n"),
]  # fmt: skip


@pytest.mark.parametrize(("source", "expected"), BRACE_RUNS)
def test_brace_runs(xoxo, tmp_path: Path, source: str, expected: str) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "a.py").touch()
    (tmp_path / "b.py").touch()
    home = str(tmp_path / "home")
    done = xoxo("-c", source)
    assert (done.stdout, done.returncode) == (expected.replace("{home}", home), 0), (
        done.stderr
    )


# (source, message)
BRACE_ERRORS = [
    ("{ls,echo} x", "brace expansion cannot be a command name"),
    ("echo > {a,b}", "a redirection target is one word"),
    ("cat <<< {a,b}", "a redirection target is one word"),
]


@pytest.mark.parametrize(("source", "message"), BRACE_ERRORS)
def test_brace_errors(xoxo, tmp_path: Path, source: str, message: str) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "a.py").touch()
    done = xoxo("-c", source)
    assert done.returncode == 1
    assert done.stdout == ""
    assert message in done.stderr


def test_too_many_brace_words_is_rendered(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "echo ok\necho {1..2000}")
    assert done.returncode == 1
    assert done.stdout == ""
    assert done.stderr.splitlines() == [
        '  File "<string>", line 2',
        "    echo {1..2000}",
        "         ^^^^^^^^^",
        "xoxo: brace expansion gives more than 1000 words",
    ]


def test_script_file(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    script = tmp_path / "s.xo"
    script.write_text("echo one\necho two | tr a-z A-Z\nfalse\n")
    done = xoxo(str(script), "arg1", "--flag")
    assert (done.stdout, done.returncode) == ("one\nTWO\n", 1), done.stderr


def test_match_on_the_session_object(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    script = tmp_path / "m.xo"
    script.write_text(
        "match @.env.get('NOPE_X'):\n    case None:\n        print('unset')\n"
    )
    done = xoxo(str(script))
    assert (done.stdout, done.returncode) == ("unset\n", 0), done.stderr


def test_session_env_of_an_unset_name_is_a_plain_key_error(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", 'print(@.env["NOPE_X"])')
    assert done.returncode == 1
    assert done.stderr.rstrip().splitlines()[-1] == "KeyError: 'NOPE_X'"
    assert "xonsh" not in done.stderr


def test_script_syntax_error_names_the_file(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    script = tmp_path / "bad.xo"
    script.write_text("echo ok\n! (a)\n")
    done = xoxo(str(script))
    assert done.returncode == 1
    assert f'File "{script}", line 2' in done.stderr


def test_missing_script(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("nope.xo")
    assert done.returncode == 2
    assert "nope.xo" in done.stderr


def test_no_rc_is_accepted(xoxo) -> None:  # type: ignore[no-untyped-def]
    assert xoxo("--no-rc", "-c", "echo hi").stdout == "hi\n"


# --- SPEC §14, the lines that are pure Unix text (M3 exit) ---------------------------


@pytest.fixture
def stand_ins(tmp_path: Path) -> Path:
    """A directory of harmless `git`, `rg` and `ssh`: each prints what it got."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    scripts = {
        "git": 'printf \'git[%s] %s\\n\' "$EDITOR" "$*"',
        "rg": 'printf \'rg %s %s\\n\' "$1" "$2"',  # echo would read `\\b` as an escape
        "ssh": "printf 'ssh %s\\n' \"$*\"",
    }
    for name, body in scripts.items():
        script = bin_dir / name
        script.write_text(f"#!/bin/sh\n{body}\n")
        script.chmod(0o755)
    return bin_dir


def test_spec_14_listing_pipeline(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    work = tmp_path / "work"
    work.mkdir()
    for name in ("a.py", "b.txt"):
        (work / name).write_text("")
    assert "ls -la | grep py" in PURE_U
    done = xoxo("-c", f"cd {work}\nls -la | grep py")
    assert done.returncode == 0, done.stderr
    assert [line.split()[-1] for line in done.stdout.splitlines()] == ["a.py"]


# (line, stdout): the commands that are not harmless run as stand-ins
STAND_IN_LINES = [
    ("EDITOR=vim git rebase -i HEAD~3", "git[vim] rebase -i HEAD~3\n"),
    ("rg '\\bfoo\\b' src", "rg \\bfoo\\b src\n"),
    ("ssh user@host uptime", "ssh user@host uptime\n"),
    ('echo "exit status: $?"', "exit status: 0\n"),
    ('false || echo "exit status: $?"', "exit status: 1\n"),
]


@pytest.mark.parametrize(("line", "stdout"), STAND_IN_LINES)
def test_spec_14_line(xoxo, stand_ins: Path, line: str, stdout: str) -> None:  # type: ignore[no-untyped-def]
    assert line in PURE_U or line.startswith("false ||")
    done = xoxo("-c", line, path=stand_ins)
    assert (done.stdout, done.returncode) == (stdout, 0), done.stderr


def test_spec_14_find_exec(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    work = tmp_path / "work"
    (work / "sub").mkdir(parents=True)
    for name in ("a.orig", "keep.txt", "sub/b.orig", "sub/keep.py"):
        (work / name).write_text("")
    line = "find . -name '*.orig' -exec rm {} \\;"
    assert line in PURE_U
    done = xoxo("-c", f"cd {work}\n{line}")
    assert (done.stdout, done.returncode) == ("", 0), done.stderr
    left = sorted(str(p.relative_to(work)) for p in work.rglob("*") if p.is_file())
    assert left == ["keep.txt", "sub/keep.py"]


# --- SPEC §14, the lines of M5 --------------------------------------------------------


def test_spec_14_m5_script(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    """The M5 lines in one `xoxo FILE` run, with `git` and `ping` as stand-ins."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, body in {
        "git": 'case "$1" in diff) exit 0;; rev-list) echo 42;; *) echo "git $*";; esac',
        "ping": "exit 0",
        "type": "exit 0",  # a builtin of sh, not a program
    }.items():
        (bin_dir / name).write_text(f"#!/bin/sh\n{body}\n")
        (bin_dir / name).chmod(0o755)
    src = tmp_path / "src"
    src.mkdir()
    (src / "a.py").write_text("x\n")
    script = tmp_path / "m5.xo"
    script.write_text(
        "@ import time\n"
        "@ from pathlib import Path\n"
        "@ n = 3\n"
        "@ host = 'h'\n"
        "@ todo = [1, 2]\n"
        "$ type ls > /dev/null\n"
        'git commit -m @(f"wip {n}")\n'
        'echo "Hello $USER, you have @(len(todo)) items"\n'
        'for f in Path("src").rglob("*.py"): $ wc -l @(f)\n'
        'if $ git diff --quiet: print("clean")\n'
        "while not $ ping -c1 -W1 @(host) > /dev/null: time.sleep(1)\n"
        "@ x = 1\n"
        "if x:\n"
        "    $ echo in a block\n"
        "n = $(git rev-list --count HEAD)\n"
        "@ print(n)\n"
    )
    done = xoxo(str(script), path=bin_dir)
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert lines[0] == "git commit -m wip 3"
    assert lines[1].endswith("you have 2 items") and lines[1].startswith("Hello ")
    assert lines[2:] == ["1 src/a.py", "clean", "in a block", "42"]


def test_a_failed_command_stops_a_script_with_its_status(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    script = tmp_path / "stop.xo"
    script.write_text("echo before\nsh -c 'exit 5'\necho after\n")
    done = xoxo(str(script))
    assert (done.stdout, done.returncode) == ("before\n", 5)
    assert "line 2\n    sh -c 'exit 5'\n    ^^^^^^^^^^^^^" in done.stderr
    assert done.stderr.endswith("xoxo: sh -c 'exit 5': exit status 5\n")


def test_command_not_found_stops_a_script_like_any_failure(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "xoxo-no-such-command\necho after")
    assert (done.stdout, done.returncode) == ("", 127)


def test_a_group_runs_in_a_subshell_with_its_redirections(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "(cd / && pwd) > out\ncat out\npwd")
    assert (done.stdout, done.returncode) == (f"/\n{tmp_path}\n", 0), done.stderr
    done = xoxo("-c", "(echo a; sh -c 'echo b >&2') &> both\ncat both")
    assert (done.stdout, done.returncode) == ("a\nb\n", 0), done.stderr
    done = xoxo("-c", "(echo a; echo b) >> log\n(echo c) >> log\ncat log")
    assert done.stdout == "a\nb\nc\n"
    done = xoxo("-c", "(false; echo not-reached)")
    assert (done.stdout, done.returncode) == ("", 1)
    done = xoxo("-c", "(exit 3); echo not-reached")  # a failed group stops a script
    assert (done.stdout, done.returncode) == ("", 3)
    done = xoxo("-c", "(exit 3) || echo after")
    assert (done.stdout, done.returncode) == ("after\n", 0)


def test_value_pipes_with_real_commands(xoxo) -> None:  # type: ignore[no-untyped-def]
    assert xoxo("-c", '@ ["a", "b"] |$ wc -l').stdout == "2\n"
    assert xoxo("-c", "@ 'x y' |$ tr a-z A-Z").stdout == "X Y\n"
    assert xoxo("-c", "tr a-z A-Z <| 'abc'").stdout == "ABC\n"
    assert xoxo("-c", "echo a b |> .split() |$ cat").stdout == "a\nb\n"
    assert xoxo("-c", "echo hi |> it.upper() |$ cat").stdout == "HI\n"
    done = xoxo("-c", "@ print(len('abc' |> list))")
    assert done.stdout == "3\n", done.stderr
    done = xoxo("-c", "n = $(echo 41) |> int\n@ print(n + 1)")
    assert done.stdout == "42\n", done.stderr
    done = xoxo("-c", "false |> len\necho not-reached")
    assert (done.stdout, done.returncode) == ("", 1)


def test_capture_forms_with_real_commands(xoxo) -> None:  # type: ignore[no-untyped-def]
    code = (
        "r = ![-oe sh -c 'echo o; echo e >&2; exit 3']\n"
        "@ print(r.returncode, repr(r.out), repr(r.err))\n"
        "log = $(-e sh -c 'echo a; echo b >&2; echo c')\n"
        "@ print(repr(log))\n"
        "ok = ![true]\n"
        "@ print(bool(ok))\n"
    )
    done = xoxo("-c", code)
    assert done.stdout == "3 'o\\n' 'e\\n'\n'a\\nb\\nc'\nTrue\n", done.stderr
    done = xoxo("-c", "r = ![echo hi]\n@ print(r.out)")
    assert done.returncode == 1
    assert "stdout was not captured: write `![-o …]`" in done.stderr
    done = xoxo("-c", "x = $(-e sh -c 'echo e >&2; exit 2')\necho not-reached")
    assert (done.stdout, done.returncode) == ("", 2)


def test_background_jobs_with_real_commands(xoxo) -> None:  # type: ignore[no-untyped-def]
    code = (
        "j = !(-o sh -c 'sleep 0.1; echo late')\n"
        "@ print(j.done)\n"
        "r = j.wait()\n"
        "@ print(r.returncode, repr(r.out), j.done)\n"
    )
    done = xoxo("-c", code)
    assert done.stdout == "False\n0 'late\\n' True\n", done.stderr
    done = xoxo("-c", "sh -c 'echo job' > out &\nsleep 0.3\ncat out")
    assert done.stdout == "job\n", done.stderr
    done = xoxo("-c", "j = !(false)\n@ print(bool(j))")
    assert done.returncode == 1
    assert "a Job has no truth value" in done.stderr


# --- the runnable lines of SPEC §14 as one script (T6.11) ---------------------------

STAND_INS = {
    "git": """case "$1" in
  rev-list) echo 7;;
  diff) exit 0;;
  rev-parse) pwd;;
  *) echo "git $*";;
esac""",
    "make": 'echo "make $*"',
    "fd": "echo a.pyc; echo b.pyc",
    "jq": """exec python3 -c 'import json, sys; print(*[r["name"] for r in json.load(sys.stdin)], sep="\\n")'""",
}

SPEC_SCRIPT = """\
@ import json
@ from pathlib import Path
@ d = "."
@ todo = [1, 2]
@ rows = [{"name": "a"}, {"name": "b"}]
$USER = "bob"
mkdir -p src && touch x.py a.pyc b.pyc src/m.py
ls -la | grep py
EDITOR=vim git rebase -i HEAD~3
test -d build || mkdir build && cd build
@ print(Path.cwd().name)
cd ..
find . -name '*.orig' -exec rm {} \\;
echo "Hello $USER, you have @(len(todo)) items"
echo "exit status: $?"
(cd src && make)
@ print(Path.cwd().name)
n = $(git rev-list --count HEAD) |> int
@ print(n + 1)
git commit -m @(f"wip {n}")
rm @($(fd -e pyc).splitlines())
@ rows |> json.dumps |$ jq '.[] | .name'
jq '.[] | .name' <| json.dumps(rows)
root = $(cd @(d) && git rev-parse --show-toplevel)
@ print(root == str(Path.cwd()))
for f in Path("src").rglob("*.py"): $ wc -l @(f)
if $ git diff --quiet: print("clean")
r = ![-oe make -j8]
if not r: print(r.err)
@ print(r.out.strip())
![-e make -j8].err.splitlines() |> len
j = !(make -j8)
@ print(j.wait().returncode)
"""


def test_the_runnable_lines_of_spec_14(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, body in STAND_INS.items():
        program = bin_dir / name
        program.write_text(f"#!/bin/sh\n{body}\n")
        program.chmod(0o755)
    script = tmp_path / "spec.xo"
    script.write_text(SPEC_SCRIPT)
    done = xoxo(str(script), path=bin_dir)
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    listing, rest = lines[:3], lines[3:]
    assert [line.split()[-1] for line in listing] == ["a.pyc", "b.pyc", "x.py"]
    assert rest == [
        "git rebase -i HEAD~3",
        "build",
        "Hello bob, you have 2 items",
        "exit status: 0",
        "make ",  # `(cd src && make)`
        tmp_path.name,  # and the group did not move the shell
        "8",
        "git commit -m wip 7",
        "a",
        "b",
        "a",
        "b",
        "True",
        "0 src/m.py",
        "clean",
        "make -j8",  # `![-oe …]` printed by the script
        "make -j8",  # `![-e …]`: stdout is not captured
        "make -j8",  # the job
        "0",
    ]


def test_rc_is_not_read_by_scripts(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    rc = tmp_path / "home" / "xdg_config_home" / "xoxo" / "rc.xo"
    rc.parent.mkdir(parents=True)
    rc.write_text("echo from-rc\n")
    for args in (("-c", "echo hi"), ("-c", "echo hi", "--no-rc")):
        assert xoxo(*args).stdout == "hi\n"
    script = tmp_path / "s.xo"
    script.write_text("echo hi\n")
    assert xoxo(str(script)).stdout == "hi\n"


def test_exit_in_rc_ends_the_shell_with_its_status(tmp_path: Path) -> None:
    """The REPL needs a terminal now (a pipe is a script): a pty."""
    import pty

    rc = tmp_path / "home" / "xdg_config_home" / "xoxo" / "rc.xo"
    rc.parent.mkdir(parents=True)
    rc.write_text("echo from-rc\nexit 3\necho not-reached\n")
    state = tmp_path / "home"
    env = {**os.environ, **{name: str(state / name.lower()) for name in STATE_VARS}}
    env["HOME"] = str(state)
    master, slave = pty.openpty()
    shell = subprocess.Popen(
        [sys.executable, "-m", "xoxo"],
        stdin=slave,
        stdout=slave,
        stderr=slave,
        env=env,
        cwd=tmp_path,
        start_new_session=True,
    )
    os.close(slave)
    assert shell.wait(timeout=60) == 3
    out = b""
    deadline = time.monotonic() + 10  # never a bare read: it blocks while a child of
    try:  # the shell still holds the slave
        while time.monotonic() < deadline and select.select([master], [], [], 0.1)[0]:
            if not (chunk := os.read(master, 4096)):
                break
            out += chunk
    except OSError:  # EIO: the slave side is closed
        pass
    os.close(master)
    assert b"from-rc" in out and b"not-reached" not in out


# --- a script on standard input -------------------------------------------


def test_stdin_is_a_script(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo(stdin="echo hi\n")
    assert (done.stdout, done.stderr, done.returncode) == ("hi\n", "", 0)


def test_stdin_script_stops_at_a_failure_with_its_status(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo(stdin="false\necho no\n")
    assert (done.stdout, done.returncode) == ("", 1)


def test_stdin_script_from_a_file_and_from_nothing(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    script = tmp_path / "s.xo"
    script.write_text("echo from-file\n")
    with script.open() as handle:
        done = subprocess.run(
            [sys.executable, "-m", "xoxo"],
            stdin=handle,
            capture_output=True,
            text=True,
            timeout=60,
            env={**os.environ, "HOME": str(tmp_path)},
        )
    assert (done.stdout, done.returncode) == ("from-file\n", 0)
    assert xoxo(stdin="").returncode == 0  # an empty script, as in bash


def test_stdin_script_has_its_name_in_errors_and_argv(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo(stdin="@ import sys; print(sys.argv)\n! (a)\n")
    assert done.stdout == ""  # the syntax error is found before anything runs
    assert '"<stdin>", line 2' in done.stderr
    done = xoxo(stdin="@ import sys; print(sys.argv)\n")
    assert done.stdout == "['<stdin>']\n"


def test_the_stdin_script_does_not_read_the_rc(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    rc = tmp_path / "home" / "xdg_config_home" / "xoxo" / "rc.xo"
    rc.parent.mkdir(parents=True)
    rc.write_text("echo from-rc\n")
    assert xoxo(stdin="echo hi\n").stdout == "hi\n"


# --- ^C in a script (interim) ---------------------------------------------


def wait_for_child(pid: int, program: str) -> int:
    """The pid of the child of ``pid`` that runs ``program``, once it runs (30 s at
    most). The program is argv[0] of the child: a child that has not exec'd yet has the
    shell's own command line, which holds the `-c` text. A child may end between the
    two reads of `/proc` (xonsh runs `uname -p` at startup; `$(echo a)` an `echo`): it
    is skipped (M8 review: both were the flaky failures of the ^C test)."""
    import time

    children = Path(f"/proc/{pid}/task/{pid}/children")
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        with contextlib.suppress(OSError):
            for child in children.read_text().split():
                with contextlib.suppress(OSError):
                    argv0 = Path(f"/proc/{child}/cmdline").read_bytes().split(b"\0")[0]
                    if Path(os.fsdecode(argv0)).name == program:
                        return int(child)
        time.sleep(0.05)
    raise AssertionError(f"no `{program}` child of {pid} after 30 s")


@pytest.mark.parametrize("how", ["file", "code", "stdin"])
def test_ctrl_c_kills_the_script_with_sigint_and_leaves_no_temp_dir(
    tmp_path: Path, how: str
) -> None:
    import signal
    import time

    state = tmp_path / "home"
    temp = tmp_path / "tmp"
    temp.mkdir()
    env = {**os.environ, **{name: str(state / name.lower()) for name in STATE_VARS}}
    env["HOME"], env["TMPDIR"] = str(state), str(temp)
    code = "x = $(echo a)\nsleep 10\n"
    args = [sys.executable, "-m", "xoxo"]
    if how == "code":
        args += ["-c", code]
    elif how == "file":
        (tmp_path / "s.xo").write_text(code)
        args += [str(tmp_path / "s.xo")]
    stdin_file = None
    if how == "stdin":  # a file, not a pipe: its writer must not outlive the test
        (tmp_path / "in.xo").write_text(code)
        stdin_file = (tmp_path / "in.xo").open()
    shell = subprocess.Popen(
        args,
        stdin=stdin_file or subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        cwd=tmp_path,
        text=True,
        start_new_session=True,  # its own process group, as a terminal's ^C reaches it
    )
    if stdin_file:
        stdin_file.close()  # the child has its own descriptor
    wait_for_child(shell.pid, "sleep")
    time.sleep(0.2)
    os.killpg(shell.pid, signal.SIGINT)
    out, err = shell.communicate(timeout=30)
    assert shell.returncode == -signal.SIGINT
    assert (out, err) == ("", "")
    assert list(temp.iterdir()) == []


_STARTUP_ATTEMPTS = 20


def died_in_pythons_start(
    status: int, err: str, *, session_started: bool = False
) -> bool:
    """Whether a run that ``status`` says ended early printed the traceback of a ^C in
    Python's own start (site, `.pth` files, runpy, the console script's wrapper): one
    that names no file of the package. CPython also ignores a `KeyboardInterrupt`
    raised in a weakref callback ("Exception ignored", status 0): that is Python's
    start too while ``session_started`` is false, since the entry module leaves SIGINT
    at its default action until `start_session` has returned (T14.0a), and a lost ^C
    after it is a bug. ``session_started``: `xoxo.interpreter.startup` was imported (the
    `import time:` lines of ``PYTHONPROFILEIMPORTTIME``)."""
    import xoxo

    init = Path(xoxo.__file__)
    # `xoxo/__init__.py` runs before any handler of xoxo's exists (it imports `typing`
    # and nothing else), so a ^C there is Python's start too.
    named = re.findall(r'File "([^"]+)"', err)
    ours = [f for f in named if f.startswith(str(init.parent)) and Path(f) != init]
    if "KeyboardInterrupt" not in err or ours:
        return False
    return status != 0 or not session_started


@pytest.mark.parametrize("console_script", [False, True], ids=["module", "script"])
@pytest.mark.parametrize("delay", [0.05, 0.1, 0.2, 0.4])
def test_ctrl_c_at_startup_is_a_silent_sigint_death(
    tmp_path: Path, delay: float, console_script: bool
) -> None:
    """T9.0c: whatever moment the signal lands, in an import or in the
    session's start, no traceback and no temp dir (it used to print a
    `KeyboardInterrupt` traceback from an import). A signal that lands in Python's own
    start, before the entry module's first line, is out of xoxo's reach (T10.0b): under
    load that start can outlast the delay (the M10 review saw 29 of 96 at 0.05 s with 16
    starts at once on 8 cores, all in `site`, `os`, `runpy` or `abc`; T14.0a measured
    about 6 of 10 starts at 0.05 s with the suite running beside 8 workers), so the row
    tries again then, up to 20 times (never after a ^C in xoxo's own code)."""
    import signal
    import time

    state = tmp_path / "home"
    temp = tmp_path / "tmp"
    temp.mkdir()
    env = {**os.environ, **{name: str(state / name.lower()) for name in STATE_VARS}}
    env["HOME"], env["TMPDIR"] = str(state), str(temp)
    env["PYTHONPROFILEIMPORTTIME"] = "1"  # tells how far the start got (T14.0a)
    command = [sys.executable, "-m", "xoxo"]
    if console_script:
        script = Path(sys.executable).parent / "xoxo"
        if not script.exists():
            pytest.skip("no console script next to the interpreter")
        command = [str(script)]
    attempts = 0
    while True:
        attempts += 1
        shell = subprocess.Popen(
            [*command, "-c", "sleep 5"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            cwd=tmp_path,
            text=True,
            start_new_session=True,
        )
        time.sleep(delay)
        os.killpg(shell.pid, signal.SIGINT)
        out, raw = shell.communicate(timeout=30)
        lines = raw.splitlines(keepends=True)
        err = "".join(line for line in lines if not line.startswith("import time:"))
        started = any(
            line.rstrip().endswith("| xoxo.interpreter.startup") for line in lines
        )
        if attempts == _STARTUP_ATTEMPTS or not died_in_pythons_start(
            shell.returncode, err, session_started=started
        ):
            break
    where = f"after {attempts} attempt(s), status {shell.returncode}"
    assert shell.returncode == -signal.SIGINT, f"{where}; stderr:\n{err}"
    assert (out, err) == ("", ""), f"{where}; stdout {out!r}; stderr:\n{err}"
    assert list(temp.iterdir()) == [], where


def test_command_not_found_in_a_script(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "nosuch-xoxo a")
    assert (done.stdout, done.returncode) == ("", 127)
    lines = done.stderr.splitlines()
    assert lines[0] == "xoxo: nosuch-xoxo: command not found"
    assert lines[-1] == "xoxo: nosuch-xoxo a: exit status 127"  # names the statement
    assert "xonsh" not in done.stderr and "traceback" not in done.stderr


def test_a_failed_capture_keeps_its_text_in_the_error(xoxo) -> None:  # type: ignore[no-untyped-def]
    """`e.output` holds the captured text."""
    code = (
        'import subprocess\ntry:\n    x = $(sh -c "echo out; exit 4")\n'
        "except subprocess.CalledProcessError as e:\n    print(repr(e.output))"
    )
    done = xoxo("-c", code)
    assert (done.stdout, done.returncode) == ("'out\\n'\n", 0), done.stderr  # T21.11


def test_command_not_found_follows_a_stderr_redirection(xoxo) -> None:  # type: ignore[no-untyped-def]
    """The left operand of `||` is not checked, the script goes on."""
    done = xoxo("-c", "nosuch-xoxo 2>/dev/null || echo missing")
    assert (done.stdout, done.stderr, done.returncode) == ("missing\n", "", 0)


def test_command_not_found_goes_to_the_current_stderr(xoxo) -> None:  # type: ignore[no-untyped-def]
    """The line is written to fd 2 as it is then: captured by `![-e …]`."""
    done = xoxo("-c", "r = ![-e nosuch-xoxo]\n@ print(repr(r.err), r.returncode)")
    assert (done.stdout, done.stderr) == (
        "'xoxo: nosuch-xoxo: command not found\\n' 127\n",
        "",
    )


# --- SIGTERM and SIGHUP leave no temp dir (T7.8) --------------------------------------


def run_until_sleeping(
    args: list[str], tmp_path: Path, **popen: object
) -> tuple[subprocess.Popen[str], Path]:
    """Start xoxo with its own TMPDIR; return it once its `sleep` child runs."""
    import time

    state = tmp_path / "home"
    temp = tmp_path / "tmp"
    temp.mkdir()
    env = {**os.environ, **{name: str(state / name.lower()) for name in STATE_VARS}}
    env["HOME"], env["TMPDIR"] = str(state), str(temp)
    shell = subprocess.Popen(
        [sys.executable, "-m", "xoxo", *args],
        env=env,
        cwd=tmp_path,
        text=True,
        start_new_session=True,
        **popen,  # type: ignore[arg-type]
    )
    wait_for_child(shell.pid, "sleep")
    time.sleep(0.2)
    return shell, temp


@pytest.mark.parametrize(("name", "number"), [("TERM", 15), ("HUP", 1)])
def test_a_script_killed_by_a_signal_leaves_no_temp_dir(
    tmp_path: Path, name: str, number: int
) -> None:
    import signal

    shell, temp = run_until_sleeping(
        ["-c", "x = $(echo a)\nsleep 5"],
        tmp_path,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
    )
    try:
        os.kill(shell.pid, getattr(signal, f"SIG{name}"))
        assert shell.wait(timeout=30) == -number
        assert shell.stderr is not None and shell.stderr.read() == ""
        assert list(temp.iterdir()) == []
    finally:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(shell.pid, signal.SIGKILL)  # the `sleep` the shell left
        if shell.stderr is not None:
            shell.stderr.close()


def test_the_repl_hung_up_leaves_no_temp_dir_and_hangs_up_its_jobs(
    tmp_path: Path,
) -> None:
    """A pty is the REPL's terminal; closing it is what sends SIGHUP in real life."""
    import pty
    import signal
    import time

    master, slave = pty.openpty()
    shell, temp = None, tmp_path / "tmp"
    try:
        # the `sleep` is started by typing at the prompt, so first see the prompt
        state = tmp_path / "home"
        temp.mkdir()
        env = {**os.environ, **{n: str(state / n.lower()) for n in STATE_VARS}}
        env["HOME"], env["TMPDIR"] = str(state), str(temp)
        shell = subprocess.Popen(
            [sys.executable, "-m", "xoxo"],
            stdin=slave,
            stdout=slave,
            stderr=slave,
            env=env,
            cwd=tmp_path,
            start_new_session=True,
        )
        os.close(slave)
        time.sleep(3)  # the first prompt
        os.write(master, b"x = $(echo a)\rsleep 30\r")
        sleeper = wait_for_child(shell.pid, "sleep")
        time.sleep(0.2)
        os.kill(shell.pid, signal.SIGHUP)
        assert shell.wait(timeout=30) == -1
        assert list(temp.iterdir()) == []
        deadline = time.monotonic() + 10
        while Path(f"/proc/{sleeper}").exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        stat = Path(f"/proc/{sleeper}/stat")
        assert not stat.exists() or " Z " in stat.read_text()  # hung up: gone
    finally:
        os.close(master)
        if shell is not None and shell.poll() is None:
            os.killpg(shell.pid, signal.SIGKILL)


# --- SPEC §14, the one-line nested blocks of M9 ----------------------------------------


def test_a_failed_command_in_a_nested_body_exits_1(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", 'if True: for f in ["a"]: $ false\necho not-reached')
    assert (done.stdout, done.returncode) == ("", 1), done.stderr


# (code, stdout): clause lines and same-line clauses by column (T12.3)
CLAUSE_COLUMNS = [
    ("if True: if False: print(1) else: print(2)", "2\n"),
    ("if True: for f in []: pass else: print('for-else')", "for-else\n"),
    ("if False: for f in [1]: pass\nelse: print('if-else')", "if-else\n"),
    ("if True: for f in []: pass\n         else: print('for-else')", "for-else\n"),
    ("@ if False: print(1)\n  else: print(2)", "2\n"),
    ("try: print(1 / 0) except ZeroDivisionError: print('caught')", "caught\n"),
]


@pytest.mark.parametrize(("code", "stdout"), CLAUSE_COLUMNS)
def test_clauses_by_column(xoxo, code: str, stdout: str) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", code)
    assert (done.stdout, done.returncode) == (stdout, 0), done.stderr


def test_a_clause_at_no_header_s_column_exits_1(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "@ if False: print(1)\nelse: print(2)")
    assert (done.stdout, done.returncode) == ("", 1)
    assert "this `else` lines up with no header" in done.stderr


def test_a_python_word_in_a_nested_command_exits_1(xoxo) -> None:  # type: ignore[no-untyped-def]
    """Decision 105 widened (T17.1): `and` is not an argument of `echo` here."""
    done = xoxo("-c", "if $ echo and True: print(42)")
    assert (done.stdout, done.returncode) == ("", 1)
    assert "`and` cannot be used unquoted in a `$ ` command" in done.stderr
    done = xoxo("-c", "if $ echo 'and' True: print(42)")
    assert (done.stdout, done.returncode) == ("and True\n42\n", 0), done.stderr


def test_spec_14_nested_lines(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    """The three lines in one `xoxo -c` run, in a directory with a file of two lines
    (`p`), `src/big.py` (over 100 000 bytes), `src/small.py`, and a git repository."""
    if shutil.which("git") is None:
        pytest.skip("git is not installed")
    work = tmp_path / "work"
    (work / "src").mkdir(parents=True)
    (work / "p").write_text("one\ntwo\n")
    (work / "src" / "big.py").write_text("x = 1\n" * 20000)
    (work / "src" / "small.py").write_text("y = 2\n")
    git = ["git", "-c", "init.defaultBranch=main"]
    env = {
        **os.environ,
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
    }
    subprocess.run([*git, "init", "-q"], cwd=work, check=True, env=env)
    subprocess.run(["git", "add", "."], cwd=work, check=True, env=env)
    code = (
        f"cd {work}\n"
        "@ from pathlib import Path\n"
        "@ p = 'p'\n"
        "with open(p) as fh: for line in fh: print(line.rstrip())\n"
        'for f in Path("src").rglob("*.py"): if f.stat().st_size > 100_000: $ wc -l @(f)\n'
        "if $ test -d .git: for f in $(git ls-files) |> .splitlines(): $ echo @(f)\n"
    )
    done = xoxo("-c", code)
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert lines[:2] == ["one", "two"]
    assert lines[2].split() == ["20000", "src/big.py"]
    assert sorted(lines[3:]) == ["p", "src/big.py", "src/small.py"]


def test_command_error_is_importable_and_caught(xoxo) -> None:  # type: ignore[no-untyped-def]
    code = (
        "from xoxo import CommandError\n"
        "try:\n"
        "    x = $(false)\n"
        "except CommandError as e:\n"
        "    print(e.returncode, e.result.returncode)\n"
    )
    assert xoxo("-c", code).stdout == "1 1\n"
    code = (
        "import subprocess\n"
        "try:\n"
        "    x = $(false)\n"
        "except subprocess.CalledProcessError:\n"
        "    print('caught')\n"
    )
    assert xoxo("-c", code).stdout == "caught\n"


def test_result_and_job_are_importable(xoxo) -> None:  # type: ignore[no-untyped-def]
    code = (
        "from xoxo import Result, Job\n"
        "print(isinstance(![true], Result), isinstance(!(true), Job))\n"
    )
    assert xoxo("-c", code).stdout == "True True\n"


def test_source_runs_a_xoxo_file_in_the_session(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "f.xo").write_text("Y = 3\n")
    assert xoxo("-c", "source f.xo\nprint(Y)").stdout == "3\n"


def test_source_of_a_missing_file_stops_the_script(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "source missing.xo\necho after")
    assert done.returncode == 1
    assert done.stdout == ""
    assert "missing.xo: No such file or directory" in done.stderr


def test_exit_in_a_sourced_file_leaves_the_shell(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "f.xo").write_text("echo in\nexit 4\necho never\n")
    done = xoxo("-c", "source-xoxo f.xo > out\necho after")
    assert (done.returncode, done.stdout, done.stderr) == (4, "", "")
    assert (tmp_path / "out").read_text() == "in\n"


def test_source_alone_gives_2(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", "source")
    assert done.returncode == 2
    assert done.stderr.startswith("source: filename argument required\n")


def test_exit_in_a_sourced_file_ends_the_shell(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "f.xo").write_text("echo in\nexit 4\n")
    done = xoxo("-c", "source f.xo\necho never")
    assert (done.returncode, done.stdout) == (4, "in\n")


# `shopt` (decision 117): the boolean fields of `config`, bash's flags and words.
SHOPT_RUNS = [
    ("shopt failglob; echo $?", "failglob       \ton\n0\n"),
    ("shopt -u failglob\nshopt -p failglob", "shopt -u failglob\n"),
    ("shopt -q failglob && echo on", "on\n"),
    ("shopt -u jedi; shopt -u | grep jedi", "jedi           \toff\n"),
    ("command -v shopt", "shopt\n"),
    ("shopt -s nope || echo $?", "1\n"),
    ("x = $(shopt -p failglob)\n@ print(x)", "shopt -s failglob\n"),  # alone: Ops
]  # fmt: skip


@pytest.mark.parametrize(("source", "expected"), SHOPT_RUNS)
def test_shopt_runs(xoxo, source: str, expected: str) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", source)
    assert done.stdout == expected


# `@.`: xoxo's session object in xonsh's spelling (decision 119); several statements per
# run, as e2e dominates the suite's time.
SESSION_SCRIPT = """\
@.env['X'] = 'c-t'
echo $X
p = @.imp.pathlib.Path('/a') / 'b'
print(p, @.imp.json.dumps({'k': 1}), @.imp.xml.etree.ElementTree.fromstring('<a/>').tag)
@@.imp.functools.cache
def f(n):
    return n + 1
print(f(2))
with @.env.swap(X='tmp', NEWV='1'):
    $ echo $X $NEWV
echo $X
print('NEWV' in @.env, @.env.get('NEWV', 'unset'))
ls /nonexistent-xoxo-dir 2>/dev/null || true
print(@.lastcmd is $?, @.lastcmd.returncode)
try:
    print(@.ctx)
except AttributeError as e:
    print(e)
try:
    print(@.nope)
except AttributeError as e:
    print(e)
echo @.env user@.host
@ m = 3
print(m @.5 if False else m)
"""


def test_the_session_object(xoxo) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", SESSION_SCRIPT)
    assert done.stderr == "", done.stderr
    expected = [
        "c-t",
        '/a/b {"k": 1} a',
        "3",
        "tmp 1",
        "c-t",
        "False unset",
        "True 0",
        "`@.ctx` is xonsh's: xoxo does not expose xonsh's session "
        "(`@.` has `env`, `imp` and `lastcmd`)",
        "`@.` has no `nope` (it has `env`, `imp` and `lastcmd`)",
        "@.env user@.host",
        "3",
    ]
    assert done.stdout.splitlines() == expected


BASH_ALIASES = """\
# aliases of a bash user

alias ll='ls -la'
alias gs="git status -sb"
alias ..='cd ..'
alias psg='ps aux | grep'
alias up='cd .. && ls'
alias grep='grep --color=auto'
alias sudo='sudo '
alias x='echo '\\''q'\\'''
unalias nothere 2>/dev/null
"""

DEFINITIONS = {
    "ll": "alias ll='ls -la'",
    "gs": "alias gs='git status -sb'",
    "..": "alias ..='cd ..'",
    "psg": "alias psg='ps aux | grep'",
    "up": "alias up='cd .. && ls'",
    "grep": "alias grep='grep --color=auto'",
    "sudo": "alias sudo='sudo '",
    "x": "alias x='echo '\\''q'\\'''",
}


def test_a_file_of_bash_aliases_runs_with_source_xoxo(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "aliases.sh").write_text(BASH_ALIASES)
    done = xoxo("-c", "source-xoxo aliases.sh\nprint('ok')")
    # the file's last line is the status of `unalias nothere`: it stops `-c`
    assert done.returncode == 1 and "unalias: nothere: not found" not in done.stderr
    for name, line in DEFINITIONS.items():
        done = xoxo("-c", f"source-xoxo aliases.sh || true\ncommand -v {name}")
        assert done.stdout == line + "\n", (name, done.stderr)
    done = xoxo("-c", "source-xoxo aliases.sh || true\nx\n..\npwd")
    assert done.stdout.splitlines()[0] == "q"
    assert done.stdout.splitlines()[-1] == str(tmp_path.parent)


def test_the_listing_of_alias_sourced_back_defines_the_same(
    xoxo, tmp_path: Path
) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "aliases.sh").write_text(BASH_ALIASES)
    code = (
        "source-xoxo aliases.sh || true\n"
        "alias > before\n"
        "unalias ll gs psg up x sudo\n"
        "source-xoxo before\n"
        "alias > after\n"
        "unalias -- ..\nalias -p > partial\n"
        "cmp before after && echo same\n"
    )
    done = xoxo("-c", code)
    assert done.stdout == "same\n", done.stderr
    assert "alias ll='ls -la'\n" in (tmp_path / "before").read_text()


def test_a_function_alias_traceback_leaves_out_xonsh_frames(
    xoxo, tmp_path: Path
) -> None:  # type: ignore[no-untyped-def]
    """T22.0c: the script's own frames and the error, not xonsh's `aliases.py`."""
    script = 'def f(args):\n    raise ValueError("bad")\naliases["f"] = f\n'
    (tmp_path / "a.xo").write_text(script + "f\n")
    done = xoxo(str(tmp_path / "a.xo"))
    assert done.returncode == 1
    frames = [ln.strip() for ln in done.stderr.splitlines() if "File " in ln]
    assert [f.rsplit(", in ", 1)[-1] for f in frames] == ["<module>", "f"], done.stderr
    assert done.stderr.splitlines()[-1] == "ValueError: bad"
    (tmp_path / "b.xo").write_text(script + "f 2>&1 | cat\n")
    done = xoxo(str(tmp_path / "b.xo"))
    out = done.stdout + done.stderr  # `2>&1` sends the traceback down the pipe
    assert "xonsh/aliases.py" not in out
    assert "Exception in thread" not in out
    assert "in f\n" in out
    assert out.splitlines()[-1] == "ValueError: bad"


# T22.0e: a function alias run with `&` keeps what it writes to its streams
BACKGROUND_FUNC = (
    'def f(args, stdout):\n    print("p", flush=True)\n'
    '    print("s", file=stdout, flush=True)\n    return "r\\n"\n'
    'aliases["f"] = f\n'
)


@pytest.mark.parametrize(
    "code",
    ["f &\nsleep 1", "f | cat &\nsleep 1", "f > out &\nsleep 1\ncat out"],
    ids=["alone", "piped", "redirected"],
)
def test_a_background_function_alias_keeps_its_output(xoxo, code: str) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", BACKGROUND_FUNC + code)
    assert (sorted(done.stdout.split()), done.returncode) == (["p", "r", "s"], 0), (
        done.stderr
    )
