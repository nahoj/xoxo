"""Word expansion: braces, tilde, substitution, lists, globbing (SPEC §5.3).

A word reaches here as the tuples of ARCHITECTURE.md §9.4:

    ("lit", s)                 quoted text, literal
    ("bare", s)                unquoted source text: tilde and glob characters active
    ("env", name)              `$NAME`
    ("env_default", name, d)   `${NAME:-d}`
    ("status",)                `$?`
    ("value", x)               `@(X)` or `$(L)`: any value of SPEC §8.1, lists multiply
    ("scalar", x)              the same inside `"…"`: a list is an error
    ("brace", alt, alt, …)     `{a,b}`: each alt is a tuple of parts
"""

import pwd
import re
from collections.abc import Sequence
from glob import escape
from glob import glob as find_matches
from typing import Protocol

from xoxo.runtime.convert import to_args, to_scalar
from xoxo.runtime.types import ExpansionError

Part = tuple[object, ...]

# The glob characters of an unquoted part: the pattern of the parser (`nodes.GLOB`).
_GLOB = re.compile(r"[*?]|\[\]?[^\]]+\]")


class ExpandEnv(Protocol):
    """What expansion reads from the session."""

    def env_str(self, name: str) -> str | None:
        """The string a child process sees for the variable, or None when unset."""
        ...

    def last_status(self) -> int:
        """The exit status of the last pipeline (`$?`)."""
        ...


def expand_word(
    parts: Sequence[Part], env: ExpandEnv, *, glob: bool = True
) -> list[str]:
    """The words that ``parts`` expand to; ``glob=False`` leaves glob characters alone.

    Braces expand first, each word they give going through the rest on its own. A list
    value multiplies the word, left to right. Unset variables and globs with no match
    are errors.
    """
    if not any(part[0] == "brace" for part in parts):
        return _expand_one(parts, env, glob)
    words: list[str] = []
    variants = _braces(parts)
    for index, variant in enumerate(variants):
        try:
            words.extend(_expand_one(variant, env, glob))
        except ExpansionError as error:
            if error.hint is None and str(error).startswith("no match for"):
                error.hint = _did_you_mean(variants, index, env)
            raise
    return words


def _did_you_mean(
    variants: list[list[Part]], failed: int, env: ExpandEnv
) -> str | None:
    """The hint for the glob of ``variants[failed]`` with no match: the other words of
    the brace expansion that expand (a glob that matches, or a word with no glob), as
    typed (SPEC §5.3). Error path only: it globs them all. None when none expands, or
    when one that does cannot be shown as typed."""
    typed: list[str] = []
    for index, variant in enumerate(variants):
        if index == failed:
            continue
        try:
            _expand_one(variant, env, True)
        except ExpansionError:
            continue
        shown = _typed(variant)
        if shown is None:
            return None
        typed.append(shown)
    return f"did you mean `{' '.join(typed)}`?" if typed else None


_SAFE = re.compile(r"[\w./+@%=:,-]+")


def _typed(parts: Sequence[Part]) -> str | None:
    """The word as the user would type it: bare text as is, quoted text in single
    quotes unless it is plain. None for a part that has no faithful typed form (`$X`,
    `$(…)`, a quote inside quoted text, a space in bare text)."""
    shown = ""
    for part in parts:
        text = str(part[1]) if len(part) > 1 else ""
        plain = part[0] == "bare" and not any(c.isspace() or c in "'\"" for c in text)
        if plain or (part[0] == "lit" and _SAFE.fullmatch(text)):
            shown += text
        elif part[0] == "lit" and text and "'" not in text:
            shown += f"'{text}'"
        else:
            return None
    return shown


def _braces(parts: Sequence[Part]) -> list[list[Part]]:
    """The part lists that the brace expansions of a word give, left to right, with
    neighbouring parts of the same kind merged (so that tilde sees `{~,/tmp}/x`)."""
    variants: list[list[Part]] = [[]]
    for part in parts:
        if part[0] == "brace":
            options = [v for alt in part[1:] for v in _braces(alt)]  # type: ignore[arg-type]
        else:
            options = [[part]]
        variants = [
            _merge(variant, option) for variant in variants for option in options
        ]
    return variants


def _merge(head: list[Part], tail: list[Part]) -> list[Part]:
    """``head`` and ``tail`` joined, the two parts at the join merged if alike."""
    if head and tail and head[-1][0] == tail[0][0] and head[-1][0] in ("bare", "lit"):
        joined = (head[-1][0], str(head[-1][1]) + str(tail[0][1]))
        return [*head[:-1], joined, *tail[1:]]
    return [*head, *tail]


def _expand_one(parts: Sequence[Part], env: ExpandEnv, glob: bool) -> list[str]:
    """Tilde, substitution, list multiplication and globbing of a word with no brace."""
    parts = _tilde(parts, env)
    # Each alternative is its text and its glob pattern (what is not bare is escaped).
    alternatives = [("", "")]
    for part in parts:
        options = _options(part, env)
        alternatives = [(a + t, b + p) for a, b in alternatives for t, p in options]
    if not (glob and any(_is_glob(part) for part in parts)):
        return [text for text, _ in alternatives]
    words: list[str] = []
    for text, pattern in alternatives:
        if "://" in text:  # a URL: its `?` and `[` are no globs
            words.append(text)
        elif matches := sorted(find_matches(pattern, recursive=True)):
            words.extend(matches)
        else:
            raise ExpansionError(f"no match for {text!r}")
    return words


def _is_glob(part: Part) -> bool:
    return part[0] == "bare" and bool(_GLOB.search(str(part[1])))


def _literal(text: str) -> list[tuple[str, str]]:
    return [(text, escape(text))]


def _options(part: Part, env: ExpandEnv) -> list[tuple[str, str]]:
    """The (text, pattern) pairs that a part contributes: several for a list."""
    match part:
        case ("lit", str() as text):
            return _literal(text)
        case ("bare", str() as text):
            return [(text, text)]
        case ("env", str() as name):
            return _literal(_variable(name, env))
        case ("env_default", str() as name, str() as default):
            return _literal(env.env_str(name) or default)
        case ("status",):
            return _literal(str(env.last_status()))
        case ("value", value):
            return [(arg, escape(arg)) for arg in to_args(value)]
        case ("scalar", value):
            return _literal(to_scalar(value))
    raise ValueError(f"unknown word part {part!r}")


def _variable(name: str, env: ExpandEnv) -> str:
    value = env.env_str(name)
    if value is None:
        raise ExpansionError(f"${name} is not set")
    return value


def _tilde(parts: Sequence[Part], env: ExpandEnv) -> Sequence[Part]:
    """Replace each tilde prefix of the bare parts by the home directory, which is
    then no glob pattern: a `~`, `~/…` or `~user/…` at the start of the word and one
    after any unquoted `=` (`--prefix=~/x`). Elsewhere `~` is text."""
    if not any(p[0] == "bare" and "~" in str(p[1]) for p in parts):
        return parts
    expanded: list[Part] = []
    for index, part in enumerate(parts):
        if part[0] == "bare" and "~" in (text := str(part[1])):
            at_start = index == 0
            expanded.extend(_tilde_in(text, at_start, index == len(parts) - 1, env))
        else:
            expanded.append(part)
    return expanded


def _tilde_in(text: str, at_start: bool, last: bool, env: ExpandEnv) -> list[Part]:
    """The parts that the bare ``text`` of a word becomes. A prefix that ends the text
    but not the word (`~$X`, `a=~'x'`) is no tilde prefix."""
    starts = [0] if at_start and text.startswith("~") else []
    starts += [
        i + 1 for i, char in enumerate(text[:-1]) if char == "=" and text[i + 1] == "~"
    ]
    parts: list[Part] = []
    cursor = 0
    for start in starts:
        if start < cursor:
            continue
        slash = text.find("/", start)
        if slash < 0 and not last:
            continue
        end = len(text) if slash < 0 else slash
        home = _home(text[start + 1 : end], env)
        if home is None:
            continue
        if start > cursor:
            parts.append(("bare", text[cursor:start]))
        parts.append(("lit", home))
        cursor = end
    if cursor < len(text):
        parts.append(("bare", text[cursor:]))
    return parts


def _home(name: str, env: ExpandEnv) -> str | None:
    """The home directory of ``name`` (`$HOME` when empty); None for an unknown user."""
    if not name:
        home = env.env_str("HOME")
        if not home:
            raise ExpansionError("`~`: $HOME is not set")
        return home
    try:
        return pwd.getpwnam(name).pw_dir
    except KeyError:
        return None
