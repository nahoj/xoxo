"""Running source text in a session."""

import os
import signal
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import NoReturn

from xoxo.compiler import compile_xoxo
from xoxo.interpreter.errors import report
from xoxo.interpreter.source_language import Language, language_of
from xoxo.runtime import Session
from xoxo.runtime.aliases import AliasError
from xoxo.runtime.convert import exit_status
from xoxo.runtime.types import Command, CommandError, Result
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
        report(
            error,
            interactive=interactive,
            is_command=lambda name: name in session.backend.command_names(),
        )
        if hint is not None and isinstance(error, XoxoSyntaxError):
            print(hint, file=sys.stderr)
        if interactive and (status := _status_after(error)) is not None:
            session.last_result = status
        return _status_of(error)
    return session.last_result.returncode


def _status_of(error: Exception) -> int:
    """The exit status that an uncaught exception gives."""
    if isinstance(error, CommandError):
        return error.result.returncode
    return 2 if isinstance(error, AliasError) else 1


def _status_after(error: Exception) -> Result | None:
    """What `$?` becomes after an error reported at the interactive top level, or None
    to leave it (interim: the PO may choose another rule; this is the
    one function to change). A run-time error that is not a failed command is
    `<returncode=1>`; a failed command's ``Result`` is already `$?`; a syntax error ran
    nothing."""
    if isinstance(error, CommandError | XoxoSyntaxError):
        return None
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
    return run_source(session, src, interactive=False)


def source_file(session: Session, args: Sequence[str]) -> int:
    """`source FILE…`: run the files in the language ``language_of`` gives them, which
    must be the same for all (status 2 otherwise, nothing run).

    xoxo: as ``source_xoxo``, with a hint toward the other commands after a syntax
    error in a file that nothing said was xoxo. Another language: `source-xonsh -e`
    (xonsh's `source`; `-e` because the language is decided: alone it refuses an
    extension it does not know), `source-bash`, `source-zsh` or `source-sh` with
    `--show-output` (xonsh drops what the file prints otherwise), with every
    file. Status 2 without a file, 1 when one cannot be read (nothing run).
    """
    if not args:
        print("source: filename argument required", file=sys.stderr)
        return 2
    languages: dict[str, tuple[Language, bool]] = {}
    for path in args:
        try:
            with open(path, "rb") as file:
                head = file.read(256)
        except OSError as error:
            print(f"xoxo: {path}: {error.strerror}", file=sys.stderr)
            return 1
        languages[path] = language_of(path, head)
    kinds = {language for language, _ in languages.values()}
    if len(kinds) > 1:
        listed = ", ".join(f"{path} ({lang})" for path, (lang, _) in languages.items())
        print(f"source: files in different languages: {listed}", file=sys.stderr)
        return 2
    (language,) = kinds
    if language == "xoxo":
        hints = {
            path: (
                f"hint: `source-bash {path}` runs a bash file, "
                f"`source-xonsh {path}` a xonsh one"
            )
            for path, (_, guessed) in languages.items()
            if guessed
        }
        return _run_xoxo_files(session, args, hints)
    if language == "xonsh":
        argv: tuple[str, ...] = ("source-xonsh", "-e")
    else:  # what the file prints is shown, as when bash sources it
        argv = (f"source-{language}", "--show-output")
    # A name that starts with `-` would be read as an option by xonsh's commands.
    paths = [f"./{p}" if p.startswith("-") else p for p in args]
    statuses = session.backend.start(
        [Command((*argv, *paths))], background=False
    ).wait()
    return statuses[-1] if statuses else 0


def source_xoxo(session: Session, args: Sequence[str]) -> int:
    """`source-xoxo FILE…`: run xoxo files in the session, in order.

    Status 2 without a file (bash's words), 1 when one cannot be read (nothing run),
    else the status of the last file run: a file that fails stops the others. The paths
    are relative to the working directory (no ``$PATH`` search).
    """
    if not args:
        print("source-xoxo: filename argument required", file=sys.stderr)
        return 2
    return _run_xoxo_files(session, args, {})


def _run_xoxo_files(
    session: Session, paths: Sequence[str], hints: dict[str, str]
) -> int:
    """Read every file first (1 if one cannot be read), then run them until one fails;
    ``hints[path]`` is printed after a syntax error in ``path``."""
    sources = [open_script(path) for path in paths]
    if None in sources:
        return 1
    status = 0
    for path, src in zip(paths, sources, strict=True):
        assert src is not None
        status = run_source(session, src, interactive=False, hint=hints.get(path))
        if status != 0:
            break
    return status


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
