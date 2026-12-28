"""The REPL driven by prompt_toolkit's pipe input, with a real xonsh session."""

import locale
import re
import sys
import threading
import time
from collections.abc import Iterator
from functools import partial
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput
from xonsh.built_ins import XSH

from tests.xocases import Case, all_cases, run_expectations
from xoxo.config import config
from xoxo.interpreter.builtins import define_backend_builtins
from xoxo.interpreter.builtins.source import source_file, source_xoxo
from xoxo.repl import loop as repl_module
from xoxo.repl.loop import Repl
from xoxo.runtime import Session
from xoxo.runtime.xonsh_backend import XonshBackend
from xoxo.syntax import SourceFile

pytestmark = pytest.mark.e2e

ENTER, CTRL_C, CTRL_D = "\r", "\x03", "\x04"


@pytest.fixture
def session(xonsh_session: XonshBackend) -> Iterator[Session]:
    namespace: dict[str, Any] = {"__name__": "__main__"}
    session = Session(xonsh_session, namespace)
    namespace["__xoxo__"] = session.ops
    xonsh_session.define_source("source", partial(source_file, session))
    xonsh_session.define_source("source-xoxo", partial(source_xoxo, session))
    yield session
    session.close()


@pytest.fixture
def repl(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[Repl, Any]]:
    monkeypatch.setattr(config, "autopair", False)  # the keys as typed, unpaired
    with create_pipe_input() as pipe:
        yield Repl(session, input=pipe, output=DummyOutput()), pipe


def test_two_inputs_run_in_order(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo one{ENTER}echo two | tr a-z A-Z{ENTER}{CTRL_D}")
    assert shell.run() == 0
    assert capfd.readouterr().out == "one\nTWO\n"


def test_sources_are_named_by_input_number(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"true{ENTER}{ENTER}  {ENTER}true{ENTER}{CTRL_D}")
    shell.run()
    assert shell.count == 2  # blank lines are not inputs


def test_status_after_eof_is_the_last_status(repl: tuple[Repl, Any]) -> None:
    shell, pipe = repl
    pipe.send_text(f"false{ENTER}{CTRL_D}")
    assert shell.run() == 1


def test_exit_ends_the_loop_with_its_status(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo before{ENTER}exit 3{ENTER}echo after{ENTER}")
    assert shell.run() == 3
    assert capfd.readouterr().out == "before\n"


def test_ctrl_c_at_the_prompt_clears_the_line(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo discarded{CTRL_C}echo kept{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "kept\n"


def test_syntax_error_does_not_end_the_loop(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo >(a){ENTER}echo ok{ENTER}{CTRL_D}")
    shell.run()
    captured = capfd.readouterr()
    assert captured.out == "ok\n"
    assert "not implemented yet" in captured.err


# --- multiline input (T2.9) ---------------------------------------------------------


@pytest.fixture
def ran(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The texts the REPL ran, in order."""
    texts: list[str] = []
    real = repl_module.run_source

    def record(session: Session, src: SourceFile, *, interactive: bool) -> int:
        texts.append(src.text)
        return real(session, src, interactive=interactive)

    monkeypatch.setattr(repl_module, "run_source", record)
    return texts


def test_a_trailing_pipe_continues_the_input(
    repl: tuple[Repl, Any], ran: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo hello |{ENTER}tr a-z A-Z{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "HELLO\n"
    assert ran == ["echo hello |\ntr a-z A-Z"]


def test_a_trailing_backslash_continues_the_input(
    repl: tuple[Repl, Any], ran: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo a \\{ENTER}b{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "a b\n"
    assert ran == ["echo a \\\nb"]


def test_an_open_substitution_continues_the_input(
    repl: tuple[Repl, Any], ran: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo $(echo a{ENTER}echo b){ENTER}{CTRL_D}")
    shell.run()
    assert ran == ["echo $(echo a\necho b)"]
    assert capfd.readouterr().out == "a\nb\n"


def test_with_autopair_enter_after_a_blank_continues_the_input(
    repl: tuple[Repl, Any], ran: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "autopair", True)
    shell, pipe = repl
    pipe.send_text(f"echo $(echo a {ENTER}echo b){ENTER}echo $(echo c{ENTER}{CTRL_D}")
    shell.run()
    assert ran == ["echo $(echo a \necho b)", "echo $(echo c)"]


def test_a_block_waits_for_the_empty_line(
    repl: tuple[Repl, Any], ran: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"if x:{ENTER}y(){ENTER}{ENTER}echo after{ENTER}{CTRL_D}")
    shell.run()
    captured = capfd.readouterr()
    assert ran == ["if x:\n    y()\n    ", "echo after"]  # indented by the shell
    assert captured.out == "after\n"
    assert "NameError: name 'x' is not defined" in captured.err


def test_a_one_line_compound_statement_runs_at_once(
    repl: tuple[Repl, Any], ran: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"if x: y(){ENTER}echo next{ENTER}{CTRL_D}")
    shell.run()
    assert ran == ["if x: y()", "echo next"]
    assert capfd.readouterr().out == "next\n"


def test_the_block_of_a_nested_header_is_indented_past_its_column(
    repl: tuple[Repl, Any],
    ran: list[str],
    capfd: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    """T12.4: the next line starts at the innermost header's column plus
    four (`for` is at column 20 in the line, so 24)."""
    path = tmp_path / "hostname"
    path.write_text("somehost\n")
    shell, pipe = repl
    header = f"with open({str(path)!r}) as fh: for line in fh:"
    column = header.index("for line") + 4
    pipe.send_text(f"{header}{ENTER}print(line.strip()){ENTER}{ENTER}{CTRL_D}")
    shell.run()
    assert ran == [f"{header}\n{' ' * column}print(line.strip())\n{' ' * column}"]
    assert capfd.readouterr().out == "somehost\n"


def test_a_clause_after_alt_enter_lines_up_with_a_sigil_header(
    repl: tuple[Repl, Any], ran: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"@ if False: print(1)\x1b[27;2;13~  else: print(2){ENTER}{CTRL_D}")
    shell.run()
    assert ran == ["@ if False: print(1)\n  else: print(2)"]
    assert capfd.readouterr().out == "2\n"


SHIFT_ENTERS = ["\x1b[27;2;13~", "\x1b[13;2u"]


@pytest.mark.parametrize("shift_enter", SHIFT_ENTERS)
def test_shift_enter_inserts_a_newline_in_a_whole_input(
    repl: tuple[Repl, Any],
    ran: list[str],
    capfd: pytest.CaptureFixture[str],
    shift_enter: str,
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo a{shift_enter}echo b{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "a\nb\n"
    assert ran == ["echo a\necho b"]


@pytest.mark.parametrize("shift_enter", SHIFT_ENTERS)
def test_shift_enter_keeps_the_indentation(
    repl: tuple[Repl, Any], ran: list[str], shift_enter: str
) -> None:
    shell, pipe = repl
    pipe.send_text(f"if True:{ENTER}pass{shift_enter}pass{ENTER}{ENTER}{CTRL_D}")
    shell.run()
    assert ran == ["if True:\n    pass\n    pass\n    "]


def test_ctrl_enter_stays_enter(
    repl: tuple[Repl, Any], ran: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo a\x1b[27;5;13~{CTRL_D}")
    shell.run()
    assert ran == ["echo a"]


@pytest.mark.parametrize("alt_enter", ["\x1b\r", "\x1b\n"])
def test_alt_enter_runs_the_input_with_the_cursor_in_the_middle(
    repl: tuple[Repl, Any],
    ran: list[str],
    capfd: pytest.CaptureFixture[str],
    alt_enter: str,
) -> None:
    shell, pipe = repl
    up = "\x1b[A"
    pipe.send_text(f"echo a\x1b[27;2;13~echo b{up}{alt_enter}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "a\nb\n"
    assert ran == ["echo a\necho b"]


def test_alt_enter_runs_an_unfinished_input(
    repl: tuple[Repl, Any], ran: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"if True:\x1b\r{CTRL_D}")
    shell.run()
    assert ran == ["if True:"]
    assert "expected an indented block" in capfd.readouterr().err


@pytest.mark.parametrize("form", ["\x1b[27;2;{}~", "\x1b[{};2u"])
def test_shift_space_and_shift_backspace_are_a_space_and_a_backspace(
    repl: tuple[Repl, Any], ran: list[str], form: str
) -> None:
    shell, pipe = repl
    space, backspace = form.format(32), form.format(127)
    pipe.send_text(f"echo{space}abc{backspace}{ENTER}{CTRL_D}")
    shell.run()
    assert ran == ["echo ab"]


def test_enter_in_the_middle_of_a_whole_line_runs_it(
    repl: tuple[Repl, Any], ran: list[str], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    left = "\x1b[D"
    pipe.send_text(f"echo abc{left}{left}{ENTER}{CTRL_D}")
    shell.run()
    assert ran == ["echo abc"]
    assert capfd.readouterr().out == "abc\n"


def test_enter_in_the_middle_of_an_incomplete_input_inserts_a_newline(
    repl: tuple[Repl, Any], ran: list[str]
) -> None:
    shell, pipe = repl
    left = "\x1b[D"
    pipe.send_text(f"ls |{left}{left}{ENTER}\x03{CTRL_D}")
    shell.run()
    assert ran == []  # Enter at `ls|` only split the line: nothing ran


# --- display (T5.9) ----------------------------------------------------------------


def test_a_python_expression_is_displayed(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"@ 1 + 1{ENTER}@ None{ENTER}@ True and $ true{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "2\n<returncode=0>\n"


# The prompt displays an expression statement in a block, not in a `def`
# or `class` body. (input, stdout, stderr fragment)
PROMPT_BLOCKS = [
    ("if True: 2 ** 0.5", "1.4142135623730951\n", ""),
    ("for i in range(2): i", "0\n1\n", ""),
    ("if True: 1", "1\n", ""),
    ("def f(): return 3\n\nf()", "3\n", ""),
    ("class C: 4", "", "an expression statement must be a call"),
    ('for c in "ab": ![true]', "<returncode=0>\n<returncode=0>\n", ""),
]


@pytest.mark.parametrize(
    ("text", "out", "err"), PROMPT_BLOCKS, ids=[b[0] for b in PROMPT_BLOCKS]
)
def test_the_prompt_displays_expressions_in_blocks(
    repl: tuple[Repl, Any],
    capfd: pytest.CaptureFixture[str],
    text: str,
    out: str,
    err: str,
) -> None:
    shell, pipe = repl
    pipe.send_text(f"{text}{ENTER}{ENTER}{CTRL_D}")
    shell.run()
    captured = capfd.readouterr()
    assert captured.out == out
    assert (err in captured.err) if err else captured.err == ""


def test_tab_completes_a_name_assigned_in_an_earlier_input(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    """M4's Python provider over the live namespace. Completion runs in a thread, so
    the keys after Tab wait for it."""
    shell, pipe = repl

    def type_keys() -> None:
        pipe.send_text(f"@ answer = 42{ENTER}")
        time.sleep(0.5)
        pipe.send_text("@ ans")
        time.sleep(0.1)
        pipe.send_text("\t")
        time.sleep(1.0)
        pipe.send_text(f"{ENTER}")
        time.sleep(0.5)
        pipe.send_text(CTRL_D)

    typist = threading.Thread(target=type_keys, daemon=True)
    typist.start()
    shell.run()
    typist.join(5)
    assert capfd.readouterr().out == "42\n"


def type_keys_into(shell: Repl, pipe: Any, keys: list[tuple[float, str]]) -> None:
    """Type ``keys`` (each after its delay) while the REPL runs; the completion of a
    Tab is threaded, so the keys after it wait."""

    def type_all() -> None:
        for delay, text in keys:
            time.sleep(delay)
            pipe.send_text(text)

    typist = threading.Thread(target=type_all, daemon=True)
    typist.start()
    shell.run()
    typist.join(10)


def test_tab_after_a_call_completes_through_jedi(
    repl: tuple[Repl, Any],
    capfd: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """M8 (T8.5): `"a b".upper().splitl` has one candidate, `splitlines`. jedi reads the
    stubs first, which under load takes longer than its deadline."""
    monkeypatch.setattr(config, "completion_timeout", 60.0)
    shell, pipe = repl
    completed: list[str] = []

    def type_all() -> None:
        pipe.send_text('@ x = "a b".upper().splitl')
        time.sleep(0.1)
        pipe.send_text("\t")
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if (text := shell.prompt.default_buffer.text).endswith("splitlines"):
                completed.append(text)
                break
            time.sleep(0.05)
        pipe.send_text(f"(){ENTER}@ x{ENTER}{CTRL_D}")

    typist = threading.Thread(target=type_all, daemon=True)
    typist.start()
    shell.run()
    typist.join(10)
    assert completed
    assert capfd.readouterr().out == "['A B']\n"


def test_tab_is_smart_case_in_the_repl(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    """M8 (T8.7): a lowercase prefix finds `Answer`."""
    shell, pipe = repl
    keys = [
        (0, f"@ Answer = 42{ENTER}"),
        (0.5, "@ answ"),
        (0.1, "\t"),
        (1.0, ENTER),  # one candidate: no menu is left, this Enter runs the line
        (0.5, CTRL_D),
    ]
    type_keys_into(shell, pipe, keys)
    assert capfd.readouterr().out == "42\n"


@pytest.mark.parametrize(
    ("make", "typed", "expected"),
    [
        ("my file.txt", "echo my", "my file.txt"),  # a finished word: quoted, closed
        ("subdir/", "echo sub", "subdir/"),  # a directory: its `/`, nothing quoted
        ("my dir/", "echo my", "my dir/"),  # a directory with a blank: closed (101)
    ],
)
def test_one_candidate_leaves_no_menu_so_enter_runs_the_line(
    repl: tuple[Repl, Any],
    capfd: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    make: str,
    typed: str,
    expected: str,
) -> None:
    """T11.3, T12.0b: after Tab with one candidate the first Enter runs the line, also
    for a directory whose name has a blank (Tab closes the quote it opened)."""
    if make.endswith("/"):
        (tmp_path / make).mkdir()
    else:
        (tmp_path / make).write_text("")
    monkeypatch.chdir(tmp_path)
    shell, pipe = repl
    keys = [(0.5, typed), (0.1, "\t"), (1.0, ENTER), (0.5, CTRL_D)]
    type_keys_into(shell, pipe, keys)
    assert capfd.readouterr().out.strip() == expected


def test_tab_in_a_brace_alternative_writes_the_alternative_only(
    repl: tuple[Repl, Any],
    capfd: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T15.9: `ls src/{main.py,comm⇥}⏎` runs `ls src/{main.py,common/}`."""
    (tmp_path / "src" / "common").mkdir(parents=True)
    (tmp_path / "src" / "common" / "entry.py").write_text("")
    (tmp_path / "src" / "main.py").write_text("")
    monkeypatch.chdir(tmp_path)
    shell, pipe = repl
    keys = [
        # xonsh's `ls` resolves against its own $PWD, which `chdir` leaves alone
        (0.5, f"cd {tmp_path}{ENTER}"),
        (0.5, "ls src/{main.py,comm"),
        (0.1, "\t"),
        (1.0, "}"),
        (0.3, ENTER),
        (1.0, CTRL_D),
    ]
    type_keys_into(shell, pipe, keys)
    out = capfd.readouterr().out
    assert "src/main.py" in out
    assert "entry.py" in out  # the listing of src/common/


def test_cd_into_a_directory_with_a_blank_runs_at_once(
    repl: tuple[Repl, Any],
    capfd: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T12.0b: `cd my⇥⏎` goes into `my dir/`, then `pwd` shows it."""
    (tmp_path / "my dir").mkdir()
    monkeypatch.chdir(tmp_path)
    shell, pipe = repl
    keys = [
        # xonsh's `cd` resolves against its own $PWD, which `chdir` leaves alone
        (0.5, f"cd {tmp_path}{ENTER}"),
        (0.5, "cd my"),
        (0.1, "\t"),
        (1.0, ENTER),
        (1.0, f"pwd{ENTER}"),
        (0.5, CTRL_D),
    ]
    type_keys_into(shell, pipe, keys)
    assert capfd.readouterr().out.strip().endswith("my dir")


def test_a_quote_the_user_typed_stays_open_after_a_directory(
    repl: tuple[Repl, Any],
    ran: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T12.0b: `cd 'my⇥⏎` does not run: the user's quote is still open."""
    (tmp_path / "my dir").mkdir()
    monkeypatch.chdir(tmp_path)
    shell, pipe = repl
    keys = [(0.5, "cd 'my"), (0.1, "\t"), (1.0, ENTER), (0.5, "\x03"), (0.3, CTRL_D)]
    type_keys_into(shell, pipe, keys)
    assert ran == []


# --- M6 (T6.11) ---------------------------------------------------------------------


def test_a_value_pipe_at_the_prompt_shows_its_value(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo hello |> len{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "5\n"


def test_a_failed_command_shows_nothing_and_sets_the_status(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"false{ENTER}@ $?{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "<returncode=1>\n"


# The prompt raises as a script does, silently at the top level. (input,
# stdout, `$?.returncode` after it); a failed `Result` is displayed, then raises.
PROMPT_FAILURES = [
    ("false; echo hi", "", 1),
    ("true && false; echo hi", "", 1),
    ("![false]; $ echo hi", "<returncode=1>\n", 1),
    ("![false |-e]; $ echo hi", "<returncode=1>\n", 1),
    ("$ echo hi; ![false]", "hi\n<returncode=1>\n", 1),
    ("![true]", "<returncode=0>\n", 0),
    ("![false], ![true]", "(<returncode=1>, <returncode=0>)\n", 0),
    ("if True: ![false]", "<returncode=1>\n", 1),
    ("if ![false] and ![true]: pass", "", 0),
]


@pytest.mark.parametrize(
    ("text", "out", "status"), PROMPT_FAILURES, ids=[f[0] for f in PROMPT_FAILURES]
)
def test_the_prompt_raises_as_a_script_does(
    repl: tuple[Repl, Any],
    capfd: pytest.CaptureFixture[str],
    text: str,
    out: str,
    status: int,
) -> None:
    shell, pipe = repl
    pipe.send_text(f"{text}{ENTER}print($?.returncode){ENTER}{CTRL_D}")
    shell.run()
    captured = capfd.readouterr()
    assert captured.out == f"{out}{status}\n"
    assert captured.err == ""


def test_a_failure_in_a_function_at_the_prompt_keeps_its_message(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"def f(): ![false]{ENTER}{ENTER}f(){ENTER}{CTRL_D}")
    shell.run()
    assert "xoxo: false: exit status 1" in capfd.readouterr().err


def test_a_subshell_and_a_job_at_the_prompt(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(
        f"(echo a; sh -c 'echo b >&2') &> /dev/null{ENTER}"
        f"j = !(echo job |-E){ENTER}@ j.wait().out{ENTER}{CTRL_D}"
    )
    shell.run()
    assert capfd.readouterr().out == "'job\\n'\n"


def test_rc_names_are_usable_at_the_prompt(
    session: Session,
    repl: tuple[Repl, Any],
    capfd: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from xoxo.interpreter.startup import _run_rc

    (tmp_path / "xoxo").mkdir()
    (tmp_path / "xoxo" / "rc.xo").write_text(
        "greeting = 'hello'\ndef shout(s):\n    return s.upper()\n"
    )
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    _run_rc(session)
    shell, pipe = repl
    pipe.send_text(f"@ print(shout(greeting)){ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "HELLO\n"


def test_source_runs_a_file_at_the_prompt(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    (tmp_path / "f.xo").write_text("Y = 3\n")
    shell, pipe = repl
    pipe.send_text(f"source {tmp_path / 'f.xo'}{ENTER}@ Y{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "3\n"


def test_source_of_a_sh_file_runs_source_sh(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """A `.sh` file with no `#!` is sh's: its exported variables reach the session."""
    (tmp_path / "f.sh").write_text("echo shown\nexport XOXO_FROM_SH=$((1 + 2))\n")
    shell, pipe = repl
    pipe.send_text(
        f"source {tmp_path / 'f.sh'}{ENTER}echo $XOXO_FROM_SH{ENTER}{CTRL_D}"
    )
    shell.run()
    assert capfd.readouterr().out == "shown\n3\n"


def test_source_of_a_xonsh_script_with_no_extension(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """`#!/usr/bin/env xonsh` runs the file with xonsh's `source -e`, which accepts a
    file with no `.xsh`."""
    (tmp_path / "f").write_text("#!/usr/bin/env xonsh\n$XOXO_FROM_XONSH = 'x' * 2\n")
    shell, pipe = repl
    pipe.send_text(
        f"source {tmp_path / 'f'}{ENTER}echo $XOXO_FROM_XONSH{ENTER}{CTRL_D}"
    )
    shell.run()
    assert capfd.readouterr().out == "xx\n"


def test_source_xoxo_runs_any_file_as_xoxo(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    (tmp_path / "f.sh").write_text("Y = 4\n")
    shell, pipe = repl
    pipe.send_text(f"source-xoxo {tmp_path / 'f.sh'}{ENTER}@ Y{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "4\n"


def test_source_of_a_failing_file_sets_the_status(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    (tmp_path / "f.xo").write_text("false\n")
    shell, pipe = repl
    pipe.send_text(f"source {tmp_path / 'f.xo'}{ENTER}@ $?{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "<returncode=1>\n"


def test_a_prompt_that_runs_commands_keeps_the_status(
    session: Session, repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    from dataclasses import replace

    from xoxo.config import config
    from xoxo.interpreter.execute import run_source

    saved = replace(config)
    shell, pipe = repl
    run_source(
        session,
        SourceFile(
            "<rc>",
            "from xoxo.config import config\nconfig.prompt = lambda: $(echo p) + '> '",
        ),
        interactive=False,
    )
    try:
        pipe.send_text(f"false{ENTER}@ $?{ENTER}{CTRL_D}")
        shell.run()
    finally:
        config.prompt = saved.prompt
    assert capfd.readouterr().out == "<returncode=1>\n"


# --- history and auto-suggest (T7.3): prompt_toolkit's own, nothing more ---------------

UP, RIGHT, CTRL_R, CTRL_E = "\x1b[A", "\x1b[C", "\x12", "\x05"


def send_later(pipe: Any, *parts: str, delay: float = 0.5) -> None:
    """Send ``parts`` one after the other, ``delay`` apart, from a thread: ptk loads
    the history in the background, and a key that needs it must not arrive first."""

    def feed() -> None:
        for part in parts:
            time.sleep(delay)
            pipe.send_text(part)

    threading.Thread(target=feed, daemon=True).start()


def saved_history(path: Path) -> list[str]:
    """The entries of a history file, oldest first."""
    from prompt_toolkit.history import FileHistory

    return list(reversed(list(FileHistory(str(path)).load_history_strings())))


def test_inputs_are_appended_to_the_history_file_in_order(
    repl: tuple[Repl, Any], isolated_history: Path
) -> None:
    shell, pipe = repl
    pipe.send_text(f"echo one{ENTER}echo two{ENTER}{CTRL_D}")
    shell.run()
    assert saved_history(isolated_history) == ["echo one", "echo two"]


def test_the_history_directory_is_private(
    repl: tuple[Repl, Any], isolated_history: Path
) -> None:
    assert isolated_history.parent.stat().st_mode & 0o777 == 0o700


def test_a_multiline_input_is_one_entry_and_up_recalls_it_whole(
    repl: tuple[Repl, Any], isolated_history: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    send_later(pipe, f"echo a \\{ENTER}b{ENTER}", f"{UP}{ENTER}{CTRL_D}")
    shell.run()
    assert saved_history(isolated_history) == ["echo a \\\nb"]
    assert capfd.readouterr().out == "a b\na b\n"


def test_blank_inputs_are_not_stored(
    repl: tuple[Repl, Any], isolated_history: Path
) -> None:
    shell, pipe = repl
    pipe.send_text(f"{ENTER}{ENTER}true{ENTER}{CTRL_D}")
    shell.run()
    assert saved_history(isolated_history) == ["true"]


def test_an_input_after_a_space_runs_and_is_not_stored(
    repl: tuple[Repl, Any], isolated_history: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f" echo secret{ENTER}echo kept{ENTER}{CTRL_D}")
    assert shell.run() == 0
    assert capfd.readouterr().out == "secret\nkept\n"
    assert saved_history(isolated_history) == ["echo kept"]


def test_an_indented_block_after_a_space_runs(
    repl: tuple[Repl, Any],
    ran: list[str],
    isolated_history: Path,
    capfd: pytest.CaptureFixture[str],
) -> None:
    shell, pipe = repl
    pipe.send_text(f"  if True:{ENTER}y(){ENTER}{ENTER}{CTRL_D}")
    shell.run()
    assert ran == ["if True:\n    y()\n    "]  # the margin is dropped
    assert saved_history(isolated_history) == []


def test_an_unwritable_history_warns_and_the_shell_runs(
    session: Session,
    tmp_path: Path,
    capfd: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from xoxo.config import config

    blocker = tmp_path / "file"
    blocker.write_text("")
    monkeypatch.setattr(config, "history_path", blocker / "history")
    with create_pipe_input() as pipe:
        shell = Repl(session, input=pipe, output=DummyOutput())
        pipe.send_text(f"echo ok{ENTER}{CTRL_D}")
        shell.run()
    captured = capfd.readouterr()
    assert captured.out == "ok\n"
    assert (
        captured.err
        == f"xoxo: history: {blocker / 'history'}: File exists; not saved\n"
    )


def test_right_arrow_accepts_the_history_suggestion(
    session: Session,
    isolated_history: Path,
    capfd: pytest.CaptureFixture[str],
) -> None:
    isolated_history.parent.mkdir(parents=True)
    isolated_history.write_text("\n# 2026-01-01 00:00:00.000000\n+echo hello\n")
    with create_pipe_input() as pipe:
        shell = Repl(session, input=pipe, output=DummyOutput())
        send_later(pipe, "ec", RIGHT, f"{ENTER}{CTRL_D}")
        shell.run()
    assert capfd.readouterr().out == "hello\n"


ALT_RIGHT, ALT_RIGHT_2, CTRL_RIGHT, HOME = (
    "\x1b[1;3C",
    "\x1b\x1b[C",
    "\x1b[1;5C",
    "\x1b[H",
)


def key_parts(keys: str) -> list[str]:
    """``keys`` cut into text runs and single keys: ptk reads the suggestion between
    keys, so a key that needs it must not arrive in the same chunk as the text."""
    return re.findall(r"[^\x1b\r]+|\x1b\x1b\[C|\x1b\[[0-9;]*[A-Za-z]|\r", keys)


def run_with_history(
    session: Session, history_file: Path, entries: list[str], *parts: str
) -> None:
    """Run the prompt on a history of ``entries`` (oldest first) and ``parts``."""
    history_file.parent.mkdir(parents=True)
    history_file.write_text(
        "".join(
            f"\n# 2026-01-01 00:00:0{i}.000000\n"
            + "".join(f"+{line}\n" for line in e.split("\n"))
            for i, e in enumerate(entries)
        )
    )
    with create_pipe_input() as pipe:
        shell = Repl(session, input=pipe, output=DummyOutput())
        send_later(pipe, *parts, delay=0.3)
        shell.run()


# (history, keys typed, output)
HISTORY_KEYS = [
    (["echo one", "ls -d /"], f"ec{UP}{ENTER}", "one\n"),
    (["echo one", "ls -d /"], f"{UP}{ENTER}", "/\n"),
    (["echo one", "ls -d /"], f"zz{UP}{ENTER}", ""),
    (["for i in range(1):\n    print(i)"], f"for{UP}{ENTER}{ENTER}", "0\n"),
    (["echo one two"], f"ech{ALT_RIGHT}{ENTER}", "\n"),
    (["echo one two"], f"ech{ALT_RIGHT}{ALT_RIGHT}{ENTER}", "one\n"),
    (["echo one two"], f"ech{CTRL_RIGHT}{CTRL_RIGHT}{ENTER}", "one\n"),
    (["echo one two"], f"ech{ALT_RIGHT_2}{ALT_RIGHT_2}{ENTER}", "one\n"),
    (["echo /etc/host"], f"echo{ALT_RIGHT * 3}{ENTER}", "/etc/host\n"),
]


@pytest.mark.parametrize(("entries", "keys", "out"), HISTORY_KEYS)
def test_history_keys(
    session: Session,
    isolated_history: Path,
    capfd: pytest.CaptureFixture[str],
    entries: list[str],
    keys: str,
    out: str,
) -> None:
    run_with_history(session, isolated_history, entries, *key_parts(keys), CTRL_D)
    assert capfd.readouterr().out == out


def test_alt_right_without_a_suggestion_moves_a_word(
    session: Session, isolated_history: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    run_with_history(
        session,
        isolated_history,
        [],
        *key_parts(f"echo x{HOME}{ALT_RIGHT}y{ENTER}"),
        CTRL_D,
    )
    assert "echoy: command not found" in capfd.readouterr().err


def test_enter_during_ctrl_r_runs_the_line_found(
    session: Session, isolated_history: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    isolated_history.parent.mkdir(parents=True)
    isolated_history.write_text(
        "\n# 2026-01-01 00:00:00.000000\n+echo hello\n"
        "\n# 2026-01-01 00:00:01.000000\n+echo other\n"
    )
    with create_pipe_input() as pipe:
        shell = Repl(session, input=pipe, output=DummyOutput())
        send_later(pipe, f"{CTRL_R}hel{ENTER}{CTRL_D}")
        shell.run()
    assert capfd.readouterr().out == "hello\n"


def test_a_history_file_that_vanishes_warns_once_and_the_shell_goes_on(
    repl: tuple[Repl, Any],
    isolated_history: Path,
    capfd: pytest.CaptureFixture[str],
) -> None:
    import shutil

    shell, pipe = repl
    pipe.send_text(f"echo one{ENTER}")
    send_later(
        pipe,
        f"echo two{ENTER}",
        f"echo three{ENTER}",
        UP,
        f"{ENTER}{CTRL_D}",
        delay=0.6,
    )
    # remove the directory after the first input was stored
    threading.Timer(0.3, shutil.rmtree, [isolated_history.parent]).start()
    shell.run()
    captured = capfd.readouterr()
    assert captured.out == "one\ntwo\nthree\nthree\n"  # Up recalls the last
    assert captured.err.count("not saved") == 1
    assert "Traceback" not in captured.err
    assert f"xoxo: history: {isolated_history}: " in captured.err


def test_a_background_job_is_announced_and_reported_when_it_ends(
    session: Session, repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    session.interactive = True
    shell, pipe = repl
    pipe.send_text(f"sleep 0.2 &{ENTER}")
    # the job ends during the pause, before the next prompt is drawn
    send_later(pipe, f"true{ENTER}{CTRL_D}", delay=1.0)
    shell.run()
    err = capfd.readouterr().err
    first, second = err.splitlines()[:2]
    assert first.startswith("[1] ") and first[4:].isdigit()
    assert second == "[1]+  Done                    sleep 0.2"


def test_a_job_in_a_thread_is_numbered_without_a_pid(
    session: Session, repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    session.interactive = True
    shell, pipe = repl
    pipe.send_text(f"( sleep 0.2 ) &{ENTER}")
    send_later(pipe, f"true{ENTER}{CTRL_D}", delay=1.0)
    shell.run()
    first, second = capfd.readouterr().err.splitlines()[:2]
    assert first == "[1]"
    assert second == "[1]+  Done                    ( … )"


@pytest.mark.parametrize("command", ["sleep 0.2", "( sleep 0.2 )"])
def test_a_disowned_job_is_not_reported(
    command: str,
    session: Session,
    repl: tuple[Repl, Any],
    capfd: pytest.CaptureFixture[str],
) -> None:
    session.interactive = True
    define_backend_builtins(session.backend, session.background)
    shell, pipe = repl
    pipe.send_text(f"{command} &{ENTER}disown{ENTER}")
    send_later(pipe, f"true{ENTER}{CTRL_D}", delay=1.0)
    shell.run()
    err = capfd.readouterr().err
    assert err.startswith("[1]")
    assert "Done" not in err


def test_a_sourced_file_in_the_background_is_a_job(
    session: Session,
    repl: tuple[Repl, Any],
    capfd: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    session.interactive = True
    shell, pipe = repl
    file = tmp_path / "f.xo"
    file.write_text("sleep 0.2\n")
    pipe.send_text(f"source-xoxo {file} &{ENTER}")
    send_later(pipe, f"true{ENTER}{CTRL_D}", delay=1.0)
    shell.run()
    first, second = capfd.readouterr().err.splitlines()[:2]
    assert first == "[1]"
    assert second.startswith("[1]+  Done ")


# --- `$?` after an error at the prompt (T7.7, interim) ----------------------

# (inputs, what `@ $?` shows afterwards)
STATUS_AFTER_ERRORS = [
    ("@ 1/0", "<returncode=1>"),
    ("true\recho $XOXO_UNSET_VARIABLE", "<returncode=1>"),
    ("@ x = $(sh -c 'exit 3')", "<returncode=3>"),
    ("true\recho >(a)", "<returncode=0>"),
    ("nosuch-xoxo", "<returncode=127>"),
]


@pytest.mark.parametrize(("inputs", "shown"), STATUS_AFTER_ERRORS)
def test_status_after_an_error(
    repl: tuple[Repl, Any],
    capfd: pytest.CaptureFixture[str],
    inputs: str,
    shown: str,
) -> None:
    shell, pipe = repl
    pipe.send_text(f"{inputs}{ENTER}@ $?{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == f"{shown}\n"


def test_ctrl_d_after_an_error_exits_with_the_status(repl: tuple[Repl, Any]) -> None:
    shell, pipe = repl
    pipe.send_text(f"@ 1/0{ENTER}{CTRL_D}")
    assert shell.run() == 1


def test_command_not_found_is_one_line_in_the_repl(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"nosuch-xoxo a | cat{ENTER}{CTRL_D}")
    shell.run()
    captured = capfd.readouterr()
    assert captured.out == ""
    assert captured.err == "xoxo: nosuch-xoxo: command not found\n"


def test_a_python_name_used_as_a_command_gets_a_hint(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    """The line and its hint; the value pipe's own failure is silent at the prompt."""
    shell, pipe = repl
    pipe.send_text(f"x = [1]{ENTER}x |> len{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().err == (
        "xoxo: x: command not found\nhint: `x` is a Python name: `@ x` for its value\n"
    )


def test_name_word_alone_assigns_at_the_prompt(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    """Decision 209: nothing is shown, and the global lasts."""
    shell, pipe = repl
    pipe.send_text(f"x=3{ENTER}A=1 B=$A{ENTER}echo $x $B{ENTER}{CTRL_D}")
    shell.run()
    captured = capfd.readouterr()
    assert (captured.out, captured.err) == ("3 1\n", "")
    assert shell.session.namespace["x"] == "3"


def test_an_exported_local_across_inputs(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    """Each input is a compilation of its own: the guard of one reads the export
    that another's function makes."""
    shell, pipe = repl
    pipe.send_text(f'x = "global"{ENTER}@ def g(): print(x){ENTER}{ENTER}')
    pipe.send_text(f'def f():{ENTER}x = "f"{ENTER}$x = "exported"{ENTER}g(){ENTER}')
    pipe.send_text(f"{ENTER}f(){ENTER}g(){ENTER}{CTRL_D}")
    shell.run()
    captured = capfd.readouterr()
    assert (captured.out, captured.err) == ("exported\nglobal\n", "")


def _as_typed(text: str) -> str:
    """The keys that type ``text``: auto-indent gives a block's lines their
    indentation, and an empty line ends the block. For blocks one level deep."""
    lines = [*text.split("\n"), ""]
    keys = []
    for line, after in pairwise(lines):
        keys.append(line.lstrip() + ENTER)
        if line.startswith(" ") and not after.startswith(" "):
            keys.append(ENTER)
    return "".join(keys)


@pytest.fixture
def design_env(
    xonsh_session: XonshBackend, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[None]:
    """What ``tests/cases/design_variables.xo`` expects of ``xoxo -c``, in this
    process, which its writes must not outlive."""
    env = XSH.env
    path = list(env["PATH"])
    names = ("HOME", "PWD", "EDITOR", "LANG", "NEW", "MODE")
    saved = {name: env[name] for name in names if name in env}
    locale_before = locale.setlocale(locale.LC_ALL)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", list(sys.path))
    env.update(HOME=str(tmp_path / "home"), PWD=str(tmp_path), EDITOR="inherited")
    try:
        yield
    finally:
        sys.modules.pop("home_library", None)
        for name in names:
            env.pop(name, None)
        env.update(saved)
        env["PATH"] = path
        locale.setlocale(locale.LC_ALL, locale_before)


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(c, id=c.id)
        for c in all_cases()
        if c.path.name == "design_variables.xo"
    ],
)
def test_the_designs_examples_typed_at_the_prompt(
    design_env: None,
    repl: tuple[Repl, Any],
    capfd: pytest.CaptureFixture[str],
    case: Case,
) -> None:
    shell, pipe = repl
    pipe.send_text(_as_typed(case.text) + CTRL_D)
    status = shell.run()
    captured = capfd.readouterr()
    assert case.stdout is not None
    assert run_expectations(captured.out, status) == run_expectations(
        case.stdout, case.status
    ), captured.err
    assert captured.err == ""


def test_there_is_no_history_command(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    """Not-found with its hint; `$?` is 127."""
    shell, pipe = repl
    pipe.send_text(f"history{ENTER}@ $?{ENTER}{CTRL_D}")
    shell.run()
    captured = capfd.readouterr()
    assert captured.err == (
        "xoxo: history: command not found\n"
        "hint: the history is prompt_toolkit's: Up, and ^R to search\n"
    )
    assert captured.out == "<returncode=127>\n"


def test_tab_on_an_empty_command_name_asks_first(
    session: Session, capfd: pytest.CaptureFixture[str]
) -> None:
    """T7.4 on the real session: the question shows, `n` leaves the line alone."""
    from xoxo.completion.engine import Engine
    from xoxo.interpreter.sources import SessionSources
    from xoxo.repl.completer import XoxoCompleter

    completer = XoxoCompleter(Engine(SessionSources(session)))
    with create_pipe_input() as pipe:
        shell = Repl(session, input=pipe, output=DummyOutput(), completer=completer)
        send_later(pipe, "\t", "n", f"echo after{ENTER}{CTRL_D}", delay=0.3)
        shell.run()
    out = capfd.readouterr().out
    assert out.startswith("Display all ") and "possibilities? (y or n)\n" in out
    assert out.endswith("after\n")


def test_prompt_toolkit_settings_are_passed_on(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`config.prompt_toolkit` reaches the `PromptSession`; its `key_bindings` are
    added to xoxo's, not in their place."""
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.shortcuts import CompleteStyle

    from xoxo.config import config

    extra = KeyBindings()

    @extra.add("c-t")
    def _(event: Any) -> None:
        pass

    monkeypatch.setattr(
        config,
        "prompt_toolkit",
        {"complete_style": CompleteStyle.READLINE_LIKE, "key_bindings": extra},
    )
    with create_pipe_input() as pipe:
        shell = Repl(session, input=pipe, output=DummyOutput())
    assert shell.prompt.complete_style == CompleteStyle.READLINE_LIKE
    assert shell.prompt.key_bindings is not None
    keys = {
        tuple(getattr(key, "value", key) for key in binding.keys)
        for binding in shell.prompt.key_bindings.bindings
    }
    assert {("c-t",), ("c-i",), ("c-m",)} <= keys


def test_readline_display_completes_on_tab(
    session: Session, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    """With READLINE_LIKE, Tab completes through ptk's readline display (a fixed
    completer: the real one depends on what the `$PATH` holds)."""
    from prompt_toolkit.completion import WordCompleter
    from prompt_toolkit.shortcuts import CompleteStyle

    from xoxo.config import config

    monkeypatch.setattr(
        config, "prompt_toolkit", {"complete_style": CompleteStyle.READLINE_LIKE}
    )
    with create_pipe_input() as pipe:
        shell = Repl(
            session,
            input=pipe,
            output=DummyOutput(),
            completer=WordCompleter(["echo", "exit"]),
        )
        send_later(pipe, "ech", "\t", f" hi{ENTER}{CTRL_D}", delay=0.3)
        shell.run()
    assert capfd.readouterr().out.endswith("hi\n")


# --- command hooks (T13.1) ----------------------------------------------------------


def test_exit_calls_after_command_with_its_status(
    repl: tuple[Repl, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    from xoxo.config import config

    seen: list[tuple[str, int]] = []
    monkeypatch.setattr(config, "before_command", [])
    monkeypatch.setattr(
        config,
        "after_command",
        [lambda text, status, seconds: seen.append((text, status))],
    )
    shell, pipe = repl
    pipe.send_text(f"false{ENTER}exit 3{ENTER}")
    assert shell.run() == 3
    assert seen == [("false", 1), ("exit 3", 3)]


class TerminalOutput(DummyOutput):
    """A dummy output that says it is a terminal and records what is written raw."""

    def __init__(self, fd: int, log: list[str]) -> None:
        self.fd, self.log = fd, log

    def fileno(self) -> int:
        return self.fd

    def write_raw(self, data: str) -> None:
        self.log.append(data)


@pytest.mark.parametrize("ends_with", [CTRL_D, CTRL_C + CTRL_D])
def test_modify_other_keys_is_on_only_while_the_prompt_reads(
    session: Session, ends_with: str
) -> None:
    import os
    import pty

    log: list[str] = []
    master, slave = pty.openpty()
    try:
        with create_pipe_input() as pipe:
            shell = Repl(session, input=pipe, output=TerminalOutput(slave, log))
            pipe.send_text(f"{ends_with}{CTRL_D}")
            shell.run()
    finally:
        os.close(master)
        os.close(slave)
    assert log[0] == "\x1b[>4;1m"
    assert log[-1] == "\x1b[>4;0m"
    assert log.count("\x1b[>4;1m") == log.count("\x1b[>4;0m")


def test_modify_other_keys_is_off_while_a_command_runs(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T18.0b: the log's last write when the input runs is the OFF one."""
    import os
    import pty

    on, off = "\x1b[>4;1m", "\x1b[>4;0m"
    log: list[str] = []
    at_run: list[str] = []
    real = repl_module.run_source

    def record(session: Session, src: SourceFile, *, interactive: bool) -> int:
        at_run.append(log[-1])
        return real(session, src, interactive=interactive)

    monkeypatch.setattr(repl_module, "run_source", record)
    master, slave = pty.openpty()
    try:
        with create_pipe_input() as pipe:
            shell = Repl(session, input=pipe, output=TerminalOutput(slave, log))
            pipe.send_text(f"echo a{ENTER}{CTRL_D}")
            shell.run()
    finally:
        os.close(master)
        os.close(slave)
    assert at_run == [off]
    assert [w for w in log if w in (on, off)] == [on, off, on, off]


def test_modify_other_keys_is_not_asked_when_output_is_not_a_terminal(
    session: Session,
) -> None:
    import os

    log: list[str] = []
    read_end, write_end = os.pipe()  # `xoxo | cat`: a file descriptor, not a tty
    try:
        with create_pipe_input() as pipe:
            shell = Repl(session, input=pipe, output=TerminalOutput(write_end, log))
            pipe.send_text(CTRL_D)
            shell.run()
    finally:
        os.close(read_end)
        os.close(write_end)
    assert "\x1b[>4;1m" not in log


def test_a_path_assigned_itself_keeps_its_entries(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    """T35.2: `$PATH = "$PATH"` ended the shell (RecursionError at the next read)."""
    shell, pipe = repl
    pipe.send_text(f'$PATH = "$PATH"{ENTER}echo one{ENTER}$PATH = "/x:$PATH"{ENTER}')
    pipe.send_text(f"echo two{ENTER}ls /{ENTER}{CTRL_D}")
    assert shell.run() == 0
    assert capfd.readouterr().out.startswith("one\ntwo\n")


@pytest.mark.parametrize(
    ("line", "hinted"),
    [
        ("if True: ls", True),
        ('for f in ["a"]: ls -la', True),
        ("if True: nosuchname_x", False),
    ],
)
def test_a_command_in_a_prompt_block_gets_the_dollar_hint(
    repl: tuple[Repl, Any],
    capfd: pytest.CaptureFixture[str],
    line: str,
    hinted: bool,
) -> None:
    shell, pipe = repl
    pipe.send_text(f"{line}{ENTER}{CTRL_D}")
    shell.run()
    err = capfd.readouterr().err
    assert "NameError" in err
    assert ("hint: prefix with `$ ` to run it as a command" in err) is hinted


SHIFT_ENTER = "\x1b[27;2;13~"


def test_lone_name_shows_its_value(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"x = [1, 2]{ENTER}@x  # why{ENTER}$HOME{ENTER}{CTRL_D}")
    shell.run()
    out = capfd.readouterr().out
    assert out.splitlines()[0] == "[1, 2]"
    assert out.splitlines()[1] == repr(shell.session.backend.env_str("HOME"))


def test_lone_unset_name_is_an_error_not_a_command(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"@nope{ENTER}{CTRL_D}")
    shell.run()
    captured = capfd.readouterr()
    assert captured.out == ""
    assert "nope" in captured.err


def test_lone_name_holding_a_command_prefills_the_next_prompt(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"c = 'echo'{ENTER}@c{ENTER}{ENTER}{CTRL_D}")
    shell.run()
    # 'echo' is shown, then `$ @(c)` runs it (an empty line)
    assert capfd.readouterr().out == "'echo'\n\n"


def test_lone_env_name_holding_a_command_prefills_the_next_prompt(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"$C = 'echo'{ENTER}$C{ENTER}{ENTER}{CTRL_D}")
    assert shell.run() == 0
    assert capfd.readouterr().out == "'echo'\n\n"


def test_lone_name_that_is_not_a_command_does_not_prefill(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f"c = 'no such command'{ENTER}@c{ENTER}{ENTER}{CTRL_D}")
    shell.run()
    assert capfd.readouterr().out == "'no such command'\n"
    assert shell.count == 2  # the empty Enter ran nothing


def test_decorator_at_the_prompt_needs_shift_enter(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(
        f"def deco(f): return f{ENTER}"
        f"@deco{SHIFT_ENTER}def g(): return 5{ENTER}{ENTER}"
        f"@ g(){ENTER}{CTRL_D}"
    )
    shell.run()
    assert capfd.readouterr().out == "5\n"


def test_a_list_of_rows_is_shown_as_a_table(
    repl: tuple[Repl, Any], capfd: pytest.CaptureFixture[str]
) -> None:
    shell, pipe = repl
    pipe.send_text(f'@ [{{"a": 1}}, {{"a": 2}}]{ENTER}{CTRL_D}')
    shell.run()
    out = capfd.readouterr().out
    assert out.split()[0] == "a" and "{" not in out


def test_autopair_does_not_pair_in_the_history_search(
    repl: tuple[Repl, Any], ran: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "autopair", True)
    shell, pipe = repl
    pipe.send_text(f"echo 'f(x)'{ENTER}")
    send_later(pipe, f"{CTRL_R}f({ENTER}{CTRL_D}")
    shell.run()
    assert ran[-1] == "echo 'f(x)'"
    assert len(ran) == 2
