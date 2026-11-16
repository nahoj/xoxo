import pytest

from xoxo.syntax import Mode, SourceFile, Span, XoxoSyntaxError, parse
from xoxo.syntax import parser as parser_module
from xoxo.syntax.nodes import Lit, Word
from xoxo.syntax.sexpr import sexpr
from xoxo.syntax.tokens import Mode as TokMode
from xoxo.syntax.tokens import ScanResult, Tok, Token


def p(text: str) -> str:
    return sexpr(parse(SourceFile("t", text)))


def ls(*words: str) -> str:
    return f"(ulist (pipe (cmd {' '.join(words)})))"


PARSE_TABLE = [
    ("", "(module)"),
    ("ls -la", f"(module {ls('ls', '-la')})"),
    (
        "ls -la | grep py",
        "(module (ulist (pipe (cmd ls -la) (cmd grep py))))",
    ),
    ("a|b|c", "(module (ulist (pipe (cmd a) (cmd b) (cmd c))))"),
    ("a; b", f'(module {ls("a")} "; " {ls("b")})'),
    ("a;", f'(module {ls("a")} ";")'),
    ("a;b", f'(module {ls("a")} ";" {ls("b")})'),
    ("a\nb", f'(module {ls("a")} "\\n" {ls("b")})'),
    ("a\n\n  \nb\n", f'(module {ls("a")} "\\n\\n  \\n" {ls("b")} "\\n")'),
    ("ls # list", f'(module {ls("ls")} " # list")'),
    ("# c\nls", f'(module "# c\\n" {ls("ls")})'),
    ("a # x\n# y\nb", f'(module {ls("a")} " # x\\n# y\\n" {ls("b")})'),
    ("  \n\t\nls | wc", '(module "  \\n\\t\\n" (ulist (pipe (cmd ls) (cmd wc))))'),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), PARSE_TABLE)
def test_parse(text: str, expected: str) -> None:
    assert p(text) == expected


def test_structure_of_a_statement() -> None:
    module = parse(SourceFile("t", "ls -la | wc"))
    assert module.default is Mode.U
    assert module.body.kind == "module"
    (hole,) = module.body.pieces
    ulist = hole.node  # type: ignore[union-attr]
    assert (ulist.context, ulist.ops, ulist.tail, ulist.background) == (
        "stmt",
        (),
        None,
        False,
    )
    (operand,) = ulist.operands
    assert operand.kind == "expr"
    pipeline = operand.pieces[0].node
    assert pipeline.joins == ("|",)
    assert pipeline.bang is False
    assert pipeline.capture == frozenset()
    assert [w.parts[0].text for w in pipeline.elements[0].words] == ["ls", "-la"]
    assert pipeline.elements[0].words[1].parts[0].quoted is False
    spans = [pipeline.span, pipeline.elements[0].span, hole.span]
    assert [(s.start, s.end) for s in spans] == [(0, 11), (0, 6), (0, 11)]


# (text, message, span of the error)
ERRORS = [
    ("ls 'x'", "single quotes: not implemented yet", (3, 6)),
    ("ls\nls $HOME", "`$` forms: not implemented yet", (6, 11)),
    ("ls *.py", "glob patterns: not implemented yet", (3, 7)),
    ("ls a?", "glob patterns: not implemented yet", (3, 5)),
    ("ls [ab]", "glob patterns: not implemented yet", (3, 7)),
    ("ls ~", "tilde expansion: not implemented yet", (3, 4)),
    ("ls ~/src", "tilde expansion: not implemented yet", (3, 8)),
    ("x = 5", "Python statements: not implemented yet", (0, 5)),
    ("ls |", "missing command after `|`", (3, 4)),
    ("ls | | wc", "missing command after `|`", (3, 4)),
    ("| ls", "missing command before `|`", (0, 1)),
    ("; ls", "empty statement", (0, 1)),
    ("a ;; b", "empty statement", (3, 4)),
    ("a )", "unexpected `)`", (2, 3)),
    # the earliest error in the text, though the other is found first
    ("FOO=$(x $)", "`NAME=value` alone does nothing", (0, 10)),
]


@pytest.mark.parametrize(("text", "message", "span"), ERRORS)
def test_errors(text: str, message: str, span: tuple[int, int]) -> None:
    with pytest.raises(XoxoSyntaxError) as info:
        parse(SourceFile("t", text))
    diagnostic = info.value.diagnostic
    assert diagnostic.message == message
    assert (diagnostic.span.start, diagnostic.span.end) == span


# Text that looks like a pattern but is literal until M3 implements expansion.
@pytest.mark.parametrize(
    "text", ["[ -f x ]", "ls a~b", "echo a[ b]", "echo ]", "echo []"]
)
def test_literal_text_is_accepted(text: str) -> None:
    assert parse(SourceFile("t", text))


# Continuations join lines; they are not tokens of the language.
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ls |\n  grep py", "(module (ulist (pipe (cmd ls) (cmd grep py))))"),
        ("ls \\\n  -la", "(module (ulist (pipe (cmd ls -la))))"),
        ("ls a\\\nb", "(module (ulist (pipe (cmd ls ab))))"),
    ],
)
def test_continuations(text: str, expected: str) -> None:
    assert p(text) == expected


def test_default_p_is_not_implemented() -> None:
    with pytest.raises(XoxoSyntaxError, match="not implemented yet"):
        parse(SourceFile("t", "ls"), default=Mode.P)


def test_unhandled_token_kind_is_not_implemented(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = Token(Tok.FILE_DEFAULT_P, 3, 5, TokMode.U, True)
    stmt = Token(Tok.STMT_U, 0, 0, TokMode.U, True)
    word = Token(Tok.W_TEXT, 0, 2, TokMode.U, True)
    monkeypatch.setattr(
        parser_module, "scan", lambda *a, **k: ScanResult(tokens=[stmt, word, token])
    )
    with pytest.raises(XoxoSyntaxError, match="FILE_DEFAULT_P: not implemented yet"):
        parse(SourceFile("t", "ls \\x"))


def test_sexpr_falls_back_to_a_generic_rendering() -> None:
    lit = Lit(Span(0, 2), "ls", True, False)
    assert sexpr(lit) == '(Lit text="ls" quoted=True in_dq=False)'
    assert (
        sexpr(Word(Span(0, 2), (lit,)))
        == '(Word parts=((Lit text="ls" quoted=True in_dq=False)))'
    )
