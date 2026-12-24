"""What is too nested or too long to compile is an error, not a ``RecursionError``."""

import pytest

from xoxo import compiler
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


LONG = "echo @(" + "+".join(["1"] * 8000) + ")"


@pytest.mark.parametrize("kind", ["input", "alias", "analyse"])
def test_a_deep_expression_does_not_blame_its_brackets(kind: str) -> None:
    src = SourceFile("<test>", f"echo first line\n{LONG}\necho last")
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
    assert error.diagnostic.message == "expression too long to compile"
    assert error.diagnostic.hint == "split it into several statements"
    assert src.line_col(error.diagnostic.span.start) == (2, 0)


def test_a_short_text_is_not_blamed(monkeypatch: pytest.MonkeyPatch) -> None:
    """The stack was deep already, as when a file sources itself."""

    def exhausted(*args: object, **kwargs: object) -> None:
        raise RecursionError

    monkeypatch.setattr(compiler, "_build", exhausted)
    with pytest.raises(RecursionError):
        compile_xoxo(SourceFile("<test>", "source a.xo"), interactive=False)
