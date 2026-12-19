"""Printing coloured text for xonsh.

xonsh prints some of its output (``trace``, ``xontrib list``, a traceback) through
``print_color``, which hands the text over as pygments tokens. xoxo has no xonsh shell
to do it, so ``xoxo.runtime.xonsh_shell`` calls the function below, passed to it by
``startup``: only this layer may import prompt_toolkit.
"""

import sys
from collections.abc import Iterable, Mapping
from typing import Any, TextIO


def print_tokens(
    tokens: Iterable[tuple[Any, str]],
    styles: Mapping[Any, str],
    *,
    file: TextIO | None = None,
    end: str = "\n",
) -> None:
    """Print ``(pygments token, text)`` pairs in the colours of ``styles``.

    Plain text when ``file`` is not a terminal (a pipe, a file, a test): escape
    sequences have no place there, and prompt_toolkit would also write ``\\r\\n``.
    """
    out = sys.stdout if file is None else file
    if not _is_tty(out):
        out.write("".join(text for _, text in tokens) + end)
        out.flush()
        return
    # Here, not at the top: `xoxo -c` and a script would pay ~100 ms to import it.
    from prompt_toolkit.formatted_text import PygmentsTokens
    from prompt_toolkit.shortcuts import print_formatted_text
    from prompt_toolkit.styles import style_from_pygments_dict

    print_formatted_text(
        PygmentsTokens(list(tokens)),
        style=style_from_pygments_dict(dict(styles)),
        include_default_pygments_style=False,
        file=out,
        end=end,
    )


def _is_tty(out: TextIO) -> bool:
    try:
        return out.isatty()
    except (AttributeError, ValueError):  # no such method; a closed file
        return False
