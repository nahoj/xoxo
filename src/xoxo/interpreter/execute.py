"""Running source text in a session."""

import os
import signal
import sys
from collections.abc import Callable
from pathlib import Path
from types import CodeType
from typing import Any, NoReturn

from xoxo.compiler import compile_xoxo
from xoxo.interpreter.errors import report
from xoxo.runtime import Session
from xoxo.runtime.aliases import AliasError
from xoxo.runtime.convert import report_exit
from xoxo.runtime.sourced import source_namespace
from xoxo.runtime.types import CommandError, Result
from xoxo.syntax import SourceFile, XoxoSyntaxError

__all__ = [  # for `cli`
    "guarded",
    "open_script",
    "report_exit",
    "run_file",
    "run_source",
    "run_stdin",
]


def run_source(
    session: Session,
    src: SourceFile,
    *,
    interactive: bool,
    hint: str | None = None,
    path: str | None = None,
) -> int:
    """Compile and run ``src``, in a subshell in the namespace of its own
    (``source_namespace``); return the exit status of ``$?`` afterwards.

    An uncaught exception is reported and gives 1, except a failed command (a
    ``CommandError``), which gives its own status. `exit N` raises
    ``SystemExit``, which the caller handles (see ``report_exit``). ``hint`` is one more
    line printed after the report of a syntax error. ``path`` is the file that ``src``
    was read from, when it is one: ``__file__`` while it runs.
    """
    try:
        code = compile_xoxo(src, interactive=interactive)
        namespace = source_namespace(session.variables)
        if path is None:
            exec(code, namespace)
        else:
            _exec_file(code, namespace, os.path.abspath(path))
    except Exception as error:  # includes XoxoSyntaxError
        report(
            error,
            interactive=interactive,
            is_command=lambda name: name in session.backend.command_names(),
        )
        if hint is not None and isinstance(error, XoxoSyntaxError):
            print(hint, file=sys.stderr)
        if interactive and (status := _status_after(session, error)) is not None:
            session.last_result = status
        return _status_of(error)
    return session.last_result.returncode


def _exec_file(code: CodeType, namespace: dict[str, Any], path: str) -> None:
    """``exec`` with ``__file__`` set to ``path``, then what it was before (decision
    214). The item itself: a ``Sourced`` answers `in` and `[]` for the session too."""
    # Not a `@contextmanager`: its frames would show in the user's tracebacks.
    was_set = dict.__contains__(namespace, "__file__")
    previous = dict.get(namespace, "__file__")
    namespace["__file__"] = path
    try:
        exec(code, namespace)
    finally:
        if was_set:
            namespace["__file__"] = previous
        else:
            dict.pop(namespace, "__file__", None)


def _status_of(error: Exception) -> int:
    """The exit status that an uncaught exception gives."""
    if isinstance(error, CommandError):
        return error.exit_status
    return 2 if isinstance(error, AliasError) else 1


def _status_after(session: Session, error: Exception) -> Result | None:
    """What `$?` becomes after an error reported at the interactive top level, or None
    to leave it (interim: the PO may choose another rule; this is the
    one function to change). A run-time error that is not a failed command is
    `<returncode=1>`; a failed command's ``Result`` is already `$?`, unless
    ``check_returncode`` raised for one of an earlier line; a syntax error ran
    nothing."""
    if isinstance(error, XoxoSyntaxError):
        return None
    if isinstance(error, CommandError) and error.result.returncode != 0:
        already = session.last_result.returncode == error.result.returncode
        return None if already else error.result
    if isinstance(error, AliasError):
        return Result(2, (2,))
    return Result(1, (1,))


def open_script(path: str) -> SourceFile | None:
    """Read a script; on failure print the reason and return None."""
    try:
        data = Path(path).read_bytes()
    except OSError as error:
        print(f"xoxo: {path}: {error.strerror}", file=sys.stderr)
        return None
    return decode_source(path, data)


def decode_source(name: str, data: bytes) -> SourceFile | None:
    """The source text of ``data`` (UTF-8); when it is not, print the line and the byte
    that are wrong (no traceback) and return None."""
    try:
        return SourceFile(name, data.decode("utf-8"))
    except UnicodeDecodeError as error:
        line = data.count(b"\n", 0, error.start) + 1
        print(
            f"xoxo: {name}: line {line}: not valid UTF-8 "
            f"(byte 0x{data[error.start]:02x})",
            file=sys.stderr,
        )
        return None


def run_file(session: Session, path: str, argv: list[str]) -> int:
    """Run a script with ``sys.argv = [path, *argv]``; 2 if it cannot be read.

    Like ``run_source``, lets ``SystemExit`` from `exit` propagate.
    """
    src = open_script(path)
    if src is None:
        return 2
    sys.argv = [path, *argv]
    return run_source(session, src, interactive=False, path=path)


def run_stdin(session: Session) -> int:
    """Read standard input to the end and run it as the script `<stdin>`,
    with ``sys.argv = ["<stdin>"]``; 2 if it is not UTF-8."""
    sys.argv = ["<stdin>"]
    src = decode_source("<stdin>", sys.stdin.buffer.read())
    if src is None:
        return 2
    return run_source(session, src, interactive=False)


def guarded(session: Session, run: Callable[[], int]) -> int:
    """Run a script: `exit` gives its status, ^C is ``interrupted``. The session is
    left at the end (``Session.leave``)."""
    try:
        return run()
    except SystemExit as exit_:  # the `exit` command
        return report_exit(exit_)
    except KeyboardInterrupt:
        interrupted(session)
    finally:
        session.leave()


def interrupted(session: Session | None) -> NoReturn:
    """^C in a script (interim: what bash does): print nothing, remove the
    session's temp dir (if there is a session yet), and die of SIGINT so that the caller
    sees the signal (and a calling loop can stop). The PO's other options: one line
    `^C` and `exit(130)`, or Python's traceback."""
    if session is not None:
        session.close()
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    os.kill(os.getpid(), signal.SIGINT)
    os._exit(128 + signal.SIGINT)  # not reached: the default action ends the process
