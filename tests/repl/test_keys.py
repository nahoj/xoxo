"""The Enter key's decisions, on a buffer without a terminal."""

from collections.abc import Iterator
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest
from prompt_toolkit.buffer import Buffer, CompletionState
from prompt_toolkit.completion import CompleteEvent, Completer, Completion
from prompt_toolkit.document import Document

from xoxo.repl.keys import (
    PAIRS,
    SHIFT_ENTER,
    _Question,
    closers_to_delete,
    handle_closer,
    handle_enter,
    handle_opener,
    handle_tab,
    indent_to_delete,
    make_bindings,
    opened_pair,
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
    ("if x:\n    y()\n    ", 11, True, "if x:\n    y()\n    "),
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


def at_cursor(marked: str) -> Buffer:
    """A buffer from ``marked``, whose ``|`` is the cursor."""
    buffer = Buffer()
    buffer.text = marked.replace("|", "")
    buffer.cursor_position = marked.index("|")
    return buffer


def marked(buffer: Buffer) -> str:
    return (
        buffer.text[: buffer.cursor_position]
        + "|"
        + buffer.text[buffer.cursor_position :]
    )


# (text with the cursor, opener, text after)
OPENERS = [
    ("echo $|", "(", "echo $(|)"),
    ("|", "[", "[|]"),
    ("f(|)", "{", "f({|})"),
    ("x = | y", "(", "x = (|) y"),
    ("|abc", "(", "(|abc"),  # a word follows: no closer
    ("echo |", "'", "echo '|'"),
    ("echo |", '"', 'echo "|"'),
    ("echo don|", "'", "echo don'|"),  # a word precedes a quote: no closer
    ("echo 'a|'", "'", "echo 'a'|"),  # before the same quote: moves over it
    ("f(|)", '"', 'f("|")'),
    ('x = ""|', '"', 'x = """|"""'),  # a triple-quoted string
    ("x = ''|", "'", "x = '''|'''"),
    ('x = """|"""', '"', 'x = """"|""'),  # inside one: moves over
    ("x = f|", '"', 'x = f"|"'),  # a string prefix
    ("x = rb|", "'", "x = rb'|'"),
    ('echo "a |"', "(", 'echo "a (|"'),  # in a string: as typed
    ('echo "a |"', "'", 'echo "a \'|"'),
    ("ls # see |", "(", "ls # see (|"),  # in a comment
    ("ls # it|", "'", "ls # it'|"),
    ('x = f"{|}"', "[", 'x = f"{[|]}"'),  # an f-string field is code
    ("echo >|", "(", "echo >(|"),  # no construct opens: no closer
    ("print| x)", "(", "print(| x)"),  # a closer waits for it
    ("f|\nx = )", "(", "f(|)\nx = )"),  # not one of another line
    ("x = ) + f|", "(", "x = ) + f(|)"),  # an error before
    ("x = [|1, 2]]", "[", "x = [[|1, 2]]"),
    ("f(|)", "(", "f((|))"),  # the closer is the outer one's
    ("x = [|]", "[", "x = [[|]]"),
    ("[|]", "[", "[[|]]"),  # a test
    ("ls && [|]", "[", "ls && [[|]]"),
    ("[|", "[", "[[|"),  # no `]` to double
    ("[[ $a == |]]", "[", "[[ $a == [|]]"),
]


@pytest.mark.parametrize(("text", "char", "after"), OPENERS)
def test_opener(text: str, char: str, after: str) -> None:
    buffer = at_cursor(text)
    handle_opener(buffer, char)
    assert marked(buffer) == after


@pytest.mark.parametrize(
    ("text", "char", "after"),
    [
        ("f(x|)", ")", "f(x)|"),
        ("f(x|]", ")", "f(x)|]"),
        ("f(|", ")", "f()|"),
        ("[x|)", ")", "[x)|)"),  # not the closer of `[`: inserted
        ('x = "(|)"', ")", 'x = "()|)"'),  # in a string: inserted
        ("echo {a|}", "}", "echo {a}|"),
        ("[[ -n x |]]", "]", "[[ -n x ]|]"),
        ("[[ -n x ]|]", "]", "[[ -n x ]]|"),
        ("[[ $a == [ab|]]", "]", "[[ $a == [ab]|]]"),  # no blank before: inserted
        ("[[ -n x|]]", "]", "[[ -n x]|]]"),
    ],
)
def test_closer_steps_over_the_same_closer(text: str, char: str, after: str) -> None:
    buffer = at_cursor(text)
    handle_closer(buffer, char, autopair=True)
    assert marked(buffer) == after


@pytest.mark.parametrize(
    ("text", "after"),
    [
        ("x = [|]", "x = [\n    |\n]"),
        ("echo $(|)", "echo $(\n    |\n)"),
        ("x = [ |]", "x = [\n    |\n]"),
        ("x = [| ]", "x = [\n    |\n]"),
        ("  echo @(  |  )", "  echo @(\n      |\n  )"),
        ("if x:\n    f( |)", "if x:\n    f(\n        |\n    )"),
    ],
)
def test_enter_opens_an_empty_pair(text: str, after: str) -> None:
    buffer = RecordingBuffer()
    buffer.text = text.replace("|", "")
    buffer.cursor_position = text.index("|")
    handle_enter(buffer)
    assert not buffer.accepted
    assert marked(buffer) == after


@pytest.mark.parametrize(
    "text", ["f(|)", "x = [ |]", "f(a, |)", "echo 'a |'", 'x = """|"""']
)
def test_without_autopair_enter_runs_what_is_shown(text: str) -> None:
    buffer = RecordingBuffer()
    buffer.text = text.replace("|", "")
    buffer.cursor_position = text.index("|")
    handle_enter(buffer, autopair=False)
    assert buffer.accepted


@pytest.mark.parametrize(
    ("text", "after"),
    [
        ("x = [\n    1,|\n]", "x = [\n    1,\n    |\n]"),
        ("f(\n    a,|\n)", "f(\n    a,\n    |\n)"),
        ("if x:\n    y()|\n    z()", "if x:\n    y()\n    |\n    z()"),
    ],
)
def test_enter_at_the_end_of_a_line_inside_the_text_is_indented(
    text: str, after: str
) -> None:
    buffer = RecordingBuffer()
    buffer.text = text.replace("|", "")
    buffer.cursor_position = text.index("|")
    handle_enter(buffer)
    assert not buffer.accepted
    assert marked(buffer) == after


@pytest.mark.parametrize("text", ["echo 'a |'", 'echo "a |"'])
def test_enter_after_a_blank_in_a_single_line_string_runs_it(text: str) -> None:
    assert press_enter(text.replace("|", ""), text.index("|")).accepted


@pytest.mark.parametrize("text", ["f(x|)", "echo $(ls|)", "echo '|'"])
def test_enter_runs_what_is_shown(text: str) -> None:
    assert press_enter(text.replace("|", ""), text.index("|")).accepted


@pytest.mark.parametrize(
    ("text", "after"),
    [
        ("echo $(ls |)", "echo $(ls \n|)"),
        ("f(1, |))", "f(1, \n|))"),
    ],
)
def test_enter_after_a_blank_before_closers_continues(text: str, after: str) -> None:
    buffer = press_enter(text.replace("|", ""), text.index("|"))
    assert not buffer.accepted
    assert marked(buffer) == after


def test_enter_in_an_empty_triple_quoted_string_is_a_newline() -> None:
    buffer = press_enter('x = """"""', 7)
    assert not buffer.accepted
    assert marked(buffer) == 'x = """\n|"""'


@pytest.mark.parametrize(
    ("text", "count"),
    [
        ("(|)", 1),
        ("'|'", 1),
        ('x = "(|)"', 0),
        ("[|)", 0),
        ("x = '''|'''", 3),
        ('"""|"""', 3),
        ("(|", 0),
        ("a|)", 0),
        ("[[|]]", 1),
        ("[[ $a == [|]]", 0),
        ("[[|]", 0),
    ],
)
def test_backspace_deletes_the_closers_of_an_empty_pair(text: str, count: int) -> None:
    assert closers_to_delete(at_cursor(text)) == count


@pytest.mark.parametrize(
    "text",
    [
        "[[ -n $x ]]",
        "[[ $a == [ab] ]]",
        "[[ ( -f x ) ]]",
        "[[ $a =~ ^[0-9]+$ ]]",
        "[[ $(ls) ]]",
        "ls && [[ -f x ]]",
        "if $ [[ -f x ]]: pass",
        "[ -n x ]",
        "x = [[1, 2], [3]]",
        "echo [[a]]",
    ],
)
def test_a_text_typed_key_by_key_is_the_text(text: str) -> None:
    buffer = Buffer()
    for char in text:
        if char in PAIRS:
            handle_opener(buffer, char)
        elif char in ")]}":
            handle_closer(buffer, char, autopair=True)
        else:
            buffer.insert_text(char)
    assert marked(buffer) == text + "|"


@pytest.mark.parametrize(
    ("text", "span"),
    [
        ("x = (\n    |\n)", (5, 11)),
        ("  f([ \n      |  \n  ])", (5, 18)),
        ("(\n    a|\n)", None),  # not blanks only
        ("(\n|\n]", None),  # not its closer
        ("'\n|\n'", None),  # not a bracket
        ("(|)", None),
    ],
)
def test_backspace_folds_a_pair_opened_on_three_lines(
    text: str, span: tuple[int, int] | None
) -> None:
    assert opened_pair(at_cursor(text)) == span


@pytest.mark.parametrize(
    ("text", "char", "after"),
    [
        ("f(\n    |\n)", ")", "f(\n)|"),
        ("  f(a,\n      |\n  )", ")", "  f(a,\n  )|"),
        ("f(\n    |\n)", "]", "f(\n    ]|\n)"),  # another closer: as typed
    ],
)
def test_a_closer_on_a_blank_line_steps_over_the_next_one(
    text: str, char: str, after: str
) -> None:
    buffer = at_cursor(text)
    handle_closer(buffer, char, autopair=True)
    assert marked(buffer) == after


# (text with the cursor, text after Backspace in the indentation)
DEDENTS = [
    ("if x:\n    |", "if x:\n|"),
    ("if x:\n    if y:\n        z\n        |", "if x:\n    if y:\n        z\n    |"),
    ("if x:\n    if y:\n        z\n    |", "if x:\n    if y:\n        z\n|"),
    ("def f():\n  a\n  |", "def f():\n  a\n|"),  # a block indented by two
    ("if x:\n    y\n      |", "if x:\n    y\n    |"),
    ("if x:\n    a\ny\n      |", "if x:\n    a\ny\n|"),  # 4 is closed by `y`
    ("if x:\n    y\n\n  \n    |", "if x:\n    y\n\n  \n|"),  # blank lines
    ("x = [\n    |", "x = [\n|"),
    (" if x:\n     |", " if x:\n |"),  # the margin
    ("  if x:\n      y\n  |z", "  if x:\n      y\n  |z"),  # already at the margin
    ("  a\n    |\nb", "  a\n  |\nb"),
    ("if x:\n    |y()", "if x:\n|y()"),  # text after the cursor
]


@pytest.mark.parametrize(("text", "after"), DEDENTS)
def test_backspace_goes_back_one_level(text: str, after: str) -> None:
    buffer = at_cursor(text)
    buffer.delete_before_cursor(indent_to_delete(buffer))
    assert marked(buffer) == after


@pytest.mark.parametrize(
    "text",
    [
        "    |",  # the first line
        "if x:\n|",  # no blank before the cursor
        "if x:\n    y |",  # text before it
        "if x:\n\t|",  # a tab
        "if x:\n  \t  |",
        'x = """\n    |',  # in a string
        " if x:\n |",  # at the margin
    ],
)
def test_backspace_deletes_one_character(text: str) -> None:
    assert indent_to_delete(at_cursor(text)) == 0


def test_closers_are_bound() -> None:
    keys = list(bound_keys())
    for closer in ")]}":
        assert (closer,) in keys
    for opener in "([{'\"":
        assert (opener,) in keys
    assert ("c-h",) in keys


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
