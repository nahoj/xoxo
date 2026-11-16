"""Scanning of Unix text (ARCHITECTURE.md §7.5)."""

import re

from xoxo.syntax.scan_state import ScanState
from xoxo.syntax.tokens import Frame, Mode, Tok

# Characters that end a bare word or start something not implemented yet.
_WORD = re.compile(r"[^ \t\n;|'\"$@()&<>\\*?\[{]+")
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


class UScanner(ScanState):
    """Handlers of ``U_LIST`` frames."""

    def scan_u_list(self, frame: Frame) -> None:
        self.skip_blanks()
        if self.pos == self.n:
            return
        text, pos = self.text, self.pos
        char = text[pos]
        if char == "\n":
            self.pop()  # ends the statement; the frame below consumes it
        elif char == ";":
            self.pop()
        elif char == "#" and self.space_before(pos):
            self.emit(Tok.COMMENT, pos, self.line_end(pos), Mode.U)
        elif char == "|":
            self._pipe(frame)
        elif char == ")":
            self.error(pos, pos + 1, "unexpected `)`")
        elif char in _NOT_IMPLEMENTED:
            self.not_implemented(pos, pos + 1, _NOT_IMPLEMENTED[char])
            frame.cmd_pos = False
        else:
            self._bare_word(frame)

    def _pipe(self, frame: Frame) -> None:
        pos = self.pos
        if self.text[pos + 1 : pos + 2] in tuple(_PIPE_FORMS):
            self.not_implemented(pos, pos + 2, f"`{self.text[pos : pos + 2]}`")
        else:
            self.emit(Tok.PIPE, pos, pos + 1, Mode.U)
        frame.cmd_pos = True

    def _bare_word(self, frame: Frame) -> None:
        pos = self.pos
        if self.text[pos] == "~" and self.space_before(pos):
            self.not_implemented(pos, pos + 1, "tilde expansion")
        else:
            match = _WORD.match(self.text, pos)
            assert match is not None  # every other character was handled above
            word = match.group()
            if frame.cmd_pos and _ENV_ASSIGN.match(word):
                self.not_implemented(pos, match.end(), "`NAME=value` prefixes")
            elif frame.cmd_pos and word == "!":
                self.not_implemented(pos, match.end(), "`!`")
            else:
                self.emit(Tok.W_TEXT, pos, match.end(), Mode.U)
        frame.cmd_pos = False
