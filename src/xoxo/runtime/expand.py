"""Word expansion: tilde, substitution, list multiplication, globbing (SPEC §5.3).

A word reaches here as the tuples of ARCHITECTURE.md §9.4:

    ("lit", s)                 quoted text, literal
    ("bare", s)                unquoted source text: tilde and glob characters active
    ("env", name)              `$NAME`
    ("env_default", name, d)   `${NAME:-d}`
    ("status",)                `$?`
    ("value", x)               `@(X)` or `$(L)`: any value of SPEC §8.1, lists multiply
    ("scalar", x)              the same inside `"…"`: a list is an error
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

# The glob characters of an unquoted part; `[]` and an unclosed `[` are literal.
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

    A list value multiplies the word, left to right. Unset variables and globs with no
    match are errors.
    """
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


def expand_one(parts: Sequence[Part], env: ExpandEnv, *, glob: bool = True) -> str:
    """The one string that ``parts`` expand to; anything else is an error."""
    words = expand_word(parts, env, glob=glob)
    if len(words) != 1:
        raise ExpansionError(f"expands to {len(words)} words, expected one")
    return words[0]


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
    """Replace a leading `~`, `~/…` or `~user/…` of the first bare part by the home
    directory, which is then no glob pattern. Elsewhere in a word `~` is text."""
    match parts[0] if parts else None:
        case ("bare", str() as text) if text.startswith("~"):
            slash = text.find("/")
            if slash < 0 and len(parts) > 1:  # `~$X`, `~'x'`: no tilde prefix
                return parts
            name = text[1:] if slash < 0 else text[1:slash]
            home = _home(name, env)
            if home is None:
                return parts
            rest = text[1 + len(name) :]
            return [("lit", home), *([("bare", rest)] if rest else []), *parts[1:]]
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
