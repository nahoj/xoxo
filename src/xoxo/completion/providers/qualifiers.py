"""The qualifiers of a glob, `*(.)` (language tour, Glob qualifiers)."""

from xoxo.completion.contexts import GlobQualifiers
from xoxo.completion.results import Candidate, ProviderResult
from xoxo.completion.sources import Sources

_QUALIFIERS = (
    (".", "regular files"),
    ("/", "directories"),
    ("@", "symbolic links"),
    ("*", "executable files"),
    ("F", "non-empty directories"),
    ("^", "negate the tests after it"),
    ("-", "test what a link points to, for the tests after it"),
    ("D", "include dotfiles"),
    ("N", "nothing instead of an error when there is no match"),
    ("n", "numeric order: `f2` before `f10`"),
)
_TESTS = frozenset("./@*F")
# They change the tests after them only, and a second one undoes the first.
_PREFIXES = frozenset("^-")


def provide(ctx: GlobQualifiers, sources: Sources) -> ProviderResult:
    """The letters that may follow, each with a one-line description: not one already
    typed, except `^` and `-`; right after one of these two, only what it affects (a
    test) and the other one."""
    last = ctx.typed[-1:]
    offered = tuple(
        Candidate(letter, "flag", meta, nospace=True)
        for letter, meta in _QUALIFIERS
        if (letter in _PREFIXES or letter not in ctx.typed)
        and (last not in _PREFIXES or letter in (_TESTS | _PREFIXES) - {last})
    )
    return ProviderResult(offered, ordered=True)
