"""Word expansion (SPEC §5.3): one row per behaviour."""

import pwd
from pathlib import Path

import pytest

from xoxo.runtime.expand import Part, expand_word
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
    # after an unquoted `=`
    ([bare("--prefix=~/x")], ["--prefix=/home/me/x"]),
    ([bare("a=~")], ["a=/home/me"]),
    ([bare("x=~root/y")], [f"x={ROOT_HOME}/y"]),
    ([bare("a=b=~/x")], ["a=b=/home/me/x"]),
    ([bare("~/x"), bare("y=~")], ["/home/me/xy=/home/me"]),
    ([bare("a=~nosuchuser_xoxo/x")], ["a=~nosuchuser_xoxo/x"]),
    ([bare("a=~b")], ["a=~b"]),  # `~b` is no user
    ([bare("a=x~")], ["a=x~"]),  # not at the start of the value
    ([bare("a=~"), ("env", "EMPTY")], ["a=~"]),  # `~$X` is no tilde prefix
    ([lit("="), bare("~")], ["=~"]),  # `'='~`: the `=` is quoted
    ([bare("="), lit("~")], ["=~"]),  # `=\~`
    ([bare("a="), lit("~")], ["a=~"]),  # `a="~"`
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


# --- braces ------------------------------------------------------------------------


def brace(*alternatives: list[Part]) -> Part:
    return ("brace", *(tuple(alt) for alt in alternatives))


# (parts, words): braces first, left to right; the words then go on alone
BRACES: list[tuple[list[Part], list[str]]] = [
    ([brace([bare("a")], [bare("b")])], ["a", "b"]),
    ([bare("f"), brace([], [bare(".bak")])], ["f", "f.bak"]),
    ([brace([bare("a")], [bare("b")]), brace([bare("1")], [bare("2")])],
     ["a1", "a2", "b1", "b2"]),
    ([brace([bare("a")], [bare("b"), brace([bare("c")], [bare("d")])])],
     ["a", "bc", "bd"]),
    ([brace([bare("a")], [lit("b,c")])], ["a", "b,c"]),
    ([brace([bare("a")], [lit("b c")], [("env", "X")])], ["a", "b c", "a b  c"]),
    ([brace([("env", "X")], [bare("y")])], ["a b  c", "y"]),
    ([brace([], [])], ["", ""]),
    ([bare("x"), brace([bare("a")]), bare("y")], ["xay"]),  # one alternative
    ([lit("{a,b}")], ["{a,b}"]),  # no brace part: literal
    ([bare("{a,b")], ["{a,b"]),
    ([("value", ["p", "q"]), brace([bare("a")], [bare("b")])], ["pa", "qa", "pb", "qb"]),
    ([brace([bare("a")], [bare("b")]), ("value", ["p", "q"])], ["ap", "aq", "bp", "bq"]),
    ([brace([("value", ["p", "q"])], [bare("z")])], ["p", "q", "z"]),
    # tilde sees the words that the braces make
    ([bare("~/"), brace([bare("a")], [bare("b")])], ["/home/me/a", "/home/me/b"]),
    ([brace([bare("~")], [bare("/tmp")]), bare("/x")], ["/home/me/x", "/tmp/x"]),
    ([bare("--prefix="), brace([bare("~/a")], [bare("b")])],
     ["--prefix=/home/me/a", "--prefix=b"]),
    ([brace([bare("x")], [bare("~")])], ["x", "/home/me"]),
]  # fmt: skip


@pytest.mark.parametrize(
    ("parts", "expected"), BRACES, ids=[repr(p)[:60] for p, _ in BRACES]
)
def test_braces(parts: list[Part], expected: list[str]) -> None:
    assert words(*parts) == expected


def test_braces_are_expanded_before_globbing(tree: Path) -> None:
    star_py = brace([bare("*.py")], [bare("README")])
    assert words(star_py) == ["[x].py", "a.py", "b.py", "README"]  # no file: as is
    assert words(bare("*."), brace([bare("py")], [bare("txt")])) == [
        "[x].py",
        "a.py",
        "b.py",
        "c.txt",
    ]
    assert words(bare("[a"), brace([bare("]")]), bare(".py")) == ["a.py"]


def test_a_glob_that_a_brace_gives_needs_a_match(tree: Path) -> None:
    with pytest.raises(ExpansionError, match=r"\*\.md"):
        words(bare("*."), brace([bare("py")], [bare("md")]))


def hint_of(*parts: Part) -> tuple[str, str | None]:
    with pytest.raises(ExpansionError) as caught:
        words(*parts)
    return str(caught.value), caught.value.hint


HINTS = [
    # *.{py,md}: .py matches, .md does not
    ([bare("*."), brace([bare("py")], [bare("md")])], "'*.md'", "`*.py`"),
    # several matching alternatives, in order, the failing one dropped
    ([brace([bare("sub")], [bare("zz")], [bare(".")]), bare("/*.py")],
     "'zz/*.py'", "`sub/*.py ./*.py`"),
    ([brace([bare("*.zzz")], [bare("*.yyy")])], "'*.zzz'", None),  # none matches
    ([brace([bare("*.py")], [bare("*.zzz")], [bare("*.yyy")])], "'*.zzz'",
     "`*.py`"),  # a later failure is not matched either
    ([brace([bare("*.md")], [bare("*.py")])], "'*.md'", "`*.py`"),  # failing one first
    ([brace([bare("*.md")], [bare("plain")])], "'*.md'", "`plain`"),  # passed as is
]  # fmt: skip


@pytest.mark.parametrize(
    ("parts", "message", "hint"), HINTS, ids=[m + str(h) for _, m, h in HINTS]
)
def test_a_glob_with_no_match_hints_at_the_alternatives_that_match(
    tree: Path, parts: list[Part], message: str, hint: str | None
) -> None:
    got_message, got_hint = hint_of(*parts)
    assert message.strip("'") in got_message
    assert got_hint == (None if hint is None else f"did you mean {hint}?")


def test_the_hint_shows_quoted_parts_or_is_omitted(tree: Path) -> None:
    assert hint_of(brace([lit("sub")], [lit("zz")]), bare("/*.py"))[1] == (
        "did you mean `sub/*.py`?"  # plain quoted text is shown as is
    )
    (tree / "q q").mkdir()
    (tree / "q q" / "f.py").write_text("")
    spaced = hint_of(brace([lit("q q")], [lit("zz")]), bare("/*.py"))[1]
    assert spaced == "did you mean `'q q'/*.py`?"
    (tree / "q'q").mkdir()
    (tree / "q'q" / "f.py").write_text("")
    assert hint_of(brace([lit("q'q")], [lit("zz")]), bare("/*.py"))[1] is None
    # a variable has no faithful typed form
    assert hint_of(brace([("env", "DIR")], [bare("zz")]), bare("*"))[1] is None


def test_a_word_without_braces_has_no_hint(tree: Path) -> None:
    assert hint_of(bare("*.zzz")) == ("no match for '*.zzz'", None)


def test_only_the_words_with_a_glob_are_globbed(tree: Path) -> None:
    parts = [brace([bare("*.py")], [bare("[x")], [lit("*.zzz")])]
    assert words(*parts) == ["[x].py", "a.py", "b.py", "[x", "*.zzz"]


def test_braces_with_globbing_off(tree: Path) -> None:
    parts: list[Part] = [bare("*."), brace([bare("py")], [bare("md")])]
    assert expand_word(parts, ENV, glob=False) == ["*.py", "*.md"]


def test_unset_variable_in_an_alternative_is_an_error() -> None:
    with pytest.raises(ExpansionError, match="NOPE"):
        words(brace([bare("a")], [("env", "NOPE")]))


def test_unknown_part_is_a_bug() -> None:
    with pytest.raises(ValueError, match="unknown word part"):
        words(("nope", 1))
