"""Key bindings of the prompt: Enter and multiline input (ARCHITECTURE.md §12)."""

import re
from collections.abc import Callable
from typing import Protocol, runtime_checkable

from prompt_toolkit.application import get_app, run_in_terminal
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.filters import Condition, is_searching
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.key_binding.bindings.completion import (
    display_completions_like_readline,
    generate_completions,
)
from prompt_toolkit.key_binding.bindings.named_commands import get_by_name
from prompt_toolkit.key_binding.key_processor import KeyPressEvent
from prompt_toolkit.search import accept_search

from xoxo.syntax import InputStatus, continuation_indent, split_margin, status

forward_word = get_by_name("forward-word")


def handle_enter(buffer: Buffer) -> None:
    """Enter: accept a candidate of an open menu of several (a menu of one is closed);
    run the whole input when only blanks follow the cursor's line and it is whole
    (wherever the cursor is on that line);
    otherwise continue it: at the end of the text on a new indented line, elsewhere
    with a newline at the cursor."""
    state = buffer.complete_state
    if state is not None and state.current_completion:
        buffer.complete_state = None  # the candidate is already in the text
        if len(state.completions) > 1:
            return
        # a menu of one is only the echo of what Tab inserted: Enter goes on as without
    text = buffer.text
    cursor = buffer.cursor_position
    at_end = cursor == len(text)
    margin, body = split_margin(text)  # a leading blank only opts out of the history
    input_status = status(body)
    line_end = text.find("\n", cursor)
    on_last_line = line_end < 0 or not text[line_end:].strip()
    if on_last_line and input_status is not InputStatus.INCOMPLETE:
        buffer.validate_and_handle()  # an invalid input is accepted: its error shows
    elif at_end:
        buffer.insert_text("\n" + margin + continuation_indent(body))
    else:
        buffer.insert_text("\n")


def suggestion_piece(suggestion: str) -> str:
    """The next piece of a suggestion to take: a word with its blanks, or a path
    component with its ``/`` (what prompt_toolkit's Alt+F takes)."""
    pieces = re.split(r"([^\s/]+(?:\s+|/))", suggestion)
    return next((piece for piece in pieces if piece), "")


def suggestion_available() -> bool:
    """Whether a grey suggestion shows after the cursor, at the end of the text."""
    buffer = get_app().current_buffer
    return (
        buffer.suggestion is not None
        and len(buffer.suggestion.text) > 0
        and buffer.document.is_cursor_at_the_end
    )


def take_suggestion_piece(buffer: Buffer) -> None:
    """Insert the suggestion's next piece (Alt+Right, Ctrl+Right)."""
    if buffer.suggestion is not None:
        buffer.insert_text(suggestion_piece(buffer.suggestion.text))


@runtime_checkable
class NameLister(Protocol):
    """What Tab needs of the completer to ask before listing every command name."""

    def empty_name_count(self, text: str, cursor: int) -> int | None: ...

    def list_all_names_once(self) -> None: ...


def name_lister(completer: object) -> NameLister | None:
    """``completer`` if it can count and list command names (the engine's does)."""
    if isinstance(completer, NameLister):
        return completer
    return None


class _Question:
    """Whether the "Display all N possibilities?" question waits for its answer."""

    pending = False


def handle_tab(
    event: KeyPressEvent,
    question: _Question,
    lister: NameLister | None,
    readline_like: bool = False,
) -> None:
    """Tab: on an empty command name with no menu open, ask "Display all N
    possibilities? (y or n)" first (decision 48); everywhere else prompt_toolkit's own
    completion. With ``complete_style=READLINE_LIKE`` the candidates are printed
    above the prompt and prompt_toolkit asks its own question when they fill more
    than a screen."""
    buffer = event.current_buffer
    count = None
    if lister is not None and buffer.complete_state is None:
        count = lister.empty_name_count(buffer.text, buffer.cursor_position)
    if readline_like:
        if count is not None and lister is not None:
            lister.list_all_names_once()
        display_completions_like_readline(event)
        return
    if count is None:
        generate_completions(event)
        return
    question.pending = True
    run_in_terminal(lambda: print(f"Display all {count} possibilities? (y or n)"))


def make_bindings(
    completer: object = None, readline_like: Callable[[], bool] = lambda: False
) -> KeyBindings:
    """Enter as above, Alt+Enter (always a newline), Tab with its question, and
    Alt+Right, Ctrl+Right (a word of the suggestion). ``readline_like`` says, at each
    Tab, whether the session's ``complete_style`` is ``READLINE_LIKE``."""
    bindings = KeyBindings()
    question = _Question()
    lister = name_lister(completer)

    @bindings.add("tab", filter=~Condition(lambda: question.pending))
    def _(event: KeyPressEvent) -> None:
        handle_tab(event, question, lister, readline_like())

    @bindings.add("<any>", filter=Condition(lambda: question.pending), eager=True)
    def _(event: KeyPressEvent) -> None:
        """The answer: y, Y or space lists every name; any other key is dropped."""
        question.pending = False
        if event.data in ("y", "Y", " "):
            if lister is not None:
                lister.list_all_names_once()
            generate_completions(event)

    @bindings.add("enter", filter=~is_searching)
    def _(event: KeyPressEvent) -> None:
        handle_enter(event.current_buffer)

    @bindings.add("enter", filter=is_searching)
    def _(event: KeyPressEvent) -> None:
        """Enter during ^R ends the search and runs the line found (decision 76)."""
        accept_search()
        buffer = event.app.current_buffer
        buffer.cursor_position = len(buffer.text)
        handle_enter(buffer)

    @bindings.add("escape", "right", filter=Condition(suggestion_available))
    @bindings.add("c-right", filter=Condition(suggestion_available))
    def _(event: KeyPressEvent) -> None:
        """Take one word of the grey suggestion (xonsh's Alt+Right, Ctrl+Right)."""
        take_suggestion_piece(event.current_buffer)

    @bindings.add("escape", "right", filter=~Condition(suggestion_available))
    def _(event: KeyPressEvent) -> None:
        """Without a suggestion, Alt+Right moves a word, as Alt+F does."""
        forward_word.call(event)

    @bindings.add("escape", "enter")
    def _(event: KeyPressEvent) -> None:
        event.current_buffer.insert_text("\n")

    return bindings
