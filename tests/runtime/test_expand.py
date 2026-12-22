"""Word expansion (language reference, Expansion): one row per behaviour."""

import pwd
from pathlib import Path

import pytest

from xoxo.runtime.expand import GlobOptions, Part, expand_word
from xoxo.runtime.types import ExpansionError, Result


class Env:
    """The session as expansion sees it: variables, the last status, `failglob`."""

    def __init__(
        self,
        failglob: bool = True,
        globs: GlobOptions | None = None,
        **variables: str,
    ) -> None:
        self.variables = variables
        self.status = 0
        self.fail = failglob
        self.globs = globs or GlobOptions()

    def env_str(self, name: str) -> str | None:
        return self.variables.get(name)

    def var_str(self, name: str, value: object) -> str | None:
        return None if value is None else str(value)

    def last_status(self) -> int:
        return self.status

    def failglob(self) -> bool:
        return self.fail

    def glob_options(self) -> GlobOptions:
        return self.globs


def lit(s: str) -> Part:
    return ("lit", s)


def bare(s: str) -> Part:
    return ("bare", s)


ENV = Env(HOME="/home/me", X="a b  c", EMPTY="", DIR="d[1]")
NO_FAILGLOB = Env(failglob=False, HOME="/home/me")


def words(*parts: Part, env: Env = ENV) -> list[str]:
    return expand_word(parts, env)


# --- each part kind ----------------------------------------------------------------

# (parts, words)
PARTS: list[tuple[list[Part], list[str]]] = [
    ([lit("a b")], ["a b"]),
    ([bare("plain")], ["plain"]),
    ([("env", "X")], ["a b  c"]),  # never split
    ([("var", "n", 3)], ["3"]),  # a local's value, in place
    ([("var_default", "n", None, "d")], ["d"]),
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
    ([bare("~nosuchuser_xoxo"), lit("x")], ["~nosuchuser_xoxox"]),  # not a prefix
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


@pytest.mark.parametrize(
    "parts",
    [
        [bare("~nosuchuser_xoxo")],
        [bare("~nosuchuser_xoxo/x")],
        [("brace", (bare("~root"),), (bare("~nosuchuser_xoxo"),))],
    ],
)
def test_tilde_of_an_unknown_user_is_an_error(parts: list[Part]) -> None:
    with pytest.raises(ExpansionError, match=r"`~nosuchuser_xoxo`: no such user"):
        words(*parts)


def test_tilde_of_an_unknown_user_after_an_equals_stays_text() -> None:
    assert words(bare("a=~nosuchuser_xoxo")) == ["a=~nosuchuser_xoxo"]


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


def test_without_failglob_no_match_is_passed_as_typed(tree: Path) -> None:
    assert words(bare("*.zzz"), env=NO_FAILGLOB) == ["*.zzz"]
    assert words(bare("[x]*"), env=NO_FAILGLOB) == ["[x]*"]
    assert words(("value", ["a", "zz"]), bare("*"), env=NO_FAILGLOB) == ["a.py", "zz*"]


def test_no_match_is_an_error_naming_the_pattern(tree: Path) -> None:
    with pytest.raises(ExpansionError, match=r"\*\.zzz"):
        words(bare("*.zzz"))
    with pytest.raises(ExpansionError, match="nope"):
        words(bare("nope/?"))
    with pytest.raises(ExpansionError, match=r"\[x\]\*"):
        words(bare("[x]*"))  # a set, and nothing starts with x
    with pytest.raises(ExpansionError, match="zz"):
        words(("value", ["a", "zz"]), bare("*"))  # the second one


def test_glob_can_be_switched_off(tree: Path) -> None:
    assert expand_word([bare("*.py")], ENV, glob=False) == ["*.py"]
    assert expand_word([bare("~/*.py")], ENV, glob=False) == ["/home/me/*.py"]


def test_no_filesystem_access_without_a_glob(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_a: object, **_k: object) -> None:
        raise AssertionError("the file system was read")

    monkeypatch.setattr("xoxo.runtime.expand._match", fail)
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


PY = ["[x].py", "a.py", "b.py"]
# Without failglob a glob with no match stays as typed, in a brace word too (language reference, Expansion);
# the words follow the alternatives.
PARTIAL = [
    ([bare("*."), brace([bare("py")], [bare("md")])], [*PY, "*.md"]),
    ([bare("*."), brace([bare("md")], [bare("py")])], ["*.md", *PY]),
    ([bare("*."), brace([bare("txt")], [bare("md")], [bare("py")])],
     ["c.txt", "*.md", *PY]),
    ([brace([bare("sub")], [bare("zz")]), bare("/*."),
      brace([bare("py")], [bare("md")])],
     ["sub/n.py", "sub/*.md", "zz/*.py", "zz/*.md"]),
    ([brace([bare("*.py")], [bare("x"), brace([bare("*.md")], [bare("*.txt")])])],
     [*PY, "x*.md", "x*.txt"]),  # nested
    ([brace([bare("*.md")], [bare("plain")], [bare("*.py")])],
     ["*.md", "plain", *PY]),
]  # fmt: skip


@pytest.mark.parametrize(
    ("parts", "expected"), PARTIAL, ids=[",".join(e)[:50] for _, e in PARTIAL]
)
def test_without_failglob_in_a_brace_word_a_glob_with_no_match_is_literal(
    tree: Path, parts: list[Part], expected: list[str]
) -> None:
    assert words(*parts, env=NO_FAILGLOB) == expected


# A brace word drops the globs with no match (language reference, Expansion).
DROPPED = [
    ([bare("*."), brace([bare("py")], [bare("md")])], PY),
    ([bare("*."), brace([bare("txt")], [bare("md")], [bare("py")])], ["c.txt", *PY]),
    ([brace([bare("sub")], [bare("zz")]), bare("/*."),
      brace([bare("py")], [bare("md")])], ["sub/n.py"]),
    ([brace([bare("*.py")], [bare("x"), brace([bare("*.md")], [bare("*.txt")])])],
     PY),  # nested
    ([brace([bare("*.md")], [bare("plain")], [bare("*.py")])], ["plain", *PY]),
]  # fmt: skip


@pytest.mark.parametrize(
    ("parts", "expected"), DROPPED, ids=[",".join(e)[:50] for _, e in DROPPED]
)
def test_a_brace_word_drops_a_glob_with_no_match(
    tree: Path, parts: list[Part], expected: list[str]
) -> None:
    assert words(*parts) == expected


# ... and is an error when none of its globs matches, a word without a glob or
# a quoted one counting for nothing.
def test_a_brace_word_whose_globs_all_miss_is_an_error(
    tree: Path,
) -> None:
    with pytest.raises(ExpansionError, match=r"no match for '\*\.zz', '\*\.yy'$"):
        words(bare("*."), brace([bare("zz")], [bare("yy")]))
    with pytest.raises(ExpansionError, match=r"no match for '\*\.md'$"):
        words(brace([bare("*.md")], [bare("plain")], [lit("*.py")]))


def test_without_failglob_a_brace_word_whose_globs_all_miss_is_literal(
    tree: Path,
) -> None:
    env = NO_FAILGLOB
    assert words(bare("*."), brace([bare("zz")], [bare("yy")]), env=env) == [
        "*.zz",
        "*.yy",
    ]
    assert words(brace([bare("*.md")], [lit("*.py")]), env=env) == ["*.md", "*.py"]
    assert words(
        brace([bare("sub")], [bare("zz")]),
        bare("/*."),
        brace([bare("md")], [bare("rb")]),
        env=env,
    ) == ["sub/*.md", "sub/*.rb", "zz/*.md", "zz/*.rb"]


def test_a_word_without_braces_needs_every_match(tree: Path) -> None:
    with pytest.raises(ExpansionError, match=r"no match for '\*\.zz'"):
        words(bare("*.zz"))
    with pytest.raises(ExpansionError, match=r"no match for 'zz\*'"):
        words(("value", ["a", "zz"]), bare("*"))  # a list is no brace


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


# --- bash's classes and the glob options, through wcmatch -------------


@pytest.fixture
def bash_tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in ("a", "b", "c", "ab", "A1", "[x", "]a", "a]", ".dot", "x*y"):
        (tmp_path / name).write_text("")
    (tmp_path / "q\\w").write_text("")
    for directory in ("sub/deep", "real", ".hid"):
        (tmp_path / directory).mkdir(parents=True)
    for file in ("sub/s.py", "sub/deep/d.py", "real/r.py"):
        (tmp_path / file).write_text("")
    (tmp_path / "link").symlink_to("real")
    monkeypatch.chdir(tmp_path)
    return tmp_path


BASH = GlobOptions()

LETTERS = sorted(
    ["A1", "a", "a]", "ab", "b", "c", "link", "q\\w", "real", "sub", "x*y"]
)

# (parts, options, matches)
BASH_GLOBS: list[tuple[list[Part], GlobOptions, list[str]]] = [
    ([bare("[^a]")], BASH, ["b", "c"]),
    ([bare("[!a]")], BASH, ["b", "c"]),
    ([bare("[[:alpha:]]")], BASH, ["a", "b", "c"]),
    ([bare("[[:upper:]]*")], BASH, ["A1"]),
    ([bare("[[:alpha:][:digit:]]*")], BASH, LETTERS),
    ([bare("[]a]")], BASH, ["a"]),
    ([bare("a[]]")], BASH, ["a]"]),
    (
        [bare("[!]a]*")],
        BASH,
        ["A1", "[x", "b", "c", "link", "q\\w", "real", "sub", "x*y"],
    ),
    ([bare("[[]x")], BASH, ["[x"]),
    ([bare("x[*]y")], BASH, ["x*y"]),
    ([bare("**/*.py")], BASH, ["real/r.py", "sub/deep/d.py", "sub/s.py"]),
    (
        [bare("***/*.py")],
        BASH,
        ["link/r.py", "real/r.py", "sub/deep/d.py", "sub/s.py"],
    ),
    ([bare("su***")], BASH, ["sub"]),
    ([bare("[[:upper:]]*")], GlobOptions(nocase=True), LETTERS),
    ([bare("A*")], GlobOptions(nocase=True), ["A1", "a", "a]", "ab"]),
    ([("value", "x*y")], BASH, ["x*y"]),
    ([("value", "q\\w")], BASH, ["q\\w"]),
    ([("value", "[x")], BASH, ["[x"]),
    ([("value", "[x"), bare("*")], BASH, ["[x"]),
]


@pytest.mark.parametrize(
    ("parts", "options", "expected"),
    BASH_GLOBS,
    ids=[f"{p!r:.40}-{o.nocase}" for p, o, _ in BASH_GLOBS],
)
def test_bash_glob(
    bash_tree: Path, parts: list[Part], options: GlobOptions, expected: list[str]
) -> None:
    env = Env(globs=options, failglob=False)
    assert words(*parts, env=env) == (expected or [_typed(parts)])


def test_dotglob_matches_hidden_names_but_not_dot_and_dotdot(bash_tree: Path) -> None:
    names = words(bare("*"), env=Env(globs=GlobOptions(dotglob=True)))
    assert ".dot" in names and ".hid" in names
    assert "." not in names and ".." not in names
    assert ".dot" not in words(bare("*"))


def test_a_class_with_a_slash_is_no_class(bash_tree: Path) -> None:
    assert words(bare("[a/b]"), env=NO_FAILGLOB) == ["[a/b]"]
    assert words(bare("[a/b]")) == ["[a/b]"]  # no glob at all: no failglob error


def _typed(parts: list[Part]) -> str:
    return "".join(str(part[1]) for part in parts)


# --- patterns (g-strings) ----------------------------------------------


@pytest.fixture
def gtree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in ("a.py", "b.py", "c.md", ".h.py", "d/e.py"):
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_text("")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def patterns(*parts: Part, env: Env | None = None) -> list[str]:
    return expand_word(parts, env or Env(failglob=False, DIR="d"), pattern=True)


# (parts, matches), run in the `gtree` directory
PATTERNS: list[tuple[list[Part], list[str]]] = [
    ([bare("*.py")], ["a.py", "b.py"]),
    ([bare("a.py")], ["a.py"]),  # no glob character, still matched
    ([bare("zz")], []),
    ([bare("*.zz")], []),
    ([brace([bare("*.")], [bare("x")])], []),
    ([bare("*."), brace([bare("md")], [bare("py")])], ["c.md", "a.py", "b.py"]),
    ([bare("*."), brace([bare("zz")], [bare("yy")])], []),  # no error
    ([brace([bare("a")], [bare("a")]), bare(".py")], ["a.py", "a.py"]),
    ([lit("*.py")], []),  # a quoted `*` is literal
    ([lit("")], []),
    ([("env", "DIR"), bare("/*")], ["d/e.py"]),
    ([("value", ["a", "c"]), bare(".*")], ["a.py", "c.md"]),
    ([bare("**/*.py")], ["a.py", "b.py", "d/e.py"]),
    ([bare("http://x/?")], []),  # a URL is matched too
]


@pytest.mark.parametrize(
    ("parts", "expected"), PATTERNS, ids=[repr(p)[:50] for p, _ in PATTERNS]
)
def test_pattern(gtree: Path, parts: list[Part], expected: list[str]) -> None:
    assert patterns(*parts) == expected


def test_a_pattern_with_no_match_is_empty_with_failglob(gtree: Path) -> None:
    assert patterns(bare("*.zz"), env=Env(failglob=True)) == []
    assert patterns(bare("zz"), env=Env(failglob=True)) == []


def test_a_pattern_with_an_unset_variable_is_an_error(gtree: Path) -> None:
    with pytest.raises(ExpansionError, match="NOPE"):
        patterns(("env", "NOPE"), bare("/*"))


def test_pattern_dotglob(gtree: Path) -> None:
    env = Env(failglob=False, globs=GlobOptions(dotglob=True))
    assert patterns(bare("*.py"), env=env) == [".h.py", "a.py", "b.py"]


def test_pattern_nocaseglob(gtree: Path) -> None:
    env = Env(failglob=False, globs=GlobOptions(nocase=True))
    assert patterns(bare("*.PY"), env=env) == ["a.py", "b.py"]


def test_pattern_tilde(gtree: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    home = tmp_path_factory.mktemp("home")
    (home / "x1").write_text("")
    env = Env(failglob=False, HOME=str(home))
    assert patterns(bare("~/x*"), env=env) == [f"{home}/x1"]


# --- `=NAME` (decision 200) --------------------------------------------------------


@pytest.fixture
def equals_env(tmp_path: Path) -> Env:
    """A `$PATH` of one directory: an executable `prog`, a plain `data`, a dir `dir`."""
    prog = tmp_path / "prog"
    prog.write_text("")
    prog.chmod(0o755)
    (tmp_path / "data").write_text("")
    (tmp_path / "dir").mkdir()
    (tmp_path / "dir").chmod(0o755)
    return Env(PATH=str(tmp_path))


# (parts, words); `{p}` is the temp directory
EQUALS_OK: list[tuple[list[Part], list[str]]] = [
    ([bare("=prog")], ["{p}/prog"]),
    ([bare("=")], ["="]),
    ([bare("==")], ["=="]),
    ([bare("=-x")], ["=-x"]),
    ([bare("=1")], ["=1"]),
    ([bare("=/x")], ["=/x"]),
    ([bare("x=prog")], ["x=prog"]),  # not at the start
    ([lit("=prog")], ["=prog"]),  # quoted
    ([lit("="), bare("prog")], ["=prog"]),
]


@pytest.mark.parametrize(("parts", "expected"), EQUALS_OK)
def test_equals_name(
    parts: list[Part], expected: list[str], equals_env: Env, tmp_path: Path
) -> None:
    assert words(*parts, env=equals_env) == [e.format(p=tmp_path) for e in expected]


# (parts, message)
EQUALS_ERRORS: list[tuple[list[Part], str]] = [
    ([bare("=nosuch")], "no program nosuch on"),
    ([bare("=data")], "no program data on"),  # not executable
    ([bare("=dir")], "no program dir on"),  # a directory
    ([bare("=prog"), lit("x")], "whole word"),
    ([bare("=prog"), ("env", "EMPTY")], "whole word"),
    ([bare("=prog*")], "whole word"),
]


@pytest.mark.parametrize(("parts", "message"), EQUALS_ERRORS)
def test_equals_name_errors(parts: list[Part], message: str, equals_env: Env) -> None:
    with pytest.raises(ExpansionError, match=message):
        words(*parts, env=equals_env)
