"""The Enter key's decisions, on a buffer without a terminal (A§12 "Continuation")."""

from collections.abc import Iterator

import pytest
from prompt_toolkit.buffer import Buffer, CompletionState
from prompt_toolkit.completion import Completion

from xoxo.shell.keys import handle_enter, make_bindings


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
]


@pytest.mark.parametrize(("text", "accepted", "after"), AT_THE_END)
def test_enter_at_the_end(text: str, accepted: bool, after: str) -> None:
    buffer = press_enter(text)
    assert (buffer.accepted, buffer.text) == (accepted, after)
    assert buffer.cursor_position == len(buffer.text)


def test_enter_elsewhere_inserts_a_newline() -> None:
    buffer = press_enter("echo a", cursor=4)
    assert (buffer.accepted, buffer.text, buffer.cursor_position) == (
        False,
        "echo\n a",
        5,
    )


def test_enter_with_a_selected_candidate_accepts_the_candidate() -> None:
    buffer = RecordingBuffer()
    buffer.text = "ls foobar"
    buffer.cursor_position = len(buffer.text)
    buffer.complete_state = CompletionState(buffer, [Completion("foobar")])
    buffer.complete_state.go_to_index(0)
    handle_enter(buffer)
    assert (buffer.accepted, buffer.text, buffer.complete_state) == (
        False,
        "ls foobar",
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
