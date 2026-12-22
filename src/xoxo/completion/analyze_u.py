r"""The command being typed, read from the scanner's tokens.

A g-string and `[[ … ]]` (decision 165) are read as commands with no
name: their words are arguments.

A `\` that ends the text (no newline yet) is a word part, not a continuation.

``read_command`` collects the words of the command that holds the cursor: its
environment assignments, its redirection targets and its arguments. A nested form
(`$(…)`, `@(…)`) that is already closed is part of the word that holds it.
"""

from dataclasses import dataclass, field

from xoxo.syntax.diagnostics import Diagnostic
from xoxo.syntax.tokens import PAREN_OPENERS, Frame, FrameKind, Tok, Token

# Tokens that end a command: what follows is a new one.
_BOUNDARIES = frozenset(
    {
        Tok.STMT_U, Tok.OPEN_U, Tok.PIPE, Tok.PIPE_AMP, Tok.AND_AND, Tok.OR_OR,
        Tok.SEMI, Tok.AMP, Tok.UPIPE, Tok.NEWLINE, Tok.VPIPE, Tok.LPIPE,
        Tok.OPEN_P, Tok.CAPTURE_FLAGS, Tok.EXPORT,
    }
)  # fmt: skip
_PARTS = frozenset(
    {
        Tok.W_TEXT, Tok.W_ESC, Tok.W_SQ, Tok.W_TSQ, Tok.DQ_OPEN, Tok.DQ_TEXT,
        Tok.DQ_ESC, Tok.DQ_CLOSE, Tok.VAR, Tok.VAR_BRACED, Tok.VAR_DEFAULT, Tok.STATUS,
        Tok.GLOB_QUAL,
    }
)  # fmt: skip
_SUBSTITUTIONS = frozenset(
    {
        Tok.VAR, Tok.VAR_BRACED, Tok.VAR_DEFAULT, Tok.STATUS, Tok.SUBST_OPEN,
        Tok.CSUBST_OPEN, Tok.PSUBST_OPEN, Tok.PROC_OPEN,
    }
)  # fmt: skip


@dataclass(slots=True)
class WordView:
    """A word of the command as the tokens give it."""

    role: str  # "arg", "assign" (`NAME=value`) or "target" (of a redirection)
    tokens: list[Token] = field(default_factory=list)

    @property
    def start(self) -> int:
        return self.tokens[0].start

    @property
    def end(self) -> int:
        return self.tokens[-1].end

    @property
    def error(self) -> Diagnostic | None:
        """The first scanner error inside the word, if any."""
        return next((t.diagnostic for t in self.tokens if t.kind is Tok.ERROR), None)


@dataclass(slots=True)
class CommandView:
    """The command at the cursor."""

    boundary: Tok  # the token that started it
    words: list[WordView] = field(default_factory=list)
    redirect_pending: bool = False  # a redirection is waiting for its target
    glob: bool = False  # a g-string or `[[ … ]]`: no command name, words are arguments

    @property
    def args(self) -> list[WordView]:
        return [w for w in self.words if w.role == "arg"]

    @property
    def has_assign(self) -> bool:
        return any(w.role == "assign" for w in self.words)


def command_frame(stack: list[Frame]) -> Frame | None:
    """The innermost Unix list or g-string: the one whose command holds the cursor."""
    for frame in reversed(stack):
        if frame.kind in (FrameKind.U_LIST, FrameKind.U_GLOB, FrameKind.U_TEST):
            return frame
    return None


def read_command(tokens: list[Token], frame: Frame) -> CommandView:
    """The words of the command at the end of ``tokens``, inside ``frame``."""
    view = CommandView(Tok.STMT_U)
    depth = 0  # how deep in nested forms of the current word
    in_quote = False
    in_test = False  # inside a `[[ … ]]` that the frame does not hold: closed by now
    covered = frame.start  # tokens found after the fact start before this: skipped
    last = tokens[-1] if tokens else None
    for token in tokens:
        kind = token.kind
        if kind is Tok.CONT and token is last and token.end - token.start == 1:
            kind = Tok.W_TEXT  # a `\` with no newline yet is typed text
        if token.start < covered:
            continue
        covered = max(covered, token.end)
        if in_test:
            in_test = kind is not Tok.TEST_CLOSE
            if not in_test:
                view = CommandView(kind)  # nothing follows a `]]` but an operator
        elif token.start == frame.start and _opens(frame, kind):
            glob = kind in (Tok.GLOB_OPEN, Tok.TEST_OPEN)
            view = CommandView(kind, glob=glob)  # the frame's opener
        elif depth:
            _join(view, token)  # inside a nested form: part of the word around it
            depth += (kind in PAREN_OPENERS) - (kind is Tok.CLOSE)
        elif kind in _BOUNDARIES:
            view = CommandView(kind)
        elif kind is Tok.TEST_OPEN:
            in_test = True
        elif kind is Tok.TEST_OP:  # inside the frame's `[[ … ]]`: a new operand
            view = CommandView(kind, glob=True)
        elif kind is Tok.REDIR:
            view.redirect_pending = not _is_dup(token)
        elif kind is Tok.ENV_ASSIGN:
            view.words.append(WordView("assign", [token]))
        elif kind in _PARTS or kind in PAREN_OPENERS or kind in (Tok.CLOSE, Tok.ERROR):
            _add_part(view, token, in_quote)
            if kind in PAREN_OPENERS:
                depth = 1
            in_quote = (in_quote or kind is Tok.DQ_OPEN) and kind is not Tok.DQ_CLOSE
    return view


def _opens(frame: Frame, kind: Tok) -> bool:
    """Whether a token of ``kind`` where ``frame`` starts is the frame's own opener."""
    return kind is frame.opener or (kind is Tok.OPEN_U and frame.opener is Tok.STMT_U)


def _join(view: CommandView, token: Token) -> None:
    view.words[-1].tokens.append(token)


def _add_part(view: CommandView, token: Token, in_quote: bool) -> None:
    """A part of a word: it continues the last word or starts a new one."""
    starts = view.redirect_pending or not (
        view.words and (in_quote or not token.space_before)
    )
    if starts:
        role = "target" if view.redirect_pending else "arg"
        view.words.append(WordView(role, [token]))
        view.redirect_pending = False
    else:
        view.words[-1].tokens.append(token)


def _is_dup(token: Token) -> bool:
    return isinstance(token.value, str) and token.value.endswith(("&1", "&2"))


def decode(text: str, tokens: list[Token]) -> str | None:
    """The text that word-part tokens stand for; None when they have substitutions
    or errors."""
    parts: list[str] = []
    for token in tokens:
        kind = token.kind
        if kind in _SUBSTITUTIONS or kind is Tok.ERROR:
            return None
        if kind in (Tok.W_ESC, Tok.DQ_ESC):
            parts.append("" if token.value == "\n" else str(token.value))
        elif kind in (Tok.W_SQ, Tok.W_TSQ):
            parts.append(_inside_single_quotes(text, token))
        elif kind in (Tok.W_TEXT, Tok.DQ_TEXT, Tok.GLOB_QUAL) or (
            kind is Tok.CONT and token.end - token.start == 1
        ):
            parts.append(text[token.start : token.end])
    return "".join(parts)


def _inside_single_quotes(text: str, token: Token) -> str:
    """The text of `'…'` or `'''…'''`, which may be unclosed at the cursor."""
    quote = "'''" if token.kind is Tok.W_TSQ else "'"
    inner = text[token.start + len(quote) : token.end]
    return inner.removesuffix(quote) if text.startswith(quote, token.start) else inner
