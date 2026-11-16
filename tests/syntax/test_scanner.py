"""Frame machinery and P text (T2.2), plus the literal U commands of T1.3."""

import pytest

from tests.syntax.helpers import frames, scanned, show
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import Mode, Tok

P = Mode.P

# --- literal U commands ------------------------------------------------------------

U_TABLE = [
    ("", ""),
    ("ls", "STMT_U W_TEXT[ls]"),
    ("ls -la", "STMT_U W_TEXT[ls] W_TEXT[-la]"),
    ("ls  -la\t.", "STMT_U W_TEXT[ls] W_TEXT[-la] W_TEXT[.]"),
    ("ls | grep py", "STMT_U W_TEXT[ls] PIPE[|] W_TEXT[grep] W_TEXT[py]"),
    ("a|b", "STMT_U W_TEXT[a] PIPE[|] W_TEXT[b]"),
    ("a; b", "STMT_U W_TEXT[a] SEMI[;] STMT_U W_TEXT[b]"),
    ("a;b", "STMT_U W_TEXT[a] SEMI[;] STMT_U W_TEXT[b]"),
    ("a\nb", "STMT_U W_TEXT[a] NEWLINE[\\n] STMT_U W_TEXT[b]"),
    ("a\n\n\nb", "STMT_U W_TEXT[a] NEWLINE[\\n] NEWLINE[\\n] NEWLINE[\\n] STMT_U W_TEXT[b]"),
    ("  \n", "NEWLINE[\\n]"),
    ("ls # list", "STMT_U W_TEXT[ls] COMMENT[# list]"),
    ("# only", "COMMENT[# only]"),
    ("a#b c#", "STMT_U W_TEXT[a#b] W_TEXT[c#]"),
    ("a; # x\nb", "STMT_U W_TEXT[a] SEMI[;] COMMENT[# x] NEWLINE[\\n] STMT_U W_TEXT[b]"),
    ("HEAD~3", "STMT_U W_TEXT[HEAD~3]"),
    ("ls é😀", "STMT_U W_TEXT[ls] W_TEXT[é😀]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), U_TABLE)
def test_u_commands(text: str, expected: str) -> None:
    assert show(text) == expected


# One row per character that starts something A§7 defines and is not scanned yet:
# an ERROR token saying so, then scanning goes on.
NOT_IMPLEMENTED = [
    "echo 'x'", 'echo "x"', "echo $HOME", "echo @(x)", "(cd x)", "a &", "a && b",
    "a &> f", "a < f", "a > f", "a \\ b", "ls *.py", "ls a?", "ls [ab]", "echo {a,b}",
    "ls ~", "a || b", "a |& b", "a |> b", "a |$ b", "FOO=1 cmd", "! cmd", "@ x",
]  # fmt: skip


@pytest.mark.parametrize("text", NOT_IMPLEMENTED)
def test_not_implemented(text: str) -> None:
    result = scanned(text)
    errors = [t for t in result.tokens if t.kind is Tok.ERROR]
    assert errors
    assert "not implemented yet" in result.diagnostics[0].message
    assert errors[0].diagnostic == result.diagnostics[0]
    assert result.diagnostics[0].span.start == errors[0].start


def test_scanning_continues_after_an_error() -> None:
    got = show("a 'x' b")
    assert got == "STMT_U W_TEXT[a] ERROR(') W_TEXT[x] ERROR(') W_TEXT[b]".replace(
        "ERROR(')", "ERROR[']"
    )


def test_unmatched_close_paren() -> None:
    assert scanned("a )").diagnostics[0].message == "unexpected `)`"


# These stay commands: the keyword rule needs whitespace, `:`, `(`, `;` or EOL after it.
STILL_COMMANDS = ["import-im6 -x", "in.telnetd", "as -o x.o x.s", "x =5", "x == 5"]


@pytest.mark.parametrize("text", STILL_COMMANDS)
def test_command_not_taken_for_python(text: str) -> None:
    assert show(text).startswith("STMT_U")


def test_space_before() -> None:
    tokens = scanned("ab c;d").tokens
    assert [(t.kind.name, t.space_before) for t in tokens] == [
        ("STMT_U", True), ("W_TEXT", True), ("W_TEXT", True),
        ("SEMI", False), ("STMT_U", False), ("W_TEXT", False),
    ]  # fmt: skip


# --- P text ------------------------------------------------------------------------

# (text, tokens) for statements that are Python by keyword or assignment (the
# classification proper is T2.3) or by default P (see P_DEFAULT_TABLE).
P_TABLE = [
    ("x = 5", "STMT_P PY[x] PY[=] PY[5]"),
    ("x += 1", "STMT_P PY[x] PY[+=] PY[1]"),
    ("import json", "STMT_P PY[import] PY[json]"),
    ("return", "STMT_P PY[return]"),
    ("x = 1; y = 2", "STMT_P PY[x] PY[=] PY[1] SEMI[;] STMT_P PY[y] PY[=] PY[2]"),
    ("x = 1\ny = 2",
     "STMT_P PY[x] PY[=] PY[1] NEWLINE[\\n] STMT_P PY[y] PY[=] PY[2]"),
    ("x = 1  # note", "STMT_P PY[x] PY[=] PY[1] COMMENT[# note]"),
    ("x = 'a b' + \"c\"", "STMT_P PY[x] PY[=] PY_STR['a b'] PY[+] PY_STR[\"c\"]"),
    ("x = rb'\\d'", "STMT_P PY[x] PY[=] PY_STR[rb'\\d']"),
    ("x = '''a\nb''' + 1",
     "STMT_P PY[x] PY[=] PY_STR['''a\\nb'''] PY[+] PY[1]"),
    ("x = f\"a{b['k']}c\"", "STMT_P PY[x] PY[=] PY_STR[f\"a{b['k']}c\"]"),
    ("x = 1_000.5e-3j + 0xFF", "STMT_P PY[x] PY[=] PY[1_000.5e-3j] PY[+] PY[0xFF]"),
    ("x = a ** b // c >> d -> e",
     "STMT_P PY[x] PY[=] PY[a] PY[**] PY[b] PY[//] PY[c] PY[>>] PY[d] PY[->] PY[e]"),
    # brackets and continuation lines
    ("x = (1, [2], {3: 4})",
     "STMT_P PY[x] PY[=] PY_OPEN[(] PY[1] PY[,] PY_OPEN[[] PY[2] PY_CLOSE[]] PY[,] "
     "PY_OPEN[{] PY[3] PY[:] PY[4] PY_CLOSE[}] PY_CLOSE[)]"),
    ("x = (1,\n     2)",
     "STMT_P PY[x] PY[=] PY_OPEN[(] PY[1] PY[,] CONT[\\n] PY[2] PY_CLOSE[)]"),
    ("x = 1 + \\\n    2", "STMT_P PY[x] PY[=] PY[1] PY[+] CONT[\\\\n] PY[2]"),
    ("x = [\n\n1]", "STMT_P PY[x] PY[=] PY_OPEN[[] CONT[\\n] CONT[\\n] PY[1] PY_CLOSE[]]"),
    # header colons (A§7.4)
    ("if x: y", "STMT_P PY[if] PY[x] HEADER_COLON[:] STMT_P PY[y]"),
    ("else:", "STMT_P PY[else] HEADER_COLON[:]"),
    ("if x:\n", "STMT_P PY[if] PY[x] HEADER_COLON[:] NEWLINE[\\n]"),
    ("for k, v in d.items(): print(k)",
     "STMT_P PY[for] PY[k] PY[,] PY[v] PY[in] PY[d] PY[.] PY[items] PY_OPEN[(] "
     "PY_CLOSE[)] HEADER_COLON[:] STMT_P PY[print] PY_OPEN[(] PY[k] PY_CLOSE[)]"),
    ("def f(a: int = 1) -> int: return a",
     "STMT_P PY[def] PY[f] PY_OPEN[(] PY[a] PY[:] PY[int] PY[=] PY[1] PY_CLOSE[)] "
     "PY[->] PY[int] HEADER_COLON[:] STMT_P PY[return] PY[a]"),
    ("if lambda: 0: pass",
     "STMT_P PY[if] PY[lambda] PY[:] PY[0] HEADER_COLON[:] STMT_P PY[pass]"),
    ("if (x := 1): pass",
     "STMT_P PY[if] PY_OPEN[(] PY[x] PY[:=] PY[1] PY_CLOSE[)] HEADER_COLON[:] "
     "STMT_P PY[pass]"),
    ("if x := 1: pass",
     "STMT_P PY[if] PY[x] PY[:=] PY[1] HEADER_COLON[:] STMT_P PY[pass]"),
    ("x = lambda a: a", "STMT_P PY[x] PY[=] PY[lambda] PY[a] PY[:] PY[a]"),
    ("with a as b: c; d",
     "STMT_P PY[with] PY[a] PY[as] PY[b] HEADER_COLON[:] STMT_P PY[c] SEMI[;] "
     "STMT_P PY[d]"),
    ("async def f(): pass",
     "STMT_P PY[async] PY[def] PY[f] PY_OPEN[(] PY_CLOSE[)] HEADER_COLON[:] "
     "STMT_P PY[pass]"),
    ("match x:", "STMT_P PY[match] PY[x] HEADER_COLON[:]"),
    ("  x: int = 1", "INDENT[  ] STMT_P PY[x] PY[:] PY[int] PY[=] PY[1]"),  # no header
    # mismatched closers
    ("x = (1]", "STMT_P PY[x] PY[=] PY_OPEN[(] PY[1] ERROR[]]"),
    ("x = 1)", "STMT_P PY[x] PY[=] PY[1] ERROR[)]"),
    ("x = {1)}", "STMT_P PY[x] PY[=] PY_OPEN[{] PY[1] ERROR[)] PY_CLOSE[}]"),
    ("x = 'abc\ny", "STMT_P PY[x] PY[=] ERROR['abc] NEWLINE[\\n] STMT_U W_TEXT[y]"),
    # unicode names
    ("é = 1", "STMT_P PY[é] PY[=] PY[1]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), P_TABLE)
def test_p_text(text: str, expected: str) -> None:
    assert show(text) == expected


# The default mode P: every statement is Python, indented or not.
P_DEFAULT_TABLE = [
    ("ls -la", "STMT_P PY[ls] PY[-] PY[la]"),
    ("f(x)\ng(y)", "STMT_P PY[f] PY_OPEN[(] PY[x] PY_CLOSE[)] NEWLINE[\\n] STMT_P "
                   "PY[g] PY_OPEN[(] PY[y] PY_CLOSE[)]"),
    ("a; b", "STMT_P PY[a] SEMI[;] STMT_P PY[b]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), P_DEFAULT_TABLE)
def test_default_p(text: str, expected: str) -> None:
    assert show(text, default=P) == expected


# Indentation: an indented line is Python by default (A§7.2).
INDENT_TABLE = [
    ("  y", "INDENT[  ] STMT_P PY[y]"),
    ("\ty", "INDENT[\\t] STMT_P PY[y]"),
    ("if x:\n    y = 1\n    z",
     "STMT_P PY[if] PY[x] HEADER_COLON[:] NEWLINE[\\n] INDENT[    ] STMT_P PY[y] "
     "PY[=] PY[1] NEWLINE[\\n] INDENT[    ] STMT_P PY[z]"),
    ("if x:\n    y\nls", "STMT_P PY[if] PY[x] HEADER_COLON[:] NEWLINE[\\n] INDENT[    ] "
                         "STMT_P PY[y] NEWLINE[\\n] STMT_U W_TEXT[ls]"),
    ("  # comment\nls", "COMMENT[# comment] NEWLINE[\\n] STMT_U W_TEXT[ls]"),
    ("  \nls", "NEWLINE[\\n] STMT_U W_TEXT[ls]"),
    ("a; b", "STMT_U W_TEXT[a] SEMI[;] STMT_U W_TEXT[b]"),
    ("  a; b", "INDENT[  ] STMT_P PY[a] SEMI[;] STMT_P PY[b]"),
    ("x = (1,\n  2)\nls", "STMT_P PY[x] PY[=] PY_OPEN[(] PY[1] PY[,] CONT[\\n] PY[2] "
                          "PY_CLOSE[)] NEWLINE[\\n] STMT_U W_TEXT[ls]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), INDENT_TABLE)
def test_indentation(text: str, expected: str) -> None:
    assert show(text) == expected


def test_indent_value_is_the_width() -> None:
    (indent,) = [t for t in scanned("    y").tokens if t.kind is Tok.INDENT]
    assert indent.value == 4


# The default mode for a statement that would start at the end of the text.
NEXT_DEFAULT = [
    ("", Mode.U),
    ("ls", Mode.U),
    ("ls\n", Mode.U),
    ("ls; ", Mode.U),
    ("if x:\n    ", Mode.P),
    ("if x: ", Mode.P),
    ("    y;", Mode.P),
    ("if x:\n    y\n", Mode.U),
    ("if x:\n  # c\n", Mode.U),
]


@pytest.mark.parametrize(("text", "expected"), NEXT_DEFAULT)
def test_next_default(text: str, expected: Mode) -> None:
    assert scanned(text).next_default is expected


# --- frames ------------------------------------------------------------------------

# stop=n scans a prefix and returns the frames open there; MODULE is always first.
STOP_TABLE = [
    ("ls -la", 0, ["MODULE"]),
    ("ls -la", 2, ["MODULE", "U_LIST"]),
    ("ls | grep", 6, ["MODULE", "U_LIST"]),
    ("ls\nx", 3, ["MODULE"]),
    ("ls; ", 4, ["MODULE"]),
    ("ls;x", 4, ["MODULE", "U_LIST"]),
    ("x = 1", 5, ["MODULE", "P_REGION"]),
    ("x = (1", 6, ["MODULE", "P_REGION", "P_BRACKET"]),
    ("x = (1, [2", 10, ["MODULE", "P_REGION", "P_BRACKET", "P_BRACKET"]),
    ("x = (1)", 7, ["MODULE", "P_REGION"]),
    ("x = 'ab", 7, ["MODULE", "P_REGION", "P_STR"]),
    ("x = '''a\nb", 10, ["MODULE", "P_REGION", "P_STR"]),
    ("x = 'ab'", 8, ["MODULE", "P_REGION"]),
    ('x = f"a{b', 9, ["MODULE", "P_REGION", "P_STR", "P_FFIELD"]),
    ('x = f"a{b.c(', 12, ["MODULE", "P_REGION", "P_STR", "P_FFIELD", "P_BRACKET"]),
    ('x = f"a{b}c', 11, ["MODULE", "P_REGION", "P_STR"]),
    ('x = f"a{b:>{w', 13, ["MODULE", "P_REGION", "P_STR"]),
    ('x = f"{f"{y', 11, ["MODULE", "P_REGION", "P_STR", "P_FFIELD", "P_STR", "P_FFIELD"]),
    ("if x:", 5, ["MODULE"]),
    ("if x: y", 7, ["MODULE", "P_REGION"]),
    ("if x:\n  ", 8, ["MODULE"]),
]  # fmt: skip


@pytest.mark.parametrize(("text", "stop", "expected"), STOP_TABLE)
def test_stop(text: str, stop: int, expected: list[str]) -> None:
    result = scan(SourceFile("t", text), stop=stop)
    assert frames(text, stop=stop) == expected
    assert all(t.end <= stop for t in result.tokens)


def test_module_frame_holds_the_default() -> None:
    assert scanned("ls").stack[0].stmt_default is Mode.U
    assert scanned("ls", default=P).stack[0].stmt_default is Mode.P


def test_formatted_string_pieces() -> None:
    """A string left open in a field is split around the fields it holds."""
    assert show('f"a{b}c{d.e', stop=None, default=P) == (
        'STMT_P PY_STR[f"a{] PY[b] PY_STR[}c{] PY[d] PY[.] PY[e]'
    )


@pytest.mark.parametrize(
    "text",
    [
        "", "\x00", "a\r\nb", "'''", "\\\n", "|||", ")(", "é\n\n  \n;", "x = (", "x = f'{",
        'x = f"{a:{b', "if x:\n  if", "lambda", "x = 'a\\", "\\", "else: else: else:",
    ],
)  # fmt: skip
def test_never_raises(text: str) -> None:
    for default in Mode:
        scan(SourceFile("t", text), default=default)
        for stop in range(len(text) + 1):
            scan(SourceFile("t", text), default=default, stop=stop)
