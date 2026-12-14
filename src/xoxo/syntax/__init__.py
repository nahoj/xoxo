"""Text to tokens to xoxo AST. Standard library only."""

from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.nodes import Module
from xoxo.syntax.parser import parse
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile, Span
from xoxo.syntax.status import (
    InputStatus,
    PairState,
    closer_indent,
    continuation_indent,
    lone_value,
    open_brackets,
    pair_state,
    split_margin,
    status,
)
from xoxo.syntax.tokens import Mode

__all__ = [
    "Diagnostic",
    "InputStatus",
    "Mode",
    "Module",
    "PairState",
    "SourceFile",
    "Span",
    "XoxoSyntaxError",
    "closer_indent",
    "continuation_indent",
    "lone_value",
    "open_brackets",
    "pair_state",
    "parse",
    "scan",
    "split_margin",
    "status",
]
