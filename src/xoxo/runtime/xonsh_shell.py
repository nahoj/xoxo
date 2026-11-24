"""The ``XSH.shell`` that xoxo gives xonsh.

xonsh prints coloured text through ``XSH.shell.shell.print_color`` and, when it finds
no shell, falls back to ``print``: a list of pygments tokens (what ``trace`` hands over)
then comes out as the ``repr`` of the list. xoxo never builds xonsh's shell, so this
module stands in for the few parts of it that xonsh calls on its own, and no more. A
call to anything else is an ``AttributeError``, as when there was no shell.

- ``print_color(x)``: tokens go to ``render`` (set by the shell layer, which owns
  prompt_toolkit); a string with ``{RED}``-style fields keeps the path it had without a
  shell: ``ansi_partial_color_format``, or plain text when it is not for a terminal.
- ``format_color(x)``: the same for a string that is returned and not printed.
- ``styler.styles``: the colours that ``pyghooks.partial_color_tokenize`` reads;
  ``trace`` needs them to turn ``{PURPLE}`` into ``Token.Color.PURPLE``.
- ``settitle`` and ``restore_tty_sanity``: xonsh calls them once a shell exists; xoxo
  sets no title, and ``restore_tty_sanity`` is only xonsh's fallback.
"""

import sys
import threading
from collections.abc import Callable, Iterable, Mapping
from typing import Any, TextIO

from xonsh.ansi_colors import ansi_partial_color_format
from xonsh.built_ins import XSH
from xonsh.pyghooks import XonshStyle, partial_color_tokenize

# What the shell layer provides: (tokens, styles, file=…, end=…) -> None.
Render = Callable[..., None]


class _Frontend:
    """``XSH.shell.shell``."""

    def __init__(self, render: Render) -> None:
        self._render = render
        self._styler: XonshStyle | None = None
        self._styler_lock = threading.Lock()

    @property
    def styler(self) -> XonshStyle:
        """xonsh's colour style, built on first use (about 14 ms)."""
        with self._styler_lock:
            if self._styler is None:
                self._styler = XonshStyle(XSH.env.get("XONSH_COLOR_STYLE"))
            return self._styler

    def _styles(self) -> Mapping[Any, str]:
        self.styler.style_name = XSH.env.get("XONSH_COLOR_STYLE")
        self.styler.override(XSH.env.get("XONSH_STYLE_OVERRIDES", {}))
        styles: Mapping[Any, str] = self.styler.styles
        return styles

    def format_color(self, string: str, **kwargs: Any) -> str:
        """A string with ``{COLOR}`` fields as one with terminal escape sequences."""
        kwargs.pop("force_string", None)  # a ptk shell's: it always returns a string
        colored: str = ansi_partial_color_format(
            string, style=XSH.env.get("XONSH_COLOR_STYLE"), **kwargs
        )
        return colored

    def print_color(
        self,
        string: str | Iterable[tuple[Any, str]],
        end: str = "\n",
        file: TextIO | None = None,
        **kwargs: Any,
    ) -> None:
        """Print a string with ``{COLOR}`` fields or a list of ``(token, text)``."""
        styles = self._styles()
        if isinstance(string, str):
            out = sys.stdout if file is None else file
            if _is_tty(out):
                print(self.format_color(string, **kwargs), end=end, file=out)
                return
            string = partial_color_tokenize(string)
        self._render(string, styles, file=file, end=end)

    def restore_tty_sanity(self) -> None:
        pass


class _Shell:
    """``XSH.shell``."""

    shell_type = "xoxo"

    def __init__(self, render: Render) -> None:
        self.shell = _Frontend(render)

    def settitle(self) -> None:
        pass


def _is_tty(out: TextIO) -> bool:
    try:
        return out.isatty()
    except (AttributeError, ValueError):
        return False


def install(render: Render) -> None:
    """Set ``XSH.shell``. Once per session, after ``XSH.load``."""
    XSH.shell = _Shell(render)
