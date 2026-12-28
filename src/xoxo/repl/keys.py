"""Key bindings of the prompt: Enter, multiline input, indentation and pairs."""

import re
from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable

from prompt_toolkit.application import get_app, run_in_terminal
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.filters import (
    Condition,
    emacs_insert_mode,
    has_selection,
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
    PairState,
    closer_indent,
    continuation_indent,
    lone_value,
    open_brackets,
    pair_state,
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


PAIRS = {"(": ")", "[": "]", "{": "}", "'": "'", '"': '"'}


def _pair_state(before: str) -> PairState:
    """The scanner's :class:`PairState` at the cursor, ``before`` being the text up to
    it (its margin set aside)."""
    return pair_state(split_margin(before)[1])


def closers_to_delete(buffer: Buffer) -> int:
    """How many closers Backspace deletes with the opener before the cursor: 1 in an
    empty pair, ``(|)``, ``"|"``; 3 in an empty triple-quoted string, after which two
    quotes are left, as before the third was typed. Only the closer of the construct
    that the opener opened counts: not a ``)`` after ``"(``. In ``[[|]]``, 1: the ``]``
    that came with the second ``[``."""
    before = buffer.document.text_before_cursor
    after = buffer.document.text_after_cursor
    if before[-1:] not in PAIRS or after[:1] not in PAIRS.values():
        return 0
    closer = _pair_state(before).closer
    if closer is None or not after.startswith(closer):
        return 0
    if closer == "]]":  # not for a later opener in the test: `[[ $a == [|]]`
        return 1 if _pair_state(before[:-1]).closer == "]" else 0
    return len(closer)


def opened_pair(buffer: Buffer) -> tuple[int, int] | None:
    """In a pair of brackets opened on three lines, ``(⏎    |⏎)`` (the cursor on a line
    of blanks between a line that ends with the opener and one that starts with its
    closer): the span between the opener and the closer, else None."""
    text = buffer.text
    cursor = buffer.cursor_position
    start = text.rfind("\n", 0, cursor)
    end = text.find("\n", cursor)
    if start < 0 or end < 0 or text[start:end].strip():
        return None
    head = text[:start].rstrip(" \t")
    tail = text[end + 1 :].lstrip(" \t")
    if head[-1:] not in "([{" or tail[:1] not in ")]}":
        return None
    state = _pair_state(head)
    if state.in_text or state.closer is None or not tail.startswith(state.closer):
        return None
    return len(head), len(text) - len(tail)


def indent_to_delete(buffer: Buffer) -> int:
    """How many spaces Backspace deletes to go back one level in the indentation: when
    only spaces precede the cursor on its line, not the first and not in a string,
    those past the indentation of the nearest non-blank line above that is indented
    less, else past the input's margin. 0 when this does not apply: Backspace then
    deletes one character."""
    before = buffer.document.text_before_cursor
    *above, line = before.split("\n")
    if not above or not line or line.strip(" ") or _pair_state(before).in_text:
        return 0
    levels = (
        len(text) - len(text.lstrip(" \t")) for text in reversed(above) if text.strip()
    )
    margin = len(split_margin(buffer.text)[0])
    level = next((level for level in levels if level < len(line)), margin)
    return max(len(line) - level, 0)


def handle_opener(buffer: Buffer, char: str) -> None:
    """An opener (``(``, ``[``, ``{``, a quote) also inserts its closer after the
    cursor, when the scanner sees it open a construct (not ``>(``) that no closer
    after the cursor on its line closes yet (``print| x)``), and what follows the
    cursor is the end of the line, a blank or a closer
    (and, for a quote, what precedes it is the start, a blank, an opener or a string
    prefix: ``f"``). In a string or a comment it is inserted as typed, except that the
    quote that closes the string moves over it when it follows the cursor. A quote
    typed after two of them opens a triple-quoted string and inserts its three
    closing quotes. A ``[`` that makes the pair ``[|]`` a ``[[`` test brings a second
    ``]``."""
    document = buffer.document
    before = document.text_before_cursor
    after = document.text_after_cursor
    state = _pair_state(before)
    if state.in_text:
        if state.closer is not None and state.closer[0] == char and after[:1] == char:
            buffer.cursor_position += 1
        else:
            buffer.insert_text(char)
        return
    quote = char in "'\""
    if (
        quote
        and before.endswith(char * 2)
        and not before.endswith(char * 3)
        and not after.startswith(char)
    ):
        buffer.insert_text(char)
        buffer.insert_text(char * 3, move_cursor=False)
        return
    if (
        char == "["
        and state.closer == "]"
        and _pair_state(before + char).closer == "]]"
    ):
        buffer.insert_text(char)
        if after.startswith("]"):
            buffer.insert_text("]", move_cursor=False)
        return
    free_after = document.is_cursor_at_the_end_of_line or after[:1] in " \t)]}"
    if quote and free_after and before[-1:] not in ("", " ", "\t", "(", "[", "{"):
        body = split_margin(before + char)[1]
        start = pair_state(body).string_start
        free_after = start is not None and start < len(body) - 1  # a prefix: f"
    if not quote and free_after:  # a bracket the scanner sees open: not `>(`
        free_after = _pair_state(before + char).closer == PAIRS[char]
    if not quote and free_after:  # not when a closer after it on its line waits for it
        rest = after.split("\n", 1)[0]  # a later line's stray closer is not its
        unpaired = split_margin(before + rest)[1]
        typed = split_margin(before + char + rest)[1]
        free_after = open_brackets(typed) > open_brackets(unpaired)
    buffer.insert_text(char)
    if free_after:
        buffer.insert_text(PAIRS[char], move_cursor=False)


def _in_single_quoted_string(before: str) -> bool:
    """Whether the end of ``before`` is in a string that ends on its line: a blank
    there is part of it, not a place to continue."""
    state = _pair_state(before)
    return state.in_text and state.closer is not None and len(state.closer) == 1


def handle_enter(buffer: Buffer, autopair: bool = True) -> None:
    """Enter: accept a candidate of an open menu of several (a menu of one is closed);
    in an empty triple-quoted string, a newline;
    in a pair of brackets that holds nothing or blanks, ``(|)``, open it: cursor on a
    new indented line, the closer on the line after; after a blank, before closers
    only (``(a |)``), continue, the closers on the new line;
    run the whole input when only blanks follow the cursor's line and it is whole
    (wherever the cursor is on that line);
    otherwise continue it: at the end of a line on a new indented line, elsewhere
    with a newline at the cursor. Without ``autopair``, the three cases about pairs
    above do not apply, nor the one about a blank before closers."""
    state = buffer.complete_state
    if state is not None and state.current_completion:
        buffer.complete_state = None  # the candidate is already in the text
        if len(state.completions) > 1:
            return
        # a menu of one is only the echo of what Tab inserted: Enter goes on as without
    text = buffer.text
    cursor = buffer.cursor_position
    margin, body = split_margin(text)  # a leading blank only opts out of the history
    before = text[:cursor]
    line_end = text.find("\n", cursor)
    rest = text[cursor:] if line_end < 0 else text[cursor:line_end]
    if autopair and any(
        before.endswith(q) and rest.startswith(q) for q in ('"""', "'''")
    ):
        buffer.insert_text("\n")  # an empty triple-quoted string: a line inside it
        return
    empty_pair = re.search(r"([(\[{])[ \t]*$", before)
    if (
        autopair
        and empty_pair
        and re.match(r"[ \t]*" + re.escape(PAIRS[empty_pair[1]]), rest)
        and _pair_state(before).closer == PAIRS[empty_pair[1]]
    ):
        line = before[before.rfind("\n") + 1 :]
        line_indent = line[: len(line) - len(line.lstrip(" \t"))]
        blanks_after = len(rest) - len(rest.lstrip(" \t"))
        buffer.delete(blanks_after)
        buffer.delete_before_cursor(empty_pair.end() - empty_pair.start() - 1)
        opened = split_margin(buffer.document.text_before_cursor)[1]
        buffer.insert_text("\n" + margin + continuation_indent(opened))
        buffer.insert_text("\n" + line_indent, move_cursor=False)
        return
    if (
        autopair
        and before[-1:] in (" ", "\t")
        and rest.strip()
        and not rest.strip(")]}'\" \t")
        and not _in_single_quoted_string(before)
    ):
        # a blank before closers only: continue, the closers on the new line
        buffer.insert_text("\n" + margin + continuation_indent(split_margin(before)[1]))
        return
    input_status = (
        InputStatus.COMPLETE if lone_value(body) else status(body)
    )  # a lone `@name` is shown, not a decorator
    on_last_line = line_end < 0 or not text[line_end:].strip()
    if on_last_line and input_status is not InputStatus.INCOMPLETE:
        buffer.validate_and_handle()  # an invalid input is accepted: its error shows
    elif (
        not rest.strip()
    ):  # the end of a line: the next line is indented as it would be
        buffer.insert_text("\n" + margin + continuation_indent(split_margin(before)[1]))
    else:
        buffer.insert_text("\n")


def handle_closer(buffer: Buffer, char: str, autopair: bool = False) -> None:
    """A closer (``)``, ``]``, ``}``) typed on a line of blanks goes back to the line
    of the opener it closes: the line's blanks become the opener line's
    own, margin included. With ``autopair``, when it closes the innermost open
    construct and follows the cursor, it moves over it (also at the start of the next
    line from a line of blanks). Each ``]`` of the ``]]`` that ends a ``[[`` test moves
    over one that follows the cursor, when a blank precedes the ``]]``. Anywhere else it
    is inserted as typed."""
    closer = (
        _pair_state(buffer.document.text_before_cursor).closer if autopair else None
    )
    if closer == "]]" and char == "]" and _in_the_end_of_a_test(buffer):
        buffer.cursor_position += 1
        return
    if closer == char:
        if buffer.document.current_char == char:
            buffer.cursor_position += 1
            return
        if _step_over_the_next_line(buffer, char):
            return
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


def _in_the_end_of_a_test(buffer: Buffer) -> bool:
    """Whether the cursor is before a ``]`` of a ``]]`` that follows a blank: ``x |]]``
    or ``x ]|]``. Not in ``[[ $a == [ab|]]``."""
    before = buffer.document.text_before_cursor
    after = buffer.document.text_after_cursor
    if before[-1:] in (" ", "\t"):
        return after.startswith("]]")
    return before[-2:] in (" ]", "\t]") and after.startswith("]")


def _step_over_the_next_line(buffer: Buffer, char: str) -> bool:
    """A closer typed on a line of blanks whose next line starts with it (as Enter
    leaves an opened pair): the blank line goes, the cursor goes after that closer."""
    text = buffer.text
    cursor = buffer.cursor_position
    start = text.rfind("\n", 0, cursor)
    end = text.find("\n", cursor)
    if start < 0 or end < 0 or text[start:end].strip():
        return False
    tail = text[end + 1 :]
    if not tail.lstrip(" \t").startswith(char):
        return False
    buffer.cursor_position = end
    buffer.delete_before_cursor(end - start)
    buffer.cursor_position += len(tail) - len(tail.lstrip(" \t")) + 2
    return True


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
    completer: object = None,
    readline_like: Callable[[], bool] = lambda: False,
    autopair: Callable[[], bool] = lambda: True,
) -> KeyBindings:
    """Enter as above, Alt+Enter (always runs the input), Shift+Enter (always a
    newline; Shift+Space and Shift+Backspace are a space and a backspace), Tab with its
    question, Alt+Right, Ctrl+Right (a word of the suggestion), Backspace in the
    indentation (one level back), and, while ``autopair()``, openers with their closers
    and Backspace in an empty pair. ``readline_like`` says, at each Tab, whether the
    session's ``complete_style`` is ``READLINE_LIKE``."""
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
        handle_enter(event.current_buffer, autopair())

    @bindings.add("enter", filter=is_searching)
    def _(event: KeyPressEvent) -> None:
        """Enter during ^R ends the search and runs the line found."""
        accept_search()
        buffer = event.app.current_buffer
        buffer.cursor_position = len(buffer.text)
        handle_enter(buffer, autopair())

    for closer in ")]}":

        @bindings.add(
            closer,
            filter=insert_mode & ~is_searching & ~Condition(lambda: question.pending),
        )
        def _(event: KeyPressEvent) -> None:
            """A closer typed on a line of blanks goes back to its opener's line."""
            handle_closer(event.current_buffer, event.data, autopair())
            event.current_buffer.insert_text(event.data * (event.arg - 1))

    # Before the pairs' Backspace bindings: the last one that matches runs, and
    # folding ``(⏎    |⏎)`` wins over this.
    @bindings.add(
        "backspace",
        filter=insert_mode
        & ~is_searching
        & ~has_selection
        & Condition(lambda: indent_to_delete(get_app().current_buffer) > 0),
    )
    def _(event: KeyPressEvent) -> None:
        """Backspace in the indentation goes back one level."""
        buffer = event.current_buffer
        buffer.delete_before_cursor(indent_to_delete(buffer))

    pairing = insert_mode & ~is_searching & ~has_selection & Condition(autopair)
    pairing &= ~Condition(lambda: question.pending)
    for opener in PAIRS:

        @bindings.add(opener, filter=pairing)
        def _(event: KeyPressEvent) -> None:
            """An opener also inserts its closer after the cursor."""
            handle_opener(event.current_buffer, event.data)

    @bindings.add(
        "backspace",
        filter=pairing
        & Condition(lambda: closers_to_delete(get_app().current_buffer) > 0),
    )
    def _(event: KeyPressEvent) -> None:
        """Backspace in an empty pair deletes both."""
        buffer = event.current_buffer
        buffer.delete(closers_to_delete(buffer))
        buffer.delete_before_cursor(1)

    @bindings.add(
        "backspace",
        filter=pairing
        & Condition(lambda: opened_pair(get_app().current_buffer) is not None),
    )
    def _(event: KeyPressEvent) -> None:
        """Backspace in a pair opened on three lines folds it back: ``(|)``."""
        buffer = event.current_buffer
        span = opened_pair(buffer)
        if span is not None:
            buffer.cursor_position = span[1]
            buffer.delete_before_cursor(span[1] - span[0])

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
