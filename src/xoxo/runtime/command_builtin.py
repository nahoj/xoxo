"""The rules of `command`, no runtime in sight.

Standard library only. The lookups (which names are builtins, where a file is, how a
name runs) are passed in, so that the rules run and are tested without xonsh;
``through`` is wired by the backend (``runtime.xonsh_builtins``), ``answer`` by the
builtin `command` (``interpreter.builtins.command``).
"""

from collections.abc import Callable, Collection, Sequence

from xoxo.runtime.aliases import Unaliased, quoted

__all__ = ["Kind", "answer", "through"]

# How a name runs: ("builtin", name), ("alias", its text) or ("file", its path).
Kind = tuple[str, str]


def through(
    argv: tuple[str, ...],
    builtins: Collection[str],
    locate: Callable[[str], str | None],
) -> tuple[tuple[str, ...], str | None]:
    """``(argv, None)``, or for `command [--] NAME ARGS…` the argv that runs NAME with
    no alias in the way: NAME alone when it is a builtin, else the path ``locate``
    finds. ``(argv, NAME)`` when NAME is no builtin and has no file: the caller says
    it was not found. `command -v` and `-V` are not rewritten: ``answer`` handles
    them."""
    if argv[0] != "command":
        return argv, None
    rest = argv[1:]
    if rest[:1] == ("--",):
        rest = rest[1:]
    elif rest[:1] and rest[0].startswith("-"):
        return argv, None
    if not rest:
        return argv, None
    name = rest[0]
    if name in builtins:
        return (Unaliased(name), *rest[1:]), None
    path = locate(name) if name else None
    if path is None:
        return argv, name
    return (path, *rest[1:]), None


def answer(
    args: Sequence[str], kind: Callable[[str], Kind | None]
) -> tuple[str | None, str | None, int]:
    """What the `command` alias prints for ``args`` and its status, as bash does for
    `-v` and `-V`; the other forms are errors (`command NAME ARGS…` is run by the
    backend before this is called, and reaches it only from inside a string alias, which
    cannot run it). A stream with nothing to say is None: an empty string would still
    write a line break."""
    if not args:
        return None, None, 0
    flag, names = args[0], list(args[1:])
    if flag in ("-v", "-V"):
        return _describe(names, kind, verbose=flag == "-V")
    if flag.startswith("-") and flag != "--":
        return None, f"command: {flag}: option not supported\n", 2
    return None, "command: cannot run a command from inside an alias\n", 2


def _describe(
    names: Sequence[str], kind: Callable[[str], Kind | None], *, verbose: bool
) -> tuple[str | None, str | None, int]:
    out: list[str] = []
    err: list[str] = []
    for name in names:
        found = kind(name)
        if found is None:
            if verbose:
                err.append(f"command: {name}: not found")
            continue
        what, detail = found
        if not verbose:
            out.append(f"alias {name}={quoted(detail)}" if what == "alias" else detail)
        elif what == "builtin":
            out.append(f"{name} is a shell builtin")
        elif what == "alias":
            out.append(f"{name} is aliased to `{detail}'")
        else:
            out.append(f"{name} is {detail}")
    text = "".join(f"{line}\n" for line in out)
    errors = "".join(f"{line}\n" for line in err)
    # bash: success when any name was found, and when none was asked for
    return text or None, errors or None, 0 if out or not names else 1
