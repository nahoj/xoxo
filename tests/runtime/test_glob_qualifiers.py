"""Glob qualifiers in expansion (language reference, Expansion, step 4): `("qual", q)`
ends a word's parts. The end-to-end rows are in `tests/cases/globs.xo`."""

from pathlib import Path

import pytest

from tests.runtime.test_expand import ENV, NO_FAILGLOB, Env, bare, lit, words
from xoxo.runtime import expand
from xoxo.runtime.expand import GlobOptions, Part, expand_word
from xoxo.runtime.types import ExpansionError
from xoxo.syntax import scan_u


@pytest.fixture
def tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in ("f1", "f2", "f10", "a01", "a1", ".h", "e/x", "d/.h"):
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.touch()
    (tmp_path / "f2").chmod(0o755)
    (tmp_path / "l").symlink_to("f1")
    (tmp_path / "bl").symlink_to("nope")
    (tmp_path / "ld").symlink_to("e")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def q(letters: str) -> Part:
    return ("qual", letters)


# (parts, words)
ROWS: list[tuple[list[Part], list[str]]] = [
    ([bare("*"), q(".")], ["a01", "a1", "f1", "f10", "f2"]),
    ([bare("*"), q("/")], ["d", "e"]),
    ([bare("*"), q("@")], ["bl", "l", "ld"]),
    ([bare("*"), q("*")], ["f2"]),
    ([bare("*"), q("F")], ["d", "e"]),  # a dotfile counts
    (
        [bare("*"), q("D")],
        [".h", "a01", "a1", "bl", "d", "e", "f1", "f10", "f2", "l", "ld"],
    ),
    ([bare("*"), q("D/F")], ["d", "e"]),
    ([bare("*"), q("^.")], ["bl", "d", "e", "l", "ld"]),
    ([bare("*"), q("^^.")], ["a01", "a1", "f1", "f10", "f2"]),
    ([bare("*"), q("^@/")], ["a01", "a1", "f1", "f10", "f2"]),  # each is negated
    ([bare("*"), q("^@^/")], ["d", "e"]),  # `^` toggles
    ([bare("*"), q("./")], []),  # and, never or
    # `-`: on the target; a broken link fails the kinds, passes `@`
    ([bare("*"), q("-.")], ["a01", "a1", "f1", "f10", "f2", "l"]),
    ([bare("*"), q("-/")], ["d", "e", "ld"]),
    ([bare("*"), q("-@")], ["bl"]),
    ([bare("*"), q("-F")], ["d", "e", "ld"]),
    ([bare("*"), q("@-.")], ["l"]),
    ([bare("*"), q("-^@")], ["a01", "a1", "d", "e", "f1", "f10", "f2", "l", "ld"]),
    ([bare("*"), q("--.")], ["a01", "a1", "f1", "f10", "f2"]),  # `-` toggles
    # `n`: numeric order, ties in code-point order
    ([bare("f*"), q("n")], ["f1", "f2", "f10"]),
    ([bare("a*"), q("n")], ["a01", "a1"]),
    ([bare("f*"), q("n.")], ["f1", "f2", "f10"]),
    # a qualifier is a glob with no glob character; a value stays literal
    ([bare("f1"), q(".")], ["f1"]),
    ([bare("f1"), q("/")], []),
    ([lit("f*"), q("N")], []),
    ([("env", "G"), q(".")], ["f1"]),
    ([bare("***/x"), q("-.")], ["e/x", "ld/x"]),
    ([bare("**/x"), q(".")], ["e/x"]),
]


@pytest.mark.parametrize(
    ("parts", "expected"),
    ROWS,
    ids=[f"{p!r:.50}" for p, _ in ROWS],
)
def test_qualifiers(tree: Path, parts: list[Part], expected: list[str]) -> None:
    if not expected:  # a miss gives nothing
        parts = [*parts[:-1], q(str(parts[-1][1]) + "N")]
    assert expand_word(parts, Env(G="f1")) == expected


def test_a_miss_is_an_error_unless_n(tree: Path) -> None:
    with pytest.raises(ExpansionError, match=r"no match for 'zz\(\.\)'"):
        words(bare("zz"), q("."))
    assert words(bare("zz"), q("N")) == []
    assert words(bare("zz"), q(".N"), env=NO_FAILGLOB) == []
    assert words(bare("zz"), q("."), env=NO_FAILGLOB) == ["zz(.)"]


def test_the_dotglob_of_d_is_for_the_pattern(tree: Path) -> None:
    assert ".h" in words(bare("*"), q("D"))
    assert ".h" not in words(bare("*"), q("."))
    assert words(bare("d/*"), q("D")) == ["d/.h"]


def test_braces_give_each_alternative_the_qualifier(tree: Path) -> None:
    parts: list[Part] = [("brace", (bare("f*"), q("/N")), (bare("e*"), q("/N")))]
    assert words(*parts) == ["e"]


def test_a_pattern_is_filtered(tree: Path) -> None:
    result = expand_word([bare("*"), q("/")], ENV, pattern=True)
    assert result == ["d", "e"]
    assert expand_word([bare("zz"), q(".")], ENV, pattern=True) == []


def test_without_glob_the_parentheses_are_text(tree: Path) -> None:
    assert expand_word([bare("a"), q("N")], ENV, glob=False) == ["a(N)"]


def test_nocase_applies(tree: Path) -> None:
    env = Env(globs=GlobOptions(nocase=True))
    assert expand_word([bare("F1"), q(".")], env) == ["f1"]


def test_an_unknown_qualifier_is_an_error(tree: Path) -> None:
    with pytest.raises(ExpansionError, match="`x` is not a glob qualifier"):
        words(bare("*"), q("x"))


def test_natsort_is_imported_by_the_first_n(tree: Path) -> None:
    import sys

    sys.modules.pop("natsort", None)
    words(bare("f*"), q("."))
    assert "natsort" not in sys.modules
    words(bare("f*"), q("n"))
    assert "natsort" in sys.modules


def test_the_scanner_and_the_runtime_know_the_same_letters() -> None:
    assert scan_u._QUAL_LETTERS == expand._QUAL_TESTS | expand._QUAL_FLAGS
