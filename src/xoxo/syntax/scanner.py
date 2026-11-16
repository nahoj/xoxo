"""The pushdown scanner (ARCHITECTURE.md §7).

Only literal commands are scanned for now: statements, bare words, `|`, `;`, newlines
and comments. Anything else that §7 defines becomes an ERROR token saying it is not
implemented yet, and scanning continues. The scanner never raises.
"""

import re

from xoxo.syntax.diagnostics import Diagnostic
from xoxo.syntax.keywords import STATEMENT_KEYWORDS
from xoxo.syntax.source import SourceFile, Span
from xoxo.syntax.tokens import Frame, FrameKind, Mode, ScanResult, Tok, Token

_BLANK = " \t"
# Characters that end a bare word or start something not implemented yet.
_WORD = re.compile(r"[^ \t\n;|'\"$@()&<>\\*?\[{]+")
_KEYWORD = re.compile(r"(?!\d)\w+(?=[ \t:(;\n]|$)")
_ASSIGNMENT = re.compile(
    r"\S+[ \t]+(?:[-+*/%@&|^]|//|\*\*|>>|<<)?=(?=[ \t\n]|$)"
)  # fmt: skip
_ENV_ASSIGN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")

_NOT_IMPLEMENTED = {
    "'": "single quotes",
    '"': "double quotes",
    "$": "`$` forms",
    "@": "`@` forms",
    "(": "groups",
    "&": "`&`, `&&` and `&>`",
    "<": "input redirection",
    ">": "output redirection",
    "\\": "backslash escapes",
    "*": "glob patterns",
    "?": "glob patterns",
    "[": "glob patterns",
    "{": "brace patterns",
}
_PIPE_FORMS = "|&>$"  # `||`, `|&`, `|>`, `|$`


def scan(
    src: SourceFile, *, default: Mode = Mode.U, stop: int | None = None
) -> ScanResult:
    """Scan ``src`` (or its first ``stop`` characters) into tokens and open frames."""
    text = src.text if stop is None else src.text[:stop]
    return _Scanner(text, default).run()


class _Scanner:
    def __init__(self, text: str, default: Mode) -> None:
        self.text = text
        self.default = default
        self.pos = 0
        self.result = ScanResult()

    def run(self) -> ScanResult:
        while self.pos < len(self.text):
            stack = self.result.stack
            if stack:
                self._scan_frame(stack[-1])
            else:
                self._scan_statement_start()
        return self.result

    def _scan_frame(self, frame: Frame) -> None:
        """Read one token for the innermost frame; one function per frame kind."""
        if frame.kind is FrameKind.U_LIST:
            self._scan_u_list(frame)
        else:  # nothing pushes the other kinds yet
            raise AssertionError(f"unexpected frame {frame.kind}")

    # --- helpers -------------------------------------------------------------------

    def _space_before(self, start: int) -> bool:
        return start == 0 or self.text[start - 1] in " \t\n"

    def _emit(self, kind: Tok, start: int, end: int, mode: Mode = Mode.U) -> None:
        token = Token(kind, start, end, mode, self._space_before(start))
        self.result.tokens.append(token)
        self.pos = end

    def _error(self, start: int, end: int, message: str) -> None:
        diagnostic = Diagnostic(Span(start, end), message)
        space = self._space_before(start)
        token = Token(Tok.ERROR, start, end, Mode.U, space, diagnostic=diagnostic)
        self.result.tokens.append(token)
        self.result.diagnostics.append(diagnostic)
        self.pos = end

    def _not_implemented(self, start: int, end: int, what: str) -> None:
        self._error(start, end, f"{what}: not implemented yet")

    def _skip_blanks(self) -> None:
        while self.pos < len(self.text) and self.text[self.pos] in _BLANK:
            self.pos += 1

    def _line_end(self) -> int:
        end = self.text.find("\n", self.pos)
        return len(self.text) if end < 0 else end

    # --- statement start -----------------------------------------------------------

    def _scan_statement_start(self) -> None:
        """Between statements: blanks, comments, and the start of the next one."""
        text = self.text
        at_line_start = self.pos == 0 or text[self.pos - 1] == "\n"
        start = self.pos
        self._skip_blanks()
        if self.pos == len(text):
            return
        char = text[self.pos]
        if char == "\n":
            self._emit(Tok.NEWLINE, self.pos, self.pos + 1)
        elif char == ";":
            self._emit(Tok.SEMI, self.pos, self.pos + 1)
        elif char == "#":
            self._emit(Tok.COMMENT, self.pos, self._line_end())
        elif self.default is Mode.P or self._starts_python(at_line_start, start):
            self._emit(Tok.STMT_P, self.pos, self.pos, Mode.P)
            self._not_implemented(self.pos, self._line_end(), "Python statements")
        else:
            self._emit(Tok.STMT_U, self.pos, self.pos)
            self.result.stack.append(
                Frame(FrameKind.U_LIST, self.pos, list_ctx=True, stmt_default=Mode.U)
            )

    def _starts_python(self, at_line_start: bool, line_start: int) -> bool:
        """Whether the statement at ``self.pos`` is Python (§7.3 rules 4-5, indent)."""
        if at_line_start and self.pos > line_start:
            return True  # an indented line is in a block: Python by default
        keyword = _KEYWORD.match(self.text, self.pos)
        if keyword and keyword.group() in STATEMENT_KEYWORDS:
            return True
        return _ASSIGNMENT.match(self.text, self.pos) is not None

    # --- U lists -------------------------------------------------------------------

    def _scan_u_list(self, frame: Frame) -> None:
        self._skip_blanks()
        if self.pos == len(self.text):
            return
        text, pos = self.text, self.pos
        char = text[pos]
        if char == "\n":
            self._emit(Tok.NEWLINE, pos, pos + 1)
            self.result.stack.pop()
        elif char == ";":
            self._emit(Tok.SEMI, pos, pos + 1)
            self.result.stack.pop()
        elif char == "#" and self._space_before(pos):
            self._emit(Tok.COMMENT, pos, self._line_end())
        elif char == "|":
            self._scan_pipe(frame)
        elif char == ")":
            self._error(pos, pos + 1, "unexpected `)`")
        elif char in _NOT_IMPLEMENTED:
            self._not_implemented(pos, pos + 1, _NOT_IMPLEMENTED[char])
            frame.cmd_pos = False
        else:
            self._scan_bare_word(frame)

    def _scan_pipe(self, frame: Frame) -> None:
        pos = self.pos
        if self.text[pos + 1 : pos + 2] in tuple(_PIPE_FORMS):
            self._not_implemented(pos, pos + 2, f"`{self.text[pos : pos + 2]}`")
        else:
            self._emit(Tok.PIPE, pos, pos + 1)
        frame.cmd_pos = True

    def _scan_bare_word(self, frame: Frame) -> None:
        pos = self.pos
        if self.text[pos] == "~" and self._space_before(pos):
            self._not_implemented(pos, pos + 1, "tilde expansion")
        else:
            match = _WORD.match(self.text, pos)
            assert match is not None  # every other character was handled above
            word = match.group()
            if frame.cmd_pos and _ENV_ASSIGN.match(word):
                self._not_implemented(pos, match.end(), "`NAME=value` prefixes")
            elif frame.cmd_pos and word == "!":
                self._not_implemented(pos, match.end(), "`!`")
            else:
                self._emit(Tok.W_TEXT, pos, match.end())
        frame.cmd_pos = False
