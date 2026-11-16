"""Temp files and file descriptors (ARCHITECTURE.md §10.3). Only `flush_std` for now."""

import sys


def flush_std() -> None:
    """Flush Python's buffered stdout and stderr.

    Called before each pipeline starts, so that Python's own output and the children's
    do not interleave wrongly (E4).
    """
    sys.stdout.flush()
    sys.stderr.flush()
