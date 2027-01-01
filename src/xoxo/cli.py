"""Command-line entry point.

Only ``argparse``, ``sys`` and the version are imported at module level: everything
else is imported by ``main`` inside the ``KeyboardInterrupt`` guard, so that a ^C in the
first moments (a script's start) is a silent death by SIGINT and not a traceback from
an import, and ``--version`` stays fast and needs no xonsh.
"""

import argparse
import os
import sys
from collections.abc import Sequence
from typing import cast

from xoxo import __version__


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="xoxo",
        description="A shell language mixing Unix shell syntax and Python.",
    )
    parser.add_argument("--version", action="version", version=f"xoxo {__version__}")
    parser.add_argument("-c", dest="code", metavar="CODE", help="run CODE and exit")
    parser.add_argument(
        "--no-rc", action="store_true", help="do not run rc.xo (the REPL only)"
    )
    parser.add_argument(
        "--complete",
        metavar="TEXT",
        help="print the completions of TEXT at --cursor as JSON, and exit",
    )
    parser.add_argument(
        "--cursor",
        type=int,
        metavar="N",
        help="with --complete: the cursor offset (default: the end of TEXT)",
    )
    parser.add_argument(
        "--dump",
        choices=["tokens", "ast", "python"],
        help="print a compilation stage of CODE or FILE instead of running it "
        "(python: without the guard on global reads)",
    )
    parser.add_argument("file", nargs="?", help="a script to run")
    parser.add_argument("args", nargs=argparse.REMAINDER, help="script arguments")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the ``xoxo`` command and return its exit status."""
    try:
        # `xoxo.__main__` left SIGINT at its default action: it stays so while the
        # imports and `start_session` of a script run (a ^C there is a silent death
        # with nothing to clean, and CPython cannot lose it in an import lock's
        # weakref callback, where it ignores a `KeyboardInterrupt`); `_catch_sigint`
        # puts Python's handler back once the script is about to run (the REPL: once
        # the session exists, before rc.xo).
        parser = _parser()
        options = parser.parse_args(sys.argv[1:] if argv is None else argv)
        return _run(parser, options)
    except KeyboardInterrupt:  # before `guarded` or the REPL's loop took over
        from xoxo.interpreter.execute import interrupted

        interrupted(None)


def _catch_sigint() -> None:
    """^C raises ``KeyboardInterrupt`` from here on (``guarded`` or the REPL's loop)."""
    import signal

    signal.signal(signal.SIGINT, signal.default_int_handler)


def _run(parser: argparse.ArgumentParser, options: argparse.Namespace) -> int:
    from xoxo.interpreter.complete import complete_json
    from xoxo.interpreter.execute import guarded, run_file, run_source, run_stdin
    from xoxo.interpreter.startup import start_session
    from xoxo.syntax import SourceFile

    script = options.file if options.code is None else None
    _name_process(os.path.basename(script) if script else "xoxo")
    if options.complete is not None:
        print(complete_json(options.complete, options.cursor))
        return 0
    if options.cursor is not None:
        parser.error("--cursor needs --complete")
    has_source = options.code is not None or options.file is not None
    if options.dump and not has_source:
        parser.error("--dump needs -c CODE or a FILE")
    if options.dump:
        return _dump(options)
    if not has_source and sys.stdin.isatty():
        return _repl(options)
    session = start_session(interactive=False)
    _catch_sigint()  # the session creates its temp dir lazily: nothing to clean before
    if not has_source:  # a script on standard input
        return guarded(session, lambda: run_stdin(session))
    if options.code is None:
        return guarded(session, lambda: run_file(session, options.file, options.args))
    # As in `python -c`: a name after the code is the first script argument.
    rest = [options.file] if options.file else []
    sys.argv = ["-c", *rest, *options.args]
    src = SourceFile("<string>", options.code)
    return guarded(session, lambda: run_source(session, src, interactive=False))


def _name_process(name: str) -> None:
    """The name a terminal's tab and `ps` show: a script's, as the kernel gives a `#!`
    script run from bash; `python` otherwise, when run by `python -m xoxo` or by a
    `#!/usr/bin/env` line. Linux cuts it at 15 bytes."""
    if sys.platform == "linux":
        with open("/proc/self/comm", "w") as comm:
            comm.write(name)


def _dump(options: argparse.Namespace) -> int:
    from xoxo.interpreter.dump import Stage, dump
    from xoxo.interpreter.errors import report
    from xoxo.interpreter.execute import open_script
    from xoxo.syntax import SourceFile, XoxoSyntaxError

    src: SourceFile | None
    if options.code is not None:
        src = SourceFile("<string>", options.code)
    else:
        src = open_script(options.file)
    if src is None:
        return 2
    try:
        print(dump(src, cast("Stage", options.dump)))
    except XoxoSyntaxError as error:
        report(error, interactive=False)
        return 1
    return 0


def _repl(options: argparse.Namespace) -> int:
    from xoxo.interpreter.execute import report_exit
    from xoxo.interpreter.startup import run_rc, start_session
    from xoxo.repl.loop import Repl

    try:
        # SIGINT stays at its default action while xonsh loads (a ^C is a silent death,
        # as for a script); only rc.xo, which may create the temp dir, runs with
        # Python's handler: `run_rc` cleans on ^C.
        session = start_session(interactive=True)
        _catch_sigint()
        if not options.no_rc:
            run_rc(session)
    except SystemExit as exit_:  # `exit N` in rc.xo
        return report_exit(exit_)
    try:
        return Repl(session).run()
    finally:
        session.leave()
