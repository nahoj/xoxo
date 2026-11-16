"""Compact renderings of scanner output, for table-driven tests."""

from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import Mode, ScanResult, Token


def render_token(text: str, token: Token) -> str:
    """`KIND` for a zero-width token, else `KIND[text]` (escapes shown)."""
    if token.start == token.end:
        return token.kind.name
    shown = text[token.start : token.end].replace("\n", "\\n").replace("\t", "\\t")
    return f"{token.kind.name}[{shown}]"


def show(text: str, default: Mode = Mode.U, stop: int | None = None) -> str:
    """The tokens of ``text``, space separated."""
    result = scan(SourceFile("t", text), default=default, stop=stop)
    return " ".join(render_token(text, t) for t in result.tokens)


def modes(text: str, default: Mode = Mode.U) -> str:
    """One letter per token: the mode (U or P) it belongs to."""
    tokens = scan(SourceFile("t", text), default=default).tokens
    return "".join(t.mode.name for t in tokens)


def frames(text: str, default: Mode = Mode.U, stop: int | None = None) -> list[str]:
    """The names of the frames open at ``stop`` (default: the end), bottom first."""
    result = scan(SourceFile("t", text), default=default, stop=stop)
    return [f.kind.name for f in result.stack]


def scanned(text: str, default: Mode = Mode.U, stop: int | None = None) -> ScanResult:
    return scan(SourceFile("t", text), default=default, stop=stop)
