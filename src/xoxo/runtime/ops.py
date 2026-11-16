"""`Ops`: the ABI of generated code (ARCHITECTURE.md §10.1).

One instance per session, bound to ``__xoxo__`` in every namespace the shell executes
in. Only literal commands and pipelines exist so far; the other methods say which
milestone adds them.
"""

import shlex
from collections.abc import MutableMapping, Sequence
from typing import TYPE_CHECKING, Literal, NoReturn

from xoxo.runtime.streams import flush_std
from xoxo.runtime.types import Command, Result

if TYPE_CHECKING:
    from xoxo.runtime.session import Session


class _NoStdin:
    def __repr__(self) -> str:
        return "NO_STDIN"


NO_STDIN = _NoStdin()  # "no stdin value", since None is a value


def _later(what: str, milestone: str) -> NoReturn:
    raise NotImplementedError(f"{what}: not implemented yet ({milestone})")


class Ops:
    """The operations generated code calls on ``__xoxo__``."""

    def __init__(self, session: "Session") -> None:
        self._session = session

    @property
    def env(self) -> MutableMapping[str, object]:
        """The backend's typed environment."""
        return self._session.backend.env

    def cmd(
        self,
        argv: Sequence[str],
        *,
        redirects: Sequence[object] = (),
        env: Sequence[object] = (),
    ) -> Command:
        """A command from already expanded constant words."""
        if redirects or env or not all(isinstance(word, str) for word in argv):
            _later("expanded words, redirections and env prefixes", "M3")
        return Command(tuple(argv))

    def run(
        self,
        cmds: Sequence[Command],
        *,
        joins: Sequence[Literal["|", "|&"]] = (),
        capture: Literal["", "out", "err", "both"] = "",
        stdin: object = NO_STDIN,
        bang: bool = False,
    ) -> Result:
        """Run a pipeline to completion and set ``$?``.

        Raises ``SystemExit`` when the pipeline was an `exit` command.
        """
        if capture or stdin is not NO_STDIN or bang:
            _later("capture, stdin values and `!`", "M3 and M6")
        if not cmds or len(joins) != len(cmds) - 1:
            raise ValueError("a pipeline needs one join between each pair of commands")
        if any(join != "|" for join in joins):
            _later("`|&`", "M3")
        flush_std()
        rcs = self._session.backend.start(cmds, background=False).wait()
        display = " | ".join(shlex.join(cmd.argv) for cmd in cmds)
        result = Result(rcs[-1], rcs, cmd=display)
        self._session.last_result = result
        status = self._session.backend.take_exit()
        if status is not None:  # the pipeline was `exit`: unwind like Python's exit
            raise SystemExit(status)
        return result

    def last(self) -> Result:
        """The result of the last pipeline: ``$?``."""
        return self._session.last_result
