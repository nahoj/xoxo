"""Text to tokens to xoxo AST. Standard library only."""

from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.nodes import Module
from xoxo.syntax.parser import parse
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile, Span
from xoxo.syntax.status import InputStatus, status
from xoxo.syntax.tokens import Mode

__all__ = [
    "Diagnostic",
    "InputStatus",
    "Mode",
    "Module",
    "SourceFile",
    "Span",
    "XoxoSyntaxError",
    "parse",
    "scan",
    "status",
]
