"""Tab in the REPL: ptk's completer, pipe input, and keys typed during a slow provider."""

import threading
import time
from collections.abc import Iterator
from typing import Any

import pytest
from prompt_toolkit.completion import CompleteEvent
from prompt_toolkit.document import Document
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from tests.fakes import FakeBackend, FakeSources
from xoxo.completion import routes
from xoxo.completion.contexts import CmdName, Context
from xoxo.completion.engine import Engine
from xoxo.completion.providers import carapace
from xoxo.completion.results import Candidate, ProviderResult
from xoxo.completion.sources import Sources
from xoxo.repl.completer import LazyCompleter, XoxoCompleter
from xoxo.repl.loop import Repl
from xoxo.runtime import Session
from xoxo.syntax.keywords import SOFT_STATEMENT_STARTS, STATEMENT_KEYWORDS

TAB, ENTER, CTRL_D, CTRL_U = "\t", "\r", "\x04", "\x15"
CLEAR = "\x05" + CTRL_U  # ^E ^U: also what autopair put after the cursor


@pytest.fixture(autouse=True)
def without_carapace(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(carapace, "commands", lambda _s: frozenset())


def completer(**commands: str) -> XoxoCompleter:
    return XoxoCompleter(Engine(FakeSources(commands=commands)))


def completions(text: str, shell: XoxoCompleter) -> list[Any]:
    document = Document(text, len(text))
    return list(
        shell.get_completions(document, CompleteEvent(completion_requested=True))
    )


def test_completions_are_relative_to_the_cursor() -> None:
    found = completions("ls | gi", completer(git="executable", gist="alias"))
    assert [(c.text, c.start_position) for c in found] == [("gist ", -2), ("git ", -2)]
    assert found[0].display_meta_text == ""


def test_the_display_and_meta_come_from_the_engine() -> None:
    shell = XoxoCompleter(
        Engine(FakeSources(env={"HOME": "/h"}, env_docs={"HOME": "Home."}))
    )
    (found,) = completions("echo $HO", shell)
    assert (found.text, found.display_text, found.display_meta_text) == (
        "HOME",
        "HOME",
        "Home.",
    )


def test_a_marker_is_given_to_the_shell_and_is_not_a_candidate() -> None:
    told: list[tuple[tuple[str, ...], str]] = []
    shell = XoxoCompleter(
        Engine(FakeSources()), lambda markers, doc: told.append((markers, doc.text))
    )
    assert completions("# a comment", shell) == []  # nothing for ptk to apply
    assert told == [(("a comment",), "# a comment")]
    completions("ls ", shell)
    assert told[-1][0] == ()  # told each time, also when there is nothing to say


# --- the REPL --------------------------------------------------------------------


def run_repl(
    keys: list[tuple[float, str]], shell_completer: Any = None, **commands: str
) -> FakeBackend:
    """Type ``keys`` (each after a delay) into a REPL over a fake backend."""
    backend = FakeBackend()
    session = Session(backend, {})
    session.namespace["__xoxo__"] = session.ops
    shell_completer = shell_completer or completer(**commands)
    with create_pipe_input() as pipe:
        shell = Repl(
            session, input=pipe, output=DummyOutput(), completer=shell_completer
        )

        def type_keys() -> None:
            for delay, text in keys:
                time.sleep(delay)
                pipe.send_text(text)

        typist = threading.Thread(target=type_keys)
        typist.start()
        try:
            shell.run()
        finally:
            typist.join()  # before the pipe closes
    return backend


def test_backspace_in_the_indentation_leaves_the_block() -> None:
    backend = run_repl(
        [
            (0.3, "if True:\r"),
            (0.1, "$ echo a\r"),
            (0.1, "\x7f$ echo b\r"),
            (0.1, "\r"),
            (0.1, "\x04"),
        ],
        echo="/bin/echo",
    )
    assert argvs(backend) == [("echo", "a"), ("echo", "b")]


def test_backspace_folds_a_pair_rather_than_going_back_a_level() -> None:
    # `echo [⏎    |⏎]`, folded to `echo [|]`, then the empty pair deleted
    backend = run_repl(
        [(0.3, "echo ["), (0.1, "\r"), (0.1, "\x7f\x7fx\r"), (0.1, "\x04")],
        echo="/bin/echo",
    )
    assert argvs(backend) == [("echo", "x")]


def argvs(backend: FakeBackend) -> list[tuple[str, ...]]:
    return [commands[0].argv for commands in backend.started]


def test_an_exception_in_a_key_binding_fails_the_test(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def boom(*_: object) -> None:
        raise ValueError("boom")

    monkeypatch.setattr("xoxo.repl.keys.handle_enter", boom)
    with pytest.raises(ValueError, match="boom"):
        run_repl([(0, "a"), (0.05, ENTER)])


def test_tab_completes_a_command_and_enter_runs_it() -> None:
    backend = run_repl(
        [(0, "gzi"), (0.05, TAB), (0.3, ENTER), (0.1, CTRL_D)],
        gzip="executable",
        gzexe="alias",
    )
    assert argvs(backend) == [("gzip",)]


def test_enter_accepts_the_candidate_of_the_menu_without_running() -> None:
    keys = [
        (0, "gz"),
        (0.05, TAB),
        (0.3, TAB),
        (0.2, ENTER),
        (0.2, ENTER),
        (0.1, CTRL_D),
    ]
    backend = run_repl(keys, gzip="executable", gzexe="alias")
    # the first Enter takes the candidate (`gzexe`, first in order), the second runs it
    assert argvs(backend) == [("gzexe",)]


def slow_routes(monkeypatch: pytest.MonkeyPatch, seconds: float) -> None:
    def slow(ctx: Context, sources: Sources) -> ProviderResult:
        time.sleep(seconds)
        return ProviderResult((Candidate("echo", "command"),))

    monkeypatch.setitem(routes.ROUTES, CmdName, (slow,))


def test_keys_typed_while_a_provider_is_slow_are_not_lost(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """F6: the completion runs off the UI thread; the keys after Tab reach the buffer,
    and the answer for the old text is dropped."""
    slow_routes(monkeypatch, 0.6)
    keys = [(0, "ec"), (0.05, TAB), (0.1, "ho hi"), (0.1, ENTER), (0.9, CTRL_D)]
    started = time.perf_counter()
    backend = run_repl(keys)
    assert argvs(backend) == [("echo", "hi")]
    assert time.perf_counter() - started < 5


def test_keys_typed_while_jedi_answers_are_not_lost(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """F6 for jedi: it runs in its own thread; Tab on `"a".s` waits for the slow job
    off the UI thread, and the keys typed meanwhile reach the buffer."""
    from xoxo.completion.providers import jedi as provider

    def slow(source: str, line: int, column: int) -> tuple[tuple[str, str], ...]:
        time.sleep(0.6)
        return (("split", "function"),)

    monkeypatch.setattr(provider, "_run", slow)
    provider.reset()
    shell = XoxoCompleter(Engine(FakeSources()))
    keys = [
        (0, 'echo @("a b".upper().s'),
        (0.05, TAB),
        (0.1, "plit()[0])"),
        (0.1, ENTER),
        (1.0, CTRL_D),
    ]
    started = time.perf_counter()
    backend = run_repl(keys, shell)
    assert time.perf_counter() - started < 5
    assert argvs(backend) == [("echo", "A")]
    provider.reset()


def test_the_prompt_stays_usable_during_a_slow_completion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    slow_routes(monkeypatch, 0.5)
    keys = [
        (0, "ec"),
        (0.05, TAB),
        (0.05, "ho a"),
        (0.05, ENTER),
        (0.05, "true"),
        (0.05, ENTER),
        (0.8, CTRL_D),
    ]
    backend = run_repl(keys)
    assert argvs(backend) == [("echo", "a"), ("true",)]


# --- lazy ------------------------------------------------------------------------


def test_the_lazy_completer_is_made_once_on_first_use() -> None:
    made: list[XoxoCompleter] = []

    def factory() -> XoxoCompleter:
        made.append(completer(git="executable"))
        return made[-1]

    lazy = LazyCompleter(factory)
    assert made == []
    for _ in range(2):
        found = list(lazy.get_completions(Document("gi", 2), CompleteEvent()))
        assert [c.text for c in found] == ["git "]
    assert len(made) == 1


def test_start_builds_the_completer_and_warms_it_up_once() -> None:
    warmed: list[str] = []

    class Warm(XoxoCompleter):
        def warm_up(self) -> None:
            warmed.append("up")

    lazy = LazyCompleter(lambda: Warm(Engine(FakeSources())))
    lazy.start()
    lazy.start()
    for _ in range(100):
        if warmed:
            break
        time.sleep(0.02)
    assert warmed == ["up"]


def test_on_warm_runs_after_the_warm_up() -> None:
    order: list[str] = []

    class Warm(XoxoCompleter):
        def warm_up(self) -> None:
            order.append("up")

    def boom() -> None:
        order.append("warm")
        raise RuntimeError("swallowed")

    lazy = LazyCompleter(lambda: Warm(Engine(FakeSources())), boom)
    lazy._warm_up()  # what the thread runs
    assert order == ["up", "warm"]


# --- Tab on an empty command name ----------------------------------


class Recording(XoxoCompleter):
    """Records how many candidates each completion produced."""

    def __init__(self, **commands: str) -> None:
        super().__init__(Engine(FakeSources(commands=commands)))
        self.sizes: list[int] = []

    def get_completions(
        self, document: Document, complete_event: CompleteEvent
    ) -> Iterator[Any]:
        found = list(super().get_completions(document, complete_event))
        self.sizes.append(len(found))
        yield from found


NAMES = {"alpha": "executable", "beta": "alias", "gamma": "executable"}
KEYWORDS = len(STATEMENT_KEYWORDS) + len(SOFT_STATEMENT_STARTS)
QUESTION = f"Display all {len(NAMES) + KEYWORDS} possibilities? (y or n)\n"
PROBE = 0.4  # time for a completion thread to answer


def tab_then(
    text: str, answer: str, capfd: pytest.CaptureFixture[str]
) -> tuple[Recording, str]:
    shell = Recording(**NAMES)
    keys = [(0, text), (0.05, TAB), (0.2, answer), (PROBE, CLEAR + CTRL_D)]
    run_repl(keys, shell)
    return shell, capfd.readouterr().out


def test_tab_on_an_empty_buffer_asks_first(capfd: pytest.CaptureFixture[str]) -> None:
    shell, out = tab_then("", "n", capfd)
    assert out == QUESTION
    assert shell.sizes == []  # nothing was listed


def test_any_other_key_than_y_closes_the_question_and_is_dropped(
    capfd: pytest.CaptureFixture[str],
) -> None:
    shell = Recording(**NAMES)
    keys = [(0, TAB), (0.2, "x"), (0.1, "true"), (0.1, ENTER), (0.2, CTRL_D)]
    backend = run_repl(keys, shell)
    assert argvs(backend) == [("true",)]  # the `x` did not reach the buffer
    assert shell.sizes == []


@pytest.mark.parametrize("answer", ["y", "Y", " "])
def test_yes_opens_the_menu_of_every_name(
    answer: str, capfd: pytest.CaptureFixture[str]
) -> None:
    shell, out = tab_then("", answer, capfd)
    assert out == QUESTION
    assert shell.sizes == [len(NAMES) + KEYWORDS]


def test_the_question_is_asked_again_by_the_next_tab(
    capfd: pytest.CaptureFixture[str],
) -> None:
    shell = Recording(**NAMES)
    keys = [(0, TAB), (0.2, "n"), (0.1, TAB), (0.2, "n"), (0.1, CTRL_D)]
    run_repl(keys, shell)
    assert capfd.readouterr().out == QUESTION * 2


@pytest.mark.parametrize("text", ["ls | ", "true && ", "a; ", "x = $("])
def test_the_question_follows_every_command_position(
    text: str, capfd: pytest.CaptureFixture[str]
) -> None:
    _, out = tab_then(text, "n", capfd)
    assert out.endswith("possibilities? (y or n)\n") and out.count("Display") == 1


def test_the_question_counts_no_keyword_after_a_pipe(
    capfd: pytest.CaptureFixture[str],
) -> None:
    _, out = tab_then("ls | ", "n", capfd)
    assert out == f"Display all {len(NAMES)} possibilities? (y or n)\n"


@pytest.mark.parametrize("text", ["a", "ls ", "echo $", "'"])
def test_no_question_with_something_typed_or_for_an_argument(
    text: str, capfd: pytest.CaptureFixture[str]
) -> None:
    shell = Recording(**NAMES)
    run_repl([(0, text), (0.05, TAB), (PROBE, CLEAR + CTRL_D)], shell)
    assert capfd.readouterr().out == ""
    assert shell.sizes != []  # the completion ran as before


def test_the_engine_counts_and_withholds_the_names() -> None:
    engine = Engine(FakeSources(commands=NAMES))
    assert engine.empty_name_count("", 0) == len(NAMES) + KEYWORDS
    assert engine.empty_name_count("ls | ", 5) == len(NAMES)
    assert engine.empty_name_count("a", 1) is None
    assert engine.empty_name_count("ls ", 3) is None
    assert engine.complete("", 0, all_names=False).items == ()
    assert len(engine.complete("", 0).items) == len(NAMES) + KEYWORDS
    assert len(engine.complete("a", 1, all_names=False).items) > 0


# --- markers outside the menu (T7.9) ---------------------------------------------------


def test_a_marker_shows_in_the_toolbar_until_the_next_key(tmp_path: Any) -> None:
    """`ls nosuch/⇥` has no candidate: the reason shows below the prompt, and goes
    with the next keystroke."""
    backend = FakeBackend()
    session = Session(backend, {})
    session.namespace["__xoxo__"] = session.ops
    sources = FakeSources(cwd=str(tmp_path))
    seen: list[str | None] = []
    with create_pipe_input() as pipe:
        shell = Repl(
            session,
            input=pipe,
            output=DummyOutput(),
            completer=None,
        )
        shell.completer = XoxoCompleter(Engine(sources), shell._show_markers)
        shell.prompt.completer = shell.completer  # type: ignore[assignment]

        def toolbar() -> str | None:
            bar = shell.prompt.bottom_toolbar
            return None if bar is None else str(bar())  # type: ignore[operator]

        def type_keys() -> None:
            pipe.send_text("ls nosuch/")
            time.sleep(0.1)
            pipe.send_text(TAB)
            time.sleep(0.5)
            seen.append(toolbar())
            pipe.send_text("x")
            time.sleep(0.2)
            seen.append(toolbar())
            pipe.send_text("\x15" + CTRL_D)

        typist = threading.Thread(target=type_keys)
        typist.start()
        shell.run()
        typist.join()
    assert seen[0] is not None and "No such file or directory" in seen[0]
    assert seen[1] is None


def test_exit_message_is_printed_once(capsys: pytest.CaptureFixture[str]) -> None:
    run_repl([(0.3, '@ raise SystemExit("bye")\r')])  # no `exit` on the fake
    assert capsys.readouterr().err.count("bye\n") == 1
