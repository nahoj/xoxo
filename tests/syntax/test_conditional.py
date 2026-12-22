"""`[[ … ]]`: scanner, parser, highlighting, status (decision 165)."""

import pytest

from tests.syntax.helpers import frames, show
from xoxo.syntax import SourceFile, XoxoSyntaxError, parse, scan
from xoxo.syntax.highlight import spans
from xoxo.syntax.sexpr import sexpr
from xoxo.syntax.status import InputStatus, status

S = "STMT_U"
OPEN, CLOSE = "TEST_OPEN[[[]", "TEST_CLOSE[]]]"

SCAN_TABLE = [
    # the operators are tokens, glued to a word or not; the other words are words
    ("[[ -f x ]]", f"{S} {OPEN} W_TEXT[-f] W_TEXT[x] {CLOSE}"),
    (
        "[[ a && b || ( c ) ]]",
        f"{S} {OPEN} W_TEXT[a] TEST_OP[&&] W_TEXT[b] TEST_OP[||] TEST_OP[(] W_TEXT[c] TEST_OP[)] {CLOSE}",
    ),
    ("[[ a<b ]]", f"{S} {OPEN} W_TEXT[a] TEST_OP[<] W_TEXT[b] {CLOSE}"),
    ("[[ a>b ]]", f"{S} {OPEN} W_TEXT[a] TEST_OP[>] W_TEXT[b] {CLOSE}"),
    ("[[ (a == b)]]", f"{S} {OPEN} TEST_OP[(] W_TEXT[a] W_TEXT[==] W_TEXT[b] TEST_OP[)] {CLOSE}"),
    # `!` is an operator where an operand may start, a word elsewhere
    ("[[ ! -f x ]]", f"{S} {OPEN} TEST_OP[!] W_TEXT[-f] W_TEXT[x] {CLOSE}"),
    ("[[ a && ! b ]]", f"{S} {OPEN} W_TEXT[a] TEST_OP[&&] TEST_OP[!] W_TEXT[b] {CLOSE}"),
    ("[[ $a == ! ]]", f"{S} {OPEN} VAR[$a] W_TEXT[==] W_TEXT[!] {CLOSE}"),
    ("[[ !a ]]", f"{S} {OPEN} W_TEXT[!a] {CLOSE}"),
    # brackets and braces are text: no matching, no brace expansion
    ("[[ $x == [ab]* ]]", f"{S} {OPEN} VAR[$x] W_TEXT[==] W_TEXT[[ab]*] {CLOSE}"),
    ("[[ $x == { ]]", f"{S} {OPEN} VAR[$x] W_TEXT[==] W_TEXT[{{] {CLOSE}"),
    ("[[ } == ] ]]", f"{S} {OPEN} W_TEXT[}}] W_TEXT[==] W_TEXT[]] {CLOSE}"),
    # a word `]]` closes only as a word of its own
    ("[[ a]] ]]", f"{S} {OPEN} W_TEXT[a]]] {CLOSE}"),
    ("[[ a ]]x ]]", f"{S} {OPEN} W_TEXT[a] W_TEXT[]]x] {CLOSE}"),
    # the substitutions, quotes and escapes of a word
    (
        '[[ "a b" == $(x) && @(y) == \\* ]]',
        f"{S} {OPEN} DQ_OPEN[\"] DQ_TEXT[a b] DQ_CLOSE[\"] W_TEXT[==] SUBST_OPEN[$(] {S} W_TEXT[x] CLOSE[)] "
        f"TEST_OP[&&] PSUBST_OPEN[@(] PY[y] CLOSE[)] W_TEXT[==] W_ESC[\\*] {CLOSE}",
    ),
    # a newline and a comment go on
    ("[[ a ==\n b ]]", f"{S} {OPEN} W_TEXT[a] W_TEXT[==] CONT[\\n] W_TEXT[b] {CLOSE}"),
    ("[[ a # c\n ]]", f"{S} {OPEN} W_TEXT[a] COMMENT[# c] CONT[\\n] {CLOSE}"),
    # what follows the `]]`
    ("[[ a ]] && b", f"{S} {OPEN} W_TEXT[a] {CLOSE} AND_AND[&&] W_TEXT[b]"),
    ("[[ a ]]&&b", f"{S} {OPEN} W_TEXT[a] {CLOSE} AND_AND[&&] W_TEXT[b]"),
    ("[[ a ]]; b", f"{S} {OPEN} W_TEXT[a] {CLOSE} SEMI[;] {S} W_TEXT[b]"),
    ("[[ a ]] | b", f"{S} {OPEN} W_TEXT[a] {CLOSE} PIPE[|] W_TEXT[b]"),
    ("[[ a ]] 2> f", f"{S} {OPEN} W_TEXT[a] {CLOSE} REDIR[2>] W_TEXT[f]"),
    ("[[ a ]] &", f"{S} {OPEN} W_TEXT[a] {CLOSE} AMP[&]"),
    ("a && [[ b ]]", f"{S} W_TEXT[a] AND_AND[&&] {OPEN} W_TEXT[b] {CLOSE}"),
    ("a | [[ b ]]", f"{S} W_TEXT[a] PIPE[|] {OPEN} W_TEXT[b] {CLOSE}"),
    ("$([[ a ]])", f"{S} SUBST_OPEN[$(] {S} {OPEN} W_TEXT[a] {CLOSE} CLOSE[)]"),
    ("if $ [[ a ]]: $ b", f"STMT_P PY[if] OPEN_U[$] {OPEN} W_TEXT[a] {CLOSE} HEADER_COLON[:] {S} OPEN_U[$] W_TEXT[b]"),
    # `[[` is the opener only as a word at command position
    ("echo [[ a ]]", f"{S} W_TEXT[echo] W_TEXT[[[] W_TEXT[a] W_TEXT[]]]"),
    ("echo [[:alpha:]]", f"{S} W_TEXT[echo] W_TEXT[[[:alpha:]]]"),
    ("[[a ]]", f"{S} W_TEXT[[[a] W_TEXT[]]]"),
    ("![[ -f x ]]", "STMT_P RESULT_OPEN[![] STMT_U W_TEXT[[] W_TEXT[-f] W_TEXT[x] W_TEXT[]] CLOSE[]]"),
    # the right side of `=~` is a regular expression
    ("[[ $x =~ ^a+$ ]]", f"{S} {OPEN} VAR[$x] W_TEXT[=~] W_TEXT[^a+$] {CLOSE}"),
    ("[[ $x =~ ^(a|b)+$ ]]", f"{S} {OPEN} VAR[$x] W_TEXT[=~] W_TEXT[^(a|b)+$] {CLOSE}"),
    ("[[ $x =~ ^(a b)$ ]]", f"{S} {OPEN} VAR[$x] W_TEXT[=~] W_TEXT[^(a b)$] {CLOSE}"),
    ("[[ $x =~ a|b ]]", f"{S} {OPEN} VAR[$x] W_TEXT[=~] W_TEXT[a|b] {CLOSE}"),
    ("[[ $x =~ (a;b&c<d>e) ]]", f"{S} {OPEN} VAR[$x] W_TEXT[=~] W_TEXT[(a;b&c<d>e)] {CLOSE}"),
    ("[[ $x =~ ^[0-9]{2}$ ]]", f"{S} {OPEN} VAR[$x] W_TEXT[=~] W_TEXT[^[0-9]{{2}}$] {CLOSE}"),
    ("[[ $x =~ \\.\\( ]]", f"{S} {OPEN} VAR[$x] W_TEXT[=~] W_ESC[\\.] W_ESC[\\(] {CLOSE}"),
    (
        '[[ $x =~ ^$y"a b"$ ]]',
        f"{S} {OPEN} VAR[$x] W_TEXT[=~] W_TEXT[^] VAR[$y] DQ_OPEN[\"] DQ_TEXT[a b] DQ_CLOSE[\"] W_TEXT[$] {CLOSE}",
    ),
    ("[[ $x =~ $re && b ]]", f"{S} {OPEN} VAR[$x] W_TEXT[=~] VAR[$re] TEST_OP[&&] W_TEXT[b] {CLOSE}"),
    ("[[ $x =~\n a ]]", f"{S} {OPEN} VAR[$x] W_TEXT[=~] CONT[\\n] W_TEXT[a] {CLOSE}"),
    ("[[ $x =~ ]]a ]]", f"{S} {OPEN} VAR[$x] W_TEXT[=~] W_TEXT[]]a] {CLOSE}"),
]  # fmt: skip


@pytest.mark.parametrize(
    ("text", "expected"), SCAN_TABLE, ids=[r[0] for r in SCAN_TABLE]
)
def test_scan(text: str, expected: str) -> None:
    assert show(text) == expected


def test_a_blank_in_the_parentheses_of_a_regex_does_not_end_its_word() -> None:
    """The parts of the word are glued (`space_before` is False), the blank included."""
    text = '[[ $x =~ (a "b c" d) ]]'
    tokens = scan(SourceFile("t", text)).tokens
    regex = [t for t in tokens if t.start > text.index("=~") + 2][:-1]
    assert [t.space_before for t in regex] == [True] + [False] * (len(regex) - 1)


ERROR_TABLE = [
    ("[[ a ; b ]]", "`;` inside `[[ … ]]`", (5, 6)),
    ("[[ a & b ]]", "`&` inside `[[ … ]]`", (5, 6)),
    ("[[ a | b ]]", "`|` inside `[[ … ]]`", (5, 6)),
    ("[[ $x =~ a;b ]]", "`;` inside `[[ … ]]`", (10, 11)),
    ("[[ $x =~ a<b ]]", "`<` inside `[[ … ]]`", (10, 11)),
    ("[[ $x =~ a) ]]", "`)` inside `[[ … ]]`", (10, 11)),
    ("[[ a", "unclosed `[[`", (0, 2)),
    ("[[ a ]", "unclosed `[[`", (0, 2)),
    ("[[ a ==", "unclosed `[[`", (0, 2)),
    ("[[ -o x ]]", "`-o` tests a bash option", (3, 5)),
    ("[[ a && -o x ]]", "`-o` tests a bash option", (8, 10)),
    ("[[ ! -o x ]]", "`-o` tests a bash option", (5, 7)),
    ("A=1 [[ a ]]", "`NAME=value` before `[[ … ]]`: not implemented yet", (4, 6)),
    ("[[ a ]] b", "unexpected `b`", (8, 9)),
    ("[[ a ]] ( b )", "`(` inside a word", (8, 9)),
    ("[[ a ]] &", "`&` can only follow one pipeline of commands, a subshell or a group", (8, 9)),
]  # fmt: skip


@pytest.mark.parametrize(("text", "message", "span"), ERROR_TABLE)
def test_errors(text: str, message: str, span: tuple[int, int]) -> None:
    with pytest.raises(XoxoSyntaxError) as info:
        parse(SourceFile("t", text))
    diagnostic = info.value.diagnostic
    assert diagnostic.message == message
    assert (diagnostic.span.start, diagnostic.span.end) == span


PARSE_TABLE = [
    ("[[ -f x ]]", "(module (ulist (pipe (test -f x))))"),
    (
        '[[ $a == "b c"* && ( -n $d || ! -z e ) ]]',
        '(module (ulist (pipe (test (word $a) == (word "b c" *) && ( -n (word $d) || ! -z e )))))',
    ),
    # braces and globs stay as typed: bash expands neither in `[[`
    ("[[ a == {b,c} ]]", "(module (ulist (pipe (test a == {b,c}))))"),
    ("[[ $x =~ ^(a|b c)+$ ]]", "(module (ulist (pipe (test (word $x) =~ ^(a|b c)+$))))"),
    ("[[ a ]] && b", "(module (ulist (and (pipe (test a)) (pipe (cmd b)))))"),
    ("a || [[ b ]]", "(module (ulist (or (pipe (cmd a)) (pipe (test b)))))"),
    ("! [[ a ]]", "(module (ulist (pipe ! (test a))))"),
    ("[[ a ]] | b", "(module (ulist (pipe (test a) (cmd b))))"),
    ("[[ a ]] 2> f", "(module (ulist (pipe (test a (redir 2 > f)))))"),
    ("[[ a ]] > f 2>&1", "(module (ulist (pipe (test a (redir 1 > f) (redir 2 dup 1)))))"),
    ("x = $([[ a ]])", '(module "x = " (capture (ulist:capture (pipe (test a)))))'),
]  # fmt: skip


@pytest.mark.parametrize(
    ("text", "expected"), PARSE_TABLE, ids=[r[0] for r in PARSE_TABLE]
)
def test_parse(text: str, expected: str) -> None:
    assert sexpr(parse(SourceFile("t", text))) == expected


def test_a_test_spans_from_its_opener_to_its_last_redirection() -> None:
    module = parse(SourceFile("t", "[[ a ]] 2> f"))
    hole = module.body.pieces[0]
    assert (hole.span.start, hole.span.end) == (0, 12)  # type: ignore[union-attr]


HIGHLIGHT_TABLE = [
    ("[[ -f x ]]", "u.operator[[[] u.word[-f] u.word[x] u.operator[]]]"),
    (
        "[[ $a == b && ! -z c ]] && d",
        "u.operator[[[] u.variable[$a] u.word[==] u.word[b] u.operator[&&] u.operator[!] u.word[-z]"
        " u.word[c] u.operator[]]] u.operator[&&] u.command[d]",
    ),
    ("[[ a ]] | b", "u.operator[[[] u.word[a] u.operator[]]] u.operator[|] u.command[b]"),
    ("[[ $x =~ ^(a|b)$ ]]", "u.operator[[[] u.variable[$x] u.word[=~] u.word[^(a|b)$] u.operator[]]]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), HIGHLIGHT_TABLE)
def test_highlight(text: str, expected: str) -> None:
    result = scan(SourceFile("t", text))
    shown = " ".join(f"{s.cls}[{text[s.start : s.end]}]" for s in spans(text, result))
    assert shown == expected


I, N, X = InputStatus.INCOMPLETE, InputStatus.COMPLETE, InputStatus.INVALID  # noqa: E741


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("[[ -f x ]]", N),
        ("[[ -f x", I),
        ("[[ -f x ]", I),
        ("[[", I),
        ("[[ ", I),
        ("[[ a ==\n", I),
        ("[[ a ==\n b ]]", N),
        ("[[ $x =~ (a ", I),
        ("[[ a ; b ]]", X),
        ("echo $([[ a", I),
        ("echo $([[ a ]]", I),
        ("echo $([[ a ]])", N),
    ],
)
def test_status(text: str, expected: InputStatus) -> None:
    assert status(text) is expected


def test_the_test_frame_is_open_until_its_closer() -> None:
    assert frames("[[ a") == ["MODULE", "U_LIST", "U_TEST"]
    assert frames("[[ a ]]") == ["MODULE", "U_LIST"]  # the statement's own
