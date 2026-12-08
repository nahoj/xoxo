"""The Enter key's decisions, on a buffer without a terminal."""

from collections.abc import Iterator
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest
from prompt_toolkit.buffer import Buffer, CompletionState
from prompt_toolkit.completion import CompleteEvent, Completer, Completion
from prompt_toolkit.document import Document

from xoxo.repl.keys import (
    SHIFT_ENTER,
    _Question,
    handle_closer,
    handle_enter,
    handle_tab,
    make_bindings,
    suggestion_piece,
)

if TYPE_CHECKING:
    from prompt_toolkit.key_binding.key_processor import KeyPressEvent


class RecordingBuffer(Buffer):
    """A buffer that records that it was accepted instead of running a handler."""

    accepted = False

    def validate_and_handle(self) -> None:
        self.accepted = True


def press_enter(text: str, cursor: int | None = None) -> RecordingBuffer:
    buffer = RecordingBuffer()
    buffer.text = text
    buffer.cursor_position = len(text) if cursor is None else cursor
    handle_enter(buffer)
    return buffer


# (text before Enter, accepted, text after)
AT_THE_END = [
    ("ls", True, "ls"),
    ("ls | grep py", True, "ls | grep py"),
    ("", True, ""),
    ("ls |", False, "ls |\n"),
    ("ls \\", False, "ls \\\n"),
    ("echo 'a", False, "echo 'a\n"),
    ("echo $(ls", False, "echo $(ls\n"),
    ("if x:", False, "if x:\n    "),
    ("if x:\n    y()", False, "if x:\n    y()\n    "),
    ("if x:\n    y()\n    ", True, "if x:\n    y()\n    "),
    ("if x: y()", True, "if x: y()"),
    ("make 2>", True, "make 2>"),
    ("echo $", True, "echo $"),  # an invalid input is accepted, to show its error
    ("if x:\n    ", False, "if x:\n    \n    "),
    ("echo @(", False, "echo @(\n    "),
    ("  echo @(", False, "  echo @(\n      "),  # the margin
    ("x = [", False, "x = [\n    "),
    ("@x", True, "@x"),  # a lone name is shown, not a decorator
    ("@x.y", False, "@x.y\n"),
]


@pytest.mark.parametrize(("text", "accepted", "after"), AT_THE_END)
def test_enter_at_the_end(text: str, accepted: bool, after: str) -> None:
    buffer = press_enter(text)
    assert (buffer.accepted, buffer.text) == (accepted, after)
    assert buffer.cursor_position == len(buffer.text)


# (text, cursor, accepted, text after)
ELSEWHERE = [
    ("echo abc", 6, True, "echo abc"),
    ("echo abc", 0, True, "echo abc"),
    ("if x: y()", 3, True, "if x: y()"),
    ("echo $", 2, True, "echo $"),
    ("ls |", 2, False, "ls\n |"),
    ("echo 'a b", 7, False, "echo 'a\n b"),
    ("ls |\ngrep py", 2, False, "ls\n |\ngrep py"),
    ("ls |\ngrep py", 8, True, "ls |\ngrep py"),
    ("if x:\n    y()\n    ", 2, False, "if\n x:\n    y()\n    "),
    ("if x:\n    y()\n    ", 12, True, "if x:\n    y()\n    "),
    ("echo a\necho b", 4, False, "echo\n a\necho b"),
]


@pytest.mark.parametrize(("text", "cursor", "accepted", "after"), ELSEWHERE)
def test_enter_elsewhere(text: str, cursor: int, accepted: bool, after: str) -> None:
    buffer = press_enter(text, cursor)
    assert (buffer.accepted, buffer.text) == (accepted, after)


def test_enter_with_a_selected_candidate_accepts_the_candidate() -> None:
    buffer = RecordingBuffer()
    buffer.text = "ls foobar"
    buffer.cursor_position = len(buffer.text)
    buffer.complete_state = CompletionState(
        buffer, [Completion("foobar"), Completion("foobaz")]
    )
    buffer.complete_state.go_to_index(0)
    handle_enter(buffer)
    assert (buffer.accepted, buffer.text, buffer.complete_state) == (
        False,
        "ls foobar",
        None,
    )


def test_enter_with_a_menu_of_one_candidate_runs_the_line() -> None:
    buffer = RecordingBuffer()
    buffer.text = "cd 'my dir/'"
    buffer.cursor_position = len(buffer.text)
    buffer.complete_state = CompletionState(buffer, [Completion("'my dir/'")])
    buffer.complete_state.go_to_index(0)
    handle_enter(buffer)
    assert (buffer.accepted, buffer.text, buffer.complete_state) == (
        True,
        "cd 'my dir/'",
        None,
    )


def test_enter_with_an_open_menu_and_no_selection_is_a_plain_enter() -> None:
    buffer = RecordingBuffer()
    buffer.text = "ls"
    buffer.cursor_position = 2
    buffer.complete_state = CompletionState(buffer, [Completion("ls")])
    handle_enter(buffer)
    assert buffer.accepted


def bound_keys() -> Iterator[tuple[str, ...]]:
    for binding in make_bindings().bindings:
        yield tuple(getattr(key, "value", key) for key in binding.keys)


# (text, cursor or None for the end, closer, text after)
CLOSERS = [
    ("echo @(\n    ", None, ")", "echo @(\n)"),
    ("  echo @(\n      ", None, ")", "  echo @(\n  )"),
    ("echo @(\n    1 ", None, ")", "echo @(\n    1 )"),  # text before the cursor
    ("echo @(\n    ls", 12, ")", "echo @(\n    )ls"),  # text after it
    ("echo @(\n    ", None, "]", "echo @(\n    ]"),
    ("if x:\n    ", None, ")", "if x:\n    )"),
]


@pytest.mark.parametrize(("text", "cursor", "char", "after"), CLOSERS)
def test_closer(text: str, cursor: int | None, char: str, after: str) -> None:
    buffer = Buffer()
    buffer.text = text
    buffer.cursor_position = len(text) if cursor is None else cursor
    handle_closer(buffer, char)
    assert buffer.text == after
    assert buffer.cursor_position == after.index(char) + 1


def test_closers_are_bound() -> None:
    keys = list(bound_keys())
    for closer in ")]}":
        assert (closer,) in keys


def test_enter_and_alt_enter_are_bound() -> None:
    keys = list(bound_keys())
    assert ("c-m",) in keys
    assert ("escape", "c-m") in keys
    assert ("escape", "c-j") in keys
    assert (SHIFT_ENTER,) in keys


# (suggestion, piece taken)
PIECES = [
    ("echo one two", "echo "),
    (" /etc/hostname", " /"),
    ("etc/hostname", "etc/"),
    ("hostname", "hostname"),
]


@pytest.mark.parametrize(("suggestion", "piece"), PIECES)
def test_suggestion_piece(suggestion: str, piece: str) -> None:
    assert suggestion_piece(suggestion) == piece


def test_alt_right_and_ctrl_right_are_bound() -> None:
    keys = list(bound_keys())
    assert ("escape", "right") in keys
    assert ("c-right",) in keys


class Names(Completer):
    """Candidates starting with the word before the cursor; counts as a name lister
    on an empty buffer, and records that every name was asked for."""

    def __init__(self, *names: str) -> None:
        self.names = names
        self.all_asked = False

    def get_completions(
        self, document: Document, complete_event: CompleteEvent
    ) -> Iterator[Completion]:
        word = document.get_word_before_cursor()
        for name in self.names:
            if name.startswith(word):
                yield Completion(name, -len(word))

    def empty_name_count(self, text: str, cursor: int) -> int | None:
        return len(self.names) if not text else None

    def list_all_names_once(self) -> None:
        self.all_asked = True


def readline_tab(text: str, completer: Names) -> Buffer:
    buffer = Buffer(completer=completer)
    buffer.text = text
    buffer.cursor_position = len(text)
    event = SimpleNamespace(current_buffer=buffer, app=None)
    question = _Question()
    handle_tab(cast("KeyPressEvent", event), question, completer, readline_like=True)
    assert not question.pending  # never xoxo's question in readline mode
    return buffer


def test_readline_tab_inserts_the_common_part_without_a_menu() -> None:
    buffer = readline_tab("x a", Names("abc1", "abc2"))
    assert buffer.text == "x abc"
    assert buffer.complete_state is None


def test_readline_tab_inserts_a_single_candidate() -> None:
    buffer = readline_tab("x a", Names("abc"))
    assert buffer.text == "x abc"


def test_readline_tab_on_an_empty_name_lists_every_name() -> None:
    names = Names("abc")
    buffer = readline_tab("", names)
    assert names.all_asked
    assert buffer.text == "abc"
