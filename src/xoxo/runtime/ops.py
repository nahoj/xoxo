"""`Ops`: the ABI of generated code (ARCHITECTURE.md §10.1).

One instance per session, bound to ``__xoxo__`` in every namespace the shell executes
in. Words, `NAME=value` prefixes and plain pipelines exist so far; the other methods
say which milestone adds them.
"""

import shlex
from collections.abc import MutableMapping, Sequence
from typing import TYPE_CHECKING, Literal, NoReturn

from xoxo.runtime.expand import Part, expand_word
from xoxo.runtime.streams import flush_std
from xoxo.runtime.types import Command, ExpansionError, Result

if TYPE_CHECKING:
    from xoxo.runtime.session import Session


class _NoStdin:
    def __repr__(self) -> str:
        return "NO_STDIN"


NO_STDIN = _NoStdin()  # "no stdin value", since None is a value


def _later(what: str, milestone: str) -> NoReturn:
    raise NotImplementedError(f"{what}: not implemented yet ({milestone})")


class _ExpansionEnv:
    """The session as word expansion reads it."""

    def __init__(self, session: "Session") -> None:
        self._session = session

    def env_str(self, name: str) -> str | None:
        return self._session.backend.env_str(name)

    def last_status(self) -> int:
        return self._session.last_result.rc


class Ops:
    """The operations generated code calls on ``__xoxo__``."""

    def __init__(self, session: "Session") -> None:
        self._session = session
        self._expansion_env = _ExpansionEnv(session)

    @property
    def env(self) -> MutableMapping[str, object]:
        """The backend's typed environment."""
        return self._session.backend.env

    def word(self, *parts: Part, glob: bool = True) -> list[str]:
        """Expand a word (SPEC §5.3): the parts of ARCHITECTURE.md §9.4.

        Several words come back for a list value or a glob; ``glob=False`` (the value
        of `NAME=value`) leaves glob characters alone.
        """
        return expand_word(parts, self._expansion_env, glob=glob)

    def cmd(
        self,
        argv: Sequence[str | list[str]],
        *,
        redirects: Sequence[object] = (),
        env: Sequence[tuple[str, str | list[str]]] = (),
    ) -> Command:
        """A command from expanded words: a word that expanded to a list is flattened.

        Each ``env`` value must be exactly one string (decision 45).
        """
        if redirects:
            _later("redirections", "M3")
        words = [
            w for item in argv for w in ([item] if isinstance(item, str) else item)
        ]
        if not words:
            raise ExpansionError("the command expands to no word")
        prefixes: dict[str, str] = {}
        for name, value in env:
            values = [value] if isinstance(value, str) else value
            if len(values) != 1:
                raise ExpansionError(
                    f"{name}=: expands to {len(values)} words, expected one"
                )
            prefixes[name] = values[0]
        return Command(tuple(words), env=prefixes)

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
