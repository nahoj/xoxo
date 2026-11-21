"""Running source text in a session (ARCHITECTURE.md §5.3)."""

import os
import signal
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import NoReturn

from xoxo.compiler import compile_xoxo
from xoxo.runtime import Session
from xoxo.runtime.convert import exit_status
from xoxo.runtime.types import Command, CommandError, Result
from xoxo.shell.errors import report
from xoxo.shell.source_language import language_of
from xoxo.syntax import SourceFile, XoxoSyntaxError

__all__ = [  # for `cli`
    "exit_status",
    "guarded",
    "open_script",
    "run_file",
    "run_source",
    "run_stdin",
    "source_file",
    "source_xoxo",
]


def run_source(
    session: Session, src: SourceFile, *, interactive: bool, hint: str | None = None
) -> int:
    """Compile and run ``src``; return the exit status of ``$?`` afterwards.

    An uncaught exception is reported and gives 1, except a failed command (a
    ``CommandError``), which gives its own status. `exit N` raises
    ``SystemExit``, which the caller handles (see ``exit_status``). ``hint`` is one more
    line printed after the report of a syntax error.
    """
    try:
        code = compile_xoxo(src, interactive=interactive)
        exec(code, session.namespace)
    except Exception as error:  # includes XoxoSyntaxError
        report(error, interactive=interactive)
        if hint is not None and isinstance(error, XoxoSyntaxError):
            print(hint, file=sys.stderr)
        if interactive and (status := _status_after(error)) is not None:
            session.last_result = status
        return error.result.returncode if isinstance(error, CommandError) else 1
    return session.last_result.returncode


def _status_after(error: Exception) -> Result | None:
    """What `$?` becomes after an error reported at the interactive top level, or None
    to leave it (interim: the PO may choose another rule; this is the
    one function to change). A run-time error that is not a failed command is
    `<returncode=1>`; a failed command's ``Result`` is already `$?`; a syntax error ran
    nothing."""
    if isinstance(error, CommandError | XoxoSyntaxError):
        return None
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
    return run_source(session, src, interactive=False)


def source_file(session: Session, args: Sequence[str]) -> int:
    """`source FILE [ARGS…]`: run FILE in the language ``language_of`` gives it.

    xoxo: ``source_xoxo``, with a hint toward the other commands after a syntax error
    when nothing said xoxo. Another language: xonsh's `source-xonsh -e`, `source-bash`,
    `source-zsh` or `source-sh` with the same arguments (`-e` because the language is
    already decided: xonsh's `source` refuses an extension it does not know). Status 2
    without a file, 1 for a file that cannot be read.
    """
    if not args:
        print("source: filename argument required", file=sys.stderr)
        return 2
    path = args[0]
    try:
        with open(path, "rb") as file:
            head = file.read(256)
    except OSError as error:
        print(f"xoxo: {path}: {error.strerror}", file=sys.stderr)
        return 1
    language, guessed = language_of(path, head)
    if language == "xoxo":
        hint = None
        if guessed:
            hint = (
                f"hint: `source-bash {path}` runs a bash file, "
                f"`source-xonsh {path}` a xonsh one"
            )
        return source_xoxo(session, args, hint=hint)
    argv = ("source-xonsh", "-e") if language == "xonsh" else (f"source-{language}",)
    statuses = session.backend.start([Command((*argv, *args))], background=False).wait()
    return statuses[-1] if statuses else 0


def source_xoxo(
    session: Session, args: Sequence[str], *, hint: str | None = None
) -> int:
    """`source-xoxo FILE [ARGS…]`: run a xoxo file in the session.

    Status 2 without a file (bash's words), 1 for an unreadable one, else the status
    of the file as a script. With ARGS, ``sys.argv`` is ``[FILE, *ARGS]`` meanwhile.
    The path is relative to the working directory (no ``$PATH`` search). ``hint`` is
    printed after a syntax error.
    """
    if not args:
        print("source-xoxo: filename argument required", file=sys.stderr)
        return 2
    path, rest = args[0], list(args[1:])
    src = open_script(path)
    if src is None:
        return 1
    if not rest:
        return run_source(session, src, interactive=False, hint=hint)
    saved = sys.argv
    sys.argv = [path, *rest]
    try:
        return run_source(session, src, interactive=False, hint=hint)
    finally:
        sys.argv = saved


def run_stdin(session: Session) -> int:
    """Read standard input to the end and run it as the script `<stdin>`,
    with ``sys.argv = ["<stdin>"]``; 2 if it is not UTF-8."""
    sys.argv = ["<stdin>"]
    src = decode_source("<stdin>", sys.stdin.buffer.read())
    if src is None:
        return 2
    return run_source(session, src, interactive=False)


def guarded(session: Session, run: Callable[[], int]) -> int:
    """Run a script: `exit` gives its status, ^C is ``interrupted``."""
    try:
        return run()
    except SystemExit as exit_:  # the `exit` command
        return exit_status(exit_)
    except KeyboardInterrupt:
        interrupted(session)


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
