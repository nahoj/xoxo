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


# --- reserved placeholder names (T7.10) ------------------------------------------------

# (text, the reserved name that is reported, or None)
RESERVED = [
    ("@ __xh0__ = 1", "__xh0__"),
    ("@ print(__xoxo_vp__)", "__xoxo_vp__"),
    ("x = 1\n@ y = __xoxo_dot__ + 2", "__xoxo_dot__"),
    ("__xoxo_lp__ = 1", "__xoxo_lp__"),
    ("@ f(__xoxo_up__)", "__xoxo_up__"),
    ("@ (__xoxo_paren__)", "__xoxo_paren__"),
    ("@ __xh12__ = 1", "__xh12__"),
    ('@ "__xh0__"', None),  # inside a string it is text
    ("@ x = 1  # __xh0__", None),  # and in a comment
    ("@ a__xh0__ = 1", None),  # a longer name is no placeholder
    ("@ __xh0 = 1", None),
    ("@ __xhx__ = 1", None),
    ("echo __xh0__", None),  # a word of a command is text too
    ("@ x = '__xoxo_vp__'", None),
]


@pytest.mark.parametrize(("text", "name"), RESERVED)
def test_reserved_names(text: str, name: str | None) -> None:
    from xoxo.syntax import parse

    src = SourceFile("<test>", text)
    if name is None:
        parse(src)
        return
    with pytest.raises(XoxoSyntaxError) as info:
        parse(src)
    diagnostic = info.value.diagnostic
    assert diagnostic.message == f"`{name}` is a name reserved by xoxo"
    assert text[diagnostic.span.start : diagnostic.span.end] == name


def test_the_reserved_names_are_the_compilers() -> None:
    from xoxo.compiler import abi
    from xoxo.compiler.prewrite import PLACEHOLDER, PLACEHOLDER_RE
    from xoxo.syntax.keywords import RESERVED_NAME

    names = [*abi.PIPE_SENTINELS.values(), abi.DOTTED, abi.PAREN, PLACEHOLDER.format(7)]
    assert all(RESERVED_NAME.fullmatch(name) for name in names)
    assert PLACEHOLDER_RE.fullmatch(PLACEHOLDER.format(7))
