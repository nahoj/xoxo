"""Command-line entry point.

Only ``argparse``, ``sys`` and the version are imported at module level: everything
else is imported by ``main`` inside the ``KeyboardInterrupt`` guard, so that a ^C in the
first moments (a script's start) is a silent death by SIGINT and not a traceback from
an import (decision 68), and ``--version`` stays fast and needs no xonsh.
"""

import argparse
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
        help="print a compilation stage of CODE or FILE instead of running it",
    )
    parser.add_argument("file", nargs="?", help="a script to run")
    parser.add_argument("args", nargs=argparse.REMAINDER, help="script arguments")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the ``xoxo`` command and return its exit status."""
    try:
        import signal

        # `xoxo.__main__` left SIGINT at its default action until here
        signal.signal(signal.SIGINT, signal.default_int_handler)
        parser = _parser()
        options = parser.parse_args(sys.argv[1:] if argv is None else argv)
        return _run(parser, options)
    except KeyboardInterrupt:  # before `guarded` or the REPL's loop took over
        from xoxo.shell.execute import interrupted

        interrupted(None)


def _run(parser: argparse.ArgumentParser, options: argparse.Namespace) -> int:
    from xoxo.shell.complete import complete_json
    from xoxo.shell.execute import guarded, run_file, run_source, run_stdin
    from xoxo.shell.startup import start_session
    from xoxo.syntax import SourceFile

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
    session = start_session(interactive=False, rc=False)
    if not has_source:  # decision 69: a script on standard input
        return guarded(session, lambda: run_stdin(session))
    if options.code is None:
        return guarded(session, lambda: run_file(session, options.file, options.args))
    # As in `python -c`: a name after the code is the first script argument.
    rest = [options.file] if options.file else []
    sys.argv = ["-c", *rest, *options.args]
    src = SourceFile("<string>", options.code)
    return guarded(session, lambda: run_source(session, src, interactive=False))


def _dump(options: argparse.Namespace) -> int:
    from xoxo.shell.dump import Stage, dump
    from xoxo.shell.errors import report
    from xoxo.shell.execute import open_script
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
    from xoxo.shell.execute import exit_status
    from xoxo.shell.repl import Repl
    from xoxo.shell.startup import start_session

    try:
        session = start_session(interactive=True, rc=not options.no_rc)
    except SystemExit as exit_:  # `exit N` in rc.xo
        return exit_status(exit_)
    return Repl(session).run()
