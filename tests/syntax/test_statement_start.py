"""Statement-start classification: the six rules of `syntax.starts`, in order (T2.3)."""

import pytest

from tests.syntax.helpers import scanned, show
from xoxo.syntax.nesting import levels
from xoxo.syntax.starts import ASSIGNMENT_HINT, classify_statement
from xoxo.syntax.tokens import Mode, Tok

MARKERS = {
    Tok.STMT_U, Tok.STMT_P, Tok.OPEN_U, Tok.OPEN_P, Tok.DECORATOR_AT,
    Tok.FILE_DEFAULT_P,
}  # fmt: skip


def marks(
    text: str, default: Mode = Mode.U, stop: int | None = None, *, errors: bool = False
) -> str:
    """Only the statement markers and sigils of ``text`` (and ERRORs on request),
    leaving out what the bodies of its subshells, groups and forms hold."""
    wanted = MARKERS | {Tok.ERROR} if errors else MARKERS
    tokens = scanned(text, default, stop).tokens
    module = (tokens[i] for i in levels(tokens)[0].indices)
    return " ".join(t.kind.name for t in module if t.kind in wanted)


# --- rule 1: `$ ` and `@ ` ---------------------------------------------------------

RULE_1 = [
    ("$ type ls", Mode.U, "STMT_U OPEN_U"),
    ("$ ls", Mode.P, "STMT_U OPEN_U"),
    ("$\tls", Mode.U, "STMT_U OPEN_U"),
    ("@ x = 1", Mode.U, "STMT_P OPEN_P"),
    ("@ ls", Mode.P, "STMT_P OPEN_P"),
    ("  $ ls", Mode.U, "STMT_U OPEN_U"),  # indented: Python by default, `$ ` wins
    ("$ a; $ b", Mode.U, "STMT_U OPEN_U STMT_U OPEN_U"),
    ("if x: $ ls", Mode.U, "STMT_P STMT_U OPEN_U"),
]


@pytest.mark.parametrize(("text", "default", "expected"), RULE_1)
def test_rule_1(text: str, default: Mode, expected: str) -> None:
    assert marks(text, default) == expected


def test_a_header_after_the_p_sigil() -> None:
    assert show("@ if True: $ echo hi").startswith(
        "STMT_P OPEN_P[@] PY[if] PY[True] HEADER_COLON[:] STMT_U OPEN_U[$]"
    )
    modes = [
        t.mode.name
        for t in scanned("@ for f in fs: $ echo @(f); echo x", Mode.U).tokens
        if t.kind in (Tok.STMT_P, Tok.STMT_U)
    ]
    assert modes == ["P", "U", "U"]


def test_an_async_header_after_the_p_sigil() -> None:
    result = scanned("@ async for x in g(): f(x)", Mode.U)
    assert [t.kind.name for t in result.tokens if t.kind is Tok.HEADER_COLON]


# The header that a statement start gives (rule 5's keyword, also after `@ `: T10.0a);
# `$ ` gives none; a `match` or `case` needs a subject (M10 review). The scanner turns
# `async` into the next word.
HEADERS = [
    ("if a:", "if"), ("@ if a:", "if"), ("@  for x in y:", "for"), ("@\tif a:", "if"),
    ("@ async for x in g():", "async"), ("@ x: int = 1", ""), ("@ ifx = 1", ""),
    ("@ x = 1", ""), ("$ if a:", ""), ("match x:", "match"), ("@ match x:", "match"),
    ("case 1:", "case"), ("match(x)", "match"), ("match: int = 1", ""),
    ("@ match: int = 1", ""), ("case : int = 1", ""),
]  # fmt: skip


@pytest.mark.parametrize(("text", "header"), HEADERS)
def test_the_header_of_a_statement_start(text: str, header: str) -> None:
    start = classify_statement(text, 0, Mode.U, eof_is_eol=True, first_in_file=False)
    assert start is not None and start.header == header


def test_open_form_tokens() -> None:
    assert show("$ type ls") == "STMT_U OPEN_U[$] W_TEXT[type] W_TEXT[ls]"
    assert show("@ x = 1") == "STMT_P OPEN_P[@] PY[x] PY[=] PY[1]"


# --- rules 2 and 3: `@@` and decorators --------------------------------------------

RULE_2_3 = [
    ("@deco", Mode.U, "STMT_P DECORATOR_AT"),
    ("@deco(1)\ndef f(): pass", Mode.U, "STMT_P DECORATOR_AT STMT_P STMT_P"),
    ("@(x)", Mode.U, "STMT_U"),  # a command whose name is a value
    ("@(x)", Mode.P, "STMT_P DECORATOR_AT"),
    ("@@", Mode.U, "FILE_DEFAULT_P"),
    ("@@  # P by default\nls", Mode.U, "FILE_DEFAULT_P STMT_P"),
    ("# c\n\n@@\nls", Mode.U, "FILE_DEFAULT_P STMT_P"),
    ("@@\n$ ls\nx", Mode.U, "FILE_DEFAULT_P STMT_U OPEN_U STMT_P"),
    ("@x", Mode.U, "STMT_P DECORATOR_AT"),
    ("@1", Mode.U, "STMT_U"),
    ("@ ", Mode.U, "STMT_P OPEN_P"),
    # `@ ` before a compound header (language reference, Statements: valid everywhere)
    ("@ if True: $ echo hi", Mode.U, "STMT_P OPEN_P STMT_U OPEN_U"),
    ("@ x: int = 1", Mode.U, "STMT_P OPEN_P"),
    ("@ ifx = 1", Mode.U, "STMT_P OPEN_P"),
]


@pytest.mark.parametrize(("text", "default", "expected"), RULE_2_3)
def test_rules_2_and_3(text: str, default: Mode, expected: str) -> None:
    assert marks(text, default) == expected


MISPLACED_FILE_DEFAULT = [
    ("ls\n@@", "STMT_U ERROR"),
    ("@@ ls", "ERROR STMT_U"),
    ("@@\n@@", "FILE_DEFAULT_P ERROR"),
    ("if x:\n    @@", "STMT_P ERROR"),
    ("ls; @@", "STMT_U ERROR"),
]


@pytest.mark.parametrize(("text", "expected"), MISPLACED_FILE_DEFAULT)
def test_file_default_only_alone_on_the_first_line(text: str, expected: str) -> None:
    assert marks(text, errors=True) == expected


def test_file_default_changes_following_statements() -> None:
    result = scanned("@@\nx\n")
    assert result.stack[0].stmt_default is Mode.P
    assert result.next_default is Mode.P


# --- rule 4: assignment (OPEN-1) ---------------------------------------------------

ASSIGNMENTS = [
    ("x = 5", "STMT_P"),
    ("x += 1", "STMT_P"),
    ("x //= 2", "STMT_P"),
    ("x **= 2", "STMT_P"),
    ("x >>= 2", "STMT_P"),
    ("x @= y", "STMT_P"),
    ("x |= y", "STMT_P"),
    ("$EDITOR = 'vim'", "STMT_P"),
    ('$EDITOR = "vim"', "STMT_P"),
    ('d["a b"] = 1', "STMT_P"),
    ("d['a'] += 1", "STMT_P"),
    ('d["k"] +=', "STMT_P"),
    ("ls = 1", "STMT_P"),
    ("x =\t5", "STMT_P"),
    ("x =", "STMT_P"),  # a whole text ends the line
    ("x =5", "STMT_U"),
    ("x= 5", "STMT_U"),
    ("x=5", "STMT_U"),  # an error once the statement ends (T2.5)
    ("x == 5", "STMT_U"),
    ("x <= 5", "STMT_U"),
    ("x ! = 5", "STMT_U"),
    ("$(a\nb) = 1", "STMT_U"),  # the look-ahead stops at the line end
    ("@(a\nb) = 1", "STMT_U"),
    ("test x = y", "STMT_U"),
    ("[ a = b ]", "STMT_U"),
    ("[[ a = b ]]", "STMT_U"),
    ("echo = >f", "STMT_P"),
    ("echo a = b", "STMT_U"),
    ("@(x) = 1", "STMT_P"),
]


@pytest.mark.parametrize(("text", "expected"), ASSIGNMENTS)
def test_rule_4(text: str, expected: str) -> None:
    assert marks(text) == expected


def test_assignment_look_ahead_needs_the_whole_operator() -> None:
    """OPEN-1: a prefix of the text cannot know yet (the declared exception)."""
    assert marks("x =", stop=3) == "STMT_U"
    assert marks("x = ", stop=4) == "STMT_P"
    assert marks("x", stop=1) == "STMT_U"


# Rule 6, the `![` and `!(` half: a first word that makes a process object.
PROCESS_FORMS = [
    ("![make]", Mode.U, "STMT_P"),
    ("$[make]", Mode.U, "STMT_P"),
    ("$[make |-e]", Mode.U, "STMT_P"),
    ("a; $[ls]", Mode.U, "STMT_U STMT_P"),
    ("echo $[ls]", Mode.U, "STMT_U"),
    ("!(make)", Mode.U, "STMT_P"),
    ("![make |-e].err.splitlines()", Mode.U, "STMT_P"),
    ("!(sleep 1).wait()", Mode.U, "STMT_P"),
    ("![ls] = 1", Mode.U, "STMT_P"),
    ("a; ![ls]", Mode.U, "STMT_U STMT_P"),
    ("! ls", Mode.U, "STMT_U"),  # an inverted pipeline is still Unix
    ("!ls", Mode.U, "STMT_U"),
    ("echo ![ls]", Mode.U, "STMT_U"),
    ("x = ![ls]", Mode.U, "STMT_P"),  # an assignment, as before
]


@pytest.mark.parametrize(("text", "default", "expected"), PROCESS_FORMS)
def test_rule_6_process_forms(text: str, default: Mode, expected: str) -> None:
    assert marks(text, default) == expected


# Rule 6, its `(` half: a first word that holds a `(` is a call.
CALLS = [
    ('print("hi")', Mode.U, "STMT_P"),
    ("os.getcwd()", Mode.U, "STMT_P"),
    ("obj.m(a, b)", Mode.U, "STMT_P"),
    ("x[0](1)", Mode.U, "STMT_P"),
    ('$PATH.append("/x")', Mode.U, "STMT_P"),
    ("f(x) |> str", Mode.U, "STMT_P"),
    ('print(\n"a")', Mode.U, "STMT_P"),  # the look-ahead stops at the line end
    ("print(", Mode.U, "STMT_P"),
    ("f (x)", Mode.U, "STMT_U"),  # the subshell error stays
    ("$(which python) -V", Mode.U, "STMT_U"),
    ("@(cmd) a", Mode.U, "STMT_U"),
    ("'f(x)'", Mode.U, "STMT_U"),
    ("f\\(x\\)", Mode.U, "STMT_U"),
    ("(cd src)", Mode.U, "STMT_U"),  # a subshell
    ("echo f(x)", Mode.U, "STMT_U"),  # not the first word: the U error
    ("os.getc", Mode.U, "STMT_U"),  # only the first word decides, and only at the `(`
    ("a; f(x)", Mode.U, "STMT_U STMT_P"),
]


@pytest.mark.parametrize(("text", "default", "expected"), CALLS)
def test_rule_6_calls(text: str, default: Mode, expected: str) -> None:
    assert marks(text, default) == expected


# After a `;` the next statement is of the mode of the one before.
AFTER_SEMICOLON = [
    ("@ x = 3; print(x)", Mode.U, "STMT_P OPEN_P STMT_P"),
    ("@ x = 3; ls", Mode.U, "STMT_P OPEN_P STMT_P"),
    ("import os; os.getcwd()", Mode.U, "STMT_P STMT_P"),
    ("ls; cd src", Mode.U, "STMT_U STMT_U"),
    ("x = 1; ls -la", Mode.U, "STMT_P STMT_P"),
    ("ls; x = 1; ls", Mode.U, "STMT_U STMT_P STMT_P"),
    ("if a: b(); c", Mode.U, "STMT_P STMT_P STMT_P"),
    ("if a:\n    $ make; echo done", Mode.U, "STMT_P STMT_U OPEN_U STMT_U"),
    ("@ x = 3; ls\nls", Mode.U, "STMT_P OPEN_P STMT_P STMT_U"),  # a line end resets
    ("  ls; ls", Mode.U, "STMT_P STMT_P"),
    # `&` ends a statement as `;` does (T36.9)
    ("ls & cd src", Mode.U, "STMT_U STMT_U"),
    ("ls & x = 1", Mode.U, "STMT_U STMT_P"),
    ("ls & x = 1; ls", Mode.U, "STMT_U STMT_P STMT_P"),
    ("if a:\n    $ make & echo done", Mode.U, "STMT_P STMT_U OPEN_U STMT_U"),
]


@pytest.mark.parametrize(("text", "default", "expected"), AFTER_SEMICOLON)
def test_the_mode_after_a_semicolon(text: str, default: Mode, expected: str) -> None:
    assert marks(text, default) == expected


def _method(name: str) -> str:
    return f"convert the captured output with a method: `![cmd |-o].{name}()`"


# (statement, the text of the error, the hint's first words)
ALIAS_ERRORS = [
    ("@thread echo hi", "echo hi", "run the command alone"),
    ("@unthread echo hi", "echo hi", "run the command alone"),
    ("@json curl x", "curl x", _method("json")),
    ("@jsonl cat x", "cat x", _method("jsonl")),
    ("@lines ls", "ls", _method("lines")),
    ("@path which sh", "which sh", _method("path")),
    ("@paths ls", "ls", _method("paths")),
    ("@yaml cat x", "cat x", _method("yaml")),
    ("@toml cat x", "cat x", _method("toml")),
    ("@xml cat x", "cat x", _method("xml")),
    ("@error_raise false", "false", "convert the output with a value pipe: `cmd |> f`"),
    ("@deco(1) x", "x", "convert the output with a value pipe: `cmd |> f`"),
    ("@a.b  x y # c", "x y # c", "convert the output with a value pipe: `cmd |> f`"),
]


@pytest.mark.parametrize(("text", "error", "hint"), ALIAS_ERRORS)
def test_decorator_aliases_are_an_error_with_a_hint(
    text: str, error: str, hint: str
) -> None:
    assert marks(text, errors=True) == "STMT_P DECORATOR_AT ERROR"
    (diagnostic,) = scanned(text).diagnostics
    assert diagnostic.message == "xonsh decorator aliases are not supported"
    assert (diagnostic.hint or "").startswith(hint)
    assert text[diagnostic.span.start : diagnostic.span.end] == error


@pytest.mark.parametrize(
    "text",
    [
        "@deco  # c",
        "@deco(1)",
        "@deco(1)  ",
        "@buttons[0].clicked",
        "@deco\ndef f(): pass",
        "@ x",  # rule 1: the P sigil
        "@(x)",
        "@deco(1",  # not closed on its line
        "@thread ",  # nothing after it yet
    ],
)
def test_decorators_that_are_not_aliases(text: str) -> None:
    assert "ERROR" not in marks(text, errors=True)


# (text, the keyword, the text of the error)
AT_KEYWORDS = [
    ("@if a: x()", "if", "@if"),
    ("@for x in y: f(x)", "for", "@for"),
    ("@import os", "import", "@import"),
    ("@if.x", "if", "@if"),
    ("@if", "if", "@if"),  # a complete text
    # after a header colon or a `;`: this message, not "a decorator starts its own line"
    ("for x in y: @if x: f(x)", "if", "@if"),
    ("x(); @import os", "import", "@import"),
]


@pytest.mark.parametrize(("text", "word", "error"), AT_KEYWORDS)
def test_at_before_a_keyword_needs_a_space(text: str, word: str, error: str) -> None:
    (diagnostic,) = scanned(text).diagnostics
    assert diagnostic.message == f"`@ ` needs a space before `{word}`"
    assert diagnostic.hint == f"`@ {word} …`"
    assert text[diagnostic.span.start : diagnostic.span.end] == error


@pytest.mark.parametrize(
    "text", ["@match x:", "@case", "@type", "@iffy", "@thread cmd", "@json curl x"]
)
def test_at_before_a_soft_keyword_or_name_is_unchanged(text: str) -> None:
    messages = [d.message for d in scanned(text).diagnostics]
    assert not any("needs a space" in m for m in messages)


# (statement, the target that is reported)
BAD_TARGETS = [
    ("a, b = 1, 2", "a, b"),
    ("d[a + b] = 1", "d[a + b]"),
    ("x: int = 1", "x: int"),
    ("x[0], y = 1, 2", "x[0], y"),
    ("self.a, self.b = 1, 2", "self.a, self.b"),
    ("d[a + b] += 1", "d[a + b]"),
    ("x: int =", "x: int"),
]


@pytest.mark.parametrize(("text", "target"), BAD_TARGETS)
def test_bad_assignment_targets_say_to_use_at(text: str, target: str) -> None:
    result = scanned(text)
    assert marks(text, errors=True) == "STMT_P ERROR"
    (diagnostic,) = result.diagnostics
    assert diagnostic.hint == ASSIGNMENT_HINT
    assert text[diagnostic.span.start : diagnostic.span.end] == target


# Rule 6 wins over the P2 error: a call in the first word makes the statement Python,
# whatever `=` follows (a keyword argument, an item assignment); Python reports errors.
@pytest.mark.parametrize(
    "text",
    [
        'print(1, 2, sep = "-")',
        "d[f(a), b] = 1",
        "f(a, b)$(x = $(ls)",
        "f(x, y = 1)",
    ],
)
def test_a_call_in_the_first_word_is_never_a_target_error(text: str) -> None:
    assert marks(text, errors=True) == "STMT_P"


@pytest.mark.parametrize(
    "text", ["a, b", "d[a + b]", "scp host: x", "x: int", "[ -f x ]", "echo a, b"]
)
def test_targets_without_assignment_are_commands(text: str) -> None:
    assert marks(text) == "STMT_U"


@pytest.mark.parametrize(
    "text",
    [
        "else: x = 1",
        "try: x = 1",
        "finally: x = 1",
        "x = 1\nelse: y = 2",
        "type: int = 1",
    ],
)
def test_a_keywords_colon_is_not_a_targets(text: str) -> None:
    """Found in M5: `else: x = 1` was reported as the target `else:` (rule 5 first)."""
    assert "ERROR" not in marks(text, errors=True)


def test_bad_target_is_only_an_error_in_u() -> None:
    assert marks("x: int = 1", default=Mode.P) == "STMT_P"
    assert marks("  a, b = 1, 2") == "STMT_P"  # an indented line is Python


# --- rule 5: statement keywords ----------------------------------------------------

KEYWORDS = [
    ("import json", "STMT_P"),
    ("if x:", "STMT_P"),
    ("if(x)", "STMT_P"),
    ("else:", "STMT_P"),
    ("try:", "STMT_P"),
    ("pass", "STMT_P"),
    ("pass; ls", "STMT_P STMT_P"),
    ("return\n", "STMT_P"),
    ("type ls", "STMT_P"),
    ("match x:", "STMT_P"),
    ("not x", "STMT_P"),
    ("True", "STMT_P"),
    ("lambda: 0", "STMT_P"),
    ("import-im6 -x", "STMT_U"),
    ("in.telnetd", "STMT_U"),
    ("as -o x.o x.s", "STMT_U"),
    ("and x", "STMT_U"),
    ("in x", "STMT_U"),
    ("or x", "STMT_U"),
    ("is x", "STMT_U"),
    ("if2 x", "STMT_U"),
    ("typed ls", "STMT_U"),
    ("importx", "STMT_U"),
    ("$ type ls", "STMT_U OPEN_U"),
    ("if.x", "STMT_U"),
    ("if", "STMT_P"),  # a whole text ends the line
]


@pytest.mark.parametrize(("text", "expected"), KEYWORDS)
def test_rule_5(text: str, expected: str) -> None:
    assert marks(text) == expected


def test_keyword_at_the_end_of_a_prefix_is_still_a_command() -> None:
    """While `if` is being typed it is a command name (completion, row 3)."""
    assert marks("if", stop=2) == "STMT_U"
    assert marks("if ", stop=3) == "STMT_P"


# (text, offset inside the first statement, its compound keyword)
HEADERS = [
    ("if x:", 4, "if"),
    ("else :", 5, "else"),
    ("async ", 6, "async"),
    ("async def f():", 11, "def"),
    ("x = 1", 4, ""),
    ("import x", 8, ""),
    ("while 1: x", 7, "while"),
    ("match x:", 7, "match"),
]


@pytest.mark.parametrize(("text", "stop", "header"), HEADERS)
def test_header_keyword_is_recorded(text: str, stop: int, header: str) -> None:
    frame = scanned(text, stop=stop).stack[-1]
    assert frame.header == header
    assert frame.in_header is bool(header)


# --- rule 6 and statement positions ------------------------------------------------

POSITIONS = [
    ("ls", Mode.U, "STMT_U"),
    ("ls", Mode.P, "STMT_P"),
    ("ls; import x", Mode.U, "STMT_U STMT_P"),
    ("ls; x = 1", Mode.U, "STMT_U STMT_P"),
    ("ls; @deco", Mode.U, "STMT_U STMT_P DECORATOR_AT"),
    ("ls\nx = 1\nls", Mode.U, "STMT_U STMT_P STMT_U"),
    ("if x: y", Mode.U, "STMT_P STMT_P"),
    ("if x: ls -la", Mode.U, "STMT_P STMT_P"),  # after a header colon: Python
    ("for f in files: $ wc -l", Mode.U, "STMT_P STMT_U OPEN_U"),
    ("if x:\n    ls\nls", Mode.U, "STMT_P STMT_P STMT_U"),
    ("if x:\n    $ ls\n    y = 1", Mode.U, "STMT_P STMT_U OPEN_U STMT_P"),
    ("  a; b", Mode.U, "STMT_P STMT_P"),  # after `;` the line's default
    (
        "echo a; for i in x: y",
        Mode.U,
        "STMT_U STMT_P STMT_P",
    ),  # T43: a compound after `;`
    ("x(); if a: y()", Mode.U, "STMT_P STMT_P STMT_P"),
    ("x(); @ if a: y()", Mode.U, "STMT_P STMT_P OPEN_P STMT_P"),
]


@pytest.mark.parametrize(("text", "default", "expected"), POSITIONS)
def test_positions(text: str, default: Mode, expected: str) -> None:
    assert marks(text, default) == expected


# --- after a header colon or a `;` (M9, T9.2) -----------------------------

# (text, message, the text under the error's span); the clauses, `case`, compound
# decorators and what follows a `match` header.
MISPLACED = [
    ("if a: else: b()", "`else` starts its own line", "else"),
    ("try: x(); except E: y()", "`except` starts its own line", "except"),
    ("if a: elif b: c()", "`elif` starts its own line", "elif"),
    ("if a: finally: b()", "`finally` starts its own line", "finally"),
    ("match x: case 1: f()", "the cases of `match` go on the next lines", "case"),
    ("match x: y()", "the cases of `match` go on the next lines", "y"),
    ("match x: $ ls", "the cases of `match` go on the next lines", "$"),
    ("for x in xs: case 1: f()", "`case` starts its own line", "case"),
    ("if a: @dec", "a decorator starts its own line", "@"),
    ("x(); @dec", "a decorator starts its own line", "@"),
    ("if a: @dec(1)", "a decorator starts its own line", "@"),
    # `@ ` before a header: the span is the keyword's (T10.0a)
    ("if a: @ else: b()", "`else` starts its own line", "else"),
    ("match x: @ f()", "the cases of `match` go on the next lines", "@"),
]


@pytest.mark.parametrize(("text", "message", "covered"), MISPLACED)
def test_a_statement_that_may_not_follow_a_colon_or_a_semicolon(
    text: str, message: str, covered: str
) -> None:
    diagnostics = scanned(text).diagnostics
    assert [(d.message, text[d.span.start : d.span.end]) for d in diagnostics] == [
        (message, covered)
    ]


def test_the_hint_of_a_clause_after_a_semicolon_says_to_drop_it() -> None:
    (diagnostic,) = scanned("if a: x(); else: y()").diagnostics
    assert diagnostic.hint == "drop the `;`, or start a new line"
    (diagnostic,) = scanned("if a: else: y()").diagnostics
    assert diagnostic.hint and "next line" in diagnostic.hint


# (text, the word in the message, the text under the error's span) for a Python word
# that starts a word of a `$ ` command that follows Python code on its line
# (T12.2 and T17.1).
PYTHON_WORDS = [
    ("if a: $ make else: echo no", "else", "else:"),
    ("if a: $ grep except f", "except", "except"),
    ("if a: ls |$ wc else:", "else", "else:"),
    ("if a: $ ls elif", "elif", "elif"),
    ("if a: $ ls finally:", "finally", "finally:"),
    ("if a: $ ls except*", "except*", "except*"),
    ("if a: x = 1; $ make else: echo", "else", "else:"),
    ("if $ echo and True: print(42)", "and", "and"),
    ("if $ echo and: print(42)", "and", "and"),  # the colon ends the header
    ("if $ grep -q else f: x()", "else", "else"),
    ("while $ echo or x: pass", "or", "or"),
    ("for f in $ ls in x: pass", "in", "in"),
    ("with $ echo as x: pass", "as", "as"),
    ("return $ echo not", "not", "not"),
    ("not $ echo is", "is", "is"),
    ("return $ echo if", "if", "if"),
    ("if a: $ echo and$(echo roid)", "and", "and"),
    ('if a: $ echo and"x"', "and", "and"),
    ("if a: $ and", "and", "and"),  # the command word too
    ("if a: $ echo and:", "and", "and:"),
    ("if a: $ echo a |$ cat and", "and", "and"),
    ("return $ echo a |$ cat and", "and", "and"),
    ("if a: x |$ cat and", "and", "and"),
]


@pytest.mark.parametrize(("text", "word", "covered"), PYTHON_WORDS)
def test_a_python_word_in_a_command_that_follows_python_code(
    text: str, word: str, covered: str
) -> None:
    diagnostics = scanned(text).diagnostics
    assert [(d.message, text[d.span.start : d.span.end]) for d in diagnostics] == [
        (
            f"`{word}` cannot be used unquoted in a `$ ` command that follows "
            "Python code on its line",
            covered,
        )
    ]
    hint = diagnostics[0].hint
    assert hint and "quote it, or write the command as `![…]`" in hint
    assert ("next line" in hint) == (
        word in {"else", "elif", "except", "except*", "finally"}
    )


NOT_PYTHON_WORDS = [
    "if a: $ echo 'else:'",
    'if a: $ echo "else:"',
    "if a: x = $(echo else:)",
    "if a: x = ![echo else]",
    "if a: $ (echo else)",
    "$ echo else:",
    "$ make else",
    "$ echo and",
    "x = 1; $ echo and",
    "x = $(echo and)",
    "if a: x = !(echo and)",
    "if a: x = @(y) and 1",
    "if a:\n    $ echo else",
    "if a: $ echo elsewhere",
    "if a: $ echo else.txt",
    "if a: $ echo android",
    "if a: $ find -and -not -or",
    "if a: $ echo x-and",
    "if a: $ echo \"and\" 'and'",
    'if $ echo "and": x()',
    "if a: $ type ls",  # other keywords are words
    "if a: $ echo pass",
    "return $ echo pass lambda for",
    "if $ echo with: x()",
    "$ echo a |$ cat and",
    "echo a |$ cat and",
    "@@\n$ echo and\nx = 1; $ echo and",
]


@pytest.mark.parametrize("text", NOT_PYTHON_WORDS)
def test_a_python_word_that_is_only_a_word(text: str) -> None:
    assert not scanned(text).diagnostics


NOT_MISPLACED = [
    "if a: x() else: y()",  # a clause after a statement (T12.2)
    "sleep 1 & for x in y: z()",  # the `&` error of review P5, no other
    "if a: case(x)", "if a: match(y)", "x = 1; match(y)", "if a: case = 1",
    "if a: match = {}", "if a: @ x()", "if a: @ if b: x()", "@ if a: $ ls", "if a: if b: x()", "with a: for b in c: d()",
    "else: for x in y: z()", "def f(): for x in y: yield x",
    "async def f(): async for x in g(): await x",
    "class A: def f(self): return 1", "case 1: if a: f()", "match x:\n    case 1: f()",
    "if a:\n    else: b()", "x = 1; y = 2", "if a: x = 1; y = 2",
    # a `match` or `case` without a subject is a name (M10 review): Python's annotations
    "match: int = 1", "x = 1; match: int = 2", "if a: case: int = 1", "@ match : int = 1",
]  # fmt: skip


@pytest.mark.parametrize("text", NOT_MISPLACED)
def test_what_may_follow_a_colon_or_a_semicolon(text: str) -> None:
    messages = [d.message for d in scanned(text).diagnostics]
    assert not any(
        "starts its own line" in m or "go on the next" in m for m in messages
    ), messages


def test_a_clause_on_its_own_line_is_not_misplaced_after_an_earlier_line() -> None:
    assert not scanned("if a: x()\nelse: y()\n").diagnostics


# A clause after a statement starts a statement of its own, with no separator token
# (T12.2): (text, the statement markers and header colons).
SP, HC = "STMT_P", "HEADER_COLON"
AFTER_STATEMENT = [
    ("if a: if b: x() else: y()", f"{SP} {HC} {SP} {HC} {SP} {SP} {HC} {SP}"),
    ("if a: v = 1 if c else 2 else: v = 0", f"{SP} {HC} {SP} {SP} {HC} {SP}"),
    (
        "try: x() except OSError as e: y() finally: z()",
        f"{SP} {HC} {SP} {SP} {HC} {SP} {SP} {HC} {SP}",
    ),
    ("if a: x(); y() else: z()", f"{SP} {HC} {SP} {SP} {SP} {HC} {SP}"),
    ("if a: x() else: for f in fs: g(f)", f"{SP} {HC} {SP} {SP} {HC} {SP} {HC} {SP}"),
    ("if a: f = lambda: 0 else: g()", f"{SP} {HC} {SP} {SP} {HC} {SP}"),
    ("if a: d = {1: 2} else: g()", f"{SP} {HC} {SP} {SP} {HC} {SP}"),
    ("if a: x(a, b else: c)", f"{SP} {HC} {SP}"),  # in brackets: not a clause
    ("if a: @ x() else: y()", f"{SP} {HC} {SP} {SP} {HC} {SP}"),
    ("if a: x |> f else: y()", f"{SP} {HC} {SP} {SP} {HC} {SP}"),
    ("x() else: y()", f"{SP}"),  # no header colon on the line: Python's
    ("if a: x()\nelse: y()", f"{SP} {HC} {SP} {SP} {HC} {SP}"),
    ("if a: x() else y", f"{SP} {HC} {SP}"),  # `else` without its colon
]


@pytest.mark.parametrize(("text", "expected"), AFTER_STATEMENT)
def test_a_clause_after_a_statement(text: str, expected: str) -> None:
    kinds = {Tok.STMT_P, Tok.STMT_U, Tok.HEADER_COLON}
    tokens = scanned(text).tokens
    assert " ".join(t.kind.name for t in tokens if t.kind in kinds) == expected
    assert not scanned(text).diagnostics


def test_the_clause_after_a_statement_has_no_separator_and_its_header() -> None:
    assert show("if a: x() else: y()") == (
        "STMT_P PY[if] PY[a] HEADER_COLON[:] STMT_P PY[x] PY_OPEN[(] PY_CLOSE[)] "
        "STMT_P PY[else] HEADER_COLON[:] STMT_P PY[y] PY_OPEN[(] PY_CLOSE[)]"
    )


def test_a_clause_after_a_statement_is_decided_on_its_line() -> None:
    # the header colon of an earlier line does not count
    assert show("if a:\n    x() else: y()").count("HEADER_COLON") == 1


BACKSLASH = [
    ("if a: \\\n  if b: x()", "STMT_P STMT_P STMT_P"),
    ("if a: \\\n  $ ls", "STMT_P STMT_U OPEN_U"),
    ("x = 1; \\\n y = 2", "STMT_P STMT_P"),
    ("if a: \\\n  for b in c: \\\n    $ ls", "STMT_P STMT_P STMT_U OPEN_U"),
]


@pytest.mark.parametrize(("text", "expected"), BACKSLASH)
def test_a_backslash_after_a_colon_or_a_semicolon_is_skipped(
    text: str, expected: str
) -> None:
    assert marks(text) == expected


def test_the_header_after_a_backslash_has_its_colon() -> None:
    kinds = [t.kind for t in scanned("if a: \\\n  if b: x()").tokens]
    assert kinds.count(Tok.HEADER_COLON) == 2
    assert Tok.INDENT not in kinds  # the continued line is not a line start


def test_a_backslash_that_is_not_after_a_colon_is_unchanged() -> None:
    assert marks("ls \\\n  -la") == "STMT_U"


# The mode of each statement of a nested line (94 (a)).
NESTED_MODES = [
    ("if a: for f in fs: $ wc -l @(f); echo done", "STMT_P STMT_P STMT_U OPEN_U STMT_U"),
    ("if $ test -d x: $ cd x; make", "STMT_P OPEN_U STMT_U OPEN_U STMT_U"),
    ("for f in fs: rm @(f)", "STMT_P STMT_P"),
    ("if a: x: int = 1", "STMT_P STMT_P"),
    ("if a: a, b = b, a", "STMT_P STMT_P"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), NESTED_MODES)
def test_the_mode_of_each_statement_of_a_nested_line(text: str, expected: str) -> None:
    assert marks(text, errors=True) == expected


# --- `export` and `local -x` (T59) -------------------------------------------------

DECLARATIONS = [
    # P in the `X = v` form: a blank before the `=`
    ("export X = 1", Mode.U, "STMT_P"),
    ("export X =v", Mode.U, "STMT_P"),
    ("local -x X = v", Mode.U, "STMT_P"),
    ("@ export X = 1", Mode.U, "STMT_P OPEN_P"),
    # else U words, whatever the default
    ("export X=word", Mode.P, "STMT_U"),
    ("export X", Mode.P, "STMT_U"),
    ("local -x X", Mode.P, "STMT_U"),
    ("local -x X=word", Mode.P, "STMT_U"),
    ("export A B=1", Mode.P, "STMT_U"),
    ("export X == 1", Mode.U, "STMT_U"),
    ("if a: export X", Mode.U, "STMT_P STMT_U"),
    ("( export X )", Mode.U, "STMT_U"),
    # not the statement: soft keywords
    ("export = 1", Mode.U, "STMT_P"),
    ("export += 1", Mode.U, "STMT_P"),
    ("local = 1", Mode.U, "STMT_P"),
    ("export(x)", Mode.U, "STMT_P"),
    ("local(x)", Mode.U, "STMT_P"),
    ("export.x()", Mode.U, "STMT_P"),
    ("exports x", Mode.P, "STMT_P"),
    ("export_x y", Mode.U, "STMT_U"),
    ("export if x else y", Mode.P, "STMT_P"),
    ("local in x", Mode.P, "STMT_P"),
    ("local", Mode.P, "STMT_P"),
    ("local", Mode.U, "STMT_U"),
    ("$ export X", Mode.U, "STMT_U OPEN_U"),
    ("$ local x", Mode.U, "STMT_U OPEN_U"),
    ("f && export X", Mode.U, "STMT_U"),
    # refused
    ("export", Mode.P, "STMT_U ERROR"),
    ("export -n X", Mode.U, "STMT_U ERROR"),
    ("local X = 1", Mode.U, "STMT_U ERROR"),
]


@pytest.mark.parametrize(("text", "default", "expected"), DECLARATIONS)
def test_export_and_local_x(text: str, default: Mode, expected: str) -> None:
    assert marks(text, default, errors=True) == expected


REFUSED = [
    ("export", "`export` alone: not implemented yet", None),
    ("export # all", "`export` alone: not implemented yet", None),
    ("export | grep X", "`export` alone: not implemented yet", None),
    ("export -n X", "`export -n` is not in the language", "`del $X`"),
    ("export -p", "`export` options: not implemented yet", None),
    ("local -r x", "`local` options: not implemented yet", None),
    ("local -x", "`local -x` needs a name", None),
    ("local X = 1", "an assignment already makes a local", "`X = 1`"),
    ("local X=1; ls", "an assignment already makes a local", "`X=1`"),
    ("local X", "an assignment already makes a local", "`X = …`"),
]


@pytest.mark.parametrize(("text", "message", "hint"), REFUSED)
def test_a_refused_export_or_local(text: str, message: str, hint: str | None) -> None:
    (diagnostic, *_) = scanned(text).diagnostics
    assert (diagnostic.message, diagnostic.hint) == (message, hint)


@pytest.mark.parametrize("text", ["export", "local -x", "local -", "local x"])
def test_a_prefix_may_still_grow(text: str) -> None:
    """While it is typed, the word is a command name or its argument."""
    result = scanned(text, stop=len(text))
    assert not any(t.kind is Tok.EXPORT for t in result.tokens)
