"""The `help` builtin (decision 185): what a name runs, then its documentation.

The lines are bash's `type -a` words, one per definition the backend finds. The help is
that of the first definition: an alias's target, a function's docstring, a builtin's
section of the builtins page.
"""

import importlib.resources
import keyword
import os
import re
import shlex
import shutil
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
    return _show(session, name, set())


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


def _show(session: Session, name: str, seen: set[str]) -> int:
    """The lines for ``name``, then the help of its first definition: its status."""
    seen.add(name)
    definitions = session.backend.definitions(name)
    if not definitions:  # an alias's target that runs nothing
        print(f"help: {name}: not found", file=sys.stderr, flush=True)
        return 1
    for definition in definitions:
        print(_line(name, definition), flush=True)
    return _help_of(session, name, definitions, 0, seen)


def _help_of(
    session: Session,
    name: str,
    definitions: list[Definition],
    index: int,
    seen: set[str],
) -> int:
    """The help of ``definitions[index]``: its status."""
    definition = definitions[index]
    match definition.kind:
        case "alias":
            words = definition.detail.split(None, 1)
            target = words[0] if words else ""
            if not re.fullmatch(r"[\w.+-]+", target):
                return 0
            if target == name:
                if index + 1 < len(definitions):
                    return _help_of(session, name, definitions, index + 1, seen)
            elif target not in seen:
                return _show(session, target, seen)
        case "function":
            print(definition.doc or "(no docstring)", flush=True)
        case "builtin":
            text = section_of(name)
            parts = [part for part in (text, definition.doc) if part]
            if parts:
                print("\n\n".join(parts), flush=True)
        case _:
            return _file_help(session, name, definition.detail)
    return 0


def _file_help(session: Session, name: str, path: str) -> int:
    """`man NAME` when there is a page, else `PATH --help` through the pager.

    Run through ``session.ops`` so that the shell's `$PATH`, environment and terminal
    apply. The lines are already flushed: `man` takes the screen after them.
    """
    ops = session.ops
    probe = ops.run([ops.cmd(["man", "-w", name])], capture="both")
    if probe.returncode == 0:
        return ops.run([ops.cmd(["man", name])]).returncode
    no_input = ops.redir(0, "<", "/dev/null")
    commands = [ops.cmd([path, "--help"], redirects=[no_input])]
    pager = _pager(session)
    if pager:
        commands.append(ops.cmd(pager))
    return ops.run(commands, joins=["|&"] * (len(commands) - 1)).pipestatus[0]


def _pager(session: Session) -> list[str]:
    """`$PAGER` (else `less`) as words; none when its program is not on the `$PATH`."""
    env = session.ops.env
    words = shlex.split(str(env.get("PAGER") or "")) or ["less"]
    path = env.get("PATH", "")
    search = path if isinstance(path, str) else os.pathsep.join(map(str, path))  # type: ignore[call-overload]
    return words if shutil.which(words[0], path=search) else []


def _page() -> str | None:
    """The builtins page: packaged (the wheel), else the checkout's ``docs/``."""
    packaged = importlib.resources.files("xoxo") / "data" / PAGE
    if packaged.is_file():
        return packaged.read_text()
    checkout = Path(xoxo.__file__).resolve().parents[2] / "docs" / PAGE
    return checkout.read_text() if checkout.is_file() else None


def section_of(name: str) -> str | None:
    """The lines under the `###` heading whose backquoted names include ``name``, up to
    the next heading, stripped; None when the page or the section is missing. A fenced
    code block is shown indented by four, without its fences."""
    page = _page()
    if page is None:
        return None
    lines: list[str] | None = None
    fenced = False
    for line in page.splitlines():
        if lines is not None:
            if line.startswith("```"):
                fenced = not fenced
            elif fenced:
                lines.append(f"    {line}" if line else "")
            elif line.startswith("#"):
                break
            else:
                lines.append(line)
        elif line.startswith("### ") and name in re.findall(r"`([^`]+)`", line):
            lines = []
    if lines is None:
        return None
    return "\n".join(lines).strip() or None
