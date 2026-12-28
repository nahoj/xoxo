"""Tracebacks and syntax errors point at the xoxo source (E5)."""

import ast
import itertools
import warnings
from types import SimpleNamespace

import pytest

from tests.fakes import FakeBackend, namespace_for
from xoxo.compiler import compile_xoxo
from xoxo.compiler.lower import lower_module
from xoxo.runtime import Session
from xoxo.runtime.at_session import AtSession
from xoxo.syntax import SourceFile, parse
from xoxo.syntax.diagnostics import XoxoSyntaxError


def failing_position(text: str) -> tuple[int, int, int, int]:
    """Run ``text``; the (line, end line, col, end col) that the innermost frame of the
    exception points at, as ``co_positions()`` says (columns in UTF-8 bytes)."""
    backend = FakeBackend()
    backend.env["HOME"] = "/h"
    session = Session(backend, {})
    code = compile_xoxo(SourceFile("<xoxo-1>", text), interactive=True)
    with pytest.raises(NameError) as raised:
        exec(
            code,
            {
                **namespace_for(session),
                "__xoxo_at__": AtSession(
                    backend, session.variables, lambda: session.last_result
                ),
            },
        )
    traceback = raised.value.__traceback__
    assert traceback is not None
    while traceback.tb_next is not None:
        traceback = traceback.tb_next
    positions = itertools.islice(traceback.tb_frame.f_code.co_positions(), None)
    line, end_line, col, end_col = list(positions)[traceback.tb_lasti // 2]
    assert None not in (line, end_line, col, end_col)
    return line, end_line, col, end_col  # type: ignore[return-value]


def test_a_name_error_after_a_hole_points_at_the_name() -> None:
    """Second line, after a U statement and a hole, with a multibyte name (E5): the
    columns are those of the source, where `$HOME` is shorter than its placeholder."""
    line = "@ y = $HOME + undefined_é"
    start = len(line[: line.index("undefined_é")].encode())
    width = len("undefined_é".encode())
    assert failing_position(f"ls\n{line}\n") == (2, 2, start, start + width)


def test_a_name_error_after_multibyte_text() -> None:
    assert failing_position("é = 1\n@ y = é + undefined_x\n") == (2, 2, 11, 22)


def test_a_name_error_in_a_block_after_a_command() -> None:
    text = "for f in [1]:\n    $ echo a\n    y = f + undefined\n"
    assert failing_position(text) == (3, 3, 12, 21)


def test_every_statement_has_its_source_position() -> None:
    text = "é = $X\nfor f in xs:\n    $ wc -l f\n    z = $?\n"
    src = SourceFile("<t>", text)
    tree = lower_module(parse(src), src, interactive=True)
    lines = [
        (n.lineno, n.col_offset) for n in ast.walk(tree) if isinstance(n, ast.stmt)
    ]
    assert lines == [(1, 0), (2, 0), (3, 4), (4, 4)]


def test_a_name_error_in_a_function_side_points_at_the_name() -> None:
    """`x |> undefined_f` calls `undefined_f(x)`: the carets are under the name."""
    line = "@ y = 5 |> undefined_f"
    start = line.index("undefined_f")
    assert failing_position(line) == (1, 1, start, start + len("undefined_f"))


def test_a_name_error_in_a_stage_with_it_points_at_the_name() -> None:
    line = "@ y = 5 |> f(it, undefined_é)"
    start = len(line[: line.index("undefined_é")].encode())
    width = len("undefined_é".encode())
    assert failing_position(f"f = print\n{line}") == (2, 2, start, start + width)


@pytest.mark.parametrize(
    "line",
    ["@ y = 'é' |> x => x + undefined_é", "@ y = 'é' |> (x, z=undefined_é) => x"],
    ids=["body", "default"],
)
def test_a_name_error_in_an_arrow_lambda_points_at_the_name(line: str) -> None:
    start = len(line[: line.index("undefined_é")].encode())
    width = len("undefined_é".encode())
    assert failing_position(line) == (1, 1, start, start + width)


def test_a_syntax_error_in_an_arrow_body_is_at_the_source() -> None:
    with pytest.raises(XoxoSyntaxError) as raised:
        compile_xoxo(SourceFile("<xoxo-1>", "a |> x => 1 +"), interactive=False)
    diagnostic = raised.value.diagnostic
    assert "__xoxo" not in diagnostic.message
    assert diagnostic.span.start == len("a |> x => 1 +")


def test_a_name_error_after_a_u_first_stage_points_at_the_function() -> None:
    line = "ls |> undefined_g"
    start = line.index("undefined_g")
    assert failing_position(line) == (1, 1, start, start + len("undefined_g"))


# --- Python's own texts name source lines (T9.3) -------------------------

JOINED = "x = [1] |>\n  len\n"  # one rewritten line for two source lines


def compile_error(text: str) -> str:
    with pytest.raises(XoxoSyntaxError) as raised:
        compile_xoxo(SourceFile("<xoxo-1>", text), interactive=False)
    return raised.value.diagnostic.message


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (JOINED + "if x:\nprint(1)\n", "'if' statement on line 3"),
        (
            JOINED + "for y in x:\n    pass\nelse:\nz = 1\n",
            "'else' statement on line 5",
        ),
        ("if x:\nprint(1)\n", "'if' statement on line 1"),
    ],
)
def test_a_line_number_in_pythons_message_is_a_source_line(
    text: str, expected: str
) -> None:
    assert compile_error(text).endswith(expected)


def test_a_message_without_a_line_is_unchanged() -> None:
    assert compile_error(JOINED + "x = = 1\n") == "invalid syntax"


def test_a_syntax_warning_names_the_source_line() -> None:
    src = SourceFile("<warned>", JOINED + 'y = "\\d"\n')
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        compile_xoxo(src, interactive=False)
    assert [(w.category, w.filename, w.lineno) for w in caught] == [
        (SyntaxWarning, "<warned>", 3)
    ]


def test_a_syntax_warning_follows_the_users_filters() -> None:
    src = SourceFile("<warned>", 'y = "\\d"\n')
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(SyntaxWarning):
            compile_xoxo(src, interactive=False)


# What a script needs of the runtime for a dropped value (`Ops.check`).
NAMESPACE = {"__xoxo__": SimpleNamespace(check=lambda value: value), "__xoxo_n__": 0}


# One-line nested blocks (T9.5): errors and tracebacks point at the source line.
def test_a_run_time_error_in_a_nested_line_points_at_the_source() -> None:
    text = "for x in [1, 0]: if True: print(1 / x)"
    code = compile_xoxo(SourceFile("<xoxo-1>", text), interactive=False)
    with pytest.raises(ZeroDivisionError) as raised:
        exec(code, NAMESPACE)
    traceback = raised.value.__traceback__
    assert traceback is not None
    while traceback.tb_next is not None:
        traceback = traceback.tb_next
    positions = list(traceback.tb_frame.f_code.co_positions())[traceback.tb_lasti // 2]
    start = text.index("1 / x")
    assert positions == (1, 1, start, start + len("1 / x"))


def compile_error_at(text: str) -> tuple[str, int]:
    """The message and the source line of the error of ``text``."""
    src = SourceFile("<xoxo-1>", text)
    with pytest.raises(XoxoSyntaxError) as raised:
        compile_xoxo(src, interactive=False)
    diagnostic = raised.value.diagnostic
    return diagnostic.message, src.line_col(diagnostic.span.start)[0]


@pytest.mark.parametrize(
    ("text", "message", "line"),
    [
        (
            "if a: for x in y:",
            "expected an indented block after 'for' statement on line 1",
            1,
        ),
        (
            "if a: for x in y:\n          f(x)\n        g()",
            "unindent does not match any outer indentation level",
            3,
        ),
        (
            "if a:\n    x()\n   else: y()",
            "unindent does not match any outer indentation level",
            3,
        ),
        ("with a: b()\nelse: c()", "invalid syntax", 2),
        (
            "if a: if b:\nc()",
            "the block of `if` (line 1) must be indented past its column 6",
            2,
        ),
        (
            "if a: for f in fs: g(f)\n   else: y()",
            "this `else` lines up with no header",
            2,
        ),
    ],
)
def test_python_errors_in_nested_lines_are_at_source_lines(
    text: str, message: str, line: int
) -> None:
    assert compile_error_at(text) == (message, line)


def test_a_run_time_error_in_a_same_line_clause_points_at_the_source() -> None:
    text = "if False: pass else: print(1 / 0)"
    code = compile_xoxo(SourceFile("<xoxo-1>", text), interactive=False)
    with pytest.raises(ZeroDivisionError) as raised:
        exec(code, NAMESPACE)
    traceback = raised.value.__traceback__
    assert traceback is not None
    while traceback.tb_next is not None:
        traceback = traceback.tb_next
    positions = list(traceback.tb_frame.f_code.co_positions())[traceback.tb_lasti // 2]
    start = text.index("1 / 0")
    assert positions == (1, 1, start, start + len("1 / 0"))


@pytest.mark.parametrize(
    ("text", "covered"),
    [
        ("if a: for f in fs: g(f)\n   else: y()", "else"),  # E1
        ("if a: with l: x()\n      else: y()", "else"),  # E2
        ("@ if a:\n  x()", "x"),  # E3
        ("for f in fs: with l: x() elif c: y()", "elif"),  # E4
    ],
)
def test_the_plans_errors_have_their_carets_at_the_token(
    text: str, covered: str
) -> None:
    src = SourceFile("<xoxo-1>", text)
    with pytest.raises(XoxoSyntaxError) as raised:
        compile_xoxo(src, interactive=False)
    span = raised.value.diagnostic.span
    assert text[span.start : span.end] == covered


def test_a_name_error_after_the_session_object_points_at_the_name() -> None:
    """`@` is shorter than the name it stands for: the columns are the source's."""
    line = "y = @.env.get('a', undefined_x)"
    start = line.index("undefined_x")
    assert failing_position(line + "\n") == (1, 1, start, start + len("undefined_x"))
