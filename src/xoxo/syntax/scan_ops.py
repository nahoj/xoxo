"""Scanning of Unix operators, redirections and line ends (ARCHITECTURE.md §7.5).

The ``U_LIST`` frame handler: it reads operators itself and leaves the parts of words
to ``UWordScanner``.
"""

import re

from xoxo.syntax.scan_u import UWordScanner
from xoxo.syntax.tokens import Frame, FrameKind, Mode, Tok, Token

# Redirections that start with a digit: only at the start of a word.
_FD_REDIRECT = re.compile(r"2>&1|1>&2|2>>|2>")
_CAPTURING = frozenset({">", "2>", "&>"})  # redirections that may have no target
_ANY_REDIRECT = ("&>>", "&>", "<<<", "<", ">&2", ">>", ">")

# Previous tokens after which a newline continues the list (§10).
_CONTINUES_LINE = frozenset({Tok.PIPE, Tok.PIPE_AMP, Tok.AND_AND, Tok.OR_OR, Tok.UPIPE})
_VALUE_PIPES = {"|>": Tok.VPIPE, "?>": Tok.RPIPE, "<|": Tok.LPIPE}
# What may follow a `&` that ends a statement.
_AFTER_AMPERSAND = ("\n", "#", ")", ";")
_ENV_ONLY_HINT = "use `$NAME = …` to set an environment variable"


class UOperatorScanner(UWordScanner):
    """The handler of ``U_LIST`` frames."""

    @staticmethod
    def delimited(frame: Frame) -> bool:
        """Whether ``frame`` is a `$(`, `?(` or group list: a `)` closes it."""
        return frame.opener in (Tok.SUBST_OPEN, Tok.RESULT_OPEN, Tok.GROUP_OPEN)

    def scan_u_list(self, frame: Frame) -> None:
        """Read one token of Unix text: an operator or a part of a word."""
        self.skip_blanks()
        if self.pos >= self.n:
            return
        text, pos = self.text, self.pos
        char = text[pos]
        boundary = self._u_word_boundary(frame, pos)
        if char == "\n":
            self._u_newline(frame, pos)
        elif char == ";":
            self._u_ends_command(frame)
            self._u_semicolon(frame, pos)
        elif char == "#" and boundary:
            self.emit(Tok.COMMENT, pos, self.line_end(pos), Mode.U)
        elif char == "|":
            self._u_bar(frame, pos)
        elif char == "&":
            self._u_ampersand(frame, pos)
        elif char in "<>":
            self._u_angle(frame, pos)
        elif char == ")":
            self._u_ends_command(frame)
            self._u_close(frame, pos)
        elif char == ":" and frame.in_header and self._u_ends_header(pos):
            self._u_ends_command(frame)
            self.pop()  # the colon ends the header: the Python frame below reads it
        elif char in "12" and boundary and _FD_REDIRECT.match(text, pos):
            self._u_redirect(frame, pos, _FD_REDIRECT.match(text, pos))
        elif char == "?" and text.startswith("?>", pos) and self.space_before(pos):
            self._u_value_pipe(frame, pos, "?>")
        elif char == "@" and self._u_open_p(frame, pos):
            return
        else:
            self._u_word_part(frame, pos, boundary)

    # --- ends of commands and lists ------------------------------------------------

    def _u_ends_command(self, frame: Frame) -> None:
        """A command ends: a pending redirection is a capture; `NAME=v` alone is bad."""
        if frame.redir_pending:
            frame.redir_pending = False
            self._u_untargeted_redirect(command_ends=True)
        if frame.assigns:
            frame.assigns = False
            start = frame.assign_start
            self.error_at(
                start,
                self.tokens[-1].end,
                "`NAME=value` alone does nothing",
                _ENV_ONLY_HINT,
            )

    def _u_untargeted_redirect(self, *, command_ends: bool) -> None:
        """The redirection just read got no target: a capture, or an error.

        It is a capture (A§7.5) when the command ends here and the operator is one
        that can capture. The ERROR token overlaps the redirection it refers to.
        """
        index = len(self.tokens) - 1
        while self.tokens[index].kind in (Tok.COMMENT, Tok.CONT):
            index -= 1
        token = self.tokens[index]
        if token.kind is not Tok.REDIR:
            return
        if command_ends and token.value in _CAPTURING:
            self.tokens[index] = Token(
                Tok.CAPTURE, token.start, token.end, token.mode, token.space_before,
                token.value,
            )  # fmt: skip
        else:
            self.error_at(token.start, token.end, f"`{token.value}` needs a target")

    def finish_u(self) -> None:
        """At the end of a complete text, the open statements end."""
        for frame in reversed(self.stack):
            if frame.kind is FrameKind.U_LIST and not self.delimited(frame):
                self._u_ends_command(frame)

    def _u_newline(self, frame: Frame, pos: int) -> None:
        if frame.after in _CONTINUES_LINE:
            self.emit(Tok.CONT, pos, pos + 1, Mode.U)
        elif not self.delimited(frame):
            self._u_ends_command(frame)
            self.pop()  # ends the statement; the frame below consumes it
        elif frame.cmd_pos:
            self.emit(Tok.CONT, pos, pos + 1, Mode.U)  # nothing to separate
        else:
            self._u_ends_command(frame)
            self.emit(Tok.SEMI, pos, pos + 1, Mode.U)  # a newline is a `;` here (G1)
            frame.cmd_pos = True
            frame.after = Tok.SEMI

    def _u_semicolon(self, frame: Frame, pos: int) -> None:
        if self.delimited(frame):
            self._u_emit(frame, Tok.SEMI, pos, pos + 1)
            frame.cmd_pos = True
        else:
            self.pop()

    def _u_close(self, frame: Frame, pos: int) -> None:
        if self.delimited(frame):
            self.pop()
            self.emit(Tok.CLOSE, pos, pos + 1, self.mode_of(self.top))
        elif self.paren_closes_below():
            self.pop()  # the `)` belongs to a form below
        else:
            self.error(pos, pos + 1, "unexpected `)`")

    # --- operators -----------------------------------------------------------------

    def _u_bar(self, frame: Frame, pos: int) -> None:
        """`|`, `|&`, `||`, `|>` and `|$ ` (the last only before whitespace)."""
        two = self.text[pos : pos + 2]
        if two == "||":
            self._u_list_operator(frame, pos, Tok.OR_OR, 2)
        elif two == "|>":
            self._u_value_pipe(frame, pos, "|>")
        elif two == "|$" and self._u_space_after(pos + 2):
            self._u_value_pipe(frame, pos, "|$ ")
        elif two == "|&":
            self._u_pipe(frame, pos, Tok.PIPE_AMP, 2)
        else:
            self._u_pipe(frame, pos, Tok.PIPE, 1)

    def _u_pipe(self, frame: Frame, pos: int, kind: Tok, width: int) -> None:
        self._u_ends_command(frame)
        self._u_emit(frame, kind, pos, pos + width)
        frame.cmd_pos = True

    def _u_list_operator(self, frame: Frame, pos: int, kind: Tok, width: int) -> None:
        """`&&` and `||`: they end a pipeline that was only a right-hand side."""
        self._u_ends_command(frame)
        if frame.pipeline_only:
            self.pop()
            return
        self._u_emit(frame, kind, pos, pos + width)
        frame.cmd_pos = True

    def _u_value_pipe(self, frame: Frame, pos: int, operator: str) -> None:
        """`|>`, `?>`, `<|` (a Python stage follows) and `|$ ` (a pipeline follows)."""
        self._u_ends_command(frame)
        if frame.pipeline_only:
            self.pop()  # value pipes are left associative: the pipeline ends here
            return
        if operator == "|$ ":
            self._u_emit(frame, Tok.UPIPE, pos, pos + 2)
            right = Frame(FrameKind.U_LIST, pos, Tok.UPIPE, Mode.U, pipeline_only=True)
            right.after = Tok.UPIPE
            right.in_header = frame.in_header
            self.push(right)
        else:
            kind = _VALUE_PIPES[operator]
            self._u_emit(frame, kind, pos, pos + 2)
            stage = Frame(FrameKind.P_REGION, pos, kind)
            stage.after = kind
            stage.in_header = frame.in_header
            self.push(stage)

    def _u_ampersand(self, frame: Frame, pos: int) -> None:
        text = self.text
        if text.startswith("&&", pos):
            self._u_list_operator(frame, pos, Tok.AND_AND, 2)
        elif text.startswith(("&>>", "&>"), pos):
            self._u_angle(frame, pos)
        else:
            self._u_ends_command(frame)
            rest = text[pos + 1 : self.line_end(pos)].lstrip(" \t")
            if rest and not rest.startswith(_AFTER_AMPERSAND):
                self.error(
                    pos,
                    pos + 1,
                    "`&` must end the command",
                    "`2>&1` is written without spaces; `&&` joins commands",
                )
            elif self.delimited(frame):
                self._u_emit(frame, Tok.AMP, pos, pos + 1)
            else:
                self.pop()  # ends the statement; the frame below reads the `&`

    # --- redirections --------------------------------------------------------------

    def _u_angle(self, frame: Frame, pos: int) -> None:
        text = self.text
        if text.startswith("<|", pos):
            self._u_value_pipe(frame, pos, "<|")
        elif text.startswith(("<(", ">("), pos):
            self.not_implemented(pos, pos + 2, "process substitution")
        else:
            for op in _ANY_REDIRECT:
                if text.startswith(op, pos):
                    self._u_redirect_op(frame, pos, op)
                    return

    def _u_redirect(self, frame: Frame, pos: int, match: re.Match[str] | None) -> None:
        assert match is not None
        self._u_redirect_op(frame, pos, match.group())

    def _u_redirect_op(self, frame: Frame, pos: int, op: str) -> None:
        if frame.redir_pending:  # a redirection right after one that has no target
            self._u_untargeted_redirect(command_ends=False)
            frame.redir_pending = False
        self._u_emit(frame, Tok.REDIR, pos, pos + len(op), op)
        if not op.endswith(("&1", "&2")):  # `2>&1`, `1>&2`, `>&2` have no target
            frame.redir_pending = True

    def _u_open_p(self, frame: Frame, pos: int) -> bool:
        """`@ ` after `&&` or `||`: a Python operand."""
        after = self.text[pos + 1 : pos + 2]
        if frame.after in (Tok.AND_AND, Tok.OR_OR) and (
            after in (" ", "\t", "\n") or (not after and self.eof_is_eol)
        ):
            self._u_emit(frame, Tok.OPEN_P, pos, pos + 1)
            region = Frame(FrameKind.P_REGION, pos, Tok.OPEN_P)
            region.after = Tok.OPEN_P
            region.in_header = frame.in_header
            self.push(region)
            return True
        return False
