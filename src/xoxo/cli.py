"""Command-line entry point."""

import argparse
import sys
from collections.abc import Sequence

from xoxo import __version__


def main(argv: Sequence[str] | None = None) -> int:
    """Run the ``xoxo`` command and return its exit status."""
    parser = argparse.ArgumentParser(prog="xoxo", description=__doc__)
    parser.add_argument("--version", action="version", version=f"xoxo {__version__}")
    parser.parse_args(sys.argv[1:] if argv is None else argv)
    return 0
