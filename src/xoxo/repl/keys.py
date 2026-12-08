"""Key bindings of the prompt: Enter and multiline input."""

import re
from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable

from prompt_toolkit.application import get_app, run_in_terminal
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.filters import (
    Condition,
    emacs_insert_mode,
    is_searching,
    vi_insert_mode,
)
from prompt_toolkit.input import ansi_escape_sequences
from prompt_toolkit.key_binding import KeyBindings, KeyPress
from prompt_toolkit.key_binding.bindings.completion import (
    display_completions_like_readline,
    generate_completions,
)
from prompt_toolkit.key_binding.bindings.named_commands import get_by_name
from prompt_toolkit.key_binding.key_processor import KeyPressEvent
from prompt_toolkit.search import accept_search

from xoxo.syntax import (
    InputStatus,
    closer_indent,
    continuation_indent,
    lone_value,
    split_margin,
    status,
)

forward_word = get_by_name("forward-word")

# Shift+Enter, Shift+Space and Shift+Backspace as modifyOtherKeys (xterm, tmux with
# `extended-keys on`) and the kitty protocol send them. prompt_toolkit knows neither
# (the first form it reads as Enter), so each gets a spare one-character key slot, as
# xonsh does (xonsh/shells/ptk_shell/key_bindings.py, 2026-09). Done once, at import:
# the table is prompt_toolkit's own, shared by every input.
SHIFT_ENTER = "\x80"
# slot, key code, the key the slot stands for
SHIFT_KEYS = ((SHIFT_ENTER, 13, ""), ("\x81", 32, " "), ("\x82", 127, "\x7f"))
_ansi_table: dict[Any, Any] = ansi_escape_sequences.ANSI_SEQUENCES
_reverse_table: dict[Any, Any] = ansi_escape_sequences.REVERSE_ANSI_SEQUENCES
for _slot, _code, _plain in SHIFT_KEYS:
    _ansi_table[f"\x1b[27;2;{_code}~"] = _slot
    _ansi_table[f"\x1b[{_code};2u"] = _slot
    _reverse_table[_slot] = f"\x1b[27;2;{_code}~"

MODIFY_OTHER_KEYS_ON = "\x1b[>4;1m"
MODIFY_OTHER_KEYS_OFF = "\x1b[>4;0m"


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
    input_status = (
        InputStatus.COMPLETE if lone_value(body) else status(body)
    )  # a lone `@name` is shown, not a decorator
    line_end = text.find("\n", cursor)
    on_last_line = line_end < 0 or not text[line_end:].strip()
    if on_last_line and input_status is not InputStatus.INCOMPLETE:
        buffer.validate_and_handle()  # an invalid input is accepted: its error shows
    elif at_end:
        buffer.insert_text("\n" + margin + continuation_indent(body))
    else:
        buffer.insert_text("\n")


def handle_closer(buffer: Buffer, char: str) -> None:
    """A closer (``)``, ``]``, ``}``) typed on a line of blanks goes back to the line
    of the opener it closes (decision 155): the line's blanks become the opener line's
    own, margin included. Anywhere else it is inserted as typed."""
    text = buffer.text
    cursor = buffer.cursor_position
    start = text.rfind("\n", 0, cursor) + 1
    end = text.find("\n", cursor)
    end = len(text) if end < 0 else end
    if not text[start:end].strip():
        margin, body = split_margin(text[:cursor])
        indent = closer_indent(body, char)
        if indent is not None:
            buffer.cursor_position = end
            buffer.delete_before_cursor(end - start)
            buffer.insert_text(margin + indent)
    buffer.insert_text(char)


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
    possibilities? (y or n)" first; everywhere else prompt_toolkit's own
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
    """Enter as above, Alt+Enter (always runs the input), Shift+Enter (always a
    newline; Shift+Space and Shift+Backspace are a space and a backspace), Tab with its
    question, and Alt+Right, Ctrl+Right (a word of the suggestion). ``readline_like``
    says, at each Tab, whether the session's ``complete_style`` is ``READLINE_LIKE``."""
    bindings = KeyBindings()
    question = _Question()
    lister = name_lister(completer)

    insert_mode = vi_insert_mode | emacs_insert_mode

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
        """Enter during ^R ends the search and runs the line found."""
        accept_search()
        buffer = event.app.current_buffer
        buffer.cursor_position = len(buffer.text)
        handle_enter(buffer)

    for closer in ")]}":

        @bindings.add(closer, filter=insert_mode & ~Condition(lambda: question.pending))
        def _(event: KeyPressEvent) -> None:
            """A closer typed on a line of blanks goes back to its opener's line
            (decision 155)."""
            handle_closer(event.current_buffer, event.data)
            event.current_buffer.insert_text(event.data * (event.arg - 1))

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
    @bindings.add("escape", "c-j")
    def _(event: KeyPressEvent) -> None:
        """Alt+Enter runs the input as it is, whatever its status and the cursor
        (xonsh's "execute block now")."""
        event.current_buffer.validate_and_handle()

    @bindings.add(SHIFT_ENTER, filter=insert_mode)
    def _(event: KeyPressEvent) -> None:
        """Shift+Enter inserts a newline that keeps the line's indentation."""
        event.current_buffer.newline(copy_margin=True)

    for slot, _code, plain in SHIFT_KEYS[1:]:
        plain_key = _ansi_table.get(plain, plain)

        @bindings.add(slot)
        def _(
            event: KeyPressEvent, plain_key: object = plain_key, plain: str = plain
        ) -> None:
            """Shift+Space and Shift+Backspace act as the plain key."""
            event.app.key_processor.feed(KeyPress(plain_key, plain), first=True)  # type: ignore[arg-type]

    return bindings
