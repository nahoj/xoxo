"""The carapace provider over a fake `carapace` script, and over the real one if present."""

import os
import shutil
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.fakes import FakeSources
from xoxo.completion.analyze import analyze
from xoxo.completion.contexts import CmdArg
from xoxo.completion.providers import carapace
from xoxo.completion.results import ProviderResult
from xoxo.config import config

FAKE = Path(__file__).with_name("fake_carapace.py")
REAL = shutil.which("carapace")
CURSOR = "¦"


@pytest.fixture(autouse=True)
def forget_the_list() -> Iterator[None]:
    carapace._read_list.cache_clear()
    yield
    carapace._read_list.cache_clear()


@pytest.fixture
def fake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A `carapace` on PATH that runs the fake script; returns the pid file of `slow`."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    shim = bin_dir / "carapace"
    shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE}" "$@"\n')
    shim.chmod(0o755)
    pid_file = tmp_path / "pid"
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.setenv("FAKE_CARAPACE_PID", str(pid_file))
    return pid_file


def ask(text: str, cwd: str = "/") -> ProviderResult:
    cursor = text.index(CURSOR)
    ctx = analyze(text.replace(CURSOR, ""), cursor)
    assert isinstance(ctx, CmdArg), ctx
    return carapace.provide(ctx, FakeSources(cwd=cwd))


def test_the_listed_commands_come_from_carapace_list(fake: Path) -> None:
    assert {"fast", "slow", "messages"} <= carapace.commands()


def test_the_list_is_read_once(fake: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []
    run = carapace._run

    def counting(
        argv: list[str], *, cwd: str | None
    ) -> "subprocess.CompletedProcess[str]":
        calls.append(argv)
        return run(argv, cwd=cwd)

    monkeypatch.setattr(carapace, "_run", counting)
    assert carapace.commands() == carapace.commands()
    assert len(calls) == 1


def test_a_failed_list_is_asked_again(
    fake: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "completion_timeout", 0.0001)
    assert carapace.commands() == frozenset()  # too slow to answer
    monkeypatch.setattr(config, "completion_timeout", 5.0)
    assert "fast" in carapace.commands()


def test_a_fast_answer(fake: Path) -> None:
    started = time.perf_counter()
    result = ask("fast al¦")
    assert time.perf_counter() - started < 1
    assert result.marker is None
    assert [(c.name, c.kind, c.meta, c.display) for c in result.candidates] == [
        ("alpha", "value", "first", None),
        ("beta", "value", "", None),
    ]


def test_the_words_are_passed_decoded(fake: Path) -> None:
    result = ask("argv a 'b c' d\\ e fg¦")
    assert [c.name for c in result.candidates] == ["a", "b c", "d e", "fg"]


def test_an_opt_value_comes_back_as_a_whole_word(fake: Path) -> None:
    result = ask("opt --color=a¦")
    assert [c.name for c in result.candidates] == [
        "--color=always",
        "--color=auto",
        "--color=never",
    ]
    assert [c.display for c in result.candidates] == ["always", "auto", "never"]


def test_nospace_is_a_set_of_characters(fake: Path) -> None:
    result = ask("nospace ¦")
    assert [(c.name, c.nospace) for c in result.candidates] == [
        ("dir/", True),
        ("key=", True),
        ("word", False),
    ]


def test_messages_alone_are_a_marker(fake: Path) -> None:
    result = ask("messages ¦")
    assert (result.candidates, result.marker) == (
        (),
        "carapace: no repository here; second line",
    )


def test_nothing_is_nothing(fake: Path) -> None:
    assert ask("empty ¦") == ProviderResult()


@pytest.mark.parametrize("command", ["badjson", "crash"])
def test_a_failure_is_a_marker(fake: Path, command: str) -> None:
    assert ask(f"{command} ¦") == ProviderResult(marker=carapace.FAILED)


def test_a_slow_answer_times_out_and_the_process_is_killed(
    fake: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "completion_timeout", 0.3)
    started = time.perf_counter()
    result = ask("slow ¦")
    assert time.perf_counter() - started < 2
    assert result == ProviderResult(marker=carapace.TIMED_OUT)
    pid = int(fake.read_text())
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)  # killed and reaped: no zombie remains


def test_a_word_with_a_substitution_is_not_passed(fake: Path) -> None:
    assert (
        ask("argv $HOME/x ¦").marker
        == "carapace: not asked about a word with `$` or `@(`"
    )
    assert ask("argv @(x) ¦").marker is not None
    assert ask('argv "$HOME/¦').marker is not None


def test_the_command_runs_in_the_session_directory(fake: Path, tmp_path: Path) -> None:
    probe = tmp_path / "bin" / "carapace"
    probe.write_text(
        '#!/bin/sh\npwd -P > "$FAKE_CARAPACE_PID"\necho \'{"values":[]}\'\n'
    )
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    ask("argv ¦", cwd=str(elsewhere))
    assert fake.read_text().strip() == str(elsewhere.resolve())


def test_without_carapace_there_is_a_marker_and_no_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    assert carapace.commands() == frozenset()
    assert ask("fast ¦") == ProviderResult(marker="carapace: not available")


def test_the_user_can_turn_it_off(fake: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "carapace", False)
    assert carapace.commands() == frozenset()
    assert ask("fast ¦").marker == "carapace: not available"


# --- the real thing -------------------------------------------------------------------

real = pytest.mark.skipif(REAL is None, reason="carapace is not installed")


@real
def test_real_list_has_git() -> None:
    assert {"git", "ls"} <= carapace.commands()


@real
def test_real_branches_and_whole_word_options(tmp_path: Path) -> None:
    env = {**os.environ, "GIT_AUTHOR_NAME": "n", "GIT_AUTHOR_EMAIL": "a@b",
           "GIT_COMMITTER_NAME": "n", "GIT_COMMITTER_EMAIL": "a@b"}  # fmt: skip
    for args in (["init", "-q", "."], ["commit", "-q", "--allow-empty", "-m", "x"],
                 ["branch", "maint"]):  # fmt: skip
        subprocess.run(["git", *args], cwd=tmp_path, env=env, check=True)
    branches = ask("git checkout ma¦", cwd=str(tmp_path))
    assert {c.name for c in branches.candidates} >= {"maint"}
    assert all(c.name.startswith("ma") for c in branches.candidates)
    option = ask("ls --color=a¦")
    assert [c.name for c in option.candidates] == ["--color=always", "--color=auto"]
