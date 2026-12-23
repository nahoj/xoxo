"""Bash forms get one message and one hint; near misses do not."""

import pytest

from xoxo.compiler import compile_xoxo
from xoxo.compiler.bash_forms import at_name_hint, extglob_hint
from xoxo.syntax import SourceFile, XoxoSyntaxError


def report(text: str) -> tuple[str, str | None, str]:
    """(message, hint, the source text under the span) of the error ``text`` raises."""
    with pytest.raises(XoxoSyntaxError) as raised:
        compile_xoxo(SourceFile("<t>", text), interactive=True)
    diagnostic = raised.value.diagnostic
    span = diagnostic.span
    return diagnostic.message, diagnostic.hint, text[span.start : span.end]


FOR = "bash's `for … do … done` is not xoxo"
WHILE = "bash's `while … do … done` is not xoxo"
IF = "bash's `if … then … fi` is not xoxo"
CASE = "bash's `case … esac` is not xoxo"
FUNCTION = "bash's function definition is not xoxo"
BACKQUOTE = "backquotes are reserved: command substitution is `$(…)`"
HEREDOC = "there are no heredocs"
LENGTH = "`${#NAME}` is bash's length"
TYPE = "`type` starts a Python type alias, not bash's lookup"
DOC = "(a triple-quoted string may span lines)"

ROWS = [
    # for
    ("for f in *; do echo $f; done", FOR, "for f in …: $ echo @(f)"),
    ("for x in a b c; do echo ${x}-1; done", FOR, "for x in …: $ echo @(x)-1"),
    ("for f in *; do\n    echo $f\ndone", FOR, "for f in …: $ …"),
    ("if x:\n    for f in *; do echo $f; done", FOR, "for f in …: $ echo @(f)"),
    ("x = 1; for f in $(ls); do echo $f; done", FOR, "for f in …: $ echo @(f)"),
    # a brace list
    ("for i in {1..3}", FOR, "for i in range(1, 4): $ …"),
    ("for i in {a,b}", FOR, "for i in …: $ …"),
    ("for i in {1..3}; do echo $i; done", FOR, "for i in range(1, 4): $ echo @(i)"),
    ("for i in {3..1}; do echo $i; done", FOR, "for i in …: $ echo @(i)"),
    ("for i in {01..3}", FOR, "for i in range(1, 4): $ …"),
    # a `[[ … ]]` is a command of xoxo: the hint offers it as it is (decision 165)
    ("if [[ $a < b ]]; then echo y; fi", IF, "if $ [[ $a < b ]]: …"),
    ("if [[ -f a && -f b ]]; then echo y; fi", IF, "if $ [[ -f a && -f b ]]: …"),
    ("if [[ $a == b* ]]; then echo y; fi", IF, "if $ [[ $a == b* ]]: …"),
    ('if [[ $a == "b*" ]]; then echo y; fi', IF, 'if $ [[ $a == "b*" ]]: …'),
    ("while [[ $a =~ b ]]", WHILE, "while $ [[ $a =~ b ]]: …"),
    # while
    ("while true; do echo hi; done", WHILE, "while $ true: …"),
    ("while [ -f x ]; do sleep 1; done", WHILE, "while $ test -f x: …"),
    ("if x:\n    while read l; do echo; done", WHILE, "while $ read l: …"),
    # if / elif
    ("if [ -f x ]; then echo y; fi", IF, "if $ test -f x: …"),
    ("if [[ -f x ]]; then echo y; fi", IF, "if $ [[ -f x ]]: …"),
    ("if grep -q a f; then echo y; fi", IF, "if $ grep -q a f: …"),
    ("if x:\n    if [ -d d ]; then ls; fi", IF, "if $ test -d d: …"),
    ("if x:\n    $ true\nelif [ -n y ]; then ls", IF, "elif $ test -n y: …"),
    ("x = 1; if [ -f x ]; then echo y; fi", IF, "if $ test -f x: …"),
    # case
    (
        "case $x in a) echo a;; esac",
        CASE,
        '`match x:` then `case "a": …` on the next lines',
    ),
    (
        'if x:\n    case "$mode" in fast) ls;; esac',
        CASE,
        '`match mode:` then `case "fast": …` on the next lines',
    ),
    # for / while / if / case over two lines (T15.0a)
    ("for f in *\ndo\n  echo $f\ndone", FOR, "for f in …: $ …"),
    (
        "x = 1\nif x:\n    for f in *\n    do\n        echo $f\n    done",
        FOR,
        "for f in …: $ …",
    ),
    ("for f in *\ndo echo $f; done", FOR, "for f in …: $ echo @(f)"),
    ("if x:\n    for f in *\n\n    do echo $f; done", FOR, "for f in …: $ echo @(f)"),
    ("while read l\ndo\n  echo\ndone", WHILE, "while $ read l: …"),
    (
        "if x:\n    while read l\n    do\n        echo\n    done",
        WHILE,
        "while $ read l: …",
    ),
    ("if [ -f x ]\nthen\n  echo y\nfi", IF, "if $ test -f x: …"),
    ("if x:\n    if grep -q a f\n    then echo y\n    fi", IF, "if $ grep -q a f: …"),
    ("if grep -q a f\nthen\n  echo y\nfi", IF, "if $ grep -q a f: …"),
    ("if x:\n    $ true\nelif [ -n y ]\nthen\n    ls", IF, "elif $ test -n y: …"),
    ("if [ -f x ]", IF, "if $ test -f x: …"),
    ("x = 1\nif [ -f x ]", IF, "if $ test -f x: …"),
    # a lone `for`/`while` header at the end of the source (T16.0c)
    ("for f in *", FOR, "for f in …: $ …"),
    ("for f in *.txt", FOR, "for f in …: $ …"),
    ("for f in a b c", FOR, "for f in …: $ …"),
    ("for f in src/*", FOR, "for f in …: $ …"),
    ("while read l", WHILE, "while $ read l: …"),
    ("x = 1\nfor f in *", FOR, "for f in …: $ …"),
    ("x = 1\nfor f in *.txt", FOR, "for f in …: $ …"),
    ("x = 1\nfor f in a b c", FOR, "for f in …: $ …"),
    ("x = 1\nwhile read l", WHILE, "while $ read l: …"),
    ("if x:\n    for f in *\n", FOR, "for f in …: $ …"),
    ("while [[ -n $x ]]", WHILE, "while $ [[ -n $x ]]: …"),
    ("if x:\n    while [ -f y ]", WHILE, "while $ test -f y: …"),
    (
        "case $x in\n  fast) ls;;\nesac",
        CASE,
        '`match x:` then `case "fast": …` on the next lines',
    ),
    (
        'if y:\n    case "$m" in\n        (a) ls;;\n        *) ls;;\n    esac',
        CASE,
        '`match m:` then `case "*": …` on the next lines',
    ),
    # for (( … )) (T15.0c)
    ("for (( i=0; i<3; i++ )); do echo $i; done", FOR, "for i in range(…): …"),
    ("for ((k = 1; k < 9; k++))\ndo\n  echo $k\ndone", FOR, "for k in range(…): …"),
    ("if x:\n    for ((;;)); do break; done", FOR, "for i in range(…): …"),
    ("x = 1\nfor (( n=2; n<5; n++ ))\ndo echo $n; done", FOR, "for n in range(…): …"),
    # functions
    ("function g() { echo hi; }", FUNCTION, "def g(): $ echo hi"),
    ("g() { echo hi; }", FUNCTION, "def g(): $ echo hi"),
    ("if x:\n    h() {\n        ls\n    }", FUNCTION, "def h(): $ …"),
    # backquotes
    ("echo `date`", BACKQUOTE, "$(date)"),
    ("x = 1; $ echo a `uname -r` b", BACKQUOTE, "$(uname -r)"),
    # heredocs
    ("cat <<EOF", HEREDOC, f'cat <<< """…"""  {DOC}'),
    ("if x:\n    $ cat <<-END", HEREDOC, f'$ cat <<< """…"""  {DOC}'),
    # ${#NAME}
    ("echo ${#HOME}", LENGTH, "@(len($HOME))"),
    ("x = 1; echo ${#PATH}", LENGTH, "@(len($PATH))"),
    # type
    ("type ls", TYPE, "`which ls` says what a name runs"),
    ("if x:\n    type -a git", TYPE, "`which git` says what a name runs"),
]


@pytest.mark.parametrize(("text", "message", "hint"), ROWS)
def test_bash_form(text: str, message: str, hint: str) -> None:
    assert report(text)[:2] == (message, hint)


def test_spans_are_the_bash_word() -> None:
    assert report("cat <<EOF")[2] == "<<EOF"
    assert report("echo ${#HOME}")[2] == "${#HOME}"
    assert report("type ls")[2] == "type"
    assert report("echo `date`")[2] == "`"


# A form inside a body gets the same report, on one line or on lines of its own.
IN_A_BODY = [
    ("type ls", TYPE, "`which ls` says what a name runs"),
    ("type -p ls", TYPE, "`which ls` says what a name runs"),
    ("for f in a b; do echo $f; done", FOR, "for f in …: $ echo @(f)"),
    ("if true; then echo a; fi", IF, "if $ true: …"),
    ("while true; do echo a; done", WHILE, "while $ true: …"),
]
BODIES = ["( {} )", "{{ {} }}", "$({})", "(\n  {}\n)", "{{\n  {}\n}}", "$(\n  {}\n)"]


@pytest.mark.parametrize("body", BODIES)
@pytest.mark.parametrize(("text", "message", "hint"), IN_A_BODY)
def test_bash_form_in_a_body(body: str, text: str, message: str, hint: str) -> None:
    assert report(body.format(text))[:2] == (message, hint)


BODY_ROWS = [
    ("x = $(type -p ls)", TYPE, "`which ls` says what a name runs"),
    ("echo a | ( echo b; type ls ) > f", TYPE, "`which ls` says what a name runs"),
    ("( (type ls) )", TYPE, "`which ls` says what a name runs"),
    ("( for f in *\ndo\n  echo $f\ndone )", FOR, "for f in …: $ …"),
    ("(\n  for f in *\n  do\n    echo $f\n  done\n)", FOR, "for f in …: $ …"),
    ("{\n  if [ -f x ]\n  then\n    echo y\n  fi\n}", IF, "if $ test -f x: …"),
    ("( g() { echo hi; } )", FUNCTION, "def g(): $ echo hi"),
    (
        "{\n  case $x in a) echo a;; esac\n}",
        CASE,
        '`match x:` then `case "a": …` on the next lines',
    ),
    # a pattern's `)` does not end the body
    *(
        (text, CASE, '`match x:` then `case "a": …` on the next lines')
        for text in (
            "( case $x in a) echo b;; esac )",
            "x = $(case $x in a) echo b;; esac)",
            "( case $x in a) echo b;; c) echo d;; esac ) > f",
            "( ls; case $x in a) echo $(date);; esac; ls )",
        )
    ),
]


@pytest.mark.parametrize(("text", "message", "hint"), BODY_ROWS)
def test_bash_form_in_a_body_as_written(text: str, message: str, hint: str) -> None:
    assert report(text)[:2] == (message, hint)


@pytest.mark.parametrize(
    "text",
    [
        "( x = foo bar )",
        "{ print(a b) }",
        "( x = 1; y = foo bar )",
        "( print(type ls) )",  # a Python bracket opens no body
        "x = [(type ls) b c]",
        "( d = {type ls} )",
    ],
)
def test_a_python_error_in_a_body_keeps_its_report(text: str) -> None:
    message, hint, _ = report(text)
    assert message.startswith("invalid syntax")
    assert hint is None


# Inputs that keep their old report, or compile.
NEAR_MISSES_COMPILE = [
    "x = 1; if x: $ echo then",
    "for f in fs: $ echo do",
    "$ echo for do done",
    "echo '$((1+2))'",
    'echo "a; then"',
    "type X = int",
    "type X[T] = list[T]",
    "for (x) in y: pass",
    "for f in fs:\n    pass\nthen = 1",
    "for i in {1, 2}:\n    pass",
]


@pytest.mark.parametrize("text", NEAR_MISSES_COMPILE)
def test_near_miss_still_compiles(text: str) -> None:
    compile_xoxo(SourceFile("<t>", text), interactive=True)


NEAR_MISSES_ERROR = [
    ("for f in : pass", "invalid syntax"),
    ("for f in fs\nx = 1", "expected ':'"),
    ("for f in fs", "expected ':'"),
    ("for f in $(ls)", None),
    ("for f in range(3)", "expected ':'"),
    ("while true", "expected ':'"),
    ("while x[0]", "expected ':'"),
    ("while not done", "expected ':'"),
    ("x = 1\nwhile not done", "expected ':'"),
    ("for f in *\nx = 1", None),
    ("if [a, b]", None),
    ("if x\nthence()", None),
    ("for ((x)) in y\nx = 1", None),
    ("while [ x ] :\n  pass\nx = [", None),
    ("case $x in\nesac\nfast) ls", "unexpected `)`"),
    ("x = 1\ncase $x in\nesac\nprint(1))", "unmatched `)`"),
    ("# case $x in\nfast) ls", "unexpected `)`"),
    ("if [ a ] and [ b ]", None),
    ("echo a(b", "`(` inside a word"),
    ("for f in fs: $ echo a; do (", None),
    ("echo 'a${#X}' )", None),
    ("(ls))", "unexpected `)`"),
    ("( echo case x in a) )", "unexpected `)`"),
]


@pytest.mark.parametrize(("text", "message"), NEAR_MISSES_ERROR)
def test_near_miss_keeps_its_report(text: str, message: str | None) -> None:
    got = report(text)[0]
    if message is not None:
        assert got == message
    assert not got.startswith("bash's")
    assert "heredoc" not in got and "backquote" not in got and "length" not in got


# --- a form that fails at run time: extended globs -------------------------------

EXTGLOB = [
    ("echo *.@(py|md)", "py"),
    ("echo *.@(py | md)", "md"),
    ("ls src/?.@(c|h)", "h"),
    ("rm [a-c]@(x|y)", "y"),
    ("echo *.@(a|b|c)", "b"),
]


@pytest.mark.parametrize(("line", "name"), EXTGLOB)
def test_extglob_gets_a_hint(line: str, name: str) -> None:
    hint = extglob_hint(line, name)
    assert hint is not None
    assert "`*.{py,md}`" in hint


NOT_AN_EXTGLOB = [
    ("echo a@(b|c)", "b"),  # no glob character in the word
    ("echo *.@(py|md)", "other"),  # the missing name is not an alternative
    ("echo *.@(py)", "py"),  # no alternation
    ("print(x|y)", "x"),  # not an `@(…)` form
    ("echo *.@(f(x)|md)", "x"),  # a call, not a list of names
]


@pytest.mark.parametrize(("line", "name"), NOT_AN_EXTGLOB)
def test_other_name_errors_get_no_extglob_hint(line: str, name: str) -> None:
    assert extglob_hint(line, name) is None


AT_NAME = [
    ("echo @x", "x", True),
    ("echo 'a'@x", "x", True),
    ("echo @x(1)", "x", True),
    ("echo user@x", "x", False),
    ("echo @(x)", "x", False),
    ("echo @xy", "x", False),
    ("echo @x", "y", False),
]


@pytest.mark.parametrize(("line", "name", "hinted"), AT_NAME)
def test_at_name_gets_a_hint(line: str, name: str, hinted: bool) -> None:
    hint = at_name_hint(line, name)
    assert (hint is not None) == hinted
    assert hint is None or f"`'@{name}'`" in hint


# A command in a block that is not valid Python: Python's message plus the `$ ` hint.
COMMAND_HINT = "prefix with `$ ` to run it as a command"
COMMAND_ROWS = [
    "for i in range(2): echo hi",
    "for i in range(2):\n    echo $HOME",
    # in a body, where only `@ ` and `$ ` carry over `;` (decision 208)
    '( for f in g"*.py": print(f); echo done )',
    "x = $(if True: echo a)",
    "{ @ x = 1; echo a b }",
    "echo $( ( for f in x: echo a ) )",
    "if x:\n    git status",
    "def f():\n    apt-get install x",
    "@@\necho hi",
    "for i in range(2): a = 1; cd ..",
    "for d in ds: grep -r foo .",
    "for d in ds: rm -rf build",
    "for d in ds: ./run.sh x",
    # a subshell or a group, which is Python's in a block
    "def f():\n    ( echo a )",
    "def f():\n    ( y = 2; echo $y )",
    "if x: ( cd d; ls ) | cat",
    "if x:\n    { echo a; ls; } > f",
    "x = 1  # (a note\nfor i in range(2): echo hi",  # a comment's bracket is not open
]

PYTHON_ONLY_ROWS = [
    "x = foo bar",
    "print(a b)",
    "f(a,\n  b c)",
    "d = {1: foo bar}",
    "lambda: foo bar",
    "if x:\n    (a - b, c d); y = 1",
]


@pytest.mark.parametrize("text", COMMAND_ROWS)
def test_a_command_in_a_block_gets_the_dollar_hint(text: str) -> None:
    message, hint, _ = report(text)
    assert message.startswith("invalid syntax")
    assert hint == COMMAND_HINT


@pytest.mark.parametrize("text", PYTHON_ONLY_ROWS)
def test_python_errors_keep_no_hint(text: str) -> None:
    message, hint, _ = report(text)
    assert message.startswith("invalid syntax")
    assert hint is None


def test_a_bash_for_keeps_its_own_message() -> None:
    message, hint, _ = report("for f in *; do echo $f; done")
    assert message == FOR
    assert hint != COMMAND_HINT
