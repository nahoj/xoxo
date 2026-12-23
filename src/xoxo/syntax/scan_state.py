"""State and helpers shared by the scanner's frame handlers."""

import re

from xoxo.syntax.diagnostics import Diagnostic
from xoxo.syntax.source import Span
from xoxo.syntax.tokens import (
    BODY_CLOSERS,
    BRACE_OPENERS,
    SQUARE_OPENERS,
    BodyFrame,
    Checkpoint,
    Frame,
    FrameKind,
    LineState,
    Mode,
    ModuleFrame,
    PBracketFrame,
    PFrame,
    ScanResult,
    Tok,
    Token,
    UListFrame,
)

BLANKS = " \t"
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")  # a variable name
VALUE_PIPES = {"|>": Tok.VPIPE, "<|": Tok.LPIPE}
# What may follow a `&` that ends a statement (instead of an operand after it).
AFTER_AMPERSAND = ("\n", "#", ")", ";")

_U_FRAMES = frozenset(
    {
        FrameKind.U_LIST,
        FrameKind.U_DQ,
        FrameKind.U_SQ,
        FrameKind.U_GLOB,
        FrameKind.U_TEST,
    }
)
_P_FRAMES = frozenset(
    {FrameKind.P_REGION, FrameKind.P_BRACKET, FrameKind.P_STR, FrameKind.P_FFIELD}
)


def _closed_by_paren(frame: Frame) -> bool:
    """Whether a `)` ends ``frame``: `$(`, `!(`, a subshell, `@(`, a bracket."""
    if isinstance(frame, BodyFrame):
        assert frame.opener is not None
        return BODY_CLOSERS[frame.opener] == ")"
    if isinstance(frame, UListFrame):
        return frame.paren_closed
    return frame.opener is Tok.PSUBST_OPEN or (
        isinstance(frame, PBracketFrame) and frame.closer == ")"
    )


class ScanState:
    """The text, the position, the output and the frame stack of one scan.

    The handlers (functions of ``state`` and a frame, one module per concern) read a
    token at ``pos`` through these helpers. They talk to each other only through the
    stack: a frame that meets something it does not own pops itself and leaves it to
    the frame below.
    """

    def __init__(self, text: str, default: Mode, *, complete: bool) -> None:
        self.text = text
        self.n = len(text)
        self.pos = 0
        # Whether the end of the text is a line end. It is for a whole input; it is
        # not for a prefix scanned for completion, which may continue.
        self.eof_is_eol = complete
        self.tokens: list[Token] = []
        self.diagnostics: list[Diagnostic] = []
        self.stack: list[Frame] = [ModuleFrame(0, stmt_default=default)]
        # The mode of a statement that starts on the current line (indentation rule).
        self.line_default = default
        # That mode at the start of the logical line: a `;` or `&` does not change it.
        self.line_mode = default
        # The mode a `;` or `&` gives to the next statement of the line: that of the
        # last statement, except as ``scan_module._carries_over`` says for a body. Not
        # in a checkpoint: a line start sets it again.
        self.statement_mode = default
        # What ended the previous statement of the line: a header colon (with its
        # header word) or a `;`; None at a line start (M9). Like
        # `statement_mode`, not in a checkpoint. ``follows`` is its value when the
        # statement being read began: a header colon tells there what it follows.
        self.after_stmt: tuple[Tok, str] | None = None
        self.follows: tuple[Tok, str] | None = None
        # Whether the logical line has had a header colon: a
        # clause may then follow a statement, and a clause word is no command word.
        # Reset at a line start; not in a checkpoint.
        self.line_colon = False
        self.first_statement = True  # no statement seen yet (for `@@`)
        self.checkpoints: list[Checkpoint] = []

    @classmethod
    def resumed(
        cls, text: str, prior: ScanResult, at: Checkpoint, *, complete: bool
    ) -> "ScanState":
        """The state of a scan that continues ``prior`` from its checkpoint ``at``.

        What precedes the checkpoint is copied; ``text`` must start with the text that
        ``prior`` scanned up to ``at.offset``.
        """
        state = cls(text, at.stmt_default, complete=complete)
        state.pos = at.offset
        state.first_statement = not at.statement_seen
        state.tokens = prior.tokens[: at.tokens]
        state.diagnostics = prior.diagnostics[: at.diagnostics]
        # Those up to and including ``at``: the scan does not pass it again.
        state.checkpoints = [c for c in prior.checkpoints if c.offset <= at.offset]
        return state

    # --- reading -------------------------------------------------------------------

    @property
    def top(self) -> Frame:
        return self.stack[-1]

    def space_before(self, start: int) -> bool:
        """Whether whitespace (or the start of the text) precedes ``start``."""
        if start == 0:
            return True
        before = self.text[start - 1]
        if before in BLANKS:
            # An escaped blank (`a\ b`) does not separate words.
            last = self.tokens[-1] if self.tokens else None
            return not (last and last.kind is Tok.W_ESC and last.end == start)
        if before == "\n":
            # A backslash-newline is removed: what follows it is as separate from
            # what precedes it as the backslash was.
            last = self.tokens[-1] if self.tokens else None
            if last and last.kind is Tok.CONT and last.value == "\\":
                return last.space_before
            return True
        return False

    def space_after(self, pos: int) -> bool:
        """Whether ``pos`` is at whitespace or the end of the line."""
        return self.at_eol(pos) or (pos < self.n and self.text[pos] in BLANKS)

    def at_eol(self, pos: int) -> bool:
        """Whether ``pos`` is the end of a line."""
        if pos >= self.n:
            return self.eof_is_eol
        return self.text[pos] == "\n"

    def line_end(self, pos: int) -> int:
        end = self.text.find("\n", pos)
        return self.n if end < 0 else end

    def after_ampersand(self, pos: int) -> str:
        """The rest of the line after the `&` at ``pos``, without leading blanks."""
        return self.text[pos + 1 : self.line_end(pos)].lstrip(BLANKS)

    def skip_blanks(self) -> None:
        text, pos, n = self.text, self.pos, self.n
        while pos < n and text[pos] in BLANKS:
            pos += 1
        self.pos = pos

    def mode_of(self, frame: Frame) -> Mode:
        """The mode of the text inside ``frame``."""
        if frame.kind in _U_FRAMES:
            return Mode.U
        if frame.kind in _P_FRAMES:
            return Mode.P
        return self.line_default

    @staticmethod
    def bracketed(frame: Frame) -> bool:
        """Whether newlines in a P frame continue the line (it sits in brackets)."""
        return frame.kind is not FrameKind.P_REGION or frame.opener is Tok.PSUBST_OPEN

    def paren_closes_below(self) -> bool:
        """Whether a `)` would end a frame below the top one."""
        return any(_closed_by_paren(f) for f in self.stack[:-1])

    def bracket_closes_below(self) -> bool:
        """Whether a `]` would end a frame below the top one: the `![` around it."""
        return self.form_below() in SQUARE_OPENERS

    def brace_closes_below(self) -> bool:
        """Whether a `}` would end a frame below the top one: `{ L }` or `${ L }`."""
        return self.form_below() in BRACE_OPENERS

    def form_below(self) -> Tok | None:
        """The opener of the nearest form below the top frame that only its closer
        ends (None for a bracket of Python text or `@(`)."""
        for f in reversed(self.stack[:-1]):
            if isinstance(f, BodyFrame) or (isinstance(f, UListFrame) and f.delimited):
                return f.opener
            if isinstance(f, PBracketFrame) or f.opener is Tok.PSUBST_OPEN:
                return None
        return None

    def closes_form(self, frame: UListFrame, char: str) -> bool:
        """Whether the `]` or `}` ``char`` ends ``frame``, a U list with no bracket
        open: `]` ends `![`, `}` ends `{ L }` and `${ L }`, and a pipeline inside one
        of them (`{ x |$ cat }`) ends there too, leaving the closer to the form."""
        if frame.brackets:
            return False
        opener = self.form_of(frame)
        if char == "]":
            return opener in SQUARE_OPENERS
        return opener in BRACE_OPENERS

    def form_of(self, frame: UListFrame) -> Tok | None:
        """The opener of the form that ends ``frame``'s list: its own for `!(`, else
        the one below; None for a statement of the module."""
        if frame.delimited:
            return frame.opener
        return self.form_below()

    # --- writing -------------------------------------------------------------------

    def emit(
        self,
        kind: Tok,
        start: int,
        end: int,
        mode: Mode,
        value: str | int | None = None,
    ) -> Token:
        """Append a token and move the position to its end."""
        # `space_before`, inlined: this is the hot path of every scan.
        before = self.text[start - 1] if start else " "
        if before in BLANKS:
            # An escaped blank (`a\ b`) does not separate words.
            last = self.tokens[-1] if self.tokens else None
            space = not (last and last.kind is Tok.W_ESC and last.end == start)
        elif before == "\n":
            space = self.space_before(start)
        else:
            space = False
        token = Token(kind, start, end, mode, space, value)
        self.tokens.append(token)
        self.pos = end
        return token

    def error(
        self, start: int, end: int, message: str, hint: str | None = None
    ) -> None:
        """Append an ERROR token (in the mode of the text it is in) and move past it."""
        diagnostic = Diagnostic(Span(start, end), message, hint)
        mode = self.mode_of(self.top)
        space = self.space_before(start)
        self.tokens.append(Token(Tok.ERROR, start, end, mode, space, None, diagnostic))
        self.diagnostics.append(diagnostic)
        self.pos = end

    def error_at(
        self, start: int, end: int, message: str, hint: str | None = None
    ) -> None:
        """Append an ERROR token for text already scanned (it overlaps that text)."""
        pos = self.pos
        self.error(start, end, message, hint)
        self.pos = pos

    def not_implemented(self, start: int, end: int, what: str) -> None:
        self.error(start, end, f"{what}: not implemented yet")

    @staticmethod
    def touch(frame: Frame, kind: Tok, text: str = "") -> None:
        """Remember the P token just read, for the rules that look at the one before."""
        if isinstance(frame, PFrame):
            frame.after = kind
            frame.after_text = text

    def push(self, frame: Frame) -> Frame:
        self.stack.append(frame)
        return frame

    def pop(self) -> None:
        self.stack.pop()

    def open_body(self, start: int, opener: Tok) -> None:
        """A body starts: its statements and lines are its own, and it starts in U."""
        outer = LineState(
            self.line_default,
            self.line_mode,
            self.statement_mode,
            self.after_stmt,
            self.follows,
            self.line_colon,
        )
        self.line_default = self.statement_mode = Mode.U
        self.after_stmt = self.follows = None
        self.line_colon = False
        self.push(BodyFrame(start, opener, outer=outer))

    def close_body(self, frame: BodyFrame) -> None:
        """Pop the body on top and go back to the line around it."""
        self.pop()
        outer = frame.outer
        self.line_default = outer.line_default
        self.line_mode = outer.line_mode
        self.statement_mode = outer.statement_mode
        self.after_stmt = outer.after_stmt
        self.follows = outer.follows
        self.line_colon = outer.line_colon

    def checkpoint(self, frame: ModuleFrame) -> None:
        """Record the line start at the position as a place where a scan can resume."""
        self.checkpoints.append(
            Checkpoint(
                self.pos,
                frame.stmt_default,
                not self.first_statement,
                len(self.tokens),
                len(self.diagnostics),
            )
        )

    def result(self) -> ScanResult:
        return ScanResult(
            self.tokens,
            self.stack,
            self.diagnostics,
            self.line_default,
            self.line_mode,
            self.mode_of(self.top),
            self.checkpoints,
        )
