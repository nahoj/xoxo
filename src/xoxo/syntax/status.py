"""Whether the text typed at the prompt is a whole input (ARCHITECTURE.md §12).

The REPL asks on Enter: an incomplete input continues on the next line, a complete or
invalid one is accepted (an invalid input is accepted so that its error is shown).
"""

from enum import Enum, auto

from xoxo.syntax.nesting import indent_width, open_header_column
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import (
    PAREN_OPENERS,
    Frame,
    FrameKind,
    PStringFrame,
    ScanResult,
    Tok,
    UListFrame,
)

# Tokens after which the line goes on: an operator that needs a right-hand side, or a
# continuation (a backslash, or a newline after such an operator).
_CONTINUING = frozenset(
    {
        Tok.PIPE, Tok.PIPE_AMP, Tok.AND_AND, Tok.OR_OR, Tok.VPIPE,
        Tok.LPIPE, Tok.UPIPE, Tok.CONT,
    }
)  # fmt: skip
_INSIGNIFICANT = frozenset({Tok.COMMENT, Tok.NEWLINE, Tok.INDENT})
# Frames that end only at their closer: the input goes on while one is open.
_OPEN_UNTIL_CLOSED = frozenset(
    {FrameKind.U_DQ, FrameKind.U_SQ, FrameKind.P_BRACKET, FrameKind.P_FFIELD}
)


INDENT_STEP = "    "


class InputStatus(Enum):
    COMPLETE = auto()
    INCOMPLETE = auto()
    INVALID = auto()


def split_margin(text: str) -> tuple[str, str]:
    """``text`` that starts with a blank, as its margin (the indentation common to its
    non-blank lines) and the rest, as ``textwrap.dedent`` would make it. The leading
    blank keeps an input out of the history; it does not open a block. A text that
    starts with no blank is its own rest, unchanged."""
    if not text[:1].isspace():
        return "", text
    lines = text.split("\n")
    indents = [line[: len(line) - len(line.lstrip(" \t"))] for line in lines]
    kept = [indent for line, indent in zip(lines, indents, strict=True) if line.strip()]
    margin = kept[0] if kept else ""
    for indent in kept[1:]:
        while not indent.startswith(margin):
            margin = margin[:-1]
    if not margin:
        return "", text
    body = [
        line.removeprefix(margin) if line.startswith(margin) else line.lstrip(" \t")
        for line in lines
    ]
    return margin, "\n".join(body)


def status(text: str) -> InputStatus:
    """Classify ``text`` as a whole input, one that needs more lines, or one with an
    error that more lines cannot fix."""
    result = scan(SourceFile("<input>", text))
    if result.diagnostics:
        return InputStatus.INVALID
    if (verdict := _open_frames(result.stack[1:])) is not None:
        return verdict
    significant = [t for t in result.tokens if t.kind not in _INSIGNIFICANT]
    if significant:
        last = significant[-1].kind
        if last in _CONTINUING or last is Tok.HEADER_COLON:
            return InputStatus.INCOMPLETE  # an operator waits, or a header has no suite
        if _ends_with_decorator(result):
            return InputStatus.INCOMPLETE
    if _starts_block(result) and text.rsplit("\n", 1)[-1].strip():
        return InputStatus.INCOMPLETE  # a block ends with an empty line
    return InputStatus.COMPLETE


def continuation_indent(text: str) -> str:
    """The indentation of the line that continues an incomplete ``text``: that of its
    last line, and after the colon of a compound header the column of the header's
    keyword plus four (for a nested header, a same-line clause or one
    after `@ `, that header's column, not the line's). Unless the last line is a block's
    empty first line that is already indented past the header's column."""
    last_line = text.rsplit("\n", 1)[-1]
    indent = last_line[: len(last_line) - len(last_line.lstrip(" \t"))]
    result = scan(SourceFile("<input>", text))
    tokens = [t for t in result.tokens if t.kind not in _INSIGNIFICANT]
    if not tokens or tokens[-1].kind is not Tok.HEADER_COLON:
        return indent
    parser_tokens = [t for t in result.tokens if t.kind is not Tok.CONT]
    column = open_header_column(text, parser_tokens)
    if column is None:
        return indent
    colon_line = text.rfind("\n", 0, tokens[-1].start) + 1
    if len(text) - len(last_line) > colon_line and indent_width(indent) > column:
        return indent  # the block's empty first line, already past the header
    # the indentation of the header's own line, then spaces up to column + four
    lead_line = text[text.rfind("\n", 0, tokens[-1].start) + 1 :]
    lead = lead_line[: len(lead_line) - len(lead_line.lstrip(" \t"))]
    return lead + " " * max(column + len(INDENT_STEP) - indent_width(lead), 0)


def _open_frames(frames: list[Frame]) -> InputStatus | None:
    """The verdict of the frames still open at the end, if they decide it."""
    for frame in frames:
        if frame.kind in _OPEN_UNTIL_CLOSED or frame.opener in PAREN_OPENERS:
            return InputStatus.INCOMPLETE
        if isinstance(frame, UListFrame) and frame.brackets:  # `[ -f x` (2026-11-22)
            return InputStatus.INCOMPLETE
    if frames and isinstance(frames[-1], PStringFrame):
        # A one-line Python string cannot go on over a newline.
        triple = len(frames[-1].string.quote) == 3
        return InputStatus.INCOMPLETE if triple else InputStatus.INVALID
    return None


def _ends_with_decorator(result: ScanResult) -> bool:
    """Whether the last statement is a decorator line: a definition must follow."""
    markers = [
        i for i, t in enumerate(result.tokens) if t.kind in (Tok.STMT_U, Tok.STMT_P)
    ]
    if not markers:
        return False
    following = result.tokens[markers[-1] + 1 : markers[-1] + 2]
    return bool(following) and following[0].kind is Tok.DECORATOR_AT


def _starts_block(result: ScanResult) -> bool:
    """Whether a compound header ends its line: its suite follows on the next lines."""
    tokens = result.tokens
    for i, token in enumerate(tokens):
        if token.kind is Tok.HEADER_COLON:
            after = i + 1
            while after < len(tokens) and tokens[after].kind is Tok.COMMENT:
                after += 1
            if after == len(tokens) or tokens[after].kind is Tok.NEWLINE:
                return True
    return False
