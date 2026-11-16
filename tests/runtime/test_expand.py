"""Word expansion (SPEC §5.3): one row per behaviour."""

import pwd
from pathlib import Path

import pytest

from xoxo.runtime.expand import Part, expand_one, expand_word
from xoxo.runtime.types import ExpansionError, Result


class Env:
    """The session as expansion sees it: variables and the last status."""

    def __init__(self, **variables: str) -> None:
        self.variables = variables
        self.status = 0

    def env_str(self, name: str) -> str | None:
        return self.variables.get(name)

    def last_status(self) -> int:
        return self.status


def lit(s: str) -> Part:
    return ("lit", s)


def bare(s: str) -> Part:
    return ("bare", s)


ENV = Env(HOME="/home/me", X="a b  c", EMPTY="", DIR="d[1]")


def words(*parts: Part, env: Env = ENV) -> list[str]:
    return expand_word(parts, env)


# --- each part kind ----------------------------------------------------------------

# (parts, words)
PARTS: list[tuple[list[Part], list[str]]] = [
    ([lit("a b")], ["a b"]),
    ([bare("plain")], ["plain"]),
    ([("env", "X")], ["a b  c"]),  # never split
    ([("env", "EMPTY")], [""]),
    ([("env_default", "X", "d")], ["a b  c"]),
    ([("env_default", "EMPTY", "d")], ["d"]),  # empty counts as unset
    ([("env_default", "NOPE", "d")], ["d"]),
    ([("env_default", "NOPE", "")], [""]),
    ([("status",)], ["0"]),
    ([lit("rc="), ("status",)], ["rc=0"]),
    ([("value", "s")], ["s"]),
    ([("value", 3)], ["3"]),
    ([("value", Path("p"))], ["p"]),
    ([("scalar", 2.5)], ["2.5"]),
    ([lit("Hello "), ("env", "EMPTY"), lit("!")], ["Hello !"]),
    ([bare("a"), lit("b"), ("env", "EMPTY"), bare("c")], ["abc"]),  # one word
]


@pytest.mark.parametrize(("parts", "expected"), PARTS)
def test_parts(parts: list[Part], expected: list[str]) -> None:
    assert words(*parts) == expected


def test_status_is_the_last_one() -> None:
    env = Env()
    env.status = 130
    assert words(("status",), env=env) == ["130"]


def test_unset_variable_is_an_error_naming_it() -> None:
    with pytest.raises(ExpansionError, match=r"\$NOPE"):
        words(lit("x"), ("env", "NOPE"))


# --- lists multiply the word -------------------------------------------------------

LISTS: list[tuple[list[Part], list[str]]] = [
    ([("value", ["a", "b"])], ["a", "b"]),
    ([("value", ["a", "b"]), bare(".txt")], ["a.txt", "b.txt"]),
    ([lit("x-"), ("value", ["a", "b"])], ["x-a", "x-b"]),
    ([("value", ["a", "b"]), lit("/"), ("value", ["1", "2"])], ["a/1", "a/2", "b/1", "b/2"]),
    ([("value", [])], []),  # an empty list: no argument
    ([lit("x"), ("value", ())], []),
    ([("value", range(2))], ["0", "1"]),
]  # fmt: skip


@pytest.mark.parametrize(("parts", "expected"), LISTS)
def test_lists_multiply_the_word(parts: list[Part], expected: list[str]) -> None:
    assert words(*parts) == expected


@pytest.mark.parametrize("value", [["a"], None, True, Result(0)])
def test_scalar_refuses_what_is_not_a_scalar(value: object) -> None:
    with pytest.raises(ExpansionError):
        words(("scalar", value))


def test_value_refuses_what_has_no_arguments() -> None:
    with pytest.raises(ExpansionError, match="None"):
        words(("value", None))


# --- tilde -------------------------------------------------------------------------

ROOT_HOME = pwd.getpwnam("root").pw_dir

TILDES: list[tuple[list[Part], list[str]]] = [
    ([bare("~")], ["/home/me"]),
    ([bare("~/x")], ["/home/me/x"]),
    ([bare("~/x/y.txt")], ["/home/me/x/y.txt"]),
    ([bare("~root")], [ROOT_HOME]),
    ([bare("~root/x")], [f"{ROOT_HOME}/x"]),
    ([bare("~nosuchuser_xoxo")], ["~nosuchuser_xoxo"]),  # unknown: literal, as bash
    ([bare("~nosuchuser_xoxo/x")], ["~nosuchuser_xoxo/x"]),
    ([bare("a~")], ["a~"]),
    ([bare("HEAD~3")], ["HEAD~3"]),
    ([bare("a/~")], ["a/~"]),
    ([bare("~/"), lit("a b")], ["/home/me/a b"]),
    ([lit("~")], ["~"]),  # quoted: literal
    ([lit("~"), bare("/x")], ["~/x"]),
    ([("env", "EMPTY"), bare("~")], ["~"]),  # not at the start of the word
    ([bare("~"), ("env", "EMPTY")], ["~"]),  # `~$X` is no tilde prefix
    ([bare("~"), lit("x")], ["~x"]),
    ([bare("~-")], ["~-"]),
    ([bare("~+")], ["~+"]),
]


@pytest.mark.parametrize(("parts", "expected"), TILDES)
def test_tilde(parts: list[Part], expected: list[str]) -> None:
    assert words(*parts) == expected


def test_tilde_needs_home() -> None:
    with pytest.raises(ExpansionError, match="HOME"):
        words(bare("~/x"), env=Env())
    with pytest.raises(ExpansionError, match="HOME"):
        words(bare("~"), env=Env(HOME=""))


def test_tilde_of_a_home_is_not_a_pattern(tmp_path: Path) -> None:
    """A home directory holding glob characters is matched literally."""
    home = tmp_path / "h[1]"
    home.mkdir()
    (home / "a.py").write_text("")
    assert words(bare("~/*.py"), env=Env(HOME=str(home))) == [f"{home}/a.py"]


# --- globbing ----------------------------------------------------------------------


@pytest.fixture
def tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in ("a.py", "b.py", "c.txt", ".hidden.py", "[x].py", "d[1]", "*.star"):
        (tmp_path / name).write_text("")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "n.py").write_text("")
    (tmp_path / "sub" / ".h.py").write_text("")
    (tmp_path / "sub" / "deep").mkdir()
    (tmp_path / "sub" / "deep" / "m.py").write_text("")
    (tmp_path / "[ab]").write_text("")
    monkeypatch.chdir(tmp_path)
    return tmp_path


# (parts, matches), run in the `tree` directory
GLOBS: list[tuple[list[Part], list[str]]] = [
    ([bare("*.py")], ["[x].py", "a.py", "b.py"]),  # sorted, hidden files excluded
    ([bare("*")], ["*.star", "[ab]", "[x].py", "a.py", "b.py", "c.txt", "d[1]", "sub"]),
    ([bare(".*")], [".hidden.py"]),  # a dot in the pattern matches hidden files
    ([bare("**/*.py")], ["[x].py", "a.py", "b.py", "sub/deep/m.py", "sub/n.py"]),
    ([bare("sub/**/*.py")], ["sub/deep/m.py", "sub/n.py"]),
    ([bare("sub/.*")], ["sub/.h.py"]),
    ([bare("?.py")], ["a.py", "b.py"]),
    ([bare("[ab].py")], ["a.py", "b.py"]),
    ([bare("[!a].py")], ["b.py"]),
    ([bare("[a-b].py")], ["a.py", "b.py"]),
    ([bare("su*/n.py")], ["sub/n.py"]),
    ([bare("*.p"), bare("y")], ["[x].py", "a.py", "b.py"]),  # two bare parts
    ([bare("*"), lit(".py")], ["[x].py", "a.py", "b.py"]),  # next to a quoted part
    ([lit("*"), bare(".star")], ["*.star"]),  # the quoted star is literal
    ([lit("*.py")], ["*.py"]),
    ([lit("[x]"), bare("*")], ["[x].py"]),  # quoted brackets are not a set
    ([("env", "DIR"), bare("*")], ["d[1]"]),  # a value is not a pattern
    ([("value", "*.py")], ["*.py"]),
    ([("value", ["a", "b"]), bare("*")], ["a.py", "b.py"]),  # each word is globbed
]


@pytest.mark.parametrize(
    ("parts", "expected"), GLOBS, ids=[repr(p)[:50] for p, _ in GLOBS]
)
def test_glob(tree: Path, parts: list[Part], expected: list[str]) -> None:
    assert words(*parts) == expected


# Brackets that do not close or hold nothing are text; so is a URL, whatever it holds.
NOT_PATTERNS = ["a[b", "a]b", "[]", "[", "x[]y", "https://x/?a=1", "http://h/p[1]/*"]


@pytest.mark.parametrize("text", NOT_PATTERNS)
def test_not_a_pattern(tree: Path, text: str) -> None:
    assert words(bare(text)) == [text]


def test_no_match_is_an_error_naming_the_pattern(tree: Path) -> None:
    with pytest.raises(ExpansionError, match=r"\*\.zzz"):
        words(bare("*.zzz"))
    with pytest.raises(ExpansionError, match="nope"):
        words(bare("nope/?"))
    with pytest.raises(ExpansionError, match=r"\[x\]\*"):
        words(bare("[x]*"))  # a set, and nothing starts with x
    with pytest.raises(ExpansionError, match="zz"):
        words(("value", ["a", "zz"]), bare("*"))  # the second alternative


def test_glob_can_be_switched_off(tree: Path) -> None:
    assert expand_word([bare("*.py")], ENV, glob=False) == ["*.py"]
    assert expand_word([bare("~/*.py")], ENV, glob=False) == ["/home/me/*.py"]


def test_no_filesystem_access_without_a_glob(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_a: object, **_k: object) -> None:
        raise AssertionError("the file system was read")

    monkeypatch.setattr("xoxo.runtime.expand.find_matches", fail)
    assert words(bare("a[b"), lit("*"), ("env", "X"), bare("~")) == ["a[b*a b  c~"]


# --- expand_one --------------------------------------------------------------------


def one(*parts: Part) -> str:
    return expand_one(parts, ENV)


def test_expand_one() -> None:
    assert one(bare("~/x")) == "/home/me/x"
    assert one(lit("a"), ("env", "X")) == "aa b  c"


@pytest.mark.parametrize(
    ("parts", "count"), [([("value", ["a", "b"])], 2), ([("value", [])], 0)]
)
def test_expand_one_wants_exactly_one(parts: list[Part], count: int) -> None:
    with pytest.raises(ExpansionError, match=f"expands to {count} words"):
        expand_one(parts, ENV)


def test_expand_one_with_a_glob_matching_twice(tree: Path) -> None:
    with pytest.raises(ExpansionError, match="expands to 3 words"):
        expand_one([bare("*.py")], ENV)
    assert expand_one([bare("a.*")], ENV) == "a.py"
    assert expand_one([bare("*.py")], ENV, glob=False) == "*.py"


def test_unknown_part_is_a_bug() -> None:
    with pytest.raises(ValueError, match="unknown word part"):
        words(("nope", 1))
