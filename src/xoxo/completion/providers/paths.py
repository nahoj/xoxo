"""File and directory names.

The word typed so far is turned into a directory to list and a name prefix. A word
with a substitution is read as source text: only `$NAME`, `${NAME}` and `~` are
resolved, through ``Sources``; anything that would run code (`$(…)`, `@(…)`) or depend
on it (`$?`) ends in a marker.
"""

import ast
import os
import pwd
import re
from typing import NamedTuple

from xoxo.completion.contexts import CmdArg, CmdName, EnvAssignVal, PyStrPath, Redir
from xoxo.completion.rank import matches
from xoxo.completion.results import Candidate, ProviderResult
from xoxo.completion.sources import Sources
from xoxo.syntax.tokens import u_escapes

_VARIABLE = re.compile(
    r"\$(?:\{(?P<braced>[A-Za-z_][A-Za-z0-9_]*)(?::-(?P<default>[^}]*))?\}"
    r"|(?P<plain>[A-Za-z_][A-Za-z0-9_]*))"
)
_NOT_COMPLETED = "paths: not completed after `$(…)`, `@(…)` or `$?`"


class _Typed(NamedTuple):
    """The word split at its last `/`: the directory part, the name prefix."""

    directory: str
    name: str


class _Refused(Exception):
    """The word cannot be resolved without running code or guessing; it is a marker."""


PathContext = CmdName | CmdArg | Redir | EnvAssignVal | PyStrPath


def provide(
    ctx: PathContext,
    sources: Sources,
    *,
    dirs_only: bool = False,
    executables: bool = False,
) -> ProviderResult:
    """The entries of the directory that the word names, that start with its last
    component. Hidden entries only when that component starts with a `.`. With
    ``dirs_only`` the directories, with ``executables`` the directories and the files
    that can be run."""
    try:
        typed = _typed(ctx, sources)
        directory = _directory(typed.directory, sources.cwd(), ctx, sources)
    except _Refused as refusal:
        return ProviderResult(marker=str(refusal))
    try:
        entries = list(os.scandir(directory))
    except OSError as error:
        return ProviderResult(
            marker=f"paths: {error.strerror or error}: {typed.directory or '.'}"
        )
    show_hidden = typed.name.startswith(".")
    found: list[Candidate] = []
    for entry in entries:
        name = entry.name
        if not matches(name, typed.name) or (name[0] == "." and not show_hidden):
            continue
        is_dir = _is_dir(entry)
        if is_dir or _wants_file(entry, dirs_only=dirs_only, executables=executables):
            found.append(
                Candidate(name, "dir", display=name + "/")
                if is_dir
                else Candidate(name, "file")
            )
    return ProviderResult(tuple(found), prefix=typed.name)


def _is_dir(entry: os.DirEntry[str]) -> bool:
    try:
        return entry.is_dir()  # a symlink to a directory is a directory
    except OSError:
        return False


def _wants_file(entry: os.DirEntry[str], *, dirs_only: bool, executables: bool) -> bool:
    """Whether a file is a candidate (a directory always is)."""
    return not dirs_only and (not executables or os.access(entry.path, os.X_OK))


# --- what was typed ----------------------------------------------------------------


def _typed(ctx: PathContext, sources: Sources) -> _Typed:
    if isinstance(ctx, PyStrPath):
        typed = _split(_python_value(ctx.prefix, ctx.quote))
        if not ctx.path:
            return typed
        directory = _VARIABLE.sub(lambda m: _expanded(m, sources), typed.directory)
        return _Typed(directory, typed.name)
    start = ctx.value_start if isinstance(ctx, CmdArg) else 0  # `--opt=value`
    prefix = ctx.prefix[start:]
    if not ctx.raw:
        return _split(prefix)
    # Source text: split at the last `/` of the text, then decode each side.
    slash = prefix.rfind("/") + 1
    if not slash:
        raise _Refused("paths: no directory before a substitution")
    decoded = _decode_source(prefix, slash, sources)
    return _Typed(*decoded)


def _split(value: str) -> _Typed:
    slash = value.rfind("/") + 1
    return _Typed(value[:slash], value[slash:])


def _python_value(body: str, quote: str) -> str:
    """The text that the body of a Python string literal stands for, so far."""
    try:
        return str(ast.literal_eval(f"{quote}{body}{quote}"))
    except (SyntaxError, ValueError):  # a trailing backslash, an unfinished escape
        return body


_QUOTES = ("'''", '"""', "'", '"')
# What a backslash escapes in `"…"` (unquoted: `u_escapes`; a lone one stands for
# itself).
_IN_DQ = ("\\", '"', "$", "@", "\n")


def _decode_source(raw: str, split: int, sources: Sources) -> tuple[str, str]:
    """The text of a word with quotes and `$NAME` forms, cut at the raw offset ``split``
    into the decoded text before it and after it."""
    out: list[str] = []
    cut = 0
    quote = ""
    i = 0
    while i < len(raw):
        if i == split:
            cut = len("".join(out))
        char = raw[i]
        if quote and raw.startswith(quote, i):
            quote, i = "", i + len(quote)
        elif not quote and (
            opener := next((q for q in _QUOTES if raw.startswith(q, i)), "")
        ):
            quote, i = opener, i + len(opener)
        elif quote in ("'", "'''"):
            out.append(char)
            i += 1
        elif char == "\\" and (
            raw[i + 1 : i + 2] in _IN_DQ if quote else u_escapes(raw[i + 1 : i + 2])
        ):
            out.append("" if raw[i + 1] == "\n" else raw[i + 1])
            i += 2
        elif raw.startswith(("$(", "$?", "@("), i):
            raise _Refused(_NOT_COMPLETED)
        elif match := _VARIABLE.match(raw, i):
            out.append(_variable(match, sources))
            i = match.end()
        else:
            out.append(char)
            i += 1
    if i == split:
        cut = len("".join(out))
    text = "".join(out)
    return text[:cut], text[cut:]


def _variable(match: re.Match[str], sources: Sources) -> str:
    name = match["braced"] or match["plain"]
    value = sources.env_str(name)
    if value:
        return value
    if match["default"] is not None:
        return str(match["default"])
    raise _Refused(f"paths: ${name} is not set")


def _expanded(match: re.Match[str], sources: Sources) -> str:
    """A variable of a p-string as Xonsh's ``expand_path`` reads it (decision 152): an
    unset name stays as typed, and `${NAME:-d}` is no form of it."""
    if match["default"] is None:
        value = sources.env_str(match["braced"] or match["plain"])
        if value is not None:
            return value
    return match[0]


# --- where to look -----------------------------------------------------------------


def _directory(typed: str, cwd: str, ctx: PathContext, sources: Sources) -> str:
    """The directory to list: ``typed`` with a leading `~` resolved, made absolute."""
    if typed.startswith("~") and _tilde_is_real(ctx):
        typed = _home(typed, sources)
    return os.path.join(cwd, typed) if typed else cwd


def _tilde_is_real(ctx: PathContext) -> bool:
    """A `~` at the start of an unquoted word is the home directory; quoted, in Python
    (but in a p-string) or after a substitution it is a name. (The prefix of a word with
    a substitution is source text: a quote before the `~` shows in it.)"""
    if isinstance(ctx, PyStrPath):
        return ctx.path
    if isinstance(ctx, CmdArg):
        return ctx.home
    return ctx.word.tilde


def _home(typed: str, sources: Sources) -> str:
    """``typed`` (`~/…` or `~user/…`) with the home directory in place of the `~`."""
    slash = typed.find("/")
    user, rest = (typed[1:], "") if slash < 0 else (typed[1:slash], typed[slash:])
    if not user:
        home = sources.env_str("HOME")
        if not home:
            raise _Refused("paths: $HOME is not set")
        return home + rest
    try:
        return pwd.getpwnam(user).pw_dir + rest
    except KeyError:
        raise _Refused(f"paths: no user {user}") from None
