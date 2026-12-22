"""Word expansion: braces, tilde, substitution, lists, globbing (language reference,
Expansion).

A word reaches here as the tuples that `compiler.lower_u` builds:

    ("lit", s)                 quoted text, literal
    ("bare", s)                unquoted source text: tilde and glob characters active
    ("env", name)              `$NAME`
    ("env_default", name, d)   `${NAME:-d}`
    ("var", name, x)           `$NAME` where NAME is a local or a closure: its value
    ("var_default", name, x, d)  the same of `${NAME:-d}`
    ("status",)                `$?`
    ("value", x)               `@(X)` or `$(L)`: any value of the language
                           reference, Conversions; lists multiply
    ("scalar", x)              the same inside `"…"`: a list is an error
    ("brace", alt, alt, …)     `{a,b}`: each alt is a tuple of parts
    ("qual", q)                the glob qualifiers `(q)` that end the word
    ("quoted", part)           a `$NAME` or `$?` inside `"…"`; only in an operand of
                           `[[ … ]]` (``expand_operand``)
"""

import os
import pwd
import re
import stat
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from xoxo.runtime.convert import to_args, to_scalar
from xoxo.runtime.types import ExpansionError, Owning

Part = tuple[object, ...]
_Pieces = tuple[tuple[bool, str], ...]

# The glob characters of an unquoted part: the pattern of the parser (`nodes.GLOB`).
_POSIX = (
    r"\[:(?:alnum|alpha|ascii|blank|cntrl|digit|graph|lower|print|punct|space|upper"
    r"|word|xdigit):\]"
)
_GLOB = re.compile(rf"[*?]|\[[!^]?+\]?+(?:{_POSIX}|[^\]/])*+\]")

_wcglob: Any = None  # wcmatch.glob, imported on the first glob (13-16 ms)

# The glob qualifiers (language reference, Expansion, step 5): the kinds of file they
# test, in the order of ``_file_test``; the scanner has the same letters
# (`scan_u._QUAL_LETTERS`).
_QUAL_TESTS = frozenset("./@*F")
_QUAL_FLAGS = frozenset("NDn^-")


@dataclass(frozen=True, slots=True)
class _Qualifiers:
    """The glob qualifiers of a word, parsed: the flags for the pattern and the tests
    that a path must pass, each as (letter, negated, follows links)."""

    text: str
    nullglob: bool = False
    dotglob: bool = False
    numeric: bool = False
    tests: tuple[tuple[str, bool, bool], ...] = ()


def _parse_qualifiers(text: str) -> _Qualifiers:
    """The qualifiers of ``text`` (what stands between the parentheses): `^` and `-`
    toggle for the letters after them, as in zsh."""
    flags: set[str] = set()
    tests: list[tuple[str, bool, bool]] = []
    negated = follow = False
    for letter in text:
        if letter == "^":
            negated = not negated
        elif letter == "-":
            follow = not follow
        elif letter in _QUAL_TESTS:
            tests.append((letter, negated, follow))
        elif letter in _QUAL_FLAGS:
            flags.add(letter)
        else:
            raise ExpansionError(f"`{letter}` is not a glob qualifier")
    return _Qualifiers(text, "N" in flags, "D" in flags, "n" in flags, tuple(tests))


@dataclass(frozen=True, slots=True)
class GlobOptions:
    """The glob options of the session (language reference, Expansion)."""

    dotglob: bool = False
    nocase: bool = False


# The shape of a user name after a `~` that starts a word. Bash's `~-`, `~+` and `~N`
# do not have it: they stay literal.
_USER_NAME = re.compile(r"[A-Za-z_][\w.-]*")


class ExpandEnv(Protocol):
    """What expansion reads from the session."""

    def env_str(self, name: str) -> str | None:
        """The string a child process sees for the variable, or None when unset;
        ``ExpansionError`` when its value has no text."""
        ...

    def var_str(self, name: str, value: object) -> str | None:
        """``env_str`` of the variable ``name`` if it held ``value``."""
        ...

    def last_status(self) -> int:
        """The exit status of the last pipeline (`$?`)."""
        ...

    def failglob(self) -> bool:
        """Whether a glob with no match is an error (`config.failglob`)."""
        ...

    def glob_options(self) -> GlobOptions:
        """`dotglob` and `nocaseglob` of the session."""
        ...


def expand_word(
    parts: Sequence[Part],
    env: ExpandEnv,
    *,
    glob: bool = True,
    pattern: bool = False,
) -> list[str]:
    """The words that ``parts`` expand to; ``glob=False`` leaves glob characters alone.

    Braces expand first, each word they give going through the rest on its own. A list
    value multiplies the word, left to right. Unset variables are errors. With
    ``failglob`` (the default) a glob with no match is an error, except that in a word
    with braces it is dropped, the word being an error only when none of its globs
    matches; without, it is passed as typed. A word that ends in glob qualifiers is
    always a glob, and `N` makes a miss give nothing, whatever ``failglob``.

    ``pattern=True`` (g-strings) reads every alternative as a pattern,
    even with no glob character and even with `://`, and returns the paths that match:
    an alternative with no match adds nothing, with no error whatever ``failglob``
    says, and is never passed as typed. The other glob options apply.
    """
    failglob = env.failglob()
    has_brace = any(part[0] == "brace" for part in parts)
    variants = _braces(parts) if has_brace else [list(parts)]
    words: list[str] = []
    misses: list[str] = []
    matched = False
    for variant in variants:
        for text, matches, quiet in _expand_one(variant, env, glob, pattern):
            if matches is None:
                words.append(text)
            elif pattern or quiet:
                words.extend(matches)
            elif matches:
                words.extend(matches)
                matched = True
            elif not failglob:
                words.append(text)
            elif not has_brace:
                raise ExpansionError(f"no match for {text!r}")
            else:
                misses.append(text)
    if misses and not matched:
        raise ExpansionError(f"no match for {', '.join(map(repr, misses))}")
    return words


def temps_of(parts: Sequence[Part]) -> tuple[str, ...]:
    """The temp files that the `<(L)` values among ``parts`` own, braces included."""
    found: list[str] = []
    for part in parts:
        if part[0] == "brace":
            for alternative in part[1:]:
                found.extend(temps_of(alternative))  # type: ignore[arg-type]
        elif part[0] == "value" and isinstance(part[1], Owning):
            found.extend(part[1].temps)
    return tuple(found)


def expand_operand(
    parts: Sequence[Part], env: ExpandEnv, escape: Callable[[str], str] | None
) -> str:
    """The one string that an operand of `[[ … ]]` stands for (decision 165): tilde
    and substitutions as in a word, no braces, no splitting, no glob. A part that is
    quoted (text in quotes or escaped, a `("quoted", …)` part, a value inside
    quotes, a tilde's home) goes through ``escape`` (None: as it is); what is not stays
    as typed or valued, so that bash reads a pattern or a regular expression in it.
    Anything but one string for each part is an error."""
    text: list[str] = []
    for part in _tilde(parts, env):
        quoted = part[0] == "quoted"
        options = _options(part[1] if quoted else part, env)  # type: ignore[arg-type]
        if len(options) != 1:
            raise ExpansionError(
                f"an operand of `[[ … ]]` expands to {len(options)} words, expected one"
            )
        value = options[0][0]
        active = not quoted and part[0] in _ACTIVE
        text.append(value if active or escape is None else escape(value))
    return "".join(text)


# The parts of an operand whose text is read as a pattern or a regular expression.
_ACTIVE = frozenset(
    {"bare", "env", "env_default", "var", "var_default", "status", "value"}
)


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


def _expand_one(
    parts: Sequence[Part], env: ExpandEnv, glob: bool, pattern: bool = False
) -> list[tuple[str, list[str] | None, bool]]:
    """Tilde, substitution, list multiplication and globbing of a word with no brace:
    each alternative's text with its sorted matches (None when it is not globbed) and
    whether a miss is no error (`N`). With ``pattern`` every alternative is globbed, a
    URL included; so is one that ends in glob qualifiers."""
    qualifiers = None
    if parts and parts[-1][0] == "qual":  # never with ``glob=False`` (the parser)
        qualifiers = _parse_qualifiers(str(parts[-1][1]))
        parts = parts[:-1]
    parts = _tilde(_equals(parts, env), env)
    # Each alternative is its text and the pieces of its glob pattern: (bare?, text);
    # what is not bare is escaped, but only when there is a glob (wcmatch is lazy).
    alternatives: list[tuple[str, _Pieces]] = [("", ())]
    for part in parts:
        options = _options(part, env)
        alternatives = [(a + t, b + p) for a, b in alternatives for t, p in options]
    if qualifiers is not None:
        typed = f"({qualifiers.text})"
        return [
            (
                text + typed,
                _match(_pattern(pieces), env.glob_options(), qualifiers),
                qualifiers.nullglob,
            )
            for text, pieces in alternatives
        ]
    if pattern:
        return [
            (text, _match(_pattern(pieces), env.glob_options()) if text else [], True)
            for text, pieces in alternatives
        ]
    if not (glob and any(_is_glob(part) for part in parts)):
        return [(text, None, False) for text, _ in alternatives]
    return [
        # A URL: its `?` and `[` are no globs.
        (
            text,
            None if "://" in text else _match(_pattern(pieces), env.glob_options()),
            False,
        )
        for text, pieces in alternatives
    ]


def _match(
    pattern: str, options: GlobOptions, qualifiers: _Qualifiers | None = None
) -> list[str]:
    """The sorted paths that match ``pattern`` as bash reads it (wcmatch), but `***`
    follows symbolic links to directories as in zsh (`**` does not); then the
    ``qualifiers``' dotglob, tests and sort.
    Never `BRACE`, `GLOBTILDE`, `EXTGLOB`, `NEGATE` or `SPLIT`: braces and tilde are
    xoxo's own, on the source parts, and `!`, `@`, `+`, `|` mean nothing special."""
    global _wcglob
    if _wcglob is None:
        from wcmatch import glob

        _wcglob = glob
    flags = _wcglob.GLOBSTAR | _wcglob.GLOBSTARLONG
    if options.dotglob or (qualifiers is not None and qualifiers.dotglob):
        flags |= _wcglob.DOTGLOB
    if options.nocase:
        flags |= _wcglob.IGNORECASE
    paths = sorted(_wcglob.glob(pattern, flags=flags))
    if qualifiers is None:
        return paths
    for letter, negated, follow in qualifiers.tests:
        paths = [p for p in paths if _file_test(letter, p, follow) != negated]
    if qualifiers.numeric:
        import natsort

        paths = natsort.natsorted(paths)  # stable: ties keep the code-point order
    return paths


def _file_test(letter: str, path: str, follow: bool) -> bool:
    """Whether ``path`` is of the kind ``letter`` says (zsh's qualifiers): on the file
    itself, or with ``follow`` on what a link points to; a broken link is then still
    a link."""
    try:
        mode = (os.stat if follow else os.lstat)(path).st_mode
    except OSError:
        try:
            mode = os.lstat(path).st_mode
        except OSError:
            return False
    match letter:
        case ".":
            return stat.S_ISREG(mode)
        case "/":
            return stat.S_ISDIR(mode)
        case "@":
            return stat.S_ISLNK(mode)
        case "*":
            return stat.S_ISREG(mode) and bool(mode & 0o111)
        case _:  # "F": a directory with something in it
            return stat.S_ISDIR(mode) and _non_empty(path)


def _non_empty(directory: str) -> bool:
    try:
        with os.scandir(directory) as entries:
            return next(entries, None) is not None
    except OSError:
        return False


def _escape(text: str) -> str:
    """``text`` as a pattern that matches itself."""
    global _wcglob
    if _wcglob is None:
        from wcmatch import glob

        _wcglob = glob
    return str(_wcglob.escape(text))


def _is_glob(part: Part) -> bool:
    return part[0] == "bare" and bool(_GLOB.search(str(part[1])))


def _literal(text: str) -> list[tuple[str, _Pieces]]:
    return [(text, ((False, text),))]


def _pattern(pieces: _Pieces) -> str:
    """The glob pattern of a word: its bare text as typed, the rest escaped."""
    return "".join(text if bare else _escape(text) for bare, text in pieces)


def _options(part: Part, env: ExpandEnv) -> list[tuple[str, _Pieces]]:
    """The (text, pattern pieces) pairs that a part contributes: several for a list."""
    match part:
        case ("lit", str() as text):
            return _literal(text)
        case ("bare", str() as text):
            return [(text, ((True, text),))]
        case ("env", str() as name):
            return _literal(_set(name, env.env_str(name)))
        case ("env_default", str() as name, str() as default):
            return _literal(env.env_str(name) or default)
        case ("var", str() as name, value):
            return _literal(_set(name, env.var_str(name, value)))
        case ("var_default", str() as name, value, str() as default):
            return _literal(env.var_str(name, value) or default)
        case ("status",):
            return _literal(str(env.last_status()))
        case ("value", value):
            return [(arg, ((False, arg),)) for arg in to_args(value)]
        case ("scalar", value):
            return _literal(to_scalar(value))
    raise ValueError(f"unknown word part {part!r}")


def _set(name: str, value: str | None) -> str:
    """``value``, the text of the variable ``name``, which must be set."""
    if value is None:
        raise ExpansionError(f"${name} is not set")
    return value


# `=NAME` (decision 200).
_EQUALS_NAME = re.compile(r"=[A-Za-z_][A-Za-z0-9_.+-]*")


def _equals(parts: Sequence[Part], env: ExpandEnv) -> Sequence[Part]:
    """zsh's `=NAME` (decision 200): a word that is exactly one bare `=NAME` becomes
    the path of the first executable file NAME in the `$PATH` a child sees. `=NAME`
    followed by other parts is an error; any other `=…` stays text."""
    if not parts or parts[0][0] != "bare":
        return parts
    text = str(parts[0][1])
    if len(parts) == 1 and _EQUALS_NAME.fullmatch(text):
        name = text[1:]
        for directory in (env.env_str("PATH") or "").split(os.pathsep):
            path = os.path.join(directory or ".", name)
            if os.access(path, os.X_OK) and not os.path.isdir(path):
                return [("lit", path)]
        raise ExpansionError(
            f"`{text}`: no program {name} on $PATH (quote the `=` to keep it)"
        )
    head = _EQUALS_NAME.match(text)
    if head is not None:  # more follows: other parts, or text the name does not take
        raise ExpansionError(
            f"`{head.group()}`: an `=NAME` word is the whole word "
            "(quote the `=` to keep it)"
        )
    return parts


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
        name = text[start + 1 : end]
        home = _home(name, env)
        if home is None:
            if start == 0 and _USER_NAME.fullmatch(name):
                raise ExpansionError(
                    f"`~{name}`: no such user (quote or escape the `~` to keep it)"
                )
            continue
        if start > cursor:
            parts.append(("bare", text[cursor:start]))
        parts.append(("lit", home))
        cursor = end
    if cursor < len(text):
        parts.append(("bare", text[cursor:]))
    return parts


def _home(name: str, env: ExpandEnv) -> str | None:
    """The home directory of ``name`` (`$HOME` when empty); None for an unknown user
    (``_tilde_in`` decides whether that is an error)."""
    if not name:
        home = env.env_str("HOME")
        if not home:
            raise ExpansionError("`~`: $HOME is not set")
        return home
    try:
        return pwd.getpwnam(name).pw_dir
    except KeyError:
        return None
