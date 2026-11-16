"""Command-line parsing and `--dump`, in process (nothing here starts a session)."""

import pytest

from xoxo import __version__
from xoxo.cli import main


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        main(["--version"])
    assert info.value.code == 0
    assert capsys.readouterr().out == f"xoxo {__version__}\n"


DUMPS = [
    ("tokens", "ls | wc", "STMT_U     U 0-0 ''\nW_TEXT     U 0-2 'ls'\n"
        "PIPE       U 3-4 '|'\nW_TEXT     U 5-7 'wc'"),
    ("ast", "ls -la | grep py", "(module (ulist (pipe (cmd ls -la) (cmd grep py))))"),
    (
        "python",
        "ls -la | grep py",
        "__xoxo__.check(__xoxo__.run([__xoxo__.cmd(['ls', '-la']), "
        "__xoxo__.cmd(['grep', 'py'])], joins=('|',)))",
    ),
]  # fmt: skip


@pytest.mark.parametrize(("stage", "code", "expected"), DUMPS)
def test_dump_code(
    capsys: pytest.CaptureFixture[str], stage: str, code: str, expected: str
) -> None:
    assert main(["--dump", stage, "-c", code]) == 0
    assert capsys.readouterr().out == expected + "\n"


def test_dump_file(capsys: pytest.CaptureFixture[str], tmp_path) -> None:  # type: ignore[no-untyped-def]
    script = tmp_path / "s.xo"
    script.write_text("ls\n")
    assert main(["--dump", "ast", str(script)]) == 0
    assert capsys.readouterr().out == '(module (ulist (pipe (cmd ls))) "\\n")\n'


def test_dump_syntax_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--dump", "python", "-c", "ls {a,b}"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "brace expansion: not implemented yet" in captured.err


def test_dump_missing_file(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--dump", "ast", "/nonexistent/s.xo"]) == 2
    assert "/nonexistent/s.xo" in capsys.readouterr().err


def test_dump_needs_a_source(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        main(["--dump", "ast"])
    assert info.value.code == 2
    assert "--dump needs" in capsys.readouterr().err


def test_cursor_needs_complete(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        main(["--cursor", "3", "-c", "true"])
    assert info.value.code == 2
    assert "--cursor needs --complete" in capsys.readouterr().err
