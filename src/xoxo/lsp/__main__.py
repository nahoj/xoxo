"""``xoxo-lsp`` and ``python -m xoxo.lsp``: the language server on stdio (A§21)."""

import argparse
import sys

MISSING_EXTRA = (
    "xoxo-lsp: the language server needs the lsp extra: uv tool install 'xoxo[lsp]'"
)


def run() -> None:
    """Parse the command line and serve on stdio; status 1 without the lsp extra."""
    try:
        import pygls  # noqa: F401
    except ImportError:
        print(MISSING_EXTRA, file=sys.stderr)
        sys.exit(1)
    from xoxo import __version__

    parser = argparse.ArgumentParser(
        prog="xoxo-lsp", description="xoxo language server"
    )
    parser.add_argument(
        "--stdio", action="store_true", help="use stdio (the default; clients pass it)"
    )
    parser.add_argument(
        "--version", action="version", version=f"xoxo-lsp {__version__}"
    )
    parser.parse_args()

    from xoxo.lsp.server import start

    start()


if __name__ == "__main__":
    run()
