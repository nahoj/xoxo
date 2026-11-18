"""Smart case (A§13.6, decision 86), end to end through the engine."""

import os
from pathlib import Path

import pytest

from tests.completion.contexts import CURSOR
from tests.fakes import FakeSources
from xoxo.completion.engine import Engine
from xoxo.completion.providers import carapace
from xoxo.completion.results import Completion
from xoxo.config import config


@pytest.fixture(autouse=True)
def without_carapace(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(carapace, "commands", lambda _s: frozenset())


@pytest.fixture
def docs(tmp_path: Path) -> Path:
    for name in ("readme.txt", "README.md", "Read Me.txt", "other"):
        (tmp_path / name).write_text("")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "Notes.txt").write_text("")
    (tmp_path / "sub" / "notes.md").write_text("")
    return tmp_path


def complete(marked: str, cwd: Path | str = "/", **kw: object) -> list[Completion]:
    sources = FakeSources(
        commands={"Xvfb": "executable", "xargs": "executable", "ls": "executable"},
        env={"PATH": "/bin", "Path": "x", "HOME": "/h", "pager": "less"},
        namespace={"os": os},
        cwd=str(cwd),
        **kw,  # type: ignore[arg-type]
    )
    text = marked.replace(CURSOR, "")
    return Engine(sources).complete(text, marked.index(CURSOR)).items


def shown(marked: str, cwd: Path | str = "/") -> list[str]:
    return [item.display for item in complete(marked, cwd)]


def test_a_lowercase_prefix_matches_both_cases_and_exact_ones_come_first(
    docs: Path,
) -> None:
    assert shown(f"ls readme{CURSOR}", docs) == ["readme.txt", "README.md"]


def test_an_uppercase_prefix_matches_exactly(docs: Path) -> None:
    assert shown(f"ls READ{CURSOR}", docs) == ["README.md"]
    assert shown(f"ls Read{CURSOR}", docs) == ["Read Me.txt"]


def test_insertion_writes_the_candidates_own_spelling(docs: Path) -> None:
    items = {i.display: i for i in complete(f"ls read{CURSOR}", docs)}
    typed = "ls read"
    assert items["README.md"].text == "README.md "
    assert (items["README.md"].start, items["README.md"].end) == (3, len(typed))
    assert items["Read Me.txt"].text == "'Read Me.txt' "  # quoted for its own spelling


def test_a_directory_prefix_keeps_what_was_typed_and_the_name_is_the_candidates(
    docs: Path,
) -> None:
    items = {i.display: i for i in complete(f"ls sub/not{CURSOR}", docs)}
    assert sorted(items) == ["Notes.txt", "notes.md"]
    assert items["Notes.txt"].text == "sub/Notes.txt "
    assert shown(f"ls sub/not{CURSOR}", docs) == ["notes.md", "Notes.txt"]


def test_a_command_is_found_whatever_its_case() -> None:
    assert shown(f"xv{CURSOR}") == ["Xvfb"]
    assert shown(f"XV{CURSOR}") == []
    assert shown(f"xa{CURSOR}") == ["xargs"]


def test_an_environment_variable_is_found_whatever_its_case() -> None:
    assert shown(f"echo $pa{CURSOR}") == ["pager", "PATH", "Path"]
    assert shown(f"echo $PA{CURSOR}") == ["PATH"]
    assert shown(f"echo $path{CURSOR}") == ["PATH", "Path"]


def test_python_names_and_attributes() -> None:
    assert shown(f"@ os.ENV{CURSOR}") == []  # an uppercase letter: exact only
    assert "environ" in shown(f"@ os.env{CURSOR}")
    assert shown(f"@ os.environ.Get{CURSOR}") == []  # an uppercase letter: exact only
    assert "get" in shown(f"@ os.environ.ge{CURSOR}")
    assert "OSError" in shown(f"@ oserr{CURSOR}")  # a builtin name, wrong case
    assert shown(f"@ OSerr{CURSOR}") == []


def test_jedi_names_follow_the_same_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    # The first jedi call of a process imports jedi: under xdist's load it can pass the
    # 2 s completion timeout (T9.4c). Warm it up and give the calls room.
    monkeypatch.setattr(config, "completion_timeout", 30.0)
    Engine(FakeSources()).warm_up()
    assert shown(f'@ "a".upper().SPL{CURSOR}') == []
    assert shown(f'@ "a".upper().spl{CURSOR}') == ["split", "splitlines"]
    assert shown(f'@ "a".upper().Spl{CURSOR}') == []


def test_the_hidden_rule_looks_at_the_typed_prefix(docs: Path) -> None:
    (docs / ".Profile").write_text("")
    assert shown(f"ls .pro{CURSOR}", docs) == [".Profile"]
    assert ".Profile" not in shown(f"ls {CURSOR}", docs)


def test_an_empty_prefix_lists_everything_in_the_one_order() -> None:
    assert shown(f"echo ${CURSOR}") == ["HOME", "pager", "PATH", "Path"]
