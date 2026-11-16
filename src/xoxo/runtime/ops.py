"""`Ops`: the ABI of generated code (ARCHITECTURE.md §10.1).

One instance per session, bound to ``__xoxo__`` in every namespace the shell executes
in. Words, `NAME=value` prefixes, redirections and pipelines (with captures and stdin
values) exist so far; the other methods say which milestone adds them.
"""

import shlex
from collections.abc import MutableMapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from xoxo.runtime.convert import to_stdin_bytes
from xoxo.runtime.expand import Part, expand_word
from xoxo.runtime.streams import TempFiles, flush_std
from xoxo.runtime.types import Command, ExpansionError, Redirect, Result

if TYPE_CHECKING:
    from xoxo.runtime.session import Session


class _NoStdin:
    def __repr__(self) -> str:
        return "NO_STDIN"


NO_STDIN = _NoStdin()  # "no stdin value", since None is a value


def _wire(
    cmds: Sequence[Command],
    joins: Sequence[Literal["|", "|&"]],
    stdin: Path | None,
    out: Path | None,
    err: Path | None,
) -> list[Command]:
    """The commands with the redirections that `|&`, captures and stdin values add."""
    extra: list[list[Redirect]] = [[] for _ in cmds]
    for index, join in enumerate(joins):
        if join == "|&":
            extra[index].append(Redirect(2, "dup", 1))
    if stdin is not None:
        extra[0].append(Redirect(0, "r", str(stdin)))
    if out is not None:
        extra[-1].append(Redirect(1, "w", str(out)))
    if err is not None:
        # Every command appends to one file, but for a stderr that is in the pipe.
        for index, redirects in enumerate(extra):
            if index >= len(joins) or joins[index] != "|&":
                redirects.append(Redirect(2, "a", str(err)))
    return [
        replace(cmd, redirects=(*cmd.redirects, *added))
        for cmd, added in zip(cmds, extra, strict=True)
    ]


def _display(cmds: Sequence[Command], joins: Sequence[str]) -> str:
    """The pipeline as one line, for messages."""
    parts = [shlex.join(cmds[0].argv)]
    for join, cmd in zip(joins, cmds[1:], strict=True):
        parts += [join, shlex.join(cmd.argv)]
    return " ".join(parts)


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

    def redir(self, fd: int, op: str, target: str | list[str] | int) -> list[Redirect]:
        """The redirections that one written redirection stands for (SPEC §5.4).

        ``op`` is `<`, `<<<`, `>`, `>>`, `&>`, `&>>` or `dup` (``target`` is then the
        fd that ``fd`` is merged into); any other target must be exactly one string.
        `<<<` writes its string and a newline to a temp file, that `run` removes.
        """
        if isinstance(target, int):
            return [Redirect(fd, "dup", target)]
        words = [target] if isinstance(target, str) else target
        if len(words) != 1:
            raise ExpansionError(
                f"redirection target: expands to {len(words)} words, expected one"
            )
        (word,) = words
        match op:
            case "<":
                return [Redirect(0, "r", word)]
            case "<<<":
                path = self._session.temp.temp_path()
                path.write_bytes(to_stdin_bytes(word + "\n"))
                return [Redirect(0, "r", str(path))]
            case ">":
                return [Redirect(fd, "w", word)]
            case ">>":
                return [Redirect(fd, "a", word)]
            case "&>":  # stderr goes wherever stdout does (decision 28)
                return [Redirect(1, "w", word), Redirect(2, "dup", 1)]
            case "&>>":
                return [Redirect(1, "a", word), Redirect(2, "dup", 1)]
        raise ValueError(f"unknown redirection {op!r}")

    def cmd(
        self,
        argv: Sequence[str | list[str]],
        *,
        redirects: Sequence[list[Redirect]] = (),
        env: Sequence[tuple[str, str | list[str]]] = (),
    ) -> Command:
        """A command from expanded words: a word that expanded to a list is flattened.

        ``redirects`` are the results of ``redir``, in the order written. Each ``env``
        value must be exactly one string (decision 45).
        """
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
        flat = tuple(r for group in redirects for r in group)
        return Command(tuple(words), flat, prefixes)

    def run(
        self,
        cmds: Sequence[Command],
        *,
        joins: Sequence[Literal["|", "|&"]] = (),
        capture: Literal["", "out", "err", "both"] = "",
        stdin: object = NO_STDIN,
        bang: bool = False,
    ) -> Result:
        """Run a pipeline to completion and set ``$?`` (ARCHITECTURE.md §10.1).

        Captures and a stdin value go through temp files; they are removed whatever
        happens. Raises ``SystemExit`` when the pipeline was an `exit` command.
        """
        if not cmds or len(joins) != len(cmds) - 1:
            raise ValueError("a pipeline needs one join between each pair of commands")
        feed = None if stdin is NO_STDIN else to_stdin_bytes(stdin)
        files = TempFiles(self._session.temp)
        try:
            out = files.new() if capture in ("out", "both") else None
            err = files.new() if capture in ("err", "both") else None
            stdin_file = None if feed is None else files.new(feed)
            for command in cmds:  # here-strings made while the words were expanded
                for r in command.redirects:
                    if r.mode == "r" and self._session.temp.owns(str(r.target)):
                        files.adopt(str(r.target))
            wired = _wire(cmds, joins, stdin_file, out, err)
            flush_std()
            rcs = self._session.backend.start(wired, background=False).wait()
            result = Result(
                rcs[-1],
                rcs,
                None if out is None else files.text(out),
                None if err is None else files.text(err),
                _display(cmds, joins),
            )
        finally:
            files.discard()
        if bang:
            result = result.inverted()
        self._session.last_result = result
        status = self._session.backend.take_exit()
        if status is not None:  # the pipeline was `exit`: unwind like Python's exit
            raise SystemExit(status)
        return result

    def last(self) -> Result:
        """The result of the last pipeline: ``$?``."""
        return self._session.last_result
