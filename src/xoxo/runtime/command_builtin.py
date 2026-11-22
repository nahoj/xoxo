"""The rules of `command` (SPEC §13, ARCHITECTURE.md §10.6), with no runtime in sight.

Standard library only. The lookups (which names are builtins, which are aliases, where a
file is) are passed in, so that the rules run and are tested without xonsh; the backend
wires them to its tables (``runtime.xonsh_builtins``).
"""

from collections.abc import Callable, Collection, Mapping, Sequence

from xoxo.runtime.aliases import TextAlias

__all__ = ["answer", "kind_of", "through"]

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
        return rest, None
    path = locate(name) if name else None
    if path is None:
        return argv, name
    return (path, *rest[1:]), None


def _quoted(text: str) -> str:
    """``text`` in single quotes, a `'` written as bash does (`'\\''`)."""
    return "'" + text.replace("'", "'\\''") + "'"


def kind_of(
    name: str,
    builtins: Collection[str],
    aliases: Mapping[str, object],
    locate: Callable[[str], str | None],
) -> Kind | None:
    """How ``name`` runs, or None when it does not."""
    if name in builtins:
        return "builtin", name
    if name in aliases:
        value = aliases[name]
        if isinstance(value, TextAlias):
            return "alias", value.text
        if isinstance(value, str | list | tuple):
            return "alias", value if isinstance(value, str) else " ".join(value)
        return "builtin", name  # a function the user defined: bash has no word for it
    if path := locate(name):
        return "file", path
    return None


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
            out.append(f"alias {name}={_quoted(detail)}" if what == "alias" else detail)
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
