"""``XSH.shell``: how xonsh's ``print_color`` and ``format_color`` come out."""

import io
import os
import pty
from collections.abc import Iterator

import pytest
from pygments.token import Token
from xonsh.built_ins import XSH
from xonsh.tools import format_color, print_color

from xoxo.interpreter.colors import print_tokens
from xoxo.runtime.xonsh_backend import XonshBackend

TOKENS = [(Token.Color.PURPLE, "f.xo"), (Token.Text, ":"), (Token.Name.Builtin, "echo")]


@pytest.fixture
def shell(xonsh_session: XonshBackend) -> Iterator[None]:
    """``XSH.shell`` set for one test: the other tests run without, as before."""
    xonsh_session.set_color_printer(print_tokens)
    yield
    XSH.shell = None


def on_a_terminal(call) -> str:  # type: ignore[no-untyped-def]
    """What ``call(file)`` writes to a terminal."""
    master, slave = pty.openpty()
    with os.fdopen(slave, "w") as out:
        call(out)
        out.flush()
        # read before the slave closes: macOS drops what is pending then
        text = os.read(master, 4096).decode()
    os.close(master)
    return text


def test_tokens_to_a_pipe_are_plain_text(shell: None) -> None:
    out = io.StringIO()
    print_color(TOKENS, file=out)
    assert out.getvalue() == "f.xo:echo\n"


def test_template_to_a_pipe_is_plain_text(shell: None) -> None:
    out = io.StringIO()
    print_color("{RED}error{RESET}: x", file=out, end="")
    assert out.getvalue() == "error: x"


def test_tokens_to_a_terminal_are_coloured(shell: None) -> None:
    text = on_a_terminal(lambda out: print_color(TOKENS, file=out))
    assert "\x1b[" in text
    assert "echo" in text
    assert "Token" not in text


def test_template_to_a_terminal_is_coloured(shell: None) -> None:
    text = on_a_terminal(lambda out: print_color("{RED}error{RESET}", file=out))
    assert "\x1b[" in text
    assert "error" in text
    assert "{RED}" not in text


def test_format_color_returns_escape_sequences(shell: None) -> None:
    text = format_color("{RED}error{RESET}")
    assert "\x1b[" in text
    assert "error" in text
    assert "{RED}" not in text


def test_format_color_accepts_a_ptk_shells_keywords(shell: None) -> None:
    assert "error" in format_color("{RED}error{RESET}", hide=True, force_string=True)


def test_xonsh_still_runs_a_command(shell: None, xonsh_session: XonshBackend) -> None:
    """``XSH.shell`` set: the paths xonsh takes for a shell (title, tty) do not fail."""
    from xoxo.runtime.types import Command

    assert xonsh_session.start((Command(("true",)),), background=False).wait() == (0,)


def test_the_colour_style_is_built_on_first_use(
    shell: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T25.1: no ``XonshStyle`` at install; one, shared, for every later reader."""
    from xonsh import pyghooks

    built: list[object] = []
    real = pyghooks.XonshStyle

    def counting(*args: object, **kwargs: object) -> object:
        built.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr("xoxo.runtime.xonsh_shell.XonshStyle", counting)
    XSH.shell = None
    from xoxo.runtime.xonsh_shell import install

    install(print_tokens)
    assert built == []
    styler = XSH.shell.shell.styler  # type: ignore[attr-defined]
    assert styler is XSH.shell.shell.styler  # type: ignore[attr-defined]
    assert built == [1]
