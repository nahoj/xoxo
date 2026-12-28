"""Whether the text typed at the prompt is a whole input.

The REPL asks on Enter: an incomplete input continues on the next line, a complete or
invalid one is accepted (an invalid input is accepted so that its error is shown).
"""

import re
from dataclasses import dataclass
from enum import Enum, auto

from xoxo.syntax.nesting import indent_width, levels, open_header_column
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import (
    BODY_CLOSERS,
    PAREN_OPENERS,
    BodyFrame,
    Frame,
    FrameKind,
    PBracketFrame,
    PStringFrame,
    ScanResult,
    Tok,
    Token,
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
# Openers after which the next line is indented one step: the U forms
# that end at a closer (`$(`, `@(`, `![`, `$[`, `!(`, `${ `, `{ `, `( `) and a P
# bracket.
_HANGING_OPENERS = PAREN_OPENERS | {Tok.PY_OPEN}
# The closer of each frame opener (a P bracket carries its own).
_CLOSER_OF = {**BODY_CLOSERS, Tok.JOB_OPEN: ")", Tok.PSUBST_OPEN: ")"}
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


_LONE_VALUE = re.compile(r"[ \t]*(\$[A-Za-z_]\w*|@[A-Za-z_]\w*)(?:[ \t]+#.*)?[ \t]*\n?")


def lone_value(text: str) -> str | None:
    """``$NAME`` or ``@name`` when ``text`` is only that (blanks and a comment allowed,
    one line), else None: the prompt shows its value instead of running it."""
    match = _LONE_VALUE.fullmatch(text)
    return match.group(1) if match else None


def status(text: str) -> InputStatus:
    """Classify ``text`` as a whole input, one that needs more lines, or one with an
    error that more lines cannot fix."""
    result = scan(SourceFile("<input>", text))
    if result.diagnostics:
        return InputStatus.INVALID
    if (verdict := _open_frames(result.stack[1:])) is not None:
        return verdict
    significant = [t for t in result.tokens if t.kind not in _INSIGNIFICANT]
    # The bodies are closed: what they hold asks for nothing more.
    module = [result.tokens[i] for i in levels(result.tokens)[0].indices]
    if significant:
        last = significant[-1].kind
        if last in _CONTINUING or last is Tok.HEADER_COLON:
            return InputStatus.INCOMPLETE  # an operator waits, or a header has no suite
        if _ends_with_decorator(module):
            return InputStatus.INCOMPLETE
    if _starts_block(module) and text.rsplit("\n", 1)[-1].strip():
        return InputStatus.INCOMPLETE  # a block ends with an empty line
    return InputStatus.COMPLETE


def continuation_indent(text: str) -> str:
    """The indentation of the line that continues an incomplete ``text``: that of its
    last line, and after the colon of a compound header the column of the header's
    keyword plus four (for a nested header, a same-line clause or one
    after `@ `, that header's column, not the line's). Unless the last line is a block's
    empty first line that is already indented past the header's column. After a line
    that ends with an opener (`echo @(`, `x = [`), that line's indentation plus four."""
    last_line = text.rsplit("\n", 1)[-1]
    indent = last_line[: len(last_line) - len(last_line.lstrip(" \t"))]
    result = scan(SourceFile("<input>", text))
    tokens = [t for t in result.tokens if t.kind not in _INSIGNIFICANT]
    if not tokens or tokens[-1].kind is not Tok.HEADER_COLON:
        if tokens and _ends_with_opener(result, tokens[-1], len(text) - len(last_line)):
            return indent + INDENT_STEP
        return indent
    parser_tokens = [t for t in result.tokens if t.kind is not Tok.CONT]
    body = next((f for f in reversed(result.stack) if isinstance(f, BodyFrame)), None)
    base = None if body is None else body.column if body.base is None else body.base
    column = open_header_column(text, parser_tokens, base or 0)
    if column is None:
        return indent
    colon_line = text.rfind("\n", 0, tokens[-1].start) + 1
    if len(text) - len(last_line) > colon_line and indent_width(indent) > column:
        return indent  # the block's empty first line, already past the header
    # the indentation of the header's own line, then spaces up to column + four
    lead_line = text[text.rfind("\n", 0, tokens[-1].start) + 1 :]
    lead = lead_line[: len(lead_line) - len(lead_line.lstrip(" \t"))]
    return lead + " " * max(column + len(INDENT_STEP) - indent_width(lead), 0)


def closer_indent(text: str, closer: str) -> str | None:
    """The indentation a ``closer`` typed after ``text`` should have: ``text`` is the
    input up to the cursor and its last line holds blanks only. When ``closer`` closes
    the innermost open frame, the leading blanks of the line that holds that frame's
    opener; else None."""
    result = scan(SourceFile("<input>", text))
    frame = _innermost(result.stack)
    frame_closer = (
        frame.closer
        if isinstance(frame, PBracketFrame)
        else _CLOSER_OF.get(frame.opener)
        if frame.opener
        else None
    )
    if frame_closer != closer:
        return None
    line = text[text.rfind("\n", 0, frame.start) + 1 :]
    return line[: len(line) - len(line.lstrip(" \t"))]


def _innermost(stack: list[Frame]) -> Frame:
    """The frame of the innermost open construct: a statement of a body is not one of
    its own, unless a bracket of its words is open."""
    frame = stack[-1]
    if isinstance(frame, UListFrame) and frame.brackets:
        return frame
    return stack[-2] if len(stack) > 1 and stack[-2].kind is FrameKind.BODY else frame


def _ends_with_opener(result: ScanResult, last: Token, last_line_start: int) -> bool:
    """Whether ``last``, the last significant token, opens the innermost open frame and
    stands on the last line."""
    frame = result.stack[-1]
    return (
        last.kind in _HANGING_OPENERS
        and last.kind is frame.opener
        and last.start == frame.start
        and last.start >= last_line_start
    )


def _open_frames(frames: list[Frame]) -> InputStatus | None:
    """The verdict of the frames still open at the end, if they decide it."""
    for frame in frames:
        if (
            frame.kind in _OPEN_UNTIL_CLOSED
            or frame.opener in PAREN_OPENERS
            or frame.opener is Tok.TEST_OPEN
        ):
            return InputStatus.INCOMPLETE
        if isinstance(frame, UListFrame) and frame.brackets:  # `[ -f x` (2026-11-22)
            return InputStatus.INCOMPLETE
    if frames and isinstance(frames[-1], PStringFrame):
        # A one-line Python string cannot go on over a newline.
        triple = len(frames[-1].string.quote) == 3
        return InputStatus.INCOMPLETE if triple else InputStatus.INVALID
    return None


def _ends_with_decorator(tokens: list[Token]) -> bool:
    """Whether the last statement is a decorator line: a definition must follow."""
    markers = [i for i, t in enumerate(tokens) if t.kind in (Tok.STMT_U, Tok.STMT_P)]
    if not markers:
        return False
    following = tokens[markers[-1] + 1 : markers[-1] + 2]
    return bool(following) and following[0].kind is Tok.DECORATOR_AT


def _starts_block(tokens: list[Token]) -> bool:
    """Whether a compound header ends its line: its suite follows on the next lines."""
    for i, token in enumerate(tokens):
        if token.kind is Tok.HEADER_COLON:
            after = i + 1
            while after < len(tokens) and tokens[after].kind is Tok.COMMENT:
                after += 1
            if after == len(tokens) or tokens[after].kind is Tok.NEWLINE:
                return True
    return False


_STRING_FRAMES = frozenset(
    {FrameKind.U_DQ, FrameKind.U_SQ, FrameKind.U_GLOB, FrameKind.P_STR}
)
_BRACKET_CLOSER = {"(": ")", "[": "]", "{": "}"}


@dataclass(frozen=True, slots=True)
class PairState:
    """What the REPL's auto-pairing needs to know at the end of a text: whether it is
    in a string or a comment, the closer of the innermost open construct (a bracket,
    a U form, a string's quote or quotes), and where an open string starts (its
    prefix included)."""

    in_text: bool
    closer: str | None
    string_start: int | None


def pair_state(text: str) -> PairState:
    """The :class:`PairState` at the end of ``text`` (the input up to the cursor)."""
    result = scan(SourceFile("<input>", text))
    frame = result.stack[-1]
    comment = any(
        token.kind is Tok.COMMENT and token.end == len(text)
        for token in result.tokens[-2:]
    )
    if frame.kind in _STRING_FRAMES:
        quotes = text[frame.start :].lstrip(
            "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        )
        quote = quotes[:1]
        triple = quote * 3 if quotes.startswith(quote * 3) else quote
        return PairState(True, triple or None, frame.start)
    return PairState(comment, _bracket_closer(_innermost(result.stack)), None)


def _bracket_closer(frame: Frame) -> str | None:
    """The closer of ``frame``'s innermost bracket: its own, or that of the last
    bracket of a U word it holds, `]]` for a `[[` test; None for a frame that no bracket
    closes."""
    if isinstance(frame, PBracketFrame):
        return frame.closer
    if frame.kind is FrameKind.P_FFIELD:
        return "}"
    if isinstance(frame, UListFrame) and frame.brackets:
        return _BRACKET_CLOSER[frame.brackets[-1][0]]
    if frame.opener is Tok.TEST_OPEN:
        return "]]"
    if frame.opener is not None:
        return _CLOSER_OF.get(frame.opener)
    return None


def open_brackets(text: str) -> int:
    """How many brackets and bracketed forms (``$(``, ``@(``, ``{`` of a U word, …)
    are open at the end of ``text``. Typing an opener that leaves this count unchanged
    matched a closer that was waiting for it."""
    count = 0
    for frame in scan(SourceFile("<input>", text)).stack:
        if isinstance(frame, UListFrame):
            count += len(frame.brackets)
            if frame.opener is not None and frame.opener in _CLOSER_OF:
                count += 1
        elif _bracket_closer(frame) is not None:
            count += 1
    return count
