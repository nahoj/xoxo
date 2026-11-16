"""Command-line entry point."""

import argparse
import sys
from collections.abc import Sequence
from typing import cast

from xoxo import __version__
from xoxo.shell.dump import Stage, dump
from xoxo.shell.errors import report
from xoxo.shell.execute import open_script, run_file, run_source
from xoxo.shell.startup import start_session
from xoxo.syntax import SourceFile, XoxoSyntaxError


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="xoxo",
        description="A shell language mixing Unix shell syntax and Python.",
    )
    parser.add_argument("--version", action="version", version=f"xoxo {__version__}")
    parser.add_argument("-c", dest="code", metavar="CODE", help="run CODE and exit")
    parser.add_argument("--no-rc", action="store_true", help="do not run rc.xo")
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
    parser = _parser()
    options = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if options.code is None and options.file is None:
        parser.print_usage(sys.stderr)
        print("xoxo: the interactive shell is not implemented yet", file=sys.stderr)
        return 2
    if options.dump:
        return _dump(options)
    session = start_session(interactive=False, rc=not options.no_rc)
    if options.code is not None:
        # As in `python -c`: a name after the code is the first script argument.
        rest = [options.file] if options.file else []
        sys.argv = ["-c", *rest, *options.args]
        return run_source(
            session, SourceFile("<string>", options.code), interactive=False
        )
    return run_file(session, options.file, options.args)


def _dump(options: argparse.Namespace) -> int:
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
        report(error)
        return 1
    return 0
