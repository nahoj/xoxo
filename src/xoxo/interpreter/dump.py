"""Debug views of the compilation stages, for `xoxo --dump`."""

import ast
from typing import Literal

from xoxo.compiler.lower import lower_module
from xoxo.syntax import SourceFile, parse, scan
from xoxo.syntax.sexpr import sexpr
from xoxo.syntax.tokens import Token

Stage = Literal["tokens", "ast", "python"]


def dump(src: SourceFile, stage: Stage) -> str:
    """The tokens, the xoxo AST or the lowered Python of ``src``.

    Raises ``XoxoSyntaxError`` for the last two when the source does not parse.
    """
    if stage == "tokens":
        return "\n".join(_token_line(src, t) for t in scan(src).tokens)
    module = parse(src)
    if stage == "ast":
        return sexpr(module)
    return ast.unparse(lower_module(module, src, interactive=False))


def _token_line(src: SourceFile, token: Token) -> str:
    text = src.text[token.start : token.end]
    return f"{token.kind.name:<10} {token.mode.name} {token.start}-{token.end} {text!r}"
