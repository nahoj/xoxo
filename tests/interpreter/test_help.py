"""`help NAME` over the real xonsh backend (decisions 184, 185)."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from xonsh.built_ins import XSH

from tests.fakes import FakeBackend
from xoxo.interpreter.builtins.help import USAGE, help_builtin, section_of
from xoxo.lsp.sources import session_commands
from xoxo.runtime import Session
from xoxo.runtime.definitions import Definition
from xoxo.runtime.xonsh_backend import XonshBackend


@pytest.fixture
def session(xonsh_session: XonshBackend) -> Iterator[Session]:
    value = Session(xonsh_session, {})
    try:
        yield value
    finally:
        value.close()


def run(
    session: Session, capsys: pytest.CaptureFixture[str], *args: str
) -> tuple[int, str, str]:
    status = help_builtin(session, args)
    out = capsys.readouterr()
    return status, out.out, out.err


def test_every_builtin_has_a_section_on_the_page(xonsh_session: XonshBackend) -> None:
    # the names the session defines itself are the lsp's list (a test compares it)
    names = xonsh_session._own.names | session_commands() - {
        "ls",
        "grep",
        "egrep",
        "fgrep",
    }
    missing = sorted(n for n in names if section_of(n) is None)
    assert missing == []


@pytest.mark.parametrize("args", [[], ["-h"], ["--help"]])
def test_the_usage(
    session: Session, capsys: pytest.CaptureFixture[str], args: list[str]
) -> None:
    assert run(session, capsys, *args) == (0, USAGE, "")
    assert USAGE.startswith("usage: help NAME\n")


def test_an_unknown_option_and_two_names(
    session: Session, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(session, capsys, "-x") == (2, "", "help: -x: option not supported\n")
    assert run(session, capsys, "a", "b") == (2, "", USAGE)


def test_an_unknown_name_and_the_python_hint(
    session: Session, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(session, capsys, "xoxo-nosuch") == (
        1,
        "",
        "help: xoxo-nosuch: not found\n",
    )
    assert run(session, capsys, "for") == (
        1,
        "",
        'help: for: not found\nhint: help("for") is Python\'s help\n',
    )
    assert run(session, capsys, "len")[2].endswith(
        'hint: help("len") is Python\'s help\n'
    )


def test_a_builtin_shows_its_section_then_its_parser(
    session: Session, capsys: pytest.CaptureFixture[str]
) -> None:
    status, out, _ = run(session, capsys, "pushd")
    assert status == 0
    assert out.startswith("pushd is a shell builtin\n")
    assert "Xonsh builtins" in out and "usage: pushd" in out
    assert out.index("Xonsh builtins") < out.index("usage: pushd")


def test_an_alias_shows_its_target(
    session: Session, capsys: pytest.CaptureFixture[str]
) -> None:
    XSH.aliases["xoxo-t-ll"] = ["pushd", "-q"]
    try:
        _, out, _ = run(session, capsys, "xoxo-t-ll")
    finally:
        del XSH.aliases["xoxo-t-ll"]
    lines = out.splitlines()
    assert lines[0] == "xoxo-t-ll is aliased to `pushd -q'"
    assert lines[1] == "pushd is a shell builtin"


def test_an_alias_of_its_own_name_shows_the_next_definition(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend = FakeBackend()
    backend.defined["f"] = [
        Definition("alias", "f --x"),
        Definition("function", "a.py:3", "Does f."),
    ]
    session = Session(backend, {})
    try:
        status, out, _ = run(session, capsys, "f")
    finally:
        session.close()
    assert status == 0
    assert out == ("f is aliased to `f --x'\nf is a function alias (a.py:3)\nDoes f.\n")


def test_an_alias_whose_target_runs_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend = FakeBackend()
    backend.defined["f"] = [Definition("alias", "xoxo-nosuch -v")]
    session = Session(backend, {})
    try:
        result = run(session, capsys, "f")
    finally:
        session.close()
    assert result == (
        1,
        "f is aliased to `xoxo-nosuch -v'\n",
        "help: xoxo-nosuch: not found\n",
    )


def test_a_function_without_a_docstring(capsys: pytest.CaptureFixture[str]) -> None:
    backend = FakeBackend()
    backend.defined["f"] = [Definition("function", "")]
    session = Session(backend, {})
    try:
        _, out, _ = run(session, capsys, "f")
    finally:
        session.close()
    assert out == "f is a function alias\n(no docstring)\n"


FAKE_MAN = """#!/bin/sh
if [ "$1" = -w ]; then [ "$2" = known ]; exit; fi
echo "MAN $1"
"""
FAKE_TOOL = """#!/bin/sh
echo "usage: tool $*"
if [ -t 0 ] || [ -n "$(cat)" ]; then echo stdin not empty; else echo stdin empty; fi
exit ${TOOL_STATUS:-0}
"""


@pytest.fixture
def fakes(tmp_path: Path) -> Iterator[Path]:
    for name, text in (
        ("man", FAKE_MAN),
        ("tool", FAKE_TOOL),
        ("known", "#!/bin/sh\n"),
    ):
        path = tmp_path / name
        path.write_text(text)
        path.chmod(0o755)
    saved = {key: XSH.env.get(key) for key in ("PATH", "PAGER", "TOOL_STATUS")}
    XSH.env["PATH"] = [str(tmp_path), *XSH.env["PATH"]]
    XSH.env["PAGER"] = "cat"
    try:
        yield tmp_path
    finally:
        for key, value in saved.items():
            if value is None:
                XSH.env.pop(key, None)
            else:
                XSH.env[key] = value


def run_text(
    session: Session, capfd: pytest.CaptureFixture[str], *args: str
) -> tuple[int, str]:
    """`help ARGS`: its status and what it and its children wrote to stdout."""
    status = help_builtin(session, args)
    return status, capfd.readouterr().out


def test_a_file_with_a_man_page_runs_man(
    session: Session, fakes: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    status, out = run_text(session, capfd, "known")
    assert (status, out) == (0, f"known is {fakes}/known\nMAN known\n")


def test_a_file_without_one_shows_its_help_with_no_input(
    session: Session, fakes: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    status, out = run_text(session, capfd, "tool")
    assert (status, out) == (
        0,
        f"tool is {fakes}/tool\nusage: tool --help\nstdin empty\n",
    )


@pytest.mark.parametrize("pager", ["", "xoxo-no-such-pager"])
def test_no_pager_still_shows_the_help(
    session: Session, fakes: Path, capfd: pytest.CaptureFixture[str], pager: str
) -> None:
    XSH.env["PAGER"] = pager
    if not pager:
        XSH.env["PATH"] = [str(fakes), "/nonexistent"]  # no `less` either
    status, out = run_text(session, capfd, "tool")
    assert status == 0 and "usage: tool --help\n" in out


def test_an_alias_to_a_file_shows_both_lines_then_the_help(
    session: Session, fakes: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    XSH.aliases["t"] = ["tool", "-v"]
    try:
        status, out = run_text(session, capfd, "t")
    finally:
        del XSH.aliases["t"]
    assert status == 0
    assert out.splitlines()[:3] == [
        "t is aliased to `tool -v'",
        f"tool is {fakes}/tool",
        "usage: tool --help",
    ]


def test_the_status_is_the_help_commands(
    session: Session,
    fakes: Path,
    capfd: pytest.CaptureFixture[str],
) -> None:
    XSH.env["TOOL_STATUS"] = "2"
    status, _ = run_text(session, capfd, "tool")
    assert status == 2


def test_the_section_of_a_heading_with_several_names() -> None:
    assert section_of("xexec") == section_of("exec") is not None
    assert section_of("nosuch") is None
