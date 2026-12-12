"""`Result.parse()`: command output as a structured value, through jc (decision 204).

jc is an optional extra, imported on first use, here only.
"""

import os


def parse(text: str, argv: tuple[str, ...], parser: str | None) -> object:
    """``text`` parsed by ``parser``, or by the parser jc's magic syntax picks for
    ``argv``: the first word's basename, then one or two words against jc's magic
    commands (`jc/cli.py`: two words win over one)."""
    try:
        import jc
        from jc.magic_commands import magic_commands
    except ImportError:
        raise ModuleNotFoundError(
            "`.parse()` needs jc: install the package `jc` in xoxo's environment"
        ) from None
    if parser is None:
        words = list(argv)
        if words:
            words[0] = os.path.basename(words[0])
        found = magic_commands.get(" ".join(words[:2])) or magic_commands.get(
            words[0] if words else ""
        )
        if found is None:
            shown = " ".join(words) or "(no command)"
            raise LookupError(f'no jc parser for `{shown}`: name one: `.parse("…")`')
        parser = found.lstrip("-")  # the CLI form `--git-log`: jc.parse takes the name
    return jc.parse(parser, text, quiet=True)
