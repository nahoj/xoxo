"""``BoundNames`` gives the results of ``bound_names``."""

import pytest
from hypothesis import given, settings

from tests.programs import ALL
from tests.syntax.test_scan_cache import apply_edit, edits, programs
from xoxo.syntax.bound_names import BoundNames, bound_names
from xoxo.syntax.scan_cache import ScanCache
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile


def check(text: str, cache: ScanCache, kept: BoundNames) -> None:
    fresh = bound_names(text, scan(SourceFile("t", text)))
    assert kept.names(text, cache.scan(text)) == fresh, text


@pytest.mark.parametrize(
    ("text", "names"),
    [
        ("@ f(x => x)", {"x"}),
        ("@ f((a, *b, c=d, **e) => a)", {"a", "b", "c", "e"}),
        ("@ a |> => _", {"_"}),
        ("@ a |> x =>", {"x"}),
    ],
)
def test_the_parameters_of_an_arrow_are_bound(text: str, names: set[str]) -> None:
    assert bound_names(text, scan(SourceFile("t", text))) == names
    assert BoundNames().names(text, scan(SourceFile("t", text))) == names


def test_the_programs_edited_at_several_places() -> None:
    cache, kept = ScanCache(), BoundNames()
    text = "\n".join(ALL)
    check(text, cache, kept)
    pieces = ["new = 1\n", "\n", "x", "(", "'", "@@\n", "for a in b: ", ""]
    for i in range(200):
        at = (i * 389) % (len(text) + 1)
        piece = pieces[i % len(pieces)]
        edited = text[:at] + piece + text[at + (0 if piece else 3) :]
        check(edited, cache, kept)
        check(text, cache, kept)
        if i % 10 == 0:  # some edits stay
            text = edited


@settings(max_examples=300, deadline=None)
@given(text=programs, steps=edits())
def test_random_edit_sequences(text: str, steps: list[tuple[int, int, str]]) -> None:
    cache, kept = ScanCache(), BoundNames()
    check(text, cache, kept)
    for edit in steps:
        text = apply_edit(text, edit)
        check(text, cache, kept)
