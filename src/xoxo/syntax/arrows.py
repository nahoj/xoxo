"""Where each arrow lambda's parameters start and where its body ends.

Read from the tokens of a scan, by everything that needs these bounds, so that none
finds them itself. Pure, never raises, and usable on an unfinished text. The rules:
language reference, Arrow lambdas. Standard library only.
"""

import keyword
from dataclasses import dataclass, replace

from xoxo.syntax.diagnostics import Diagnostic
from xoxo.syntax.scan_pforms import operand_follows
from xoxo.syntax.source import Span
from xoxo.syntax.tokens import BODY_OPENERS, Mode, Tok, Token

__all__ = ["Arrow", "arrows", "needs_parentheses", "parameter_names"]

_BLANK = frozenset({Tok.CONT, Tok.COMMENT})
_PIPES = frozenset({Tok.VPIPE, Tok.LPIPE, Tok.UPIPE})
_STAGE_PIPES = frozenset({Tok.VPIPE, Tok.LPIPE})
_OPENERS = BODY_OPENERS | {
    Tok.PY_OPEN, Tok.JOB_OPEN, Tok.PSUBST_OPEN, Tok.GLOB_OPEN, Tok.TEST_OPEN
}  # fmt: skip
_CLOSERS = frozenset({Tok.PY_CLOSE, Tok.CLOSE, Tok.GLOB_CLOSE, Tok.TEST_CLOSE})
# Python text and the forms in it, besides brackets and pipes: what a body may hold.
_PYTHON = frozenset(
    {Tok.PY, Tok.PY_STR, Tok.PATH_OPEN, Tok.PATH_CLOSE, Tok.VAR, Tok.STATUS}
    | {Tok.SESSION, Tok.ARROW, Tok.CONT, Tok.COMMENT}
)
# What ends the Unix pipeline after a `|$` that is in a body.
_U_ENDS = frozenset(
    {Tok.NEWLINE, Tok.SEMI, Tok.COMMENT, Tok.AND_AND, Tok.OR_OR, Tok.AMP}
    | {Tok.CAPTURE_FLAGS, Tok.STMT_U, Tok.STMT_P}
)
_CLAUSES = frozenset({"for", "async", "as", "from"})
_IN_DEBUG_FIELD = "`=>` in a `{…=}` field: not implemented yet"


@dataclass(frozen=True, slots=True)
class Arrow:
    """One `=>`. The fields are indices into the tokens."""

    index: int  # of the `=>`
    params: range  # the tokens of the parameters; empty: implicit
    pipe: int | None  # the `|>` or `<|` that it is a stage of
    end: int  # just past the last token of the body
    diagnostic: Diagnostic | None = None


def arrows(text: str, tokens: list[Token]) -> list[Arrow]:
    """The arrow lambdas of ``text``, whose tokens are ``tokens``, in source order."""
    found = [i for i, token in enumerate(tokens) if token.kind is Tok.ARROW]
    if not found:
        return []
    opened = _parentheses(text, tokens)
    debug = _debug_fields(text, tokens)
    out: list[Arrow] = []
    stages: list[int] = []  # where the body of each stage lambda ends
    for i in found:
        # In the body of a stage, at its level, a lambda ends where the stage does.
        limit = min((end for end in stages if i < end), default=len(tokens))
        arrow = _arrow(text, tokens, opened, i, limit)
        if arrow.diagnostic is None and any(i in field for field in debug):
            # Python would copy the rewritten text into the value
            arrow = replace(arrow, diagnostic=_at(tokens[i], _IN_DEBUG_FIELD))
        if arrow.pipe is not None:
            stages.append(arrow.end)
        out.append(arrow)
    return out


def parameter_names(text: str, tokens: list[Token], arrow: Arrow) -> list[str]:
    """The names of the parameters of ``arrow``, in order; `_` for an implicit one."""
    if not arrow.params:
        return ["_"]
    if len(arrow.params) == 1:
        return [_text(text, tokens[arrow.params.start])]
    names: list[str] = []
    depth, previous = 0, ""
    for token in (tokens[i] for i in arrow.params):
        if token.kind in _BLANK:
            continue
        word = _text(text, token)
        if token.kind in _OPENERS:
            depth += 1
        elif token.kind in _CLOSERS:
            depth -= 1
        elif depth == 1 and previous in ("(", ",", "*", "**") and _is_name(text, token):
            names.append(word)
        previous = word
    return names


def needs_parentheses(text: str, tokens: list[Token], arrow: Arrow) -> bool:
    """Whether its `lambda` is written in parentheses: a stage, or parameters over
    several lines (the list's own parentheses are gone). Else Python's precedence
    says."""
    if arrow.pipe is not None:
        return True
    if not arrow.params:
        return False
    first, last = tokens[arrow.params[0]], tokens[arrow.params[-1]]
    return "\n" in text[first.start : last.end]


def _arrow(
    text: str, tokens: list[Token], opened: dict[int, int], index: int, limit: int
) -> Arrow:
    params, message, hint = range(index, index), None, None
    last = _before(tokens, index)
    first = opened.get(last) if last >= 0 else None
    if first is None and last >= 0 and _is_name(text, tokens[last]):
        first = last
    if first is not None and _leaves_room(text, tokens, _before(tokens, first)):
        params = range(first, last + 1)
        if first != last and _annotated(text, tokens, params):
            message = "a lambda's parameters have no annotations"
    elif not _leaves_room(text, tokens, last):
        message = "`=>` needs a name or a parenthesized list of parameters before it"
        hint = "`x => …`, `(x, y) => …`, or `=> …`, whose argument is `_`"
    previous = _before(tokens, params.start if params else index)
    pipe = None
    if previous >= 0 and tokens[previous].kind in _STAGE_PIPES:
        pipe = previous
    end = _body_end(text, tokens, index, limit, stage=pipe is not None)
    if message is None and end == index + 1:
        message = "`=>` needs an expression after it"
    diagnostic = None if message is None else _at(tokens[index], message, hint)
    return Arrow(index, params, pipe, end, diagnostic)


def _at(token: Token, message: str, hint: str | None = None) -> Diagnostic:
    return Diagnostic(Span(token.start, token.end), message, hint)


def _text(text: str, token: Token) -> str:
    return text[token.start : token.end]


def _before(tokens: list[Token], index: int) -> int:
    """The index of the token before ``index``, comments and continuations skipped;
    -1 when there is none."""
    index -= 1
    while index >= 0 and tokens[index].kind in _BLANK:
        index -= 1
    return index


def _field_bounds(text: str, token: Token) -> tuple[bool, bool]:
    """Whether a ``PY_STR`` piece closes a replacement field, and whether it opens
    one: a field has no bracket token."""
    piece = _text(text, token)
    return piece.startswith(("}", "!", ":", "=")), piece.endswith("{")


def _debug_fields(text: str, tokens: list[Token]) -> list[range]:
    """The tokens of each f-string field written `{…=}`."""
    found: list[range] = []
    opened: list[int] = []
    for i, token in enumerate(tokens):
        if token.kind is not Tok.PY_STR:
            continue
        closes, opens = _field_bounds(text, token)
        if closes and opened:
            first = opened.pop()
            if _text(text, tokens[_before(tokens, i)]) == "=":
                found.append(range(first, i))
        if opens:
            opened.append(i)
    return found


def _leaves_room(text: str, tokens: list[Token], index: int) -> bool:
    """Whether an operand may follow the token at ``index`` (-1: the start)."""
    if index < 0:
        return True
    token = tokens[index]
    if token.kind in (Tok.STMT_P, Tok.PSUBST_OPEN):
        return True
    if token.kind is Tok.PY_STR:
        return _field_bounds(text, token)[1]
    return operand_follows(token.kind, _text(text, token))


def _is_name(text: str, token: Token) -> bool:
    word = _text(text, token)
    return token.kind is Tok.PY and word.isidentifier() and not keyword.iskeyword(word)


def _parentheses(text: str, tokens: list[Token]) -> dict[int, int]:
    """The index of the `(` of Python text that each `)` closes, by that of the `)`."""
    opened: dict[int, int] = {}
    stack: list[int] = []
    for i, token in enumerate(tokens):
        if token.kind is Tok.PY_OPEN:
            stack.append(i)
        elif token.kind is Tok.PY_CLOSE and stack:
            first = stack.pop()
            if text[tokens[first].start] == "(":
                opened[i] = first
    return opened


def _annotated(text: str, tokens: list[Token], params: range) -> bool:
    """Whether the parenthesized ``params`` have a `:` that is not a `lambda`'s."""
    depth = lambdas = 0
    for token in tokens[params.start + 1 : params.stop - 1]:
        if token.kind in _OPENERS:
            depth += 1
        elif token.kind in _CLOSERS:
            depth -= 1
        elif depth == 0 and token.kind is Tok.PY:
            word = _text(text, token)
            if word == "lambda":
                lambdas += 1
            elif word == ":":
                if not lambdas:
                    return True
                lambdas -= 1
    return False


def _body_end(
    text: str, tokens: list[Token], index: int, limit: int, *, stage: bool
) -> int:
    """Just past the last token of the body of the `=>` at ``index``, at most
    ``limit``."""
    depth = lambdas = ifs = 0
    in_u = False  # in the Unix pipeline after a `|$` of the body
    end = index + 1
    while end < limit:
        token = tokens[end]
        kind = token.kind
        closes = kind in _CLOSERS
        opens = kind in _OPENERS
        if kind is Tok.PY_STR:
            closes, opens = _field_bounds(text, token)
        if closes:
            if not depth:
                break
            depth -= 1
        if opens:
            depth += 1
        elif not depth and not closes:
            if in_u and token.mode is Mode.U:
                if kind in _U_ENDS:
                    break
            elif kind in _PIPES:
                if stage:
                    break
                in_u = kind is Tok.UPIPE
            elif kind not in _PYTHON:
                break
            elif kind is Tok.PY:
                word = _text(text, token)
                if word == "lambda":
                    lambdas += 1
                elif word == "if":
                    ifs += 1
                elif word in (":", "else"):
                    if word == ":" and lambdas:
                        lambdas -= 1
                    elif word == "else" and ifs:
                        ifs -= 1
                    else:
                        break
                elif word in (",", "=") or word in _CLAUSES:
                    break
        end += 1
    while end > index + 1 and tokens[end - 1].kind in _BLANK:
        end -= 1
    return end
