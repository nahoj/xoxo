import pytest

from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import FrameKind, Mode, Tok


def rows(text: str, default: Mode = Mode.U) -> list[tuple[str, str, str]]:
    """(token text, kind, mode) of every token."""
    result = scan(SourceFile("t", text), default=default)
    return [(text[t.start : t.end], t.kind.name, t.mode.name) for t in result.tokens]


U = "U"
STMT = ("", "STMT_U", U)


def w(text: str) -> tuple[str, str, str]:
    return (text, "W_TEXT", U)


SCAN_TABLE = [
    ("", []),
    ("ls", [STMT, w("ls")]),
    ("ls -la", [STMT, w("ls"), w("-la")]),
    ("ls  -la\t.", [STMT, w("ls"), w("-la"), w(".")]),
    ("ls | grep py", [STMT, w("ls"), ("|", "PIPE", U), w("grep"), w("py")]),
    ("a|b", [STMT, w("a"), ("|", "PIPE", U), w("b")]),
    ("a; b", [STMT, w("a"), (";", "SEMI", U), STMT, w("b")]),
    ("a;b", [STMT, w("a"), (";", "SEMI", U), STMT, w("b")]),
    ("a\nb", [STMT, w("a"), ("\n", "NEWLINE", U), STMT, w("b")]),
    ("a\n\n\nb", [STMT, w("a")] + [("\n", "NEWLINE", U)] * 3 + [STMT, w("b")]),
    ("  \n", [("\n", "NEWLINE", U)]),
    ("ls # list", [STMT, w("ls"), ("# list", "COMMENT", U)]),
    ("# only", [("# only", "COMMENT", U)]),
    ("a#b c#", [STMT, w("a#b"), w("c#")]),
    ("a; # x\nb", [STMT, w("a"), (";", "SEMI", U), ("# x", "COMMENT", U),
                   ("\n", "NEWLINE", U), STMT, w("b")]),
    ("a ;; b", [STMT, w("a"), (";", "SEMI", U), (";", "SEMI", U), STMT, w("b")]),
    ("user@host", [STMT, w("user"), ("@", "ERROR", U), w("host")]),
    ("HEAD~3", [STMT, w("HEAD~3")]),
    ("ls é😀", [STMT, w("ls"), w("é😀")]),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), SCAN_TABLE)
def test_scan(text: str, expected: list[tuple[str, str, str]]) -> None:
    assert rows(text) == expected


# One row per character that starts something A§7 defines: an ERROR token saying so,
# then scanning goes on.
NOT_IMPLEMENTED = [
    "echo 'x'", 'echo "x"', "echo $HOME", "echo @(x)", "(cd x)", "a &", "a && b",
    "a &> f", "a < f", "a > f", "a \\ b", "ls *.py", "ls a?", "ls [ab]", "echo {a,b}",
    "ls ~", "a || b", "a |& b", "a |> b", "a |$ b", "FOO=1 cmd", "! cmd", "@ x",
]  # fmt: skip


@pytest.mark.parametrize("text", NOT_IMPLEMENTED)
def test_not_implemented(text: str) -> None:
    result = scan(SourceFile("t", text))
    errors = [t for t in result.tokens if t.kind is Tok.ERROR]
    assert errors
    assert "not implemented yet" in result.diagnostics[0].message
    assert errors[0].diagnostic == result.diagnostics[0]
    assert result.diagnostics[0].span.start == errors[0].start


def test_scanning_continues_after_an_error() -> None:
    assert rows("a 'x' b") == [
        STMT, w("a"), ("'", "ERROR", U), w("x"), ("'", "ERROR", U), w("b"),
    ]  # fmt: skip


def test_unmatched_close_paren() -> None:
    result = scan(SourceFile("t", "a )"))
    assert result.diagnostics[0].message == "unexpected `)`"


# Statements that are Python: a STMT_P marker, then one ERROR for the rest of the line.
PYTHON_STATEMENTS = [
    "import json", "if x:", "else:", "x = 5", "x += 1", "type ls", "match x:",
    "return", "def f(): pass", "$EDITOR = 'vim'", "  indented", "\tindented",
]  # fmt: skip


@pytest.mark.parametrize("text", PYTHON_STATEMENTS)
def test_python_statement_is_not_implemented(text: str) -> None:
    got = rows(text)
    assert got[0] == ("", "STMT_P", "P")
    assert got[1][1:] == ("ERROR", U)
    assert got[1][0] == text.lstrip(" \t")
    assert len(got) == 2


# These stay commands: the keyword rule needs whitespace, `:`, `(`, `;` or EOL after it.
STILL_COMMANDS = ["import-im6 -x", "in.telnetd", "as -o x.o x.s", "x =5", "x == 5"]


@pytest.mark.parametrize("text", STILL_COMMANDS)
def test_command_not_taken_for_python(text: str) -> None:
    assert rows(text)[0] == STMT


def test_python_statement_after_semicolon_and_default_p() -> None:
    assert [r[1] for r in rows("a; import x")] == [
        "STMT_U", "W_TEXT", "SEMI", "STMT_P", "ERROR",
    ]  # fmt: skip
    assert rows("ls", default=Mode.P)[0] == ("", "STMT_P", "P")


def test_space_before() -> None:
    tokens = scan(SourceFile("t", "ab c;d")).tokens
    assert [(t.kind.name, t.space_before) for t in tokens] == [
        ("STMT_U", True), ("W_TEXT", True), ("W_TEXT", True),
        ("SEMI", False), ("STMT_U", False), ("W_TEXT", False),
    ]  # fmt: skip


# stop=n scans a prefix and returns the frames open there.
STOP_TABLE = [
    ("ls -la", 0, []),
    ("ls -la", 2, [FrameKind.U_LIST]),
    ("ls | grep", 6, [FrameKind.U_LIST]),
    ("ls\nx", 3, []),
    ("ls; ", 4, []),
    ("ls;x", 4, [FrameKind.U_LIST]),
]


@pytest.mark.parametrize(("text", "stop", "frames"), STOP_TABLE)
def test_stop(text: str, stop: int, frames: list[FrameKind]) -> None:
    result = scan(SourceFile("t", text), stop=stop)
    assert [f.kind for f in result.stack] == frames
    assert all(t.end <= stop for t in result.tokens)


@pytest.mark.parametrize(
    "text", ["", "\x00", "a\r\nb", "'''", "\\\n", "|||", ")(", "é\n\n  \n;"]
)
def test_never_raises(text: str) -> None:
    scan(SourceFile("t", text))
    for stop in range(len(text) + 1):
        scan(SourceFile("t", text), stop=stop)
