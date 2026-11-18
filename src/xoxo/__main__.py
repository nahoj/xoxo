"""Entry point for ``python -m xoxo`` and the ``xoxo`` console script."""

# A ^C before `cli.main`'s guard is a silent death by SIGINT with nothing to clean (no
# traceback from an import); `main` puts Python's handler back inside its guard.
# `_signal` is built in, `signal` imports `enum`.
import _signal  # type: ignore[import-not-found]  # no stub

_signal.signal(_signal.SIGINT, _signal.SIG_DFL)


def run() -> None:
    """Run ``xoxo.cli.main`` and exit with its status."""
    import sys

    from xoxo.cli import main

    sys.exit(main())


if __name__ == "__main__":
    run()
