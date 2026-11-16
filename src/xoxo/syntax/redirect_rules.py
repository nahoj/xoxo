"""Redirections that xonsh refuses at run time, found at compile time (decision 46).

A pipeline of commands passes the checks when no command redirects stdout and is
followed by a pipe, none redirects stdin and follows a pipe, and no command redirects
one fd twice (`&>` stands for stdout and stderr).
"""

from collections.abc import Sequence

from xoxo.syntax.nodes import Redir, UCommand

_FD_NAMES = {0: "stdin", 1: "stdout", 2: "stderr"}


def refused_redirect(commands: Sequence[UCommand]) -> tuple[Redir, str] | None:
    """The first redirection a pipeline cannot have, with the message, or None."""
    for index, command in enumerate(commands):
        used: set[int] = set()
        for redir in command.redirects:
            fds = _fds(redir)
            if again := used & fds:
                name = _FD_NAMES[min(again)]
                return redir, f"redirecting {name} twice: not implemented yet"
            used |= fds
            if 1 in fds and index < len(commands) - 1:
                message = "redirecting stdout before a pipe: not implemented yet"
                return redir, message
            if 0 in fds and index > 0:
                message = "redirecting stdin after a pipe: not implemented yet"
                return redir, message
    return None


def _fds(redir: Redir) -> set[int]:
    """The fds that a redirection takes over."""
    return {1, 2} if redir.op in ("&>", "&>>") else {redir.fd}
