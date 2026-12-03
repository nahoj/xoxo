"""`help NAME` over the real xonsh backend (decisions 184, 185)."""

from collections.abc import Iterator

import pytest
from xonsh.built_ins import XSH

from tests.fakes import FakeBackend
from xoxo.interpreter.help import USAGE, help_builtin, section_of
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


def test_a_function_without_a_docstring(capsys: pytest.CaptureFixture[str]) -> None:
    backend = FakeBackend()
    backend.defined["f"] = [Definition("function", "")]
    session = Session(backend, {})
    try:
        _, out, _ = run(session, capsys, "f")
    finally:
        session.close()
    assert out == "f is a function alias\n(no docstring)\n"


def test_a_file_shows_only_its_line(
    session: Session, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out, _ = run(session, capsys, "cat")
    assert out.splitlines()[0].startswith("cat is ") and out.count("\n") == 1


def test_the_section_of_a_heading_with_several_names() -> None:
    assert section_of("xexec") == section_of("exec") is not None
    assert section_of("nosuch") is None
