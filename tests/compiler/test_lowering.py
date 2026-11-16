import ast
import contextlib
import linecache

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.cases import ALL, PURE_U, SPEC_14
from tests.fakes import FakeBackend
from tests.syntax.test_rule1 import FRAGMENTS
from xoxo.compiler import compile_xoxo
from xoxo.compiler.lower import lower_module
from xoxo.runtime import Session
from xoxo.runtime.types import Command
from xoxo.syntax import SourceFile, XoxoSyntaxError, parse


def lowered(text: str) -> ast.Module:
    src = SourceFile("<test>", text)
    return lower_module(parse(src), src, interactive=True)


def unparse(text: str) -> str:
    return ast.unparse(lowered(text))


# Golden table: source -> ast.unparse(lowered module). `O` stands for `__xoxo__`.
GOLDEN = [
    ("", ""),
    ("ls", "O.run([O.cmd(['ls'])])"),
    (
        "ls -la | grep py",
        "O.run([O.cmd(['ls', '-la']), O.cmd(['grep', 'py'])], joins=('|',))",
    ),
    ("a; b", "O.run([O.cmd(['a'])])\nO.run([O.cmd(['b'])])"),
    ("a\nb c", "O.run([O.cmd(['a'])])\nO.run([O.cmd(['b', 'c'])])"),
    (
        "a | b | c",
        "O.run([O.cmd(['a']), O.cmd(['b']), O.cmd(['c'])], joins=('|', '|'))",
    ),
    ("ls # comment\n\n# more\n", "O.run([O.cmd(['ls'])])"),
    # words (T3.6): a constant unless something in the word expands
    ("ls *.py", "O.run([O.cmd(['ls', O.word(('bare', '*.py'))])])"),
    ("echo ~/x", "O.run([O.cmd(['echo', O.word(('bare', '~/x'))])])"),
    ("echo ~", "O.run([O.cmd(['echo', O.word(('bare', '~'))])])"),
    (
        'echo $HOME "$HOME/x"',
        "O.run([O.cmd(['echo', O.word(('env', 'HOME')),"
        " O.word(('env', 'HOME'), ('lit', '/x'))])])",
    ),
    (
        "EDITOR=vim git rebase -i HEAD~3",
        "O.run([O.cmd(['git', 'rebase', '-i', 'HEAD~3'], env=[('EDITOR', 'vim')])])",
    ),
    ("echo '*' a\\*", "O.run([O.cmd(['echo', '*', 'a*'])])"),
    ("echo ${X:-d}", "O.run([O.cmd(['echo', O.word(('env_default', 'X', 'd'))])])"),
    ("echo ${X:-}", "O.run([O.cmd(['echo', O.word(('env_default', 'X', ''))])])"),
    ("echo $?", "O.run([O.cmd(['echo', O.word(('status',))])])"),
    ("echo \"a b\" 'c d' e\\ f", "O.run([O.cmd(['echo', 'a b', 'c d', 'e f'])])"),
    ('echo ""', "O.run([O.cmd(['echo', ''])])"),
    (
        'echo a"$X"b',
        "O.run([O.cmd(['echo', O.word(('bare', 'a'), ('env', 'X'), ('bare', 'b'))])])",
    ),
    (  # lit and bare stay apart: globbing depends on it
        "echo a*'b'*",
        "O.run([O.cmd(['echo', O.word(('bare', 'a*'), ('lit', 'b'), ('bare', '*'))])])",
    ),
    ("echo a~ x[ a]", "O.run([O.cmd(['echo', 'a~', 'x[', 'a]'])])"),
    ("cat <<< a*", "O.run([O.cmd(['cat'], redirects=[O.redir(0, '<<<', 'a*')])])"),
    (
        "cat <<< ~/x",
        "O.run([O.cmd(['cat'], redirects=[O.redir(0, '<<<', "
        "O.word(('bare', '~/x'), glob=False))])])",
    ),
    ("echo \"~\" '~/x' \\~", "O.run([O.cmd(['echo', '~', '~/x', '~'])])"),
    ("$EDITOR x", "O.run([O.cmd([O.word(('env', 'EDITOR')), 'x'])])"),
    ("FOO= cmd", "O.run([O.cmd(['cmd'], env=[('FOO', '')])])"),
    (  # env values: tilde and substitutions, never a glob
        "A=~/x B=*.py C=$X D=a\\ b cmd",
        "O.run([O.cmd(['cmd'], env=[('A', O.word(('bare', '~/x'), glob=False)),"
        " ('B', '*.py'), ('C', O.word(('env', 'X'), glob=False)), ('D', 'a b')])])",
    ),
    # `|&` and `!` (T3.10)
    ("make |& tee log", "O.run([O.cmd(['make']), O.cmd(['tee', 'log'])], joins=('|&',))"),
    (
        "a | b |& c",
        "O.run([O.cmd(['a']), O.cmd(['b']), O.cmd(['c'])], joins=('|', '|&'))",
    ),
    ("! grep -q x f", "O.run([O.cmd(['grep', '-q', 'x', 'f'])], bang=True)"),
    ("! a | b", "O.run([O.cmd(['a']), O.cmd(['b'])], joins=('|',), bang=True)"),
    # redirections (T3.9)
    ("cat < f", "O.run([O.cmd(['cat'], redirects=[O.redir(0, '<', 'f')])])"),
    ("ls > $X", "O.run([O.cmd(['ls'], redirects=[O.redir(1, '>', O.word(('env', 'X')))])])"),
    ("ls 2>&1", "O.run([O.cmd(['ls'], redirects=[O.redir(2, 'dup', 1)])])"),
    ('cat <<< "a b"', "O.run([O.cmd(['cat'], redirects=[O.redir(0, '<<<', 'a b')])])"),
    (
        "sort < f > g 2>> e",
        "O.run([O.cmd(['sort'], redirects=[O.redir(0, '<', 'f'),"
        " O.redir(1, '>', 'g'), O.redir(2, '>>', 'e')])])",
    ),
    ("ls > *.log", "O.run([O.cmd(['ls'], redirects=[O.redir(1, '>', O.word(('bare', '*.log')))])])"),
    ("ls &> ~/o", "O.run([O.cmd(['ls'], redirects=[O.redir(1, '&>', O.word(('bare', '~/o')))])])"),
    (
        "A=1 sort < f | wc 2>&1",
        "O.run([O.cmd(['sort'], redirects=[O.redir(0, '<', 'f')], env=[('A', '1')]),"
        " O.cmd(['wc'], redirects=[O.redir(2, 'dup', 1)])], joins=('|',))",
    ),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), GOLDEN)
def test_golden(text: str, expected: str) -> None:
    assert unparse(text) == expected.replace("O.", "__xoxo__.")


def test_locations_follow_the_source() -> None:
    tree = lowered("ls\né | grep é")
    ast.fix_missing_locations(tree)
    first, second = tree.body
    assert (first.lineno, first.col_offset, first.end_col_offset) == (1, 0, 2)
    assert (second.lineno, second.col_offset, second.end_col_offset) == (2, 0, 12)
    run = second.value  # type: ignore[attr-defined]
    cmd1, cmd2 = run.args[0].elts
    assert (cmd1.col_offset, cmd1.end_col_offset) == (0, 2)  # "é": 2 UTF-8 bytes
    assert (cmd2.col_offset, cmd2.end_col_offset) == (5, 12)  # "grep é" in bytes
    word = cmd2.args[0].elts[1]
    assert (word.lineno, word.col_offset, word.end_col_offset) == (2, 10, 12)


def test_exec_against_ops_over_fake_backend() -> None:
    backend = FakeBackend([(0, 1), (0,)])
    session = Session(backend, {})
    namespace = {"__xoxo__": session.ops}
    code = compile_xoxo(
        SourceFile("<xoxo-1>", "ls -la | grep py; echo done"), interactive=True
    )
    exec(code, namespace)
    assert backend.started == [
        (Command(("ls", "-la")), Command(("grep", "py"))),
        (Command(("echo", "done")),),
    ]
    assert session.last_result.rc == 0


def test_compile_registers_the_source_in_linecache() -> None:
    src = SourceFile("<xoxo-7>", "ls\nls -la")
    code = compile_xoxo(src, interactive=True)
    assert code.co_filename == "<xoxo-7>"
    assert linecache.getline("<xoxo-7>", 2) == "ls -la\n"
    linecache.checkcache("<xoxo-7>")
    assert linecache.getline("<xoxo-7>", 1) == "ls\n"
    compile_xoxo(SourceFile("<xoxo-8>", "ls\n"), interactive=True)
    assert linecache.getline("<xoxo-8>", 2) == ""
    compile_xoxo(SourceFile("<xoxo-9>", ""), interactive=True)
    assert linecache.getline("<xoxo-9>", 1) == ""


def test_syntax_errors_propagate() -> None:
    with pytest.raises(XoxoSyntaxError, match="not implemented yet"):
        compile_xoxo(SourceFile("<xoxo-1>", "ls $(x)"), interactive=True)


# SPEC §14, the lines that are pure Unix text (M3 exit): source -> lowering.
SPEC_LINES = {
    "ls -la | grep py": (
        "O.run([O.cmd(['ls', '-la']), O.cmd(['grep', 'py'])], joins=('|',))"
    ),
    "EDITOR=vim git rebase -i HEAD~3": (
        "O.run([O.cmd(['git', 'rebase', '-i', 'HEAD~3'], env=[('EDITOR', 'vim')])])"
    ),
    "find . -name '*.orig' -exec rm {} \\;": (
        "O.run([O.cmd(['find', '.', '-name', '*.orig', '-exec', 'rm', '{}', ';'])])"
    ),
    "rg '\\bfoo\\b' src": "O.run([O.cmd(['rg', '\\\\bfoo\\\\b', 'src'])])",
    "ssh user@host uptime": "O.run([O.cmd(['ssh', 'user@host', 'uptime'])])",
    'echo "exit status: $?"': (
        "O.run([O.cmd(['echo', O.word(('lit', 'exit status: '), ('status',))])])"
    ),
}


def test_spec_lines_are_all_covered() -> None:
    assert set(SPEC_LINES) == set(PURE_U)


@pytest.mark.parametrize(("text", "expected"), SPEC_LINES.items())
def test_spec_line_lowering(text: str, expected: str) -> None:
    assert unparse(text) == expected.replace("O.", "__xoxo__.")


# SPEC §14 lines that M5 lowers as it goes (T5.11 pins them all).
LOWERED_IN_M5 = {"$ type ls": "O.run([O.cmd(['type', 'ls'])])"}


@pytest.mark.parametrize(("text", "expected"), LOWERED_IN_M5.items())
def test_spec_lines_of_m5(text: str, expected: str) -> None:
    assert unparse(text) == expected.replace("O.", "__xoxo__.")


@pytest.mark.parametrize(
    "text", [line for line in SPEC_14 if line not in PURE_U | LOWERED_IN_M5.keys()]
)
def test_the_other_spec_lines_are_not_implemented_yet(text: str) -> None:
    """Never another reading (A§1 principle 5): an error until M5 and M6."""
    with pytest.raises(XoxoSyntaxError):
        compile_xoxo(SourceFile("<spec>", text), interactive=True)


# Fragments that start and end redirections, pipes and prefixes.
REDIRECTION_FRAGMENTS = ["> f", "2>&1", "<<< x", "|&", "! ", "FOO=1 ", "< f", "&> f"]


@settings(max_examples=500, deadline=None)
@given(
    text=st.lists(
        st.sampled_from([*FRAGMENTS, *ALL, *REDIRECTION_FRAGMENTS]),
        min_size=1,
        max_size=8,
    ).map(" ".join)
)
def test_compiling_raises_nothing_but_syntax_errors(text: str) -> None:
    """Found by fuzzing: `> f` alone crashed the parser with an AssertionError."""
    with contextlib.suppress(XoxoSyntaxError):
        compile_xoxo(SourceFile("<fuzz>", text), interactive=True)
