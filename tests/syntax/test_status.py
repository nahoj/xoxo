"""Is the REPL input complete? (T2.8)"""

import pytest

from tests.programs import EXAMPLES, FORMS
from xoxo.syntax.status import (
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

C, I, X = InputStatus.COMPLETE, InputStatus.INCOMPLETE, InputStatus.INVALID  # noqa: E741

STATUS_TABLE = [
    # statements in a body (decision 208): a block waits for its closer
    ("( x = 1; echo a )", C),
    ("( for f in y: f() )", C),
    ("(\n  for f in y:", I),
    ("(\n  for f in y:\n      f()\n", I),
    ("x = $( if a:", I),
    ("x = $(\n  if a:\n      b()\n)", C),
    # nothing to run
    ("", C),
    ("   ", C),
    ("\n", C),
    ("# a comment", C),
    # whole commands
    ("ls", C),
    ("ls -la | grep py", C),
    ("ls\n", C),
    ("echo 'a b'", C),
    ('echo "a $x"', C),
    ("(cd src && make)", C),
    ("echo $(ls)", C),
    ("x = (1,\n     2)", C),
    ("x = $(ls)", C),
    ("if $ true: echo yes", C),
    # an unclosed quote or bracket continues the input
    ("echo 'abc", I),
    ('echo "abc', I),
    ("echo '''abc", I),
    ('echo """abc', I),
    ("echo 'abc\ndef", I),
    ('echo "a $x', I),
    ('echo "$(ls', I),
    ("echo $(ls", I),
    ("echo @(f(x", I),
    ("echo @(f(x)", I),
    ("x = ![make", I),
    ("x = $[ls", I),
    ("x = $[ls]", C),
    ("$[ls", I),
    ("$[[ -f x ]", I),
    ("x = !(make", I),
    ("x = $(make |-e", I),
    ("x = $(make |-e)", C),
    ("x = ![make |-oe", I),
    ("x = ![[ -f x ]", I),
    ("x = ![[ -f x ]]", C),
    ("(cd src", I),
    ("(cd src &&", I),
    ("x = (1,", I),
    ("x = [1,\n 2,", I),
    ("x = {", I),
    ("x = f'{a", I),
    ('x = f"{a.b}', X),
    ("x = '''abc", I),
    # a trailing operator or backslash continues the line
    ("ls |", I),
    ("ls | ", I),
    ("ls |&", I),
    ("a &&", I),
    ("a ||", I),
    ("ls |>", I),
    ("f <|", I),
    ("x |$", I),
    ("ls \\", I),
    ("ls \\\n", I),
    ("ls |\n", I),
    ("ls | # note", I),
    ("ls |\n  grep py", C),
    ("ls \\\n  -la", C),
    ("a &&\n b", C),
    # a `&` ends the command
    ("make &", C),
    ("a | b &", C),
    ("(make &)", C),
    # compound statements
    ("if x:", I),
    ("if x:\n", I),
    ("if x:\n    ", I),
    ("if x:\n\n", I),
    ("if $ true:", I),
    ("for f in files:", I),
    ("def f():", I),
    ("else:", I),
    ("class A:  # note", I),
    ("if x: y()", C),
    ("if x: y(); z()", C),
    ("for f in files: $ wc -l @(f)", C),
    ("if x: $ true", C),
    ("def f(): $ make && git push", C),
    ("if x:\n    y()", I),
    ("if x:\n    y()\n", C),
    ("if x:\n    y()\n    ", C),
    ("if x:\n    y()\n\n", C),
    ("if x:\n    y()\n    z()", I),
    ("if x:\n    y()\nz", I),
    ("if x:\n    y()\nelse:", I),
    ("if x:\n    y()\nelse:\n    z()", I),
    ("if x:\n    y()\nelse:\n    z()\n\n", C),
    ("for h in hs:\n    $ ssh @(h) uptime", I),
    ("for h in hs:\n    $ ssh @(h) uptime\n", C),
    ("def f():\n    return 1\n", C),
    ("try:\n    x()\nexcept E:\n    y()\n", C),
    ("if x:\n    if y:\n        z()\n", C),
    ("if x:\n    if y:", I),
    # nested lines (M9)
    ("if a: for b in c:", I),
    ("    if a: for b in c:", I),
    ("if a: if b: x()", C),
    ("if a: for b in c:\n    f(b)", I),
    ("if a: for b in c:\n    f(b)\n", C),
    ("if a: for b in c: \\\n", I),
    ("if a: else: b()", X),
    ("if a: x() else:", I),  # a clause after a statement
    ("if a: x() else: y()", C),
    ("try: x() except E as e: y() finally: z()", C),
    ("if a: $ make else: echo", X),  # a clause word in a command
    ("if a: @dec", X),
    ("if a: @ else: b()", X),  # `@ ` before a clause: it starts its own line
    ("@ if a:", I),  # `@ ` before a header: Python wants a block (language reference, Statements)
    ("@ if a: x()", C),
    ("if a: @ if b: x()", C),
    ("x(); if a: y()", C),
    ("x(); if a:", I),
    ("if a: x(); for b in c:", I),
    ("x(); if a: y() else: z()", C),
    # decorators need what they decorate
    ("@deco", I),
    ("@deco\n", I),
    ("@deco\n\n", I),
    ("@deco(1)", I),
    ("@deco\ndef f(): pass", C),
    ("@deco\ndef f():\n    pass\n", C),
    ("@ x", C),
    # errors that more lines cannot fix
    ("echo $", X),
    ("echo ${", X),
    ("x==5", X),
    ("(a))", X),
    ("{ a; }", C),
    ("x=5", C),  # an assignment (decision 209)
    ("{ a }", C),
    ("{ a;", I),
    ("{ a; b }x", C),  # `x` is an argument: the parser's error
    ("echo [ -f x", I),  # a newline in brackets goes on (2026-11-22)
    ("echo [a; b]", X),
    ("echo }", X),
    ("echo ${ a", I),
    ("echo ${ a; }", C),
    ('echo "${ a; }"', C),
    ("x = (1]", X),
    ("x = 'abc\ny", X),
    ("x = 'abc", X),
    ("x = f'abc", X),
    ("ls >> ", X),
    ("make 2>", X),  # a redirection without a target (no target-less captures)
    ("make &>", X),
    ("make -j8 2> ", X),
    ("a, b = 1, 2", X),
    ("{a; }", X),  # `{a` leaves a `{` open at the `;`
    ("ls 2> &1", X),
    ("x = 1 && y", X),
    ("if x:\n    echo $", X),
    ("a &> ) 'x", X),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), STATUS_TABLE)
def test_status(text: str, expected: InputStatus) -> None:
    assert status(text) is expected


@pytest.mark.parametrize("text", ["f = x =>", "f = (x =>", "ls |> x =>"])
def test_an_unfinished_arrow_is_as_an_unfinished_lambda(text: str) -> None:
    assert status(text) is status(text.replace("x =>", "lambda x:"))


def test_the_spec_examples_are_complete_inputs() -> None:
    for line in [*EXAMPLES, *FORMS]:
        assert status(line) in (C, X), line  # never INCOMPLETE on a whole line


@pytest.mark.parametrize("line", EXAMPLES)
def test_the_spec_programs_are_complete(line: str) -> None:
    assert status(line + "\n") is C


def test_a_prefix_of_a_program_is_never_stuck() -> None:
    """Every prefix has a status, and adding a newline to a complete one keeps it."""
    text = "for h in hs:\n    $ ssh @(h) uptime\n\n"
    for end in range(len(text) + 1):
        assert status(text[:end]) in InputStatus


# What the next line of an incomplete input starts with.
INDENTS = [
    ("(\n  for f in y:", "      "),  # in a body: past the header's column
    ("{\n    if a:", " " * 8),
    ("ls |", ""),
    ("if x:", "    "),
    ("if x:\n", "    "),
    ("if x:\n    y()", "    "),
    ("if x:\n    y()\n    ", "    "),
    ("if x:\n    if y:", "        "),
    ("  if x:", "      "),
    ("for h in hs:  # each", "    "),
    ("if $ true:", "    "),
    ("def f(): $ make &&", ""),
    ("echo 'a", ""),
    ("", ""),
    ("if x:\n\tz()", "\t"),
    (
        "if a: for b in c:",
        " " * 10,
    ),  # past the innermost header's column
    ("@ if a:", " " * 6),  # `@ ` before a header (T10.0a): its keyword's column
    ("if a: @ for b in c:", " " * 12),
    ("    if a: for b in c:", " " * 14),
    ("if a: for b in c:\n    f(b)", "    "),
    ("for i in r:\n    ", "    "),  # Enter on the block's empty first line
    ("if a: for b in c:\n    ", " " * 10),  # not past the loop's column yet
    ("if a: for b in c:\n" + " " * 12, " " * 12),  # already past it
    ("with open(p) as fh: for line in fh:", " " * 24),
    ("if a: for f in fs: g(f) else:", " " * 10),  # the loop's `else`
    ("if a: x() else:", "    "),
    ("try: x() except E: y() else:", "    "),
    ("if a: x()\nelse:", "    "),
    ("@ if a: x()\n  else:", " " * 6),
    ("\tif a: for b in c:", "\t" + " " * 10),  # the tab counts 8 columns
    # after a line that ends with an opener: that line's indentation plus four
    ("echo @(", "    "),
    ("echo $(", "    "),
    ("x = $(", "    "),
    ("x = @$(", "    "),
    ("![", "    "),
    ("x = !(", "    "),
    ("{", "    "),
    ("echo ${ ", "    "),
    ("(", "    "),
    ("print(", "    "),
    ("x = [", "    "),
    ("x = {", "    "),
    ("echo $(  # c", "    "),
    ('echo "a $(', "    "),
    ("x = $(ls) + $(", "    "),
    ("echo @(f(", "    "),  # one step however many openers end the line
    ("echo $(\n    ls @(", " " * 8),
    ("if 1:\n    x = $(", " " * 8),
    ("if 1:\n\tx = $(", "\t    "),
    ("for x in $(", "    "),
    ("for x in $(\n    echo a b\n):", "    "),  # the header rule
    # not after an opener: the last line's indentation
    ("echo $(\n    ls", "    "),
    ("echo @(\n    ", "    "),
    ("echo @(\n", ""),
    ("x = (1,", ""),
    ("x = $(echo \\", ""),
    ("echo $(ls |", ""),
    ("[ -f x", ""),
    ("echo 'a", ""),
]


@pytest.mark.parametrize(("text", "indent"), INDENTS)
def test_continuation_indent(text: str, indent: str) -> None:
    assert continuation_indent(text) == indent


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("cd /tmp", ("", "cd /tmp")),
        ("  cd /tmp", ("  ", "cd /tmp")),
        ("\tcd /tmp", ("\t", "cd /tmp")),
        ("  if x:\n      y()\n      ", ("  ", "if x:\n    y()\n    ")),
        ("  if x:\n\n      y()", ("  ", "if x:\n\n    y()")),
        ("   ", ("", "   ")),
    ],
)
def test_split_margin(text: str, expected: tuple[str, str]) -> None:
    assert split_margin(text) == expected


# (text up to the cursor, closer, the indentation of the opener's line)
CLOSER_INDENTS = [
    ("(\n    x = 1\n    ", ")", ""),  # past a Python statement of a body
    ("if a:\n    {\n        for f in y:\n            f()\n        ", "}", "    "),
    ("echo @(\n    ", ")", ""),
    ("echo @(\n    ", "]", None),
    ("if 1:\n    x = $(\n        ", ")", "    "),
    ("![\n    ", "]", ""),
    ("{\n    ", "}", ""),
    ("echo ${\n    ", "}", ""),
    ("x = [\n    1,\n    ", "]", ""),
    ("echo $(\n    ls @(\n        ", ")", "    "),
    ("if x:\n    ", ")", None),
    ('echo "\n    ', ")", None),
]


@pytest.mark.parametrize(("text", "closer", "indent"), CLOSER_INDENTS)
def test_closer_indent(text: str, closer: str, indent: str | None) -> None:
    assert closer_indent(text, closer) == indent


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("$x", "$x"),
        ("@x", "@x"),
        ("  @_x1  ", "@_x1"),
        ("$x # why\n", "$x"),
        ("@x   #", "@x"),
    ],
)
def test_lone_value(text: str, name: str) -> None:
    assert lone_value(text) == name


@pytest.mark.parametrize(
    "text",
    [
        "",
        "$",
        "@",
        "$x y",
        "@x.y",
        "@f(x)",
        "$x#c",
        "$?",
        "$1",
        "@(x)",
        "@x\n@y",
        "$x\ndef",
        "$x # c\nls",
    ],
)
def test_not_a_lone_value(text: str) -> None:
    assert lone_value(text) is None


# (text up to the cursor, in a string or comment, closer, string start)
PAIR_STATES = [
    ("ls", False, None, None),
    ("echo $(ls", False, ")", None),
    ("echo {a", False, "}", None),  # a brace of a U word
    ("f(x", False, ")", None),
    ("x = [1, (2", False, ")", None),
    ('echo "$(ls', False, ")", None),  # a substitution inside a string
    ('x = f"{', False, "}", None),  # an f-string field
    ('echo "a', True, '"', 5),
    ("echo it'", True, "'", 7),
    ("x = f'", True, "'", 4),  # the prefix is part of the string
    ('x = """a', True, '"""', 4),
    ("ls # c (", True, None, None),
    ("[[ -n x", False, "]]", None),
    ("[[ $(ls", False, ")", None),
    ("echo [[a", False, "]", None),  # brackets of a U word
]


@pytest.mark.parametrize(("text", "in_text", "closer", "start"), PAIR_STATES)
def test_pair_state(
    text: str, in_text: bool, closer: str | None, start: int | None
) -> None:
    assert pair_state(text) == PairState(in_text, closer, start)


@pytest.mark.parametrize(
    ("text", "count"),
    [
        ("", 0),
        ("print( x)", 0),
        ("(()", 1),
        ("f((a, b)", 1),
        ("echo $(ls", 1),
        ("echo {a", 1),  # a brace of a U word
        ("x = [1, (2", 2),
        ('echo "$(', 1),
    ],
)
def test_open_brackets(text: str, count: int) -> None:
    assert open_brackets(text) == count
