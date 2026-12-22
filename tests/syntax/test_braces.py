"""Brace expansion in the parser (language reference, Expansion): words with `Brace` parts,
and the errors."""

import pytest

from xoxo.syntax import SourceFile, XoxoSyntaxError, parse
from xoxo.syntax.sexpr import sexpr


def word(text: str) -> str:
    """The second word of `echo TEXT`, compactly."""
    module = parse(SourceFile("t", "echo " + text))
    hole = module.body.pieces[0]
    ulist = hole.node  # type: ignore[union-attr]
    pipeline = ulist.operands[0].pieces[0].node
    return sexpr(pipeline.elements[0].words[1])


# (text, parts): a word with an expansion is one `(brace WORD…)`, one alternative per
# word bracex gives (`(word …)` for several parts, `(word)` for none); the rest of the
# rows are literal text. Unquoted text is bare, 'quoted' is a quoted literal.
PARSES = [
    ('{a,b}', '(word (brace a b))'),
    ('f{,.bak}', '(word (brace f f.bak))'),
    ('{a,b}{1,2}', '(word (brace a1 a2 b1 b2))'),
    ('{a,b{c,d}}', '(word (brace a bc bd))'),
    ('{a,"b c",$X}', '(word (brace a "b c" $X))'),
    ('{5..1}', '(word (brace 5 4 3 2 1))'),
    ('{1..10..2}', '(word (brace 1 3 5 7 9))'),
    ('{01..10}', '(word (brace 01 02 03 04 05 06 07 08 09 10))'),
    ('{a..e}', '(word (brace a b c d e))'),
    ('{x{a,b}}', '(word (brace {xa} {xb}))'),
    ("{a,'b,c'}", "(word (brace a 'b,c'))"),
    ('"{a,b}"', '(word "{a,b}")'),
    ("'{a,b}'", "(word '{a,b}')"),
    ('{a,b\\}c,d}', "(word (brace a (word b '}' c) d))"),
    ('\\{a,b\\}', "(word '{' a,b '}')"),  # unmatched braces are escaped (2026-11-22)
    ('{a"}"b,c}', '(word (brace (word a "}" b) c))'),
    ('{}', '{}'),
    ('{x}', '{x}'),
    ('HEAD@{1}', 'HEAD@{1}'),
    ('{1...3}', '{1...3}'),
    ('{a..}', '{a..}'),
    ('{..a}', '{..a}'),
    ('{1..2..3..4}', '{1..2..3..4}'),
    ('{1.5..2}', '{1.5..2}'),
    ('{,}', '(word (brace))'),
    ('{a,}', '(word (brace a))'),
    ('{$X,y}', '(word (brace $X y))'),
    ('{$(ls),y}', '(word (brace (capture (ulist:capture (pipe (cmd ls)))) y))'),
    ('@(xs){a,b}', '(word (brace (word (py "xs") a) (word (py "xs") b)))'),
    ('~/{a,b}', '(word (brace ~/a ~/b))'),
    ('{~,/tmp}/x', '(word (brace ~/x /tmp/x))'),
    ('--prefix={~/a,b}', '(word (brace --prefix=~/a --prefix=b))'),
    ('{*.py,README}', '(word (brace *.py README))'),
    ('*.{py,md}', '(word (brace *.py *.md))'),
    ('{a,{b,c}}', '(word (brace a b c))'),
    ('{1..3}x{a..c}', '(word (brace 1xa 1xb 1xc 2xa 2xb 2xc 3xa 3xb 3xc))'),
    ('$(echo {a,b})', '(word (capture (ulist:capture (pipe (cmd echo (word (brace a b)))))))'),
    ('a{b,c}\\\nd{e,f}', '(word (brace abde abdf acde acdf))'),
    ('{10..1..3}', '(word (brace 10 7 4 1))'),
    ('{1..10..-3}', '(word (brace 1 4 7 10))'),
    ('{-2..2}', '(word (brace -2 -1 0 1 2))'),
    ('{-01..1}', '(word (brace -01 000 001))'),
    ('{1..010}', '(word (brace 001 002 003 004 005 006 007 008 009 010))'),
    ('{0..3}', '(word (brace 0 1 2 3))'),
    ('{e..a..2}', '(word (brace e c a))'),
    ('{A..C}', '(word (brace A B C))'),
    ('{{1..3}}', '(word (brace {1} {2} {3}))'),
    ('{1..a}', '{1..a}'),
    ('a\\b{x,y}', '(word (brace a\\bx a\\by))'),
    ('{a,"x}"}', '(word (brace a "x}"))'),
    ('{a..zz}', '{a..zz}'),
    ('{1..5..0}', '(word (brace 1 2 3 4 5))'),
    ('{1..3..-1}', '(word (brace 1 2 3))'),
    ('\ue000{a,b}', '\ue000{a,b}'),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), PARSES)
def test_parse(text: str, expected: str) -> None:
    assert word(text) == expected


def test_a_word_without_a_brace_is_not_analysed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_a: object) -> None:
        raise AssertionError("analysed")

    monkeypatch.setattr("xoxo.syntax.parser.parse_braces", fail)
    assert word("plain") == "plain"
    assert word("'{a,b}'") == "(word '{a,b}')"  # quoted: no unquoted `{`
    assert word("${X}") == "(word $X)"


# (text, message, span of the word)
LIMIT_ERRORS = [
    ("echo {1..2000}", "brace expansion gives more than 1000 words", (5, 14)),
    ("echo x{1..40}{1..40}y", "brace expansion gives more than 1000 words", (5, 21)),
    ("echo {a,{1..2000}}", "brace expansion gives more than 1000 words", (5, 18)),
]


@pytest.mark.parametrize(("text", "message", "span"), LIMIT_ERRORS)
def test_too_many_words_is_an_error(
    text: str, message: str, span: tuple[int, int]
) -> None:
    with pytest.raises(XoxoSyntaxError) as info:
        parse(SourceFile("t", text))
    diagnostic = info.value.diagnostic
    assert (diagnostic.message, (diagnostic.span.start, diagnostic.span.end)) == (
        message,
        span,
    )


# (text, message, span)
PLACEMENT_ERRORS = [
    ("{ls,echo} x", "brace expansion cannot be a command name", (0, 9)),
    ("x | {ls,echo}", "brace expansion cannot be a command name", (4, 13)),
    ("{1..3}", "brace expansion cannot be a command name", (0, 6)),
    ("ls && f{a,b}", "brace expansion cannot be a command name", (6, 12)),
    ("A=1 {a,b}", "brace expansion cannot be a command name", (4, 9)),
    ("echo > {a,b}", "a redirection target is one word; brace expansion gives several", (7, 12)),
    ("echo >> x{a,b}", "a redirection target is one word; brace expansion gives several", (8, 14)),
    ("echo 2> {1..2}", "a redirection target is one word; brace expansion gives several", (8, 14)),
    ("echo &> {a,b}", "a redirection target is one word; brace expansion gives several", (8, 13)),
    ("cat < {a,b}", "a redirection target is one word; brace expansion gives several", (6, 11)),
    ("cat <<< {a,b}", "a redirection target is one word; brace expansion gives several", (8, 13)),
]  # fmt: skip


@pytest.mark.parametrize(("text", "message", "span"), PLACEMENT_ERRORS)
def test_a_brace_is_refused_where_one_word_is_needed(
    text: str, message: str, span: tuple[int, int]
) -> None:
    with pytest.raises(XoxoSyntaxError) as info:
        parse(SourceFile("t", text))
    diagnostic = info.value.diagnostic
    assert (diagnostic.message, (diagnostic.span.start, diagnostic.span.end)) == (
        message,
        span,
    )


# Literal braces are fine in the same places.
PLACEMENT_OK = [
    "{x} y",
    "echo > {x}",
    "echo > f\\{a",
    "cat <<< {x}",
    r"find . -exec rm {} \;",
]


# Unescaped brackets match in U (2026-11-22): an unmatched brace is an error.
BRACKET_ERRORS = [
    ("echo \\{a,b}", "unmatched `}`", (10, 11)),
    ("echo {a,b", "unclosed `{`", (5, 6)),
    ("echo a}b", "unmatched `}`", (6, 7)),
    ("echo {{a,b}", "unclosed `{`", (5, 6)),
    ("echo {a,b}}", "unmatched `}`", (10, 11)),
    ("echo > f{a", "unclosed `{`", (8, 9)),
]


@pytest.mark.parametrize(("text", "message", "span"), BRACKET_ERRORS)
def test_an_unmatched_brace_is_an_error(
    text: str, message: str, span: tuple[int, int]
) -> None:
    with pytest.raises(XoxoSyntaxError) as info:
        parse(SourceFile("t", text))
    diagnostic = info.value.diagnostic
    assert (diagnostic.message, (diagnostic.span.start, diagnostic.span.end)) == (
        message,
        span,
    )


@pytest.mark.parametrize("text", PLACEMENT_OK)
def test_a_literal_brace_is_fine_anywhere(text: str) -> None:
    parse(SourceFile("t", text))


def test_an_env_assignment_value_is_not_brace_parsed() -> None:
    module = parse(SourceFile("t", "X={a,b} env"))
    assert "brace" not in sexpr(module)
    assert sexpr(module) == "(module (ulist (pipe (cmd (set X {a,b}) env))))"
    assert "brace" not in sexpr(parse(SourceFile("t", "X={1..2000} env")))


def test_a_brace_alone_at_a_command_start_is_a_group() -> None:
    assert (
        sexpr(parse(SourceFile("t", "{ a; }")))
        == "(module (ulist (pipe (block (ulist:compound (pipe (cmd a)))))))"
    )
