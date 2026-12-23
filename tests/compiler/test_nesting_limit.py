"""Too many nested brackets are an error, not a ``RecursionError``."""

import pytest

from xoxo.compiler import analyse, compile_alias, compile_xoxo
from xoxo.syntax import SourceFile, XoxoSyntaxError

DEPTH = 1000  # far past the limit, whose exact value depends on the caller's stack
TEXTS = {
    "subshells": "( " * DEPTH + "true" + " )" * DEPTH,
    "substitutions": "echo " + "$(" * DEPTH + "true" + ")" * DEPTH,
    "brackets": "echo @(" + "[" * DEPTH + "]" * DEPTH + ")",
}


@pytest.mark.parametrize("name", TEXTS)
@pytest.mark.parametrize("kind", ["input", "alias", "analyse"])
def test_too_deep(name: str, kind: str) -> None:
    src = SourceFile("<test>", TEXTS[name])
    if kind == "analyse":
        error = analyse(src).error
        assert error is not None
    else:
        with pytest.raises(XoxoSyntaxError) as raised:
            if kind == "alias":
                compile_alias(src)
            else:
                compile_xoxo(src, interactive=False)
        error = raised.value
    assert error.diagnostic.message == "too many nested parentheses"
    assert src.text[error.diagnostic.span.start] in "($["


def test_a_deep_expression_does_not_blame_its_brackets() -> None:
    src = SourceFile("<test>", "print(" + "+".join(["1"] * 8000) + ")")
    with pytest.raises(RecursionError):
        compile_xoxo(src, interactive=False)
