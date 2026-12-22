import random

import pytest
from hypothesis import given
from hypothesis import strategies as st

from xoxo.completion.rank import matches, rank, tier
from xoxo.completion.results import Candidate


def names(cands: list[Candidate]) -> list[str]:
    return [c.name for c in cands]


def of(*words: str) -> list[Candidate]:
    return [Candidate(w, "command") for w in words]


# (input, prefix, expected): one row per rule.
ROWS = [
    (["git", "gist", "go"], "gi", ["gist", "git"]),  # prefix match, then sorted
    (["Git", "git", "gi"], "gi", ["gi", "git", "Git"]),  # smart case: exact first
    (["Git", "git", "gi"], "Gi", ["Git"]),  # an uppercase letter: exact only
    (["README.md", "readme.txt"], "readme", ["readme.txt", "README.md"]),
    (["README.md", "readme.txt"], "READ", ["README.md"]),
    (["Xvfb", "xargs", "XX"], "xv", ["Xvfb"]),
    (["PATH", "path", "Path"], "pa", ["path", "PATH", "Path"]),  # then casefold, name
    (["_Hid", "_hid", "a"], "_h", ["_hid", "_Hid"]),  # hidden: the typed prefix rules
    (["a1", "A1"], "a1", ["a1", "A1"]),
    (["a1", "A1"], "1", []),
    (["b", "B", "a", "A"], "", ["A", "a", "B", "b"]),  # casefold, then name
    (["ab", "Ab", "aB"], "", ["Ab", "aB", "ab"]),
    (["_x", "a", ".h", "b"], "", ["a", "b"]),  # hidden only when asked for
    (["_x", "a", "_a"], "_", ["_a", "_x"]),
    ([".git", ".config", "x"], ".", [".config", ".git"]),
    (["a", "a", "b", "a"], "", ["a", "b"]),  # duplicates by name
    (["x"], "y", []),
    ([], "", []),
    (["é", "e", "f"], "", ["e", "f", "é"]),  # code point order, no accent folding
]


@pytest.mark.parametrize(("words", "prefix", "expected"), ROWS)
def test_rows(words: list[str], prefix: str, expected: list[str]) -> None:
    assert names(rank(of(*words), prefix)) == expected


def test_the_first_of_two_candidates_with_one_name_stays() -> None:
    first = Candidate("a", "alias", meta="first")
    second = Candidate("a", "command", meta="second")
    assert rank([first, second], "") == [first]
    assert rank([second, first], "") == [second]


def test_a_provider_that_orders_keeps_its_order() -> None:
    cands = of("zeta", "alpha", "Mid", "_hid")
    assert names(rank(cands, "", ordered=True)) == ["zeta", "alpha", "Mid"]
    assert names(rank(cands, "_", ordered=True)) == ["_hid"]
    assert names(rank(cands, "")) == ["alpha", "Mid", "zeta"]


def test_hidden_names_come_last_even_when_ordered() -> None:
    # with an empty prefix they are dropped; with `.` all of them are hidden: still
    # the provider's order
    cands = of(".b", ".a")
    assert names(rank(cands, ".", ordered=True)) == [".b", ".a"]


def test_a_flag_is_never_hidden() -> None:
    cands = [Candidate(name, "flag") for name in (".", "/", "_")]
    assert names(rank(cands, "", ordered=True)) == [".", "/", "_"]
    assert names(rank(cands, "")) == [".", "/", "_"]


words = st.text(alphabet="abAB_.é ", max_size=4)


@given(st.lists(words, max_size=12), words, st.randoms(use_true_random=False))
def test_the_order_does_not_depend_on_the_input_order(
    ws: list[str], prefix: str, rng: random.Random
) -> None:
    cands = of(*ws)  # one candidate per name, so "the first" is not a choice
    shuffled = list(cands)
    rng.shuffle(shuffled)
    assert rank(cands, prefix) == rank(shuffled, prefix)


@given(st.lists(words, max_size=12), words)
def test_the_result_is_prefix_matches_without_duplicates(
    ws: list[str], prefix: str
) -> None:
    result = names(rank(of(*ws), prefix))
    assert all(matches(n, prefix) for n in result)
    assert len(result) == len(set(result))
    assert set(result) <= set(ws)


@pytest.mark.parametrize(
    ("name", "prefix", "expected"),
    [
        ("readme", "read", 0),
        ("README", "read", 1),
        ("README", "READ", 0),
        ("readme", "READ", None),
        ("README", "Read", None),
        ("x", "", 0),
        ("é", "É", None),  # an uppercase letter: exact
        ("É", "é", 1),
    ],
)
def test_tier(name: str, prefix: str, expected: int | None) -> None:
    assert tier(name, prefix) == expected


@given(st.lists(words, max_size=12), words)
def test_exact_matches_come_before_the_others(ws: list[str], prefix: str) -> None:
    result = names(rank(of(*ws), prefix))
    tiers = [tier(n, prefix) for n in result]
    assert tiers == sorted(t for t in tiers if t is not None)
