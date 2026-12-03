"""The `help` builtin (decisions 184 and 185): what a name runs, then its documentation.

The lines are bash's `type -a` words, one per definition the backend finds. The help is
that of the first definition: an alias's target, a function's docstring, a builtin's
section of the builtins page.
"""

import importlib.resources
import keyword
import re
import sys
from collections.abc import Sequence
from pathlib import Path

import xoxo
from xoxo.runtime import Session
from xoxo.runtime.definitions import Definition

__all__ = ["help_builtin", "section_of"]

USAGE = (
    "usage: help NAME\n"
    "What NAME runs (as `command -V` and bash's `type -a`) and its documentation. "
    "help(obj) is Python's help on a Python object.\n"
)
PAGE = "builtin_unix_commands.md"


def help_builtin(session: Session, args: Sequence[str]) -> int:
    """`help NAME`: its status."""
    if not args or args[0] in ("-h", "--help"):
        print(USAGE, end="", flush=True)
        return 0
    if args[0].startswith("-"):
        print(f"help: {args[0]}: option not supported", file=sys.stderr, flush=True)
        return 2
    if len(args) > 1:
        print(USAGE, end="", file=sys.stderr, flush=True)
        return 2
    name = args[0]
    if not session.backend.definitions(name):
        print(f"help: {name}: not found", file=sys.stderr)
        if keyword.iskeyword(name) or _in_builtins(name):
            print(f'hint: help("{name}") is Python\'s help', file=sys.stderr)
        sys.stderr.flush()
        return 1
    _show(session, name, set())
    return 0


def _in_builtins(name: str) -> bool:
    import builtins

    return name in vars(builtins)


def _line(name: str, definition: Definition) -> str:
    match definition.kind:
        case "alias":
            return f"{name} is aliased to `{definition.detail}'"
        case "builtin":
            return f"{name} is a shell builtin"
        case "function":
            where = f" ({definition.detail})" if definition.detail else ""
            return f"{name} is a function alias{where}"
        case _:
            return f"{name} is {definition.detail}"


def _show(session: Session, name: str, seen: set[str]) -> None:
    """The lines for ``name``, then the help of its first definition."""
    seen.add(name)
    definitions = session.backend.definitions(name)
    for definition in definitions:
        print(_line(name, definition), flush=True)
    if definitions:
        _help_of(session, name, definitions, 0, seen)


def _help_of(
    session: Session,
    name: str,
    definitions: list[Definition],
    index: int,
    seen: set[str],
) -> None:
    """The help of ``definitions[index]``."""
    definition = definitions[index]
    match definition.kind:
        case "alias":
            words = definition.detail.split(None, 1)
            target = words[0] if words else ""
            if not re.fullmatch(r"[\w.+-]+", target):
                return
            if target == name:
                if index + 1 < len(definitions):
                    _help_of(session, name, definitions, index + 1, seen)
            elif target not in seen:
                _show(session, target, seen)
        case "function":
            print(definition.doc or "(no docstring)", flush=True)
        case "builtin":
            text = section_of(name)
            parts = [part for part in (text, definition.doc) if part]
            if parts:
                print("\n\n".join(parts), flush=True)
        case _:
            pass  # a file's help: T33.5


def _page() -> str | None:
    """The builtins page: packaged (the wheel), else the checkout's ``docs/``."""
    packaged = importlib.resources.files("xoxo") / "data" / PAGE
    if packaged.is_file():
        return packaged.read_text()
    checkout = Path(xoxo.__file__).resolve().parents[2] / "docs" / PAGE
    return checkout.read_text() if checkout.is_file() else None


def section_of(name: str) -> str | None:
    """The lines under the `###` heading whose backquoted names include ``name``, up to
    the next heading, stripped; None when the page or the section is missing."""
    page = _page()
    if page is None:
        return None
    lines: list[str] | None = None
    for line in page.splitlines():
        if lines is not None:
            if line.startswith("#"):
                break
            lines.append(line)
        elif line.startswith("### ") and name in re.findall(r"`([^`]+)`", line):
            lines = []
    if lines is None:
        return None
    return "\n".join(lines).strip() or None
