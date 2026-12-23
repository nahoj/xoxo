"""The paths provider over a temp directory."""

import os
from pathlib import Path

import pytest

from tests.fakes import FakeSources
from xoxo.completion.analyze import analyze
from xoxo.completion.contexts import CmdArg, CmdName, EnvAssignVal, PyStrPath, Redir
from xoxo.completion.providers import paths
from xoxo.completion.results import ProviderResult

CURSOR = "¦"


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    (tmp_path / "a.txt").write_text("")
    (tmp_path / "b.py").write_text("")
    (tmp_path / ".hidden").write_text("")
    (tmp_path / "it's").write_text("")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "x.txt").write_text("")
    (tmp_path / "sub" / ".h").write_text("")
    (tmp_path / "my dir").mkdir()
    (tmp_path / "my dir" / "f.txt").write_text("")
    (tmp_path / "~").mkdir()
    (tmp_path / "~" / "inner").write_text("")
    (tmp_path / "link").symlink_to("sub")
    (tmp_path / "broken").symlink_to("nowhere")
    return tmp_path


def provide(
    text: str, root: Path, *, dirs_only: bool = False, env: dict[str, str] | None = None
) -> ProviderResult:
    cursor = text.index(CURSOR)
    buffer = text.replace(CURSOR, "")
    sources = FakeSources(cwd=str(root), env={"HOME": str(root / "sub"), **(env or {})})
    ctx = analyze(buffer, cursor)
    assert isinstance(ctx, CmdArg | Redir | EnvAssignVal | PyStrPath), ctx
    return paths.provide(ctx, sources, dirs_only=dirs_only)


def listed(text: str, root: Path, **kw: object) -> set[tuple[str, str]]:
    result = provide(text, root, **kw)  # type: ignore[arg-type]
    assert result.marker is None, result.marker
    return {(c.name, c.kind) for c in result.candidates}


HERE = {
    ("a.txt", "file"), ("b.py", "file"), ("it's", "file"), ("broken", "file"),
    ("sub", "dir"), ("my dir", "dir"), ("link", "dir"), ("~", "dir"),
}  # fmt: skip
SUB = {("x.txt", "file")}
MY_DIR = {("f.txt", "file")}
TILDE_DIR = {("inner", "file")}  # a directory named `~`

# (text with the cursor, entries): a value, a quote, a Redir, an assignment
ROWS = [
    ("ls ¦", HERE),
    ("ls a¦", {("a.txt", "file")}),
    ("ls s¦", {("sub", "dir")}),
    ("ls .¦", {(".hidden", "file")}),  # hidden only when asked for
    ("ls sub/¦", SUB),
    ("ls sub/.¦", {(".h", "file")}),
    ("ls ./sub/x¦", SUB),
    ("ls link/¦", SUB),  # a symlink to a directory is one
    ("ls 'my d¦", {("my dir", "dir")}),
    ("ls my\\ d¦", {("my dir", "dir")}),
    ("ls my\\ dir/¦", MY_DIR),
    ("ls 'my dir/f¦", MY_DIR),
    ('ls "my dir/¦', MY_DIR),
    ('ls "it\'s"¦', {("it's", "file")}),  # a finished word is a prefix too
    ("ls it\\'¦", {("it's", "file")}),
    ("ls > ¦", HERE),
    ("ls > sub/¦", SUB),
    ("A=¦ ls", HERE),
    ("A=sub/¦", SUB),
    # `~`, `$NAME` and `${NAME}` through the sources: HOME is `sub`
    ("ls ~/¦", SUB),
    ("ls ~/x¦", SUB),
    ("ls $HOME/¦", SUB),
    ("ls ${HOME}/¦", SUB),
    ("ls $HOME/x¦", SUB),
    ('ls "$HOME/¦', SUB),
    ("ls $HOME/../my\\ dir/¦", MY_DIR),
    ("ls \\~/¦", TILDE_DIR),  # an escaped or quoted `~` is a name
    ("ls '~/¦", TILDE_DIR),
    ("ls '~'/¦", TILDE_DIR),
    ('x = open("~/¦', TILDE_DIR),  # Python has no `~`
    ('x = p"~/¦', SUB),  # a p-string has
    ("x = pr'~/x¦", SUB),
    ('x = p"sub/¦', SUB),
    ('ls "~"/¦', TILDE_DIR),
    ('x = p"$HOME/x¦', SUB),  # and `$NAME`, in the directory part
    ('x = p"${HOME}/¦', SUB),
    ('x = pf"$HOME/x¦', SUB),
    # a g-string is a word: its `~`, `$NAME` and quotes are a word's (T26.3)
    ('x = g"¦', HERE),
    ('x = g"su¦', {("sub", "dir")}),
    ('x = g"sub/¦', SUB),
    ('x = gp"~/¦', SUB),
    ('x = g"$HOME/¦', SUB),
    ("x = g\"'my d¦", {("my dir", "dir")}),
    ('x = g"my\\ dir/¦', MY_DIR),
    ('x = g"sub/../sub/¦', SUB),
    ("ls ${D:-sub}/¦", SUB),
    ("ls $D/../sub/¦", SUB),
    # `--opt=value`, `a=b`, and the default of `${NAME:-…}` (T7.9)
    ("ls --prefix=¦", HERE),
    ("ls --prefix=sub/¦", SUB),
    ("ls --prefix=~/¦", SUB),  # a real `~` after the `=`
    ("ls a=s¦", {("sub", "dir")}),
    ("ls --prefix=$HOME/¦", SUB),
    ("ls ${X:-¦", HERE),
    ("ls ${X:-sub/¦", SUB),
    ("ls ${X:-~/¦", SUB),
    # a Python string
    ('x = open("¦', HERE),
    ('x = open("sub/¦', SUB),
    ("x = open('my dir/¦", MY_DIR),
    ("x = open('it\\'¦", {("it's", "file")}),
]


@pytest.mark.parametrize(("text", "expected"), ROWS, ids=[r[0] for r in ROWS])
def test_entries(text: str, expected: set[tuple[str, str]], tree: Path) -> None:
    result = provide(text, tree, env={"D": "sub"})
    assert result.marker is None, result.marker
    assert {(c.name, c.kind) for c in result.candidates} == expected


def test_directories_only(tree: Path) -> None:
    assert listed("cd ¦", tree, dirs_only=True) == {
        ("sub", "dir"),
        ("my dir", "dir"),
        ("link", "dir"),
        ("~", "dir"),
    }
    assert listed("cd sub/¦", tree, dirs_only=True) == set()


def test_a_directory_is_displayed_with_a_slash(tree: Path) -> None:
    result = provide("ls s¦", tree)
    assert [(c.name, c.display) for c in result.candidates] == [("sub", "sub/")]


# (text, marker)
MARKERS = [
    ("ls $(pwd)/¦", "paths: not completed after `$(…)`, `@(…)` or `$?`"),
    ("ls @(d)/¦", "paths: not completed after `$(…)`, `@(…)` or `$?`"),
    ("ls $?/x¦", "paths: not completed after `$(…)`, `@(…)` or `$?`"),
    ('ls "$(pwd)/¦', "paths: not completed after `$(…)`, `@(…)` or `$?`"),
    ("ls $UNSET/¦", "paths: $UNSET is not set"),
    ("ls ${HOME}x¦", "paths: no directory before a substitution"),
    ("ls ~nosuchuserxyz/¦", "paths: no user nosuchuserxyz"),
    ("ls nosuch/¦", "paths: No such file or directory: nosuch/"),
    ("ls a.txt/¦", "paths: Not a directory: a.txt/"),
    ('x = "$HOME/x¦', "paths: No such file or directory: $HOME/"),  # a plain string
    ('x = p"$NOPE/¦', "paths: No such file or directory: $NOPE/"),
    ('x = p"${HOME:-sub}/¦', "paths: No such file or directory: ${HOME:-sub}/"),
]


@pytest.mark.parametrize(("text", "marker"), MARKERS, ids=[m[0] for m in MARKERS])
def test_markers(text: str, marker: str, tree: Path) -> None:
    result = provide(text, tree)
    assert (result.candidates, result.marker) == ((), marker)


def test_a_backslash_before_an_ordinary_character_stays(tree: Path) -> None:
    """The scanner keeps `\\b`, so the directory listed is `\\bsub/`."""
    result = provide("ls \\b$D/¦", tree, env={"D": "sub"})
    assert (result.candidates, result.marker) == (
        (),
        "paths: No such file or directory: \\bsub/",
    )


def test_executables_are_directories_and_runnable_files(tree: Path) -> None:
    (tree / "run.sh").write_text("")
    (tree / "run.sh").chmod(0o755)
    ctx = analyze("./¦".replace(CURSOR, ""), 2)
    assert isinstance(ctx, CmdName)
    result = paths.provide(ctx, FakeSources(cwd=str(tree)), executables=True)
    assert {(c.name, c.kind) for c in result.candidates} == {
        ("sub", "dir"), ("my dir", "dir"), ("link", "dir"), ("~", "dir"),
        ("run.sh", "file"),
    }  # fmt: skip


def test_a_missing_home_is_a_marker(tree: Path) -> None:
    ctx = analyze("ls ~/x", 6)
    assert isinstance(ctx, CmdArg)
    result = paths.provide(ctx, FakeSources(cwd=str(tree)))
    assert result.marker == "paths: $HOME is not set"


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads every directory")
def test_an_unreadable_directory_is_a_marker(tree: Path) -> None:
    locked = tree / "locked"
    locked.mkdir()
    locked.chmod(0)
    try:
        result = provide("ls locked/¦", tree)
    finally:
        locked.chmod(0o700)
    assert (result.candidates, result.marker) == (
        (),
        "paths: Permission denied: locked/",
    )


def test_a_large_directory_is_listed_whole(tmp_path: Path) -> None:
    for number in range(1_000):
        (tmp_path / f"file{number:04}").write_text("")
    assert len(listed("ls file¦", tmp_path)) == 1_000
    assert listed("ls file0999¦", tmp_path) == {("file0999", "file")}
