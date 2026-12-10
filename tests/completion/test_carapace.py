"""The carapace provider over a fake `carapace` script, and over the real one if present."""

import os
import subprocess
import sys
import time
from collections.abc import Iterator, Mapping
from pathlib import Path

import pytest

from tests.fakes import FakeSources
from tests.real_tools import real_binary
from xoxo.completion.analyze import analyze
from xoxo.completion.contexts import CmdArg
from xoxo.completion.providers import carapace
from xoxo.completion.results import ProviderResult
from xoxo.config import config

FAKE = Path(__file__).with_name("fake_carapace.py")
REAL = real_binary("carapace")
CURSOR = "¦"


# What the session's environment is, as ``fake`` and the tests set it.
ENV: dict[str, str] = {}


def sources(cwd: str = "/") -> FakeSources:
    return FakeSources(cwd=cwd, env=ENV)


@pytest.fixture(autouse=True)
def forget_the_list(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Each test reads the list afresh, in the environment it sets up."""
    monkeypatch.setattr(carapace, "_LISTS", {})
    monkeypatch.setattr(sys.modules[__name__], "ENV", {})
    yield


@pytest.fixture
def fake(tmp_path: Path) -> Path:
    """A `carapace` on the session's PATH that runs the fake script; returns the pid
    file of `slow`. Nothing is set in the real environment: carapace must get its PATH
    and variables from the sources."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    shim = bin_dir / "carapace"
    shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE}" "$@"\n')
    shim.chmod(0o755)
    pid_file = tmp_path / "pid"
    ENV.update({"PATH": str(bin_dir), "FAKE_CARAPACE_PID": str(pid_file)})
    return pid_file


def ask(text: str, cwd: str = "/") -> ProviderResult:
    cursor = text.index(CURSOR)
    ctx = analyze(text.replace(CURSOR, ""), cursor)
    assert isinstance(ctx, CmdArg), ctx
    return carapace.provide(ctx, sources(cwd))


def test_the_listed_commands_come_from_carapace_list(fake: Path) -> None:
    assert {"fast", "slow", "messages"} <= carapace.commands(sources())


def test_the_list_is_read_once(fake: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []
    run = carapace._run

    def counting(
        argv: list[str], *, cwd: str | None, env: Mapping[str, str]
    ) -> "subprocess.CompletedProcess[str]":
        calls.append(argv)
        return run(argv, cwd=cwd, env=env)

    monkeypatch.setattr(carapace, "_run", counting)
    assert carapace.commands(sources()) == carapace.commands(sources())
    assert len(calls) == 1


def test_a_failed_list_is_asked_again(
    fake: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "completion_timeout", 0.0001)
    assert carapace.commands(sources()) == frozenset()  # too slow to answer
    monkeypatch.setattr(config, "completion_timeout", 5.0)
    assert "fast" in carapace.commands(sources())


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
    result = ask("argv a 'b c' d\\ e *(.N) fg¦")
    assert [c.name for c in result.candidates] == ["a", "b c", "d e", "*(.N)", "fg"]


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


def test_a_file_list_is_sorted_by_the_key_of_the_ranking(fake: Path) -> None:
    """T7.9: carapace lists a directory by codepoint; within one file tag the order is
    (hidden, casefold, name) as for our own paths."""
    names = [c.name for c in ask("files ¦").candidates]
    assert names == ["a", "B", "c", ".h", "_x"]


def test_other_tags_keep_carapaces_order(fake: Path) -> None:
    names = [c.name for c in ask("mixed ¦").candidates]
    assert names == ["z", "A", "b", "a"]  # only the run of `files` is sorted


def test_smart_case_keeps_files_that_differ_in_case_after_the_exact_ones(
    fake: Path,
) -> None:
    from xoxo.completion.rank import rank

    result = ask("cased rea¦")
    assert [c.name for c in rank(result.candidates, "rea", ordered=True)] == [
        "readme.txt",
        "README.md",
    ]


def test_smart_case_through_the_engine(fake: Path) -> None:
    from xoxo.completion.engine import Engine

    text = "cased rea"
    items = Engine(sources()).complete(text, len(text)).items
    assert [i.text for i in items] == ["readme.txt ", "README.md "]


def test_smart_case_drops_a_flag_that_differs_in_case(fake: Path) -> None:
    assert [c.name for c in ask("cased -a¦").candidates] == ["-a"]


def test_a_prefix_with_an_uppercase_letter_is_matched_exactly(fake: Path) -> None:
    assert [c.name for c in ask("cased REA¦").candidates] == ["README.md"]
    assert [c.name for c in ask("cased Rea¦").candidates] == ["Readme"]


def test_the_match_variable_goes_to_carapace_only(
    fake: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[Mapping[str, str]] = []
    run = carapace._run

    def spying(
        argv: list[str], *, cwd: str | None, env: Mapping[str, str]
    ) -> "subprocess.CompletedProcess[str]":
        seen.append(env)
        return run(argv, cwd=cwd, env=env)

    monkeypatch.setattr(carapace, "_run", spying)
    ask("cased rea¦")
    ask("cased REA¦")
    assert [e.get("CARAPACE_MATCH") for e in seen] == ["1", None]
    assert "CARAPACE_MATCH" not in ENV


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


def test_a_variable_of_the_session_reaches_carapace(fake: Path) -> None:
    ENV["FAKE_CARAPACE_VAR"] = "from the session"
    assert [c.name for c in ask("env ¦").candidates] == ["from the session"]


def test_carapace_is_found_on_the_session_path_not_the_process_path(
    fake: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", "/nonexistent")
    assert "fast" in carapace.commands(sources())
    ENV["PATH"] = "/nonexistent"
    assert carapace.commands(sources()) == frozenset()


def test_carapace_reads_no_terminal(fake: Path) -> None:
    assert [c.name for c in ask("stdin ¦").candidates] == ["eof"]


def test_without_carapace_there_is_a_marker_and_no_error(tmp_path: Path) -> None:
    ENV["PATH"] = str(tmp_path)
    assert carapace.commands(sources()) == frozenset()
    assert ask("fast ¦") == ProviderResult(marker="carapace: not available")


def test_the_user_can_turn_it_off(fake: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "carapace", False)
    assert carapace.commands(sources()) == frozenset()
    assert ask("fast ¦").marker == "carapace: not available"


# --- the real thing -------------------------------------------------------------------

real = pytest.mark.skipif(REAL is None, reason="carapace is not installed")


@pytest.fixture
def patient(monkeypatch: pytest.MonkeyPatch) -> None:
    """The real carapace under `-n auto`'s load, in a fresh temp HOME, can take more
    than the 2 s that a keystroke allows (the M9 review saw `--list` time out in a
    third of the parallel runs); these rows test its answers, not its speed (F3)."""
    monkeypatch.setattr(config, "completion_timeout", 30.0)


@real
@pytest.mark.usefixtures("patient")
def test_real_list_has_git() -> None:
    ENV.update(os.environ)
    ENV["PATH"] = _with_real_on_path()
    assert {"git", "ls"} <= carapace.commands(sources())


@real
@pytest.mark.usefixtures("patient")
def test_real_branches_and_whole_word_options(tmp_path: Path) -> None:
    ENV.update(os.environ)
    ENV["PATH"] = _with_real_on_path()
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


@real
def test_real_smart_case_finds_a_file_by_its_lowercase_prefix(tmp_path: Path) -> None:
    ENV.update(os.environ)
    ENV["PATH"] = _with_real_on_path()
    (tmp_path / "README.md").write_text("")
    result = ask("cat rea¦", cwd=str(tmp_path))
    assert [c.name for c in result.candidates] == ["README.md"]


def _with_real_on_path() -> str:
    """`PATH` with the directory of the resolved binary first (it may be a mise shim's target)."""
    assert REAL is not None
    return os.pathsep.join([str(Path(REAL).parent), os.environ.get("PATH", "")])
