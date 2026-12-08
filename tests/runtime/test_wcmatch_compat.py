"""The glob classes of the scanner, of `nodes.GLOB` and of expansion against wcmatch
(decision 138): the three regexes agree, and each class they find is one that wcmatch
turns into a character set, so that the scanner and the matcher cannot drift."""

import re

import pytest

from xoxo.runtime import expand
from xoxo.syntax import nodes, scan_u

# (pattern, the class texts the scanner finds)
PATTERNS: list[tuple[str, list[str]]] = [
    ("[^a]", ["[^a]"]),
    ("[!a]", ["[!a]"]),
    ("[[:alpha:]]", ["[[:alpha:]]"]),
    ("[[:upper:]]*", ["[[:upper:]]"]),
    ("[[:alpha:][:digit:]]*", ["[[:alpha:][:digit:]]"]),
    ("[]a]", ["[]a]"]),
    ("a[]]", ["[]]"]),
    ("[!]a]*", ["[!]a]"]),
    ("[[]x", ["[[]"]),
    ("x[*]y", ["[*]"]),
    ("*.[ch]", ["[ch]"]),
    ("[a-c]x[0-9]", ["[a-c]", "[0-9]"]),
    ("[a/b]", []),
    ("[[:foo:]]", ["[[:foo:]"]),
    ("a[b", []),
]


def classes(pattern: str) -> list[str]:
    """The class spans the scanner's regex finds, left to right."""
    found = []
    pos = 0
    while (start := pattern.find("[", pos)) >= 0:
        if match := scan_u._GLOB_CLASS.match(pattern, start):
            found.append(match.group())
            pos = match.end()
        else:
            pos = start + 1
    return found


@pytest.mark.parametrize(("pattern", "expected"), PATTERNS)
def test_the_scanner_finds_the_classes(pattern: str, expected: list[str]) -> None:
    assert classes(pattern) == expected


@pytest.mark.parametrize(("pattern", "expected"), PATTERNS)
def test_the_three_layers_agree_on_what_is_a_glob(
    pattern: str, expected: list[str]
) -> None:
    star = any(c in pattern for c in "*?")
    is_glob = star or bool(expected)
    assert bool(nodes.GLOB.search(pattern)) == is_glob
    assert bool(expand._GLOB.search(pattern)) == is_glob


@pytest.mark.parametrize(("pattern", "expected"), PATTERNS)
def test_wcmatch_reads_the_same_classes(pattern: str, expected: list[str]) -> None:
    from wcmatch import glob

    translated = glob.translate(pattern, flags=glob.GLOBSTAR)[0][0]
    # the separator sets (`[/]`) are wcmatch's own; the others are the pattern's classes
    sets = re.findall(r"(?<!\\)\[[^/]", translated.replace("[/]", ""))
    # a class the scanner finds is a character set in the regex (all but the one that
    # keeps the old reading of an unknown POSIX name); no class is escaped text.
    if expected and not any(c.startswith("[[:foo") for c in expected):
        assert sets, translated
    elif not expected:
        assert not sets, translated


# The checks for glob expansion across layers in this file rely on wcmatch's internal
# regex output, and a new major version could change it.
# When bumping wcmatch, check the changelog vs. the compat rows.
def test_the_pinned_version() -> None:
    from wcmatch import __meta__

    assert (13, 0) <= __meta__.__version_info__[:2] < (14, 0)
