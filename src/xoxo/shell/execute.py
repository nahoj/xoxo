"""Running source text in a session (ARCHITECTURE.md §5.3)."""

import sys
from pathlib import Path

from xoxo.compiler import compile_xoxo
from xoxo.runtime import Session
from xoxo.runtime.convert import exit_status
from xoxo.runtime.types import CommandError
from xoxo.shell.errors import report
from xoxo.syntax import SourceFile

__all__ = ["exit_status", "open_script", "run_file", "run_source"]  # for `cli`


def run_source(session: Session, src: SourceFile, *, interactive: bool) -> int:
    """Compile and run ``src``; return the exit status of ``$?`` afterwards.

    An uncaught exception is reported and gives 1, except a failed command (a
    ``CommandError``), which gives its own status (decision 49). `exit N` raises
    ``SystemExit``, which the caller handles (see ``exit_status``).
    """
    try:
        code = compile_xoxo(src, interactive=interactive)
        exec(code, session.namespace)
    except Exception as error:  # includes XoxoSyntaxError
        report(error, interactive=interactive)
        return error.result.returncode if isinstance(error, CommandError) else 1
    return session.last_result.returncode


def open_script(path: str) -> SourceFile | None:
    """Read a script; on failure print the reason and return None."""
    try:
        return SourceFile(path, Path(path).read_text(encoding="utf-8"))
    except OSError as error:
        print(f"xoxo: {path}: {error.strerror}", file=sys.stderr)
        return None


def run_file(session: Session, path: str, argv: list[str]) -> int:
    """Run a script with ``sys.argv = [path, *argv]``; 2 if it cannot be read.

    Like ``run_source``, lets ``SystemExit`` from `exit` propagate.
    """
    src = open_script(path)
    if src is None:
        return 2
    sys.argv = [path, *argv]
    return run_source(session, src, interactive=False)
