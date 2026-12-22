"""Everything inside a U word (T2.4): escapes, quotes, `$` forms, command-position forms."""

import pytest

from tests.syntax.helpers import frames, modes, scanned, show
from xoxo.syntax.tokens import Tok

S = "STMT_U"

ESCAPES = [
    ("a\\ b", f"{S} W_TEXT[a] W_ESC[\\ ] W_TEXT[b]"),
    ("\\*.py", f"{S} W_ESC[\\*] W_TEXT[.py]"),
    ("echo \\$HOME", f"{S} W_TEXT[echo] W_ESC[\\$] W_TEXT[HOME]"),
    ("echo \\@(x)", f"{S} W_TEXT[echo] W_ESC[\\@] ERROR[(x)]"),
    ("echo \\;", f"{S} W_TEXT[echo] W_ESC[\\;]"),
    ("echo \\\\", f"{S} W_TEXT[echo] W_ESC[\\\\]"),
    ("echo \\'\\\"", f"{S} W_TEXT[echo] W_ESC[\\'] W_ESC[\\\"]"),
    ("echo \\# \\! \\~ \\{ \\}",
     f"{S} W_TEXT[echo] W_ESC[\\#] W_ESC[\\!] W_ESC[\\~] W_ESC[\\{{] W_ESC[\\}}]"),
    ("echo \\< \\> \\| \\&", f"{S} W_TEXT[echo] W_ESC[\\<] W_ESC[\\>] W_ESC[\\|] W_ESC[\\&]"),
    # any ASCII character but a letter or a digit
    ("echo \\. \\- \\,", f"{S} W_TEXT[echo] W_ESC[\\.] W_ESC[\\-] W_ESC[\\,]"),
    # before a letter, a digit or non-ASCII the backslash stays
    ("echo \\é\\1", f"{S} W_TEXT[echo] W_TEXT[\\é\\1]"),
    ("rg \\bfoo\\b src", f"{S} W_TEXT[rg] W_TEXT[\\bfoo\\b] W_TEXT[src]"),
    ("echo a\\nb", f"{S} W_TEXT[echo] W_TEXT[a\\nb]"),
    ("echo \\", f"{S} W_TEXT[echo] CONT[\\]"),
    ("echo a\\\nb", f"{S} W_TEXT[echo] W_TEXT[a] CONT[\\\\n] W_TEXT[b]"),
    ("echo a \\\n b", f"{S} W_TEXT[echo] W_TEXT[a] CONT[\\\\n] W_TEXT[b]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), ESCAPES)
def test_escapes(text: str, expected: str) -> None:
    assert show(text) == expected


def test_backslash_newline_joins_the_word() -> None:
    tokens = scanned("a\\\nb c").tokens
    spaces = [(t.kind.name, t.space_before) for t in tokens if t.kind is not Tok.STMT_U]
    assert spaces == [
        ("W_TEXT", True), ("CONT", False), ("W_TEXT", False), ("W_TEXT", True)
    ]  # fmt: skip


QUOTES = [
    ("echo 'a b'", f"{S} W_TEXT[echo] W_SQ['a b']"),
    ("echo ''", f"{S} W_TEXT[echo] W_SQ['']"),
    ("echo 'a\nb'", f"{S} W_TEXT[echo] W_SQ['a\\nb']"),
    ("echo '$x \\n \"'", f"{S} W_TEXT[echo] W_SQ['$x \\n \"']"),
    ("echo '''a'b\n'''", f"{S} W_TEXT[echo] W_TSQ['''a'b\\n''']"),
    ("echo a'b'c", f"{S} W_TEXT[echo] W_TEXT[a] W_SQ['b'] W_TEXT[c]"),
    ("echo 'a''b'", f"{S} W_TEXT[echo] W_SQ['a'] W_SQ['b']"),
    ("echo \"a $x b\"",
     f'{S} W_TEXT[echo] DQ_OPEN["] DQ_TEXT[a ] VAR[$x] DQ_TEXT[ b] DQ_CLOSE["]'),
    ('echo ""', f'{S} W_TEXT[echo] DQ_OPEN["] DQ_CLOSE["]'),
    ('echo "${HOME}/x"',
     f'{S} W_TEXT[echo] DQ_OPEN["] VAR_BRACED[${{HOME}}] DQ_TEXT[/x] DQ_CLOSE["]'),
    ('echo "${X:-d}$?"',
     f'{S} W_TEXT[echo] DQ_OPEN["] VAR_DEFAULT[${{X:-d}}] STATUS[$?] DQ_CLOSE["]'),
    ('echo "\\\\ \\" \\$ \\@"',
     f'{S} W_TEXT[echo] DQ_OPEN["] DQ_ESC[\\\\] DQ_TEXT[ ] DQ_ESC[\\"] DQ_TEXT[ ] '
     'DQ_ESC[\\$] DQ_TEXT[ ] DQ_ESC[\\@] DQ_CLOSE["]'),
    ('echo "\\bfoo \\d+"', f'{S} W_TEXT[echo] DQ_OPEN["] DQ_TEXT[\\bfoo \\d+] DQ_CLOSE["]'),
    ('echo "a $"', f'{S} W_TEXT[echo] DQ_OPEN["] DQ_TEXT[a $] DQ_CLOSE["]'),
    ('echo "a$ b $"', f'{S} W_TEXT[echo] DQ_OPEN["] DQ_TEXT[a$ b $] DQ_CLOSE["]'),
    ('echo "@x a@b"', f'{S} W_TEXT[echo] DQ_OPEN["] DQ_TEXT[@x a@b] DQ_CLOSE["]'),
    ('echo "a\nb"', f'{S} W_TEXT[echo] DQ_OPEN["] DQ_TEXT[a\\nb] DQ_CLOSE["]'),
    ('echo "a\\\nb"',
     f'{S} W_TEXT[echo] DQ_OPEN["] DQ_TEXT[a] DQ_ESC[\\\\n] DQ_TEXT[b] DQ_CLOSE["]'),
    ('echo """a "b" c"""',
     f'{S} W_TEXT[echo] DQ_OPEN["""] DQ_TEXT[a "b" c] DQ_CLOSE["""]'),
    ('echo """a""b\n$x"""',
     f'{S} W_TEXT[echo] DQ_OPEN["""] DQ_TEXT[a""b\\n] VAR[$x] DQ_CLOSE["""]'),
    ('echo "a"b', f'{S} W_TEXT[echo] DQ_OPEN["] DQ_TEXT[a] DQ_CLOSE["] W_TEXT[b]'),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), QUOTES)
def test_quotes(text: str, expected: str) -> None:
    assert show(text) == expected


NESTED = [
    ('echo "$(ls)"',
     f'{S} W_TEXT[echo] DQ_OPEN["] SUBST_OPEN[$(] {S} W_TEXT[ls] CLOSE[)] DQ_CLOSE["]'),
    ('echo "n=@(len(x))"',
     f'{S} W_TEXT[echo] DQ_OPEN["] DQ_TEXT[n=] PSUBST_OPEN[@(] PY[len] PY_OPEN[(] PY[x] '
     'PY_CLOSE[)] CLOSE[)] DQ_CLOSE["]'),
    ('echo "$(git log -1 --format="%h")"',
     f'{S} W_TEXT[echo] DQ_OPEN["] SUBST_OPEN[$(] {S} W_TEXT[git] W_TEXT[log] W_TEXT[-1] '
     'W_TEXT[--format=] DQ_OPEN["] DQ_TEXT[%h] DQ_CLOSE["] CLOSE[)] DQ_CLOSE["]'),
    ("echo $(ls)x", f"{S} W_TEXT[echo] SUBST_OPEN[$(] {S} W_TEXT[ls] CLOSE[)] W_TEXT[x]"),
    ("echo @(a)@(b)",
     f"{S} W_TEXT[echo] PSUBST_OPEN[@(] PY[a] CLOSE[)] PSUBST_OPEN[@(] PY[b] CLOSE[)]"),
    ("echo $(echo $(ls))",
     f"{S} W_TEXT[echo] SUBST_OPEN[$(] {S} W_TEXT[echo] SUBST_OPEN[$(] {S} W_TEXT[ls] CLOSE[)] "
     "CLOSE[)]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), NESTED)
def test_nested_forms(text: str, expected: str) -> None:
    assert show(text) == expected


DOLLAR = [
    ("echo $HOME", f"{S} W_TEXT[echo] VAR[$HOME]"),
    ("echo $_a1", f"{S} W_TEXT[echo] VAR[$_a1]"),
    ("echo $HOME/bin", f"{S} W_TEXT[echo] VAR[$HOME] W_TEXT[/bin]"),
    ("echo x$A$B", f"{S} W_TEXT[echo] W_TEXT[x] VAR[$A] VAR[$B]"),
    ("echo ${HOME}", f"{S} W_TEXT[echo] VAR_BRACED[${{HOME}}]"),
    ("echo ${HOME:-/tmp}", f"{S} W_TEXT[echo] VAR_DEFAULT[${{HOME:-/tmp}}]"),
    ("echo ${HOME:-}", f"{S} W_TEXT[echo] VAR_DEFAULT[${{HOME:-}}]"),
    ("echo $?", f"{S} W_TEXT[echo] STATUS[$?]"),
    ("echo $(ls)", f"{S} W_TEXT[echo] SUBST_OPEN[$(] {S} W_TEXT[ls] CLOSE[)]"),
    ("$HOME/bin/x", f"{S} VAR[$HOME] W_TEXT[/bin/x]"),
]


@pytest.mark.parametrize(("text", "expected"), DOLLAR)
def test_dollar_forms(text: str, expected: str) -> None:
    assert show(text) == expected


# `$` followed by anything else outside quotes is an error.
BAD_DOLLAR = [
    ("echo $", "ERROR[$]"),
    ("echo $ x", "ERROR[$] W_TEXT[x]"),
    ("echo $1", "ERROR[$] W_TEXT[1]"),
    ("echo $-", "ERROR[$] W_TEXT[-]"),
    ("echo a$", "W_TEXT[a] ERROR[$]"),
    ("echo ${", "ERROR[${]"),
    ("echo ${}", "ERROR[${}]"),
    ("echo ${a b}", "ERROR[${a] W_TEXT[b}]"),
    ("echo ${A:-a b}", "ERROR[${A:-a] W_TEXT[b}]"),
    ("echo ${A/x}", "ERROR[${A] W_TEXT[/x}]"),
    ("echo ${A:}", "ERROR[${A:}]"),
    ("echo ${A", "ERROR[${A]"),
]


@pytest.mark.parametrize(("text", "tail"), BAD_DOLLAR)
def test_bad_dollar(text: str, tail: str) -> None:
    assert show(text) == f"{S} W_TEXT[echo] {tail}"
    assert scanned(text).diagnostics


def test_dollar_hint() -> None:
    (diagnostic,) = scanned("echo $ x").diagnostics
    assert diagnostic.hint == "write `\\$` or quote it"


# A prefix of the text may still become a variable.
PREFIX_FORMS = [
    ("echo $", 6, "VAR[$]"),
    ("echo $HO", 8, "VAR[$HO]"),
    ("echo ${", 7, "VAR_BRACED[${]"),
    ("echo ${HO", 9, "VAR_BRACED[${HO]"),
    ("echo ${HOME:", 12, "VAR_DEFAULT[${HOME:]"),
    ("echo ${HOME:-", 13, "VAR_DEFAULT[${HOME:-]"),
    ("echo ${HOME:-/t", 15, "VAR_DEFAULT[${HOME:-/t]"),
    ('echo "$HO', 10, 'DQ_OPEN["] VAR[$HO]'),
    ('echo "${HO', 11, 'DQ_OPEN["] VAR_BRACED[${HO]'),
    ('echo "$', 7, 'DQ_OPEN["] VAR[$]'),
    ('echo "a $', 9, 'DQ_OPEN["] DQ_TEXT[a ] VAR[$]'),
    ('echo """a $', 11, 'DQ_OPEN["""] DQ_TEXT[a ] VAR[$]'),
]


@pytest.mark.parametrize(("text", "stop", "tail"), PREFIX_FORMS)
def test_variable_being_typed(text: str, stop: int, tail: str) -> None:
    assert show(text, stop=stop) == f"{S} W_TEXT[echo] {tail}"


def test_variable_names_in_tokens() -> None:
    values = [t.value for t in scanned("$A ${B} ${C:-x} $?").tokens if t.value]
    assert values == ["A", "B", "C"]


GLUED_PREFIXES = [
    'echo f"x"', "echo r'x'", 'echo rb"x"', "echo Rb'x'", "echo u'x'", "echo fr'x'",
    "echo t'x'",
]  # fmt: skip
GLUED_PATH_PREFIXES = [
    'echo p"x"', "echo pr'x'", 'echo rp"x"', 'echo pf"x"', 'echo Rp"x"', 'echo prf"x"',
    "echo frp'x'",
]  # fmt: skip


@pytest.mark.parametrize("text", GLUED_PREFIXES)
def test_string_prefix_glued_to_a_quote_is_an_error(text: str) -> None:
    result = scanned(text)
    (diagnostic,) = result.diagnostics
    assert text[diagnostic.span.start : diagnostic.span.end] == text[5:-3].rstrip("'\"")
    word = text[5:-3].rstrip("'\"")
    assert diagnostic.hint == (
        f'use `@(f"…")` for a Python string, or for the text, quote the letters: `\'{word}\'"…"`'
    )


@pytest.mark.parametrize("text", GLUED_PATH_PREFIXES)
def test_p_prefix_glued_to_a_quote_is_an_error_with_its_own_hint(text: str) -> None:
    (diagnostic,) = scanned(text).diagnostics
    word = text[5:-3].rstrip("'\"")
    assert diagnostic.hint == (
        f'use `@(p"…")` for a path, or for the text, quote the letters: `\'{word}\'"…"`'
    )
    assert diagnostic.message.endswith(
        "before a quote is not a string prefix in a word"
    )


NOT_PREFIXES = [
    'echo abc"x"',
    'echo "f"x',
    "echo a-f'x'",
    "echo f 'x'",
    "echo bar'x'",
    'echo P"x"',
    'echo pb"x"',
    'echo pp"x"',
]


@pytest.mark.parametrize("text", NOT_PREFIXES)
def test_other_text_before_a_quote_is_fine(text: str) -> None:
    assert not scanned(text).diagnostics


COMMENTS = [
    ("a #c", f"{S} W_TEXT[a] COMMENT[#c]"),
    ("a#c d#", f"{S} W_TEXT[a#c] W_TEXT[d#]"),
    ("a | #c", f"{S} W_TEXT[a] PIPE[|] COMMENT[#c]"),
    (
        'a "# no" # yes',
        f'{S} W_TEXT[a] DQ_OPEN["] DQ_TEXT[# no] DQ_CLOSE["] COMMENT[# yes]',
    ),
    ("a 'x'#c", f"{S} W_TEXT[a] W_SQ['x'] W_TEXT[#c]"),
    # an escaped blank does not end the word: found by the quoting round trip (T4.5)
    ("a\\ #c", f"{S} W_TEXT[a] W_ESC[\\ ] W_TEXT[#c]"),
    ("a b\\ #c d", f"{S} W_TEXT[a] W_TEXT[b] W_ESC[\\ ] W_TEXT[#c] W_TEXT[d]"),
]


@pytest.mark.parametrize(("text", "expected"), COMMENTS)
def test_comment_only_at_word_start(text: str, expected: str) -> None:
    assert show(text) == expected


BRACES = [
    ("echo {a,b}", f"{S} W_TEXT[echo] W_TEXT[{{a,b}}]"),
    ("echo x{a,b}y", f"{S} W_TEXT[echo] W_TEXT[x{{a,b}}y]"),
    ("echo {1..5}", f"{S} W_TEXT[echo] W_TEXT[{{1..5}}]"),
    ("echo {a..e}", f"{S} W_TEXT[echo] W_TEXT[{{a..e}}]"),
    ("echo {a,}", f"{S} W_TEXT[echo] W_TEXT[{{a,}}]"),
    ("echo {}", f"{S} W_TEXT[echo] W_TEXT[{{}}]"),
    ("echo {x}", f"{S} W_TEXT[echo] W_TEXT[{{x}}]"),
    ("echo HEAD@{1}", f"{S} W_TEXT[echo] W_TEXT[HEAD@{{1}}]"),
    ("find . -exec rm {} \\;",
     f"{S} W_TEXT[find] W_TEXT[.] W_TEXT[-exec] W_TEXT[rm] W_TEXT[{{}}] W_ESC[\\;]"),
    ("echo ${HOME}", f"{S} W_TEXT[echo] VAR_BRACED[${{HOME}}]"),
    ("echo a{,b", f"{S} W_TEXT[echo] W_TEXT[a{{,b]"),
    ("echo {$X,y}", f"{S} W_TEXT[echo] W_TEXT[{{] VAR[$X] W_TEXT[,y}}]"),
    ('echo {a,"b c"}', f'{S} W_TEXT[echo] W_TEXT[{{a,] DQ_OPEN["] DQ_TEXT[b c] DQ_CLOSE["] W_TEXT[}}]'),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), BRACES)
def test_braces_are_plain_text(text: str, expected: str) -> None:
    """The scanner has no brace token: the parser reads the braces."""
    assert show(text) == expected
    assert not scanned(text).diagnostics


PARENS = [
    ("echo a(b)", f"{S} W_TEXT[echo] W_TEXT[a] ERROR[(b)]"),
    ("echo (x)", f"{S} W_TEXT[echo] ERROR[(] W_TEXT[x] ERROR[)]"),
    # glob qualifiers: `(…)` glued to the end of a word (T37)
    ("echo *(.)", f"{S} W_TEXT[echo] W_TEXT[*] GLOB_QUAL[(.)]"),
    ("echo *(.n) x", f"{S} W_TEXT[echo] W_TEXT[*] GLOB_QUAL[(.n)] W_TEXT[x]"),
    ("echo *(^-@)", f"{S} W_TEXT[echo] W_TEXT[*] GLOB_QUAL[(^-@)]"),
    (
        "echo f(N);ls",
        f"{S} W_TEXT[echo] W_TEXT[f] GLOB_QUAL[(N)] SEMI[;] {S} W_TEXT[ls]",
    ),
    ("echo f(N)|cat", f"{S} W_TEXT[echo] W_TEXT[f] GLOB_QUAL[(N)] PIPE[|] W_TEXT[cat]"),
    ("echo f(N)>o", f"{S} W_TEXT[echo] W_TEXT[f] GLOB_QUAL[(N)] REDIR[>] W_TEXT[o]"),
    (
        "echo $(ls f(N))",
        f"{S} W_TEXT[echo] SUBST_OPEN[$(] {S} W_TEXT[ls] W_TEXT[f] GLOB_QUAL[(N)] CLOSE[)]",
    ),
    (
        'echo "a"(N)',
        f'{S} W_TEXT[echo] DQ_OPEN["] DQ_TEXT[a] DQ_CLOSE["] GLOB_QUAL[(N)]',
    ),
    ("echo $X(N)", f"{S} W_TEXT[echo] VAR[$X] GLOB_QUAL[(N)]"),
    ("echo *.{a,b}(N)", f"{S} W_TEXT[echo] W_TEXT[*.{{a,b}}] GLOB_QUAL[(N)]"),
    ("echo f(N", f"{S} W_TEXT[echo] W_TEXT[f] ERROR[(] W_TEXT[N]"),
    ("echo f(N)x", f"{S} W_TEXT[echo] W_TEXT[f] ERROR[(] W_TEXT[N] ERROR[)] W_TEXT[x]"),
    ("echo f(x)", f"{S} W_TEXT[echo] W_TEXT[f] ERROR[(x)]"),
    ("echo f(a|b)", f"{S} W_TEXT[echo] W_TEXT[f] ERROR[(a|b)]"),
    ("echo f()", f"{S} W_TEXT[echo] W_TEXT[f] ERROR[(] ERROR[)]"),
    ("(cd x)", f"{S} SUBSHELL_OPEN[(] {S} W_TEXT[cd] W_TEXT[x] CLOSE[)]"),
    (
        "( (a) )",
        f"{S} SUBSHELL_OPEN[(] {S} SUBSHELL_OPEN[(] {S} W_TEXT[a] CLOSE[)] CLOSE[)]",
    ),
    # `((…))` is bash's arithmetic: an error over the whole form
    (
        "((a))",
        f"{S} SUBSHELL_OPEN[(] {S} SUBSHELL_OPEN[(] {S} W_TEXT[a] CLOSE[)] ERROR[((a))] CLOSE[)]",
    ),
]


@pytest.mark.parametrize(("text", "expected"), PARENS)
def test_parens(text: str, expected: str) -> None:
    assert show(text) == expected


AT = [
    ("ssh user@host", f"{S} W_TEXT[ssh] W_TEXT[user@host]"),
    ("git log HEAD@{1}", f"{S} W_TEXT[git] W_TEXT[log] W_TEXT[HEAD@{{1}}]"),
    ("echo a@ b", f"{S} W_TEXT[echo] W_TEXT[a@] W_TEXT[b]"),
    ("@(build) clean",
     f"{S} PSUBST_OPEN[@(] PY[build] CLOSE[)] W_TEXT[clean]"),
    ("echo @(x)y", f"{S} W_TEXT[echo] PSUBST_OPEN[@(] PY[x] CLOSE[)] W_TEXT[y]"),
    # `@name` and `@name(args)` (T36.1): the tokens of `@(…)`, the `@` alone as opener
    # and a zero-width CLOSE at the end of the form
    ("echo @x", f"{S} W_TEXT[echo] PSUBST_OPEN[@] PY[x] CLOSE"),
    ("echo @x y", f"{S} W_TEXT[echo] PSUBST_OPEN[@] PY[x] CLOSE W_TEXT[y]"),
    ("echo @f(a, b)",
     f"{S} W_TEXT[echo] PSUBST_OPEN[@] PY[f] PY_OPEN[(] PY[a] PY[,] PY[b] PY_CLOSE[)] "
     "CLOSE"),
    ("echo @f(a(1))\"x\"",
     f"{S} W_TEXT[echo] PSUBST_OPEN[@] PY[f] PY_OPEN[(] PY[a] PY_OPEN[(] PY[1] "
     'PY_CLOSE[)] PY_CLOSE[)] CLOSE DQ_OPEN["] DQ_TEXT[x] DQ_CLOSE["]'),
    ('echo @d"/o"',
     f'{S} W_TEXT[echo] PSUBST_OPEN[@] PY[d] CLOSE DQ_OPEN["] DQ_TEXT[/o] DQ_CLOSE["]'),
    ("echo 'a'@d",
     f"{S} W_TEXT[echo] W_SQ['a'] PSUBST_OPEN[@] PY[d] CLOSE"),
    ('echo "$p"@d',
     f'{S} W_TEXT[echo] DQ_OPEN["] VAR[$p] DQ_CLOSE["] PSUBST_OPEN[@] PY[d] CLOSE'),
    ("echo @x;", f"{S} W_TEXT[echo] PSUBST_OPEN[@] PY[x] CLOSE SEMI[;]"),
    ("(echo @x)",
     f"{S} SUBSHELL_OPEN[(] {S} W_TEXT[echo] PSUBST_OPEN[@] PY[x] CLOSE CLOSE[)]"),
    ("echo >@x", f"{S} W_TEXT[echo] REDIR[>] PSUBST_OPEN[@] PY[x] CLOSE"),
    # literal: not followed by a letter or `_`, after other text, in quotes, the
    # first word (a decorator)
    ("echo @ @{u} @~2 @-x @8.8.8.8 @.env",
     f"{S} W_TEXT[echo] W_TEXT[@] W_TEXT[@{{u}}] W_TEXT[@~2] W_TEXT[@-x] "
     "W_TEXT[@8.8.8.8] W_TEXT[@.env]"),
    ("echo --o=@x -F f=@x $x@y",
     f"{S} W_TEXT[echo] W_TEXT[--o=@x] W_TEXT[-F] W_TEXT[f=@x] VAR[$x] W_TEXT[@y]"),
    ("echo \\ @x", f"{S} W_TEXT[echo] W_ESC[\\ ] W_TEXT[@x]"),
    ("echo @(a)@b", f"{S} W_TEXT[echo] PSUBST_OPEN[@(] PY[a] CLOSE[)] W_TEXT[@b]"),
    ("$ @x a", f"{S} OPEN_U[$] W_TEXT[@x] W_TEXT[a]"),
    ("A=1 @x", f"{S} ENV_ASSIGN[A=] W_TEXT[1] W_TEXT[@x]"),
    ("echo a | @x", f"{S} W_TEXT[echo] W_TEXT[a] PIPE[|] W_TEXT[@x]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), AT)
def test_at_sign_is_literal_except_before_a_paren(text: str, expected: str) -> None:
    assert show(text) == expected


# `@name` at the end of a prefix may go on (completion): the form stays open, as `@(`
AT_PREFIXES = [
    ("echo @", ["MODULE", "U_LIST", "P_REGION"]),
    ("echo @na", ["MODULE", "U_LIST", "P_REGION"]),
    ("echo @f(a", ["MODULE", "U_LIST", "P_REGION", "P_BRACKET"]),
    ("echo @f(a)", ["MODULE", "U_LIST"]),
    ("echo @f(a) ", ["MODULE", "U_LIST"]),
    ("echo @x ", ["MODULE", "U_LIST"]),
    ("echo a@", ["MODULE", "U_LIST"]),
]


@pytest.mark.parametrize(("text", "expected"), AT_PREFIXES)
def test_at_name_in_a_prefix(text: str, expected: list[str]) -> None:
    assert frames(text, stop=len(text)) == expected


def test_a_lone_at_is_literal_in_a_whole_text() -> None:
    assert show("echo @") == f"{S} W_TEXT[echo] W_TEXT[@]"


# What cannot follow `@name` or `@name(…)`: an error, and nothing after it.
AT_ERRORS = [
    ("echo @types/node", "text glued to `@types`", "`@(types)/node`", (5, 16)),
    ("echo @a@b", "text glued to `@a`", "`@(a)@b`", (5, 9)),
    ("echo @x$y", "text glued to `@x`", "`@(x)$y`", (5, 9)),
    ("echo @data.json", "`@data.…` is not supported yet", "`@(data).json`", (5, 15)),
    ("echo @x.y", "`@x.…` is not supported yet", "`@(x.y)`", (5, 9)),
    ("echo @x[0]", "`@x[…` is not supported yet", "`@(x[0])`", (5, 10)),
    ("echo @f(a)(b)", "text after `@name(…)` is not supported yet", "`@(f(x).y)`", (10, 13)),
    ("echo @f(a).b", "text after `@name(…)` is not supported yet", "`@(f(x).y)`", (10, 12)),
    ("echo @f(a)[0]", "text after `@name(…)` is not supported yet", "`@(f(x).y)`", (10, 13)),
    ("echo @f(a)b", "text after `@name(…)` is not supported yet", "`@(f(x).y)`", (10, 11)),
    ('echo @f"x"', "`@f` before a quote is not a string prefix", '`@(f)"…"`', (5, 7)),
    ("echo @r'x'", "`@r` before a quote is not a string prefix", "`@(r'…')`", (5, 7)),
]  # fmt: skip


@pytest.mark.parametrize(("text", "message", "hint", "span"), AT_ERRORS)
def test_at_name_errors(
    text: str, message: str, hint: str, span: tuple[int, int]
) -> None:
    (diagnostic,) = scanned(text).diagnostics
    assert diagnostic.message == message
    assert hint in (diagnostic.hint or "")
    assert (diagnostic.span.start, diagnostic.span.end) == span


COMMAND_POSITION = [
    ("FOO=1 cmd", f"{S} ENV_ASSIGN[FOO=] W_TEXT[1] W_TEXT[cmd]"),
    ("A=1 B=2 cmd x",
     f"{S} ENV_ASSIGN[A=] W_TEXT[1] ENV_ASSIGN[B=] W_TEXT[2] W_TEXT[cmd] W_TEXT[x]"),
    ("FOO= cmd", f"{S} ENV_ASSIGN[FOO=] W_TEXT[cmd]"),
    ("FOO='a b' cmd", f"{S} ENV_ASSIGN[FOO=] W_SQ['a b'] W_TEXT[cmd]"),
    ("FOO=$X cmd", f"{S} ENV_ASSIGN[FOO=] VAR[$X] W_TEXT[cmd]"),
    ("cmd FOO=1", f"{S} W_TEXT[cmd] W_TEXT[FOO=1]"),
    ("foo-bar=1 cmd", f"{S} W_TEXT[foo-bar=1] W_TEXT[cmd]"),
    ("a | B=1 c", f"{S} W_TEXT[a] PIPE[|] ENV_ASSIGN[B=] W_TEXT[1] W_TEXT[c]"),
    ("! cmd", f"{S} BANG[!] W_TEXT[cmd]"),
    ("a | ! b", f"{S} W_TEXT[a] PIPE[|] BANG[!] W_TEXT[b]"),
    ("!cmd", f"{S} W_TEXT[!cmd]"),
    ("echo ! x", f"{S} W_TEXT[echo] W_TEXT[!] W_TEXT[x]"),
    ("echo hi!", f"{S} W_TEXT[echo] W_TEXT[hi!]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), COMMAND_POSITION)
def test_command_position_forms(text: str, expected: str) -> None:
    assert show(text) == expected


# Words from the examples.
EXAMPLE_WORDS = [
    ("rg '\\bfoo\\b' src", f"{S} W_TEXT[rg] W_SQ['\\bfoo\\b'] W_TEXT[src]"),
    ("EDITOR=vim git rebase -i HEAD~3",
     f"{S} ENV_ASSIGN[EDITOR=] W_TEXT[vim] W_TEXT[git] W_TEXT[rebase] W_TEXT[-i] "
     "W_TEXT[HEAD~3]"),
    ("find . -name '*.orig' -exec rm {} \\;",
     f"{S} W_TEXT[find] W_TEXT[.] W_TEXT[-name] W_SQ['*.orig'] W_TEXT[-exec] "
     "W_TEXT[rm] W_TEXT[{}] W_ESC[\\;]"),
    ('echo "Hello $USER, you have @(len(todo)) items"',
     f'{S} W_TEXT[echo] DQ_OPEN["] DQ_TEXT[Hello ] VAR[$USER] DQ_TEXT[, you have ] '
     'PSUBST_OPEN[@(] PY[len] PY_OPEN[(] PY[todo] PY_CLOSE[)] CLOSE[)] '
     'DQ_TEXT[ items] DQ_CLOSE["]'),
    ('echo "exit status: $?"',
     f'{S} W_TEXT[echo] DQ_OPEN["] DQ_TEXT[exit status: ] STATUS[$?] DQ_CLOSE["]'),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), EXAMPLE_WORDS)
def test_spec_examples(text: str, expected: str) -> None:
    assert show(text) == expected


# Frames open at the end of a prefix.
FRAMES = [
    ("echo 'abc", ["MODULE", "U_LIST", "U_SQ"]),
    ("echo '''a'b", ["MODULE", "U_LIST", "U_SQ"]),
    ('echo "abc', ["MODULE", "U_LIST", "U_DQ"]),
    ('echo """a"b', ["MODULE", "U_LIST", "U_DQ"]),
    ('echo "a $x', ["MODULE", "U_LIST", "U_DQ"]),
    ('echo "$(ls', ["MODULE", "U_LIST", "U_DQ", "BODY", "U_LIST"]),
    ('echo "$(ls "x', ["MODULE", "U_LIST", "U_DQ", "BODY", "U_LIST", "U_DQ"]),
    ('echo "$(ls "x")', ["MODULE", "U_LIST", "U_DQ"]),
    ('echo "@(f(x', ["MODULE", "U_LIST", "U_DQ", "P_REGION", "P_BRACKET"]),
    ("echo $(ls", ["MODULE", "U_LIST", "BODY", "U_LIST"]),
    ("echo $(ls)", ["MODULE", "U_LIST"]),
    ("(cd x", ["MODULE", "U_LIST", "BODY", "U_LIST"]),
    ("echo @(a + ", ["MODULE", "U_LIST", "P_REGION"]),
    ("echo @(a + b)", ["MODULE", "U_LIST"]),
]


@pytest.mark.parametrize(("text", "expected"), FRAMES)
def test_open_frames(text: str, expected: list[str]) -> None:
    assert frames(text) == expected


def test_quote_frames_remember_their_quote() -> None:
    assert scanned('echo """a').stack[-1].closer == '"""'
    assert scanned("echo 'a").stack[-1].closer == "'"


def test_modes_of_word_parts() -> None:
    # An opener belongs to the text that holds it; its contents have their own mode.
    assert modes("echo @(x)") == "UUUPU"
    assert modes('echo "$(ls)"') == "UUUUUUUU"


def test_backslash_newline_keeps_the_boundary_before_the_backslash() -> None:
    tokens = scanned("a \\\nb").tokens
    assert [t.space_before for t in tokens if t.kind is Tok.W_TEXT] == [True, True]


def test_an_escaped_blank_does_not_separate_words() -> None:
    tokens = scanned("a\\ b c").tokens
    assert [t.space_before for t in tokens if t.kind is Tok.W_TEXT] == [
        True,
        False,
        True,
    ]


# Glob classes as bash and wcmatch read them: one W_TEXT, no error.
BASH_CLASSES = [
    "echo [[:alpha:]]",
    "echo [[:alpha:][:digit:]]*",
    "echo [^]a]",
    "echo [^a]*",
    "echo [!]a]",
    "echo *.[[:upper:]]",
]


@pytest.mark.parametrize("text", BASH_CLASSES)
def test_bash_glob_classes_are_one_word(text: str) -> None:
    rendered = show(text)
    assert "ERROR" not in rendered
    assert rendered == f"{S} W_TEXT[echo] W_TEXT[{text[5:]}]"


def test_an_unknown_posix_class_keeps_the_old_reading() -> None:
    # `[[:foo:]` is a class, the last `]` is unmatched
    assert "ERROR" in show("echo [[:foo:]]")


def test_a_class_with_a_slash_is_a_bracket_pair() -> None:
    assert show("echo [a/b]") == f"{S} W_TEXT[echo] W_TEXT[[a/b]]"


STARTS_LINE = [
    'p"~/a" / "b" |> print', "pr'x'.name", 'pf"{x}"',
]  # fmt: skip


@pytest.mark.parametrize("text", STARTS_LINE)
def test_p_prefix_glued_to_a_quote_at_the_start_of_a_line_says_to_start_with_an_at(
    text: str,
) -> None:
    (diagnostic,) = scanned(text).diagnostics
    assert (diagnostic.hint or "").startswith(
        "start the line with `@ ` for a path, or "
    )
