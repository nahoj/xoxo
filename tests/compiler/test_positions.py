"""Tracebacks and syntax errors point at the xoxo source (E5, A§11)."""

import ast
import itertools

import pytest

from tests.fakes import FakeBackend
from xoxo.compiler import compile_xoxo
from xoxo.compiler.lower import lower_module
from xoxo.runtime import Session
from xoxo.syntax import SourceFile, parse


def failing_position(text: str) -> tuple[int, int, int, int]:
    """Run ``text``; the (line, end line, col, end col) that the innermost frame of the
    exception points at, as ``co_positions()`` says (columns in UTF-8 bytes)."""
    backend = FakeBackend()
    backend.env["HOME"] = "/h"
    session = Session(backend, {})
    code = compile_xoxo(SourceFile("<xoxo-1>", text), interactive=True)
    with pytest.raises(NameError) as raised:
        exec(code, {"__xoxo__": session.ops})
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


def test_a_name_error_after_a_u_first_stage_points_at_the_function() -> None:
    line = "ls |> undefined_g"
    start = line.index("undefined_g")
    assert failing_position(line) == (1, 1, start, start + len("undefined_g"))
