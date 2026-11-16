import pytest

from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.source import SourceFile, Span

# (text, span, message, hint, expected rendering)
ROWS = [
    (
        "ls $",
        Span(3, 4),
        "bad variable",
        None,
        '  File "<xoxo-1>", line 1\n    ls $\n       ^\nxoxo: bad variable',
    ),
    (
        "echo f\"x\"",
        Span(5, 6),
        "string prefix",
        "use @(f\"...\")",
        '  File "<xoxo-1>", line 1\n    echo f"x"\n         ^\n'
        'xoxo: string prefix\nhint: use @(f"...")',
    ),
    (
        "ok\nmake (a)\nz",
        Span(8, 11),
        "no parens",
        "use `@ `",
        '  File "<xoxo-1>", line 2\n    make (a)\n         ^^^\n'
        "xoxo: no parens\nhint: use `@ `",
    ),
    (
        "é echo 😀 (x",
        Span(9, 11),
        "unclosed",
        None,
        '  File "<xoxo-1>", line 1\n    é echo 😀 (x\n             ^^\nxoxo: unclosed',
    ),
    (
        "ab\ncd",
        Span(1, 4),
        "crosses a line end",
        None,
        '  File "<xoxo-1>", line 1\n    ab\n     ^\nxoxo: crosses a line end',
    ),
    (
        "a b",
        Span(3, 3),
        "empty span at the end",
        None,
        '  File "<xoxo-1>", line 1\n    a b\n       ^\nxoxo: empty span at the end',
    ),
    (
        "\tls (",
        Span(4, 5),
        "tab keeps alignment",
        None,
        '  File "<xoxo-1>", line 1\n    \tls (\n    \t   ^\nxoxo: tab keeps alignment',
    ),
]  # fmt: skip


@pytest.mark.parametrize(("text", "span", "message", "hint", "expected"), ROWS)
def test_render(
    text: str, span: Span, message: str, hint: str | None, expected: str
) -> None:
    src = SourceFile("<xoxo-1>", text)
    error = XoxoSyntaxError(Diagnostic(span, message, hint), src)
    assert error.render() == expected
    assert str(error) == message
