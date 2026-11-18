"""The Enter key's decisions, on a buffer without a terminal (A§12 "Continuation")."""

from collections.abc import Iterator

import pytest
from prompt_toolkit.buffer import Buffer, CompletionState
from prompt_toolkit.completion import Completion

from xoxo.shell.keys import handle_enter, make_bindings, suggestion_piece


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


def test_enter_and_alt_enter_are_bound() -> None:
    keys = list(bound_keys())
    assert ("c-m",) in keys
    assert ("escape", "c-m") in keys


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
