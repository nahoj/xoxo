"""Key bindings of the prompt: Enter and multiline input (ARCHITECTURE.md §12)."""

from prompt_toolkit.buffer import Buffer
from prompt_toolkit.filters import is_searching
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.key_binding.key_processor import KeyPressEvent

from xoxo.syntax import InputStatus, continuation_indent, status


def handle_enter(buffer: Buffer) -> None:
    """Enter: accept a candidate of the open menu; at the end of the text, run the
    input if it is whole and continue it on a new indented line if it is not; anywhere
    else, insert a newline."""
    if buffer.complete_state is not None and buffer.complete_state.current_completion:
        buffer.complete_state = None  # the candidate is already in the text
        return
    text = buffer.text
    at_end = buffer.cursor_position == len(text)
    if at_end and status(text) is not InputStatus.INCOMPLETE:
        buffer.validate_and_handle()  # an invalid input is accepted: its error shows
    elif at_end:
        buffer.insert_text("\n" + continuation_indent(text))
    else:
        buffer.insert_text("\n")


def make_bindings() -> KeyBindings:
    """Enter as above, and Alt+Enter, which always inserts a newline."""
    bindings = KeyBindings()

    @bindings.add("enter", filter=~is_searching)  # ^R's own Enter ends the search
    def _(event: KeyPressEvent) -> None:
        handle_enter(event.current_buffer)

    @bindings.add("escape", "enter")
    def _(event: KeyPressEvent) -> None:
        event.current_buffer.insert_text("\n")

    return bindings
