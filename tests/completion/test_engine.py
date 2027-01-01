"""The engine: analysis, routing, ranking and insertion together."""

import random
import threading
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tests.completion.contexts import CURSOR, P_TABLE, U_TABLE
from tests.fakes import FakeBackend, FakeSources
from xoxo import completion
from xoxo.completion import routes
from xoxo.completion.analyze import Analyzer
from xoxo.completion.contexts import CmdName, Context
from xoxo.completion.engine import Engine
from xoxo.completion.providers import carapace, python
from xoxo.completion.results import Candidate, Completion, ProviderResult
from xoxo.completion.sources import Sources
from xoxo.runtime.session import Session
from xoxo.syntax import scan_u


@pytest.fixture(autouse=True)
def without_carapace(monkeypatch: pytest.MonkeyPatch) -> None:
    """Whatever is installed here, `ls` is answered by the paths."""
    monkeypatch.setattr(carapace, "commands", lambda _s: frozenset())


def sources(**kw: object) -> FakeSources:
    return FakeSources(
        commands={
            "git": "executable",
            "gist": "executable",
            "gs": "alias",
            "ls": "executable",
        },
        env={"HOME": "/h", "HOSTNAME": "x"},
        env_docs={"HOME": "The home directory."},
        namespace={"alpha": 1},
        **kw,  # type: ignore[arg-type]
    )


def complete(text: str, **kw: object) -> list[tuple[str, int, int]]:
    """(text, start, end) of the completions at the ¦ of ``text`` (default: the end)."""
    cursor = text.index(CURSOR) if CURSOR in text else len(text)
    result = Engine(sources(**kw)).complete(text.replace(CURSOR, ""), cursor)
    return [(c.text, c.start, c.end) for c in result.items]


ROWS = [
    ("gi", [("gist ", 0, 2), ("git ", 0, 2)]),
    ("g", [("gist ", 0, 1), ("git ", 0, 1), ("global ", 0, 1), ("gs ", 0, 1)]),
    ("echo $HO", [("HOME", 6, 8), ("HOSTNAME", 6, 8)]),
    ("echo ${HO", [("HOME}", 7, 9), ("HOSTNAME}", 7, 9)]),
    ("x = alp", [("alpha", 4, 7)]),
    ("ls ~roo", [("root/", 4, 7)]),
    ("gi¦t status", [("gist ", 0, 2), ("git ", 0, 2)]),  # the text after the cursor
    ("# a comment", []),
    # capture flags: the letters that change something, inserted at the cursor (language reference, Capture flags)
    ("x = $(ls |-", [("e", 11, 11), ("O", 11, 11)]),
    ("x = $(ls |-e", [("O", 12, 12)]),
    ("![make |-", [("o", 9, 9), ("e", 9, 9)]),
    ("!(make |-", [("o", 9, 9), ("e", 9, 9)]),
    ("![make |-o", [("e", 10, 10)]),
    ("![make |-oe", []),
    ("$(ls |-O", [("e", 8, 8)]),
    ("x = $(ls |-e ", []),
    # a statement of a body: Python keywords too, as at the start of a line
    ("x = $(g", [("gist ", 6, 7), ("git ", 6, 7), ("global ", 6, 7), ("gs ", 6, 7)]),
]


@pytest.mark.parametrize(("text", "expected"), ROWS)
def test_complete(text: str, expected: list[tuple[str, int, int]]) -> None:
    assert complete(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [("x = ma", "map"), ("x = filt", "filter"), ("xs |> map(str.stri", "strip")],
)
def test_complete_around_the_sessions_map_and_filter(text: str, expected: str) -> None:
    """xoxo's own (``runtime.curried``) are in the builtins of its namespace."""
    namespace = Session(FakeBackend(), {}).namespace
    result = Engine(FakeSources(namespace=namespace)).complete(text, len(text))
    assert [c.text for c in result.items].count(expected) == 1


PROGRAMS = [
    ("ls -l =gi", [("gist ", 7, 9), ("git ", 7, 9)]),
    ("cat < =gis", [("gist ", 7, 10)]),
    ("ls =gs", []),  # an alias only
    ("ls =l", [("ls ", 4, 5)]),  # an alias with a program of its name
    ("ls =2", []),
    ("ls =", []),
]


@pytest.mark.parametrize(("text", "expected"), PROGRAMS)
def test_complete_a_program_after_equals(
    text: str, expected: list[tuple[str, int, int]]
) -> None:
    assert complete(text) == expected


def test_a_program_name_that_equals_cannot_name_is_not_offered() -> None:
    names = {"a2": "executable", "a[": "executable", "a b": "executable"}
    result = Engine(FakeSources(commands=names)).complete("ls =a", 5)
    assert [c.text for c in result.items] == ["a2 "]


def test_an_aliased_program_is_offered_after_equals() -> None:
    found = FakeSources(
        commands={"ls": "alias", "la": "alias"}, aliased_programs=["ls"]
    )
    assert [c.text for c in Engine(found).complete("cat =l", 6).items] == ["ls "]


def test_the_flag_letters_have_a_description() -> None:
    result = Engine(sources()).complete("$(ls |-", 8)
    assert [(c.display, c.meta) for c in result.items] == [
        ("e", "capture stderr (adds it)"),
        ("O", "do not capture stdout (removes it)"),
    ]


QUALIFIERS = [
    ("ls *(", ". / @ * F ^ - D N n"),
    ("ls *(.", "/ @ * F ^ - D N n"),
    ("ls *(^", ". / @ * F -"),
    ("ls *(-", ". / @ * F ^"),
    ("ls *(.^", "/ @ * F -"),
    ("ls *(^.", "/ @ * F ^ - D N n"),
    ("ls *(./@*F^-DNn", "^ -"),
]


@pytest.mark.parametrize(("text", "letters"), QUALIFIERS)
def test_complete_a_glob_qualifier(text: str, letters: str) -> None:
    at = len(text)
    assert complete(text) == [(letter, at, at) for letter in letters.split()]


def test_the_qualifiers_have_a_description() -> None:
    result = Engine(sources()).complete("ls *(", 5)
    assert [(c.display, c.meta) for c in result.items] == [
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
    ]


def test_the_offered_qualifiers_are_those_of_the_scanner() -> None:
    offered = {text for text, _, _ in complete("ls *(")}
    assert offered == scan_u._QUAL_LETTERS


def test_display_and_meta() -> None:
    result = Engine(sources()).complete("echo $HO", 8)
    assert [(c.display, c.meta) for c in result.items] == [
        ("HOME", "The home directory."),
        ("HOSTNAME", ""),
    ]


def test_paths_in_a_directory(tmp_path: Path) -> None:
    (tmp_path / "my dir").mkdir()
    (tmp_path / "my file").write_text("")
    (tmp_path / ".hidden").write_text("")
    (tmp_path / "src").mkdir()
    assert complete("ls ", cwd=str(tmp_path)) == [
        ("'my dir/'", 3, 3),
        ("'my file' ", 3, 3),
        ("src/", 3, 3),
    ]
    assert complete("ls ./sr", cwd=str(tmp_path)) == [("./src/", 3, 7)]
    assert complete("ls 'my f", cwd=str(tmp_path)) == [("'my file' ", 3, 8)]
    assert complete("cd ", cwd=str(tmp_path)) == [("'my dir/'", 3, 3), ("src/", 3, 3)]
    assert complete("ls .", cwd=str(tmp_path)) == [(".hidden ", 3, 4)]
    # a directory closed by the insertion goes on with the next Tab
    (tmp_path / "my dir" / "sub").mkdir()
    assert complete("cd 'my dir/'", cwd=str(tmp_path)) == [("'my dir/sub/'", 3, 12)]


def test_nothing_gives_its_reason_as_a_marker() -> None:
    result = Engine(sources()).complete("# a comment", 11)
    assert (result.items, result.markers) == ((), ("a comment",))


def test_a_marker_from_a_provider(tmp_path: Path) -> None:
    result = Engine(sources(cwd=str(tmp_path))).complete("ls nosuch/", 10)
    assert result.items == ()
    assert result.markers == ("paths: No such file or directory: nosuch/",)


@pytest.fixture
def brace_dir(tmp_path: Path) -> str:
    """`src/common/`, `src/compiler/`, `src/main.py` and `a,b.txt`."""
    (tmp_path / "src" / "common").mkdir(parents=True)
    (tmp_path / "src" / "compiler").mkdir()
    (tmp_path / "src" / "main.py").write_text("")
    (tmp_path / "a,b.txt").write_text("")
    return str(tmp_path)


BRACE_ROWS = [
    ("ls src/{co", [("common/", 8, 10), ("compiler/", 8, 10)]),
    ("ls src/{common,ma", [("main.py", 15, 17)]),  # no space: the brace is open
    ("ls {src/co", [("src/common/", 4, 10), ("src/compiler/", 4, 10)]),
    ("cd src/{", [("common/", 8, 8), ("compiler/", 8, 8)]),  # directories only
    ("ls src/{", [("common/", 8, 8), ("compiler/", 8, 8), ("main.py", 8, 8)]),
    ("ls {a,a", [("'a,b.txt'", 6, 7)]),  # a `,` is quoted: it would split the word
    ("ls src/{common,main.py,co", [("common/", 23, 25), ("compiler/", 23, 25)]),
    ("ls {a,b}/x", []),
    ("ls x{1..3}y{a,", []),
]


@pytest.mark.parametrize(("text", "expected"), BRACE_ROWS)
def test_brace_alternatives(
    text: str, expected: list[tuple[str, int, int]], brace_dir: str
) -> None:
    assert complete(text, cwd=brace_dir) == expected


def test_a_closed_brace_group_has_a_marker(brace_dir: str) -> None:
    result = Engine(sources(cwd=brace_dir)).complete("ls {a,b}/x", 10)
    assert (result.items, result.markers) == (
        (),
        ("paths: not completed after a closed `{…}`",),
    )


def test_a_brace_alternative_is_never_given_to_carapace(
    brace_dir: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(carapace, "commands", lambda _s: frozenset({"git"}))
    assert complete("git add src/{co", cwd=brace_dir) == [
        ("common/", 13, 15),
        ("compiler/", 13, 15),
    ]


def test_a_failing_provider_is_a_marker(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(ctx: Context, sources: Sources) -> ProviderResult:
        raise RuntimeError("boom")

    monkeypatch.setitem(routes.ROUTES, CmdName, broken)
    result = Engine(sources()).complete("gi", 2)
    assert (result.items, result.markers) == (
        (),
        ("completion failed: RuntimeError: boom",),
    )


def fake_provider(
    *names: str, ordered: bool = False, prefix: str | None = None
) -> routes.Provider:
    def provide(ctx: Context, sources: Sources) -> ProviderResult:
        found = tuple(Candidate(n, "value") for n in names)
        return ProviderResult(found, ordered=ordered, prefix=prefix)

    return provide


def test_an_ordered_provider_keeps_its_order(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(
        routes.ROUTES, CmdName, fake_provider("zz", "aa", "mm", ordered=True)
    )
    assert [t for t, *_ in complete("")] == ["zz ", "aa ", "mm "]
    monkeypatch.setitem(routes.ROUTES, CmdName, fake_provider("zz", "aa", "mm"))
    assert [t for t, *_ in complete("")] == ["aa ", "mm ", "zz "]


def test_the_provider_may_say_which_part_of_the_word_it_continues(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(
        routes.ROUTES, CmdName, fake_provider("abc", "abd", prefix="ab")
    )
    assert [t for t, *_ in complete("xyz")] == ["abc ", "abd "]


# --- properties --------------------------------------------------------------------


def perturbed(seed: int) -> FakeSources:
    rng = random.Random(seed)
    names = ["git", "ls", "zz", "foo", "_x"]
    return FakeSources(
        commands={
            n: rng.choice(["alias", "executable"]) for n in names if rng.random() < 0.5
        },
        env={n: "v" for n in ["HOME", "X", "PATH", "ZZ"] if rng.random() < 0.5},
        namespace={n: rng.random() for n in ["os", "x", "y"] if rng.random() < 0.5},
        cwd=rng.choice(["/", "/tmp", "/nonexistent"]),
    )


TEXTS = [
    (marked.replace(CURSOR, ""), marked.index(CURSOR))
    for _, marked, _ in [*U_TABLE, *P_TABLE]
]


@given(st.sampled_from(TEXTS), st.integers(0, 10**6), st.integers(0, 10**6))
def test_the_context_never_depends_on_the_runtime(
    case: tuple[str, int], first: int, second: int
) -> None:
    """Candidates change with the sources; what is being completed does not (P1)."""
    text, cursor = case
    one = Engine(perturbed(first)).context(text, cursor)
    two = Engine(perturbed(second)).context(text, cursor)
    assert one == two


def test_candidates_depend_on_the_sources() -> None:
    a = Engine(FakeSources(commands={"git": "executable"})).complete("g", 1)
    b = Engine(FakeSources(commands={"gzip": "executable"})).complete("g", 1)
    assert [i.text for i in a.items] != [i.text for i in b.items]


@given(st.lists(st.text("abAB_.", min_size=1, max_size=3), max_size=8), st.randoms())
def test_the_order_does_not_depend_on_the_order_of_a_providers_output(
    names: list[str], rng: random.Random
) -> None:
    shuffled = list(names)
    rng.shuffle(shuffled)
    with pytest.MonkeyPatch.context() as patch:
        patch.setitem(routes.ROUTES, CmdName, fake_provider(*names))
        one = Engine(sources()).complete("", 0)
        patch.setitem(routes.ROUTES, CmdName, fake_provider(*shuffled))
        two = Engine(sources()).complete("", 0)
    assert one == two


def test_the_sync_facade(tmp_path: Path) -> None:
    result = completion.complete("gi", 2, sources())
    assert [c.text for c in result.items] == ["gist ", "git "]
    assert isinstance(result.items[0], Completion)


def test_warm_up_builds_the_slow_indexes_in_the_calling_thread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called: list[tuple[str, str]] = []

    def record(name: str) -> None:
        called.append((name, threading.current_thread().name))

    monkeypatch.setattr(
        carapace, "commands", lambda _s: record("carapace") or frozenset()
    )
    monkeypatch.setattr(python, "warm_up", lambda: record("modules"))

    class Counting(FakeSources):
        def commands(self) -> dict[str, str]:  # type: ignore[override]
            record("commands")
            return {}

    assert Engine(Counting()).warm_up() is None
    here = threading.current_thread().name
    assert called == [("commands", here), ("carapace", here), ("modules", here)]


def test_a_failing_warm_up_step_is_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    """No exception reaches the caller (a thread would print it over the prompt), and
    the steps after it still run."""
    called: list[str] = []

    class Failing(FakeSources):
        def commands(self) -> dict[str, str]:  # type: ignore[override]
            raise OSError("no PATH")

    monkeypatch.setattr(python, "warm_up", lambda: called.append("modules"))
    Engine(Failing()).warm_up()
    assert called == ["modules"]
    assert Engine(FakeSources(commands={"git": "executable"})).complete("gi", 2).items


def test_an_analysis_failure_is_a_marker(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(self: object, text: str, cursor: int) -> Context:
        raise ValueError("bad scan")

    monkeypatch.setattr(Analyzer, "analyze", broken)
    result = Engine(sources()).complete("gi", 2)
    assert (result.items, result.markers) == (
        (),
        ("completion failed: ValueError: bad scan",),
    )


# (text, expected): the routes: one route, read from the word
EXECUTABLE_ROWS = [
    ("./r", [("./run.sh ", 0, 3), ("./runner/", 0, 3)]),
    ("sub/", [("sub/tool ", 0, 4)]),
    ("'./a b", [("'./a b' ", 0, 6)]),
]


@pytest.mark.parametrize(("text", "expected"), EXECUTABLE_ROWS)
def test_a_command_name_with_a_slash_is_a_path(
    text: str, expected: list[tuple[str, int, int]], tmp_path: Path
) -> None:
    for name, mode in (("run.sh", 0o755), ("run.txt", 0o644), ("a b", 0o755)):
        (tmp_path / name).write_text("")
        (tmp_path / name).chmod(mode)
    (tmp_path / "runner").mkdir()
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "tool").write_text("")
    (tmp_path / "sub" / "tool").chmod(0o755)
    (tmp_path / "sub" / "notes").write_text("")
    assert complete(text, cwd=str(tmp_path)) == expected


# --- inside `alias NAME='TEXT` ------------------------------------------


@pytest.fixture
def fake_ls_options(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(carapace, "commands", lambda _s: frozenset({"ls"}))
    monkeypatch.setattr(
        routes,
        "CARAPACE",
        lambda ctx, _s: ProviderResult(
            (Candidate("--color", "flag", nospace=True), Candidate("-l", "flag"))
        ),
    )


ALIAS_ROWS = [
    ("alias ll='ls -", [("--color", 13, 14), ("-l", 13, 14)]),
    ('alias ll="ls -', [("--color", 13, 14), ("-l", 13, 14)]),
    ("alias ll='ls --col", [("--color", 13, 18)]),
    ("alias ll='gi", [("gist", 10, 12), ("git", 10, 12)]),
    ("alias x='cd .. && gi", [("gist", 18, 20), ("git", 18, 20)]),
    ('alias ll="ls $HOME/', []),  # as today: not read as a command line
]


@pytest.mark.usefixtures("fake_ls_options")
@pytest.mark.parametrize(("text", "expected"), ALIAS_ROWS)
def test_inside_an_alias_text(text: str, expected: list[tuple[str, int, int]]) -> None:
    assert complete(text) == expected


def test_a_file_name_is_escaped_for_the_alias_quote(tmp_path: Path) -> None:
    (tmp_path / "it's").write_text("")
    assert complete("alias x='cat it", cwd=str(tmp_path)) == [("it\\'\\''s", 13, 15)]
    assert complete('alias x="cat it', cwd=str(tmp_path)) == [("it\\\\'s", 13, 15)]


Found = tuple[list[tuple[str, int, int]], tuple[str, ...]]


def _ancestors(text: str, cwd: Path | str, pwd: Path | str | None = None) -> Found:
    """(items, markers) of ``text`` with the working directory ``cwd`` and ``$PWD``."""
    env = {"PWD": str(pwd)} if pwd else {}
    result = Engine(FakeSources(cwd=str(cwd), env=env)).complete(text, len(text))
    return [(c.text, c.start, c.end) for c in result.items], tuple(result.markers)


def test_ancestor_paths(tmp_path: Path) -> None:
    """One level per Tab, `cd` only."""
    cwd = tmp_path / "a" / "b" / "c"
    cwd.mkdir(parents=True)
    (cwd / "sub").mkdir()
    no = (f"ancestors: no ancestor of {cwd} matches",)
    rows: list[tuple[str, Found]] = [
        ("cd \\", ([("\\\\b\\\\", 3, 4)], ())),
        ("cd \\b", ([("\\\\b\\\\a\\\\", 3, 5)], ())),
        ("cd \\\\b\\\\", ([("\\\\b\\\\a\\\\", 3, 8)], ())),
        ("cd \\\\b\\\\a\\\\", ([(f"\\\\b\\\\a\\\\{tmp_path.name}\\\\", 3, 11)], ())),
        ("cd \\B", ([], no)),  # an uppercase prefix matches exactly
        ("cd \\x", ([], no)),
        ("cd 'x", ([], ())),  # directories, as before
        ("pushd \\", ([], ())),
    ]
    for text, expected in rows:
        assert _ancestors(text, cwd) == expected, text
    assert _ancestors("cd s", cwd) == ([("sub/", 3, 4)], ())


def test_ancestor_paths_follow_the_logical_pwd(tmp_path: Path) -> None:
    (tmp_path / "r" / "s").mkdir(parents=True)
    (tmp_path / "l").symlink_to("r")
    items, _ = _ancestors("cd \\", tmp_path / "r" / "s", tmp_path / "l" / "s")
    assert items == [("\\\\l\\\\", 3, 4)]


def test_the_root_is_the_last_ancestor() -> None:
    """The root is `/`, with no backslash after it."""
    assert _ancestors("cd \\x", "/x/y") == ([("\\\\x\\\\/", 3, 5)], ())
    assert _ancestors("cd \\\\x\\\\/", "/x/y") == (
        [("\\\\x\\\\/", 3, 9)],
        ("ancestors: nothing above /",),
    )


def test_other_commands_get_paths_not_ancestors(tmp_path: Path) -> None:
    (tmp_path / "\\dir").mkdir()
    assert _ancestors("ls \\d", tmp_path) == ([("\\\\dir/", 3, 5)], ())
