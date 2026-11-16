import ast
import linecache

import pytest

from tests.fakes import FakeBackend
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
        compile_xoxo(SourceFile("<xoxo-1>", "ls 'x'"), interactive=True)
