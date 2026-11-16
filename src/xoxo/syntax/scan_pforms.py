"""The xoxo forms inside Python text (ARCHITECTURE.md §7.4).

`$NAME`, `$?`, `$(`, `?(`, the open form `$ `, the value pipes, `|$ `, and the
operators `&&`, `||`, `&` that end a Python stage of a Unix list.
"""

import re

from xoxo.syntax.keywords import OPEN_FORM_AFTER
from xoxo.syntax.scan_state import BLANKS, ScanState
from xoxo.syntax.tokens import (
    Mode,
    PFieldFrame,
    PFrame,
    PRegionFrame,
    Tok,
    UListFrame,
)

_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_VALUE_PIPES = {"|>": Tok.VPIPE, "<|": Tok.LPIPE, "?>": Tok.RPIPE}
_LIST_OPERATORS = {"&&": "and", "||": "or"}
# What may follow a `&` that ends a statement (instead of being a bitwise and).
_AFTER_AMPERSAND = ("\n", "#", ")", ";")
_BLANKS = tuple(BLANKS)  # `"" in "ab"` is true; a tuple tests whole elements


class PFormScanner(ScanState):
    """The handlers of xoxo forms in P text; they are called by ``PScanner``."""

    # --- `$` and `?` ---------------------------------------------------------------

    def _pf_dollar(self, frame: PFrame, pos: int) -> None:
        """`$NAME`, `$?`, `$(` and the open form `$ L`."""
        text = self.text
        after = text[pos + 1 : pos + 2]
        in_field = isinstance(frame, PFieldFrame)
        if name := _NAME.match(text, pos + 1):
            self.emit(Tok.VAR, pos, name.end(), Mode.P, name.group())
            self.touch(frame, Tok.VAR)
        elif after == "?":
            self.emit(Tok.STATUS, pos, pos + 2, Mode.P)
            self.touch(frame, Tok.STATUS)
        elif after == "(":
            self._pf_open_list(frame, pos, Tok.SUBST_OPEN, in_field)
        elif after in (" ", "\t", "\n") or (not after and self.eof_is_eol):
            self._pf_open_form(frame, pos)
        elif not after:  # the end of a prefix: a name may follow
            self.emit(Tok.VAR, pos, pos + 1, Mode.P, "")
            self.touch(frame, Tok.VAR)
        else:
            self.error(
                pos,
                pos + 1,
                "`$` must be followed by a name, `(`, `?` or a space",
                "write `$NAME`, `$(…)`, `$?` or `$ command`",
            )

    def _pf_question(self, frame: PFrame, pos: int) -> bool:
        """`?(` opens a Result form and `?>` is a value pipe; else a plain `?`."""
        if self.text.startswith("?(", pos):
            self._pf_open_list(
                frame, pos, Tok.RESULT_OPEN, isinstance(frame, PFieldFrame)
            )
            return True
        if self.text.startswith("?>", pos):
            self._pf_value_pipe(frame, pos, Tok.RPIPE)
            return True
        return False

    def _pf_open_list(self, frame: PFrame, pos: int, kind: Tok, in_field: bool) -> None:
        """`$(` or `?(`: a U list closed by `)`. Not yet allowed in f-string fields,
        but scanned all the same, so that completion still sees where it is."""
        if in_field:
            self.not_implemented(
                pos, pos + 2, f"`{self.text[pos : pos + 2]}…)` in an f-string"
            )
        else:
            self.emit(kind, pos, pos + 2, Mode.P)
        self.touch(frame, kind)
        self.push(UListFrame(pos, kind))

    def _pf_open_form(self, frame: PFrame, pos: int) -> None:
        """`$ L` in Python text: legal only where an expression starts (§7)."""
        if not self._pf_open_form_legal(frame):
            self.error(
                pos,
                pos + 1,
                "`$ ` is not allowed here",
                "use `?(…)` for a Result or `$(…)` for the output",
            )
            return
        self.emit(Tok.OPEN_U, pos, pos + 1, Mode.U)
        frame.after = Tok.OPEN_U
        header = isinstance(frame, PRegionFrame) and frame.in_header
        self.push(UListFrame(pos, Tok.OPEN_U, after=Tok.OPEN_U, in_header=header))

    @staticmethod
    def _pf_open_form_legal(frame: PFrame) -> bool:
        """Not in brackets or an assignment value; at a statement start or after one
        of the words of ``OPEN_FORM_AFTER``."""
        if (
            not isinstance(frame, PRegionFrame)
            or frame.opener is not Tok.STMT_P
            or frame.assign_seen
        ):
            return False
        if frame.after is None:
            return True
        word = frame.after_text
        if word == "in":
            return frame.header == "for"
        return frame.after is Tok.PY and word in OPEN_FORM_AFTER

    # --- value pipes ---------------------------------------------------------------

    def _pf_value_pipe(self, frame: PFrame, pos: int, kind: Tok) -> None:
        self.emit(kind, pos, pos + 2, Mode.P)
        self.touch(frame, kind)

    def _pf_bar(self, frame: PFrame, pos: int) -> bool:
        """`|>`, `|$ ` and `||`; False for a plain `|`."""
        two = self.text[pos : pos + 2]
        if two == "|>":
            self._pf_value_pipe(frame, pos, Tok.VPIPE)
        elif two == "|$" and self._pf_space_after(pos + 2):
            self.emit(Tok.UPIPE, pos, pos + 2, Mode.P)
            self.touch(frame, Tok.UPIPE)
            header = isinstance(frame, PRegionFrame) and frame.in_header
            self.push(UListFrame(pos, Tok.UPIPE, after=Tok.UPIPE, in_header=header))
        elif two == "||":
            self._pf_list_operator(frame, pos, two)
        else:
            return False
        return True

    def _pf_angle(self, frame: PFrame, pos: int) -> bool:
        """`<|` is a value pipe; False for Python's `<`."""
        if self.text.startswith("<|", pos):
            self._pf_value_pipe(frame, pos, Tok.LPIPE)
            return True
        return False

    def _pf_space_after(self, pos: int) -> bool:
        return self.at_eol(pos) or self.text[pos : pos + 1] in _BLANKS

    # --- `&&`, `||` and `&` --------------------------------------------------------

    def _pf_ampersand(self, frame: PFrame, pos: int) -> bool:
        """`&&`, and a `&` that ends the statement; False for a bitwise and."""
        if self.text.startswith("&&", pos):
            self._pf_list_operator(frame, pos, "&&")
            return True
        if self.bracketed(frame) or self.text.startswith("&=", pos):
            return False
        end = self.line_end(pos)
        rest = self.text[pos + 1 : end].lstrip(BLANKS)
        if rest.startswith(_AFTER_AMPERSAND) or (not rest and self.at_eol(end)):
            self.pop()  # a `&` with no operand ends the statement (§7)
            return True
        return False

    def _pf_list_operator(self, frame: PFrame, pos: int, operator: str) -> None:
        """`&&`/`||` end a Python stage of a list; anywhere else they are errors."""
        if not self.bracketed(frame) and self._pf_in_list(frame):
            self.pop()
            return
        self.error(
            pos,
            pos + 2,
            f"`{operator}` is only valid in a Unix list",
            f"in Python text, use `{_LIST_OPERATORS[operator]}`",
        )

    def _pf_in_list(self, frame: PFrame) -> bool:
        parent = self.stack[-2]
        return (
            isinstance(frame, PRegionFrame)
            and isinstance(parent, UListFrame)
            and parent.list_ctx
        )

    # --- arrows --------------------------------------------------------------------

    def _pf_arrow(self, pos: int) -> bool:
        """`=>` (arrow lambdas) is not implemented yet."""
        if self.text.startswith("=>", pos):
            self.not_implemented(pos, pos + 2, "arrow lambdas")
            return True
        return False
