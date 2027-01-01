"""Command-line parsing and `--dump`, in process (nothing here starts a session)."""

import ast
import importlib.util
import signal
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from xoxo import __version__
from xoxo.cli import main


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        main(["--version"])
    assert info.value.code == 0
    assert capsys.readouterr().out == f"xoxo {__version__}\n"


def test_main_leaves_sigint_alone_until_a_session_exists() -> None:
    """T14.0a: `SIG_DFL` stays through the imports and `start_session` (a ^C raised
    in an import lock's weakref callback is ignored by CPython and was lost); here a
    command that starts none. `SIG_IGN` stands for the entry module's `SIG_DFL`, so
    that a stray ^C cannot kill the test run."""
    before = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        with pytest.raises(SystemExit):
            main(["--version"])
        assert signal.getsignal(signal.SIGINT) is signal.SIG_IGN
    finally:
        signal.signal(signal.SIGINT, before)


def test_a_script_runs_with_pythons_sigint_handler() -> None:
    """The handler is back before the script's first statement (`guarded` needs it),
    though the entry module leaves SIGINT at its default action (a process of its own:
    the entry module is never imported here)."""
    code = "import signal; print(signal.getsignal(signal.SIGINT).__name__)"
    done = subprocess.run(
        [sys.executable, "-m", "xoxo", "-c", code],
        capture_output=True,
        text=True,
        check=False,
    )
    assert (done.stdout, done.returncode) == ("default_int_handler\n", 0), done.stderr


def test_entry_module_sets_sigint_first() -> None:
    """T10.0b: the first two statements after the docstring (read with `ast`)."""
    # never imported here: it would set SIGINT to its default action in the test process
    spec = importlib.util.find_spec("xoxo.__main__")
    assert spec is not None and spec.origin is not None
    tree = ast.parse(Path(spec.origin).read_text())
    first, second = tree.body[1:3]
    assert ast.unparse(first) == "import _signal"
    assert ast.unparse(second) == "_signal.signal(_signal.SIGINT, _signal.SIG_DFL)"


def test_console_script_goes_through_the_entry_module() -> None:
    root = Path(__file__).parent.parent
    scripts = tomllib.loads((root / "pyproject.toml").read_text())["project"]["scripts"]
    assert scripts["xoxo"] == "xoxo.__main__:run"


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
    assert main(["--dump", "python", "-c", "echo >(a)"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "process substitution `>(…)`: not implemented yet" in captured.err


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


def _python(code: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60
    )


def test_import_xoxo_loads_no_runtime() -> None:
    done = _python("import sys, xoxo; print('xoxo.runtime' in sys.modules)")
    assert done.stdout == "False\n", done.stderr


def test_runtime_names_are_importable_from_the_package() -> None:
    import xoxo
    from xoxo.runtime import types

    assert xoxo.CommandError is types.CommandError
    assert xoxo.Result is types.Result
    assert xoxo.Job is types.Job
    assert xoxo.converter is types.converter
    with pytest.raises(AttributeError):
        xoxo.Nothing  # noqa: B018


def test_the_repl_catches_sigint_between_start_session_and_the_rc(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T29.6 (architecture.md, Threads, Signals): `SIG_DFL` while xonsh loads,
    Python's handler for the rc file. The entry module's `SIG_DFL` is set here."""
    from xoxo import cli
    from xoxo.interpreter import startup
    from xoxo.repl import loop

    calls: list[tuple[str, object]] = []

    class FakeSession:
        def leave(self) -> None:
            calls.append(("leave", self))

    fake = FakeSession()

    def start_session(*, interactive: bool) -> FakeSession:
        calls.append(("start_session", (interactive, signal.getsignal(signal.SIGINT))))
        return fake

    def run_rc(session: FakeSession) -> None:
        calls.append(("run_rc", (session, signal.getsignal(signal.SIGINT))))

    class FakeRepl:
        def __init__(self, session: FakeSession) -> None:
            calls.append(("Repl", session))

        def run(self) -> int:
            return 0

    monkeypatch.setattr(startup, "start_session", start_session)
    monkeypatch.setattr(startup, "run_rc", run_rc)
    monkeypatch.setattr(loop, "Repl", FakeRepl)
    before = signal.signal(signal.SIGINT, signal.SIG_DFL)
    try:
        assert cli._repl(cli._parser().parse_args([])) == 0
    finally:
        signal.signal(signal.SIGINT, before)
    assert calls == [
        ("start_session", (True, signal.SIG_DFL)),
        ("run_rc", (fake, signal.default_int_handler)),
        ("Repl", fake),
        ("leave", fake),
    ]
