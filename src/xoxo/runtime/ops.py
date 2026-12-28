"""`Ops`: the ABI of generated code.

One instance per session, bound to ``__xoxo__`` in every namespace the shell executes
in: words, `NAME=value` prefixes and redirections, pipelines and jobs, captures,
subshells, groups, `![…]` results, and the checks and display of statements.

The methods that stand for a form (``run``, ``capture``, ``subshell``…) only pass the
session to its definition in ``semantics``.
"""

import pathlib
from collections.abc import Callable, MutableMapping, Sequence
from contextlib import AbstractContextManager, nullcontext
from dataclasses import replace
from functools import partial
from types import FunctionType
from typing import TYPE_CHECKING, Literal

from xoxo.runtime import conditional, semantics, variables
from xoxo.runtime.expand import GlobOptions, Part, expand_word, temps_of
from xoxo.runtime.pipeline import NO_STDIN
from xoxo.runtime.types import (
    Command,
    ExpansionError,
    Job,
    Owning,
    Redirect,
    Result,
)

if TYPE_CHECKING:
    from xoxo.runtime.session import Session


def _exactly_one(words: Sequence[str], what: str) -> str:
    """The only word of ``words``; anything else is an error about ``what``."""
    if len(words) != 1:
        raise ExpansionError(f"{what}: expands to {len(words)} words, expected one")
    return words[0]


class _ExpansionEnv:
    """The session as word expansion reads it."""

    def __init__(self, session: "Session") -> None:
        self._session = session

    def env_str(self, name: str) -> str | None:
        if name == "PWD":
            self._session.backend.sync_pwd()
        return self._session.variables.text(name)

    def var_str(self, name: str, value: object) -> str | None:
        return self._session.backend.env_text(name, value)

    def last_status(self) -> int:
        return self._session.last_result.returncode

    def failglob(self) -> bool:
        return self._session.options.failglob

    def glob_options(self) -> GlobOptions:
        options = self._session.options
        return GlobOptions(options.dotglob, options.nocaseglob)


class Ops:
    """The operations generated code calls on ``__xoxo__``."""

    def __init__(self, session: "Session") -> None:
        self._session = session
        self._expansion_env = _ExpansionEnv(session)

    @property
    def env(self) -> MutableMapping[str, object]:
        """What `$NAME` reads and writes in P where it is no local: the shell's
        variables (``Variables``), with `$PWD` synced first (decision 143)."""
        self._session.backend.sync_pwd()
        return self._session.variables

    def unset(self, name: str, local: bool = False) -> None:
        """What follows `del NAME` of a global: it is no environment variable any
        more (``Variables.unset``). With ``local``, of a local of a subshell's body
        (``variables.unset``)."""
        if local:
            variables.unset(name)
        else:
            self._session.variables.unset(name)

    def inherit(
        self,
        outer: dict[str, FunctionType] | None = None,
        /,
        **names: FunctionType,
    ) -> None:
        """At the start of a subshell's body: its locals, each `lambda: NAME` giving
        the cell. Each gets the value that its name has around the subshell, if any:
        that of a local around, which ``outer`` gives, else what `$NAME` reads. Those
        that are variables (``Variables.inherited``) are the subshell's, a copy."""
        for name, local in names.items():
            assert local.__closure__ is not None
            cell = local.__closure__[0]
            inherited = self._session.variables.inherited(name)
            around = None if outer is None else outer.get(name)
            try:
                if around is not None and around.__closure__ is not None:
                    value = self.own(name, around)
                else:  # a global or the environment: its lambda has no cell
                    value = self.env[name]
            except (NameError, KeyError):
                pass
            else:
                cell.cell_contents = variables.copied(value) if inherited else value
            variables.inherit(name, cell, inherited)

    def before(self, name: str, local: FunctionType) -> None:
        """Before `local -x NAME = v`, for ``v`` to read the `NAME` around: when the
        local has no value and `$NAME` has one, the local gets it, a copy of a
        variable. ``local``, `lambda: NAME`, gives its cell."""
        assert local.__closure__ is not None
        cell = local.__closure__[0]
        if variables.value_of(cell) is not variables.DELETED:
            return
        with variables.without(name, cell):  # which, empty, would hide `$NAME`
            try:
                value = self.env[name]
            except KeyError:
                return
            if self._session.variables.inherited(name):
                value = variables.copied(value)
        cell.cell_contents = value

    def maybe(self, local: Callable[[], object]) -> object:
        """A local of a subshell's body in `${NAME:-d}`; None, which is unset, when
        it has no value. ``local``, `lambda: NAME`, gives it."""
        try:
            return local()
        except NameError:
            return None

    def exports(self, inside: bool = False) -> AbstractContextManager[object]:
        """Around the body of a function that exports a local: the layer of the call.
        ``inside``: the function of a `{ … }` in it, which has a layer of its own only
        where there is none for its exports (a stage's thread)."""
        if inside and variables.has_export_layer():
            return nullcontext()
        return variables.pushed(variables.Layer(call=True))

    def export(self, name: str, local: FunctionType) -> None:
        """What follows `$NAME = v` of a local: the callees and the children of the
        call see it; ``local``, `lambda: NAME`, gives its cell."""
        assert local.__closure__ is not None
        cell = local.__closure__[0]
        try:
            value = cell.cell_contents
        except ValueError:  # no value: nothing to type
            pass
        else:  # as a global that is written through the environment
            cell.cell_contents = self._session.backend.env_typed(name, value)
        variables.export(name, cell)

    def export_name(self, name: str, local: FunctionType | None = None) -> None:
        """`export NAME` where no local is ``name``, or, in a subshell, one of a
        function around it, which ``local`` gives (``Variables.export``)."""
        found = None if local is None else partial(self._as_here, name, local)
        self._session.variables.export(name, found)

    def _as_here(self, name: str, local: FunctionType) -> object:
        """The local around that ``local``, `lambda: NAME`, gives, as the running
        subshell has it: its copy of a body's local, else the local."""
        assert local.__closure__ is not None
        cell = variables.copy_of_local(name, local.__closure__[0])
        if cell is None or (value := variables.value_of(cell)) is variables.DELETED:
            return local()
        return value

    def _says(self, name: str) -> bool:
        """Whether the layers, or a `$name = …` of what a sourced file bound, say
        something about ``name``, before any local around."""
        if variables.find(name) is not None:
            return True
        files = variables.sourced()
        return files is not None and name in files.assigned

    def own(self, name: str, local: FunctionType) -> object:
        """A read of a local of a function around, which a subshell may have a copy
        of: in a subshell, what the layers say, else its copy of the local."""
        if not variables.in_subshell():
            return local()
        try:
            value = variables.lookup(name)
        except KeyError:
            if not self._says(name):
                return self._as_here(name, local)
            value = variables.sourced_item(name)
        if value is variables.DELETED:
            raise NameError(f"name {name!r} is not defined", name=name)
        return value

    def own_env(self, name: str, local: FunctionType) -> object:
        """``own`` for `$NAME`."""
        if not variables.in_subshell():
            return local()
        if self._says(name):
            return self.env[name]
        return self._as_here(name, local)

    def own_part(self, part: Part, name: str, local: FunctionType) -> Part:
        """``own`` for ``part``, a word's read of `$NAME` (``word``)."""
        here = variables.in_subshell()
        if here and self._says(name):
            return part
        value = self._as_here(name, local) if here else local()
        kind, _, *default = part
        return ("var" if kind == "env" else "var_default", name, value, *default)

    def seed(self, name: str, local: FunctionType) -> None:
        """Before `$NAME += …` in a subshell: the layers get a copy of the local, when
        they say nothing."""
        if not self._says(name):
            variables.write(name, variables.copied(self._as_here(name, local)))

    def drop(self, name: str) -> None:
        """`del $NAME` in a subshell of a local of a function around it: unset for the
        rest of the subshell."""
        variables.unset_in_subshell(name)

    # Whether a read of the global `name` is `read`'s. The function itself: a method
    # around it would cost a frame for each read under an export.
    hides = staticmethod(variables.hides)

    def read(self, name: str) -> object:
        """The global ``name`` as an export of a calling function, or a `swap`, has
        it, or as a sourced file of the subshell bound it."""
        try:
            value = variables.lookup(name)
        except KeyError:
            return variables.sourced_item(name)
        if value is variables.DELETED:
            raise NameError(f"name {name!r} is not defined", name=name)
        return value

    def one_word(self, name: str, words: Sequence[str]) -> str:
        """The value of `NAME=word`: the one word that the word expands to."""
        return _exactly_one(words, f"{name}=")

    def assign(self, name: str, value: str) -> None:
        """`PATH=word` as an operand, for a name that has no Python global."""
        self.env[name] = value

    def assigned(self, *values: object) -> Result:
        """`NAME=word` as an operand of `&&` and `||`, its ``values`` assigned by now:
        a success, which is `$?`."""
        return self.reset()

    def word(self, *parts: Part, glob: bool = True) -> list[str]:
        """Expand a word (language reference, Expansion): the parts that
        `compiler.lower_u` builds (see `runtime.expand`).

        Several words come back for a list value or a glob; ``glob=False`` (the value
        of `NAME=value`) leaves glob characters alone.
        """
        words = expand_word(parts, self._expansion_env, glob=glob)
        if temps := temps_of(parts):  # the words of `<(L)` keep its files
            return [Owning(word, temps) for word in words]
        return words

    def glob(self, *parts: Part, paths: bool = False) -> list[str] | list[pathlib.Path]:
        """The paths that match a g-string: `g"…"` and `gp"…"` (language reference,
        Glob strings). Every alternative is a pattern and none matching gives `[]`;
        ``paths`` gives `pathlib.Path` objects instead of strings.
        """
        found = expand_word(parts, self._expansion_env, pattern=True)
        return [pathlib.Path(f) for f in found] if paths else found

    def redir(self, fd: int, op: str, target: str | list[str] | int) -> list[Redirect]:
        """The redirections that one written redirection stands for (language
        reference, Redirections).

        ``op`` is `<`, `<<<`, `>`, `>>`, `&>`, `&>>` or `dup` (``target`` is then the
        fd that ``fd`` is merged into); any other target must be exactly one string.
        A `<<<` string stays in the redirection: `run` puts it in a temp file.
        """
        if isinstance(target, int):
            return [Redirect(fd, "dup", target)]
        words = [target] if isinstance(target, str) else target
        word = _exactly_one(words, "redirection target")
        match op:
            case "<":
                return [Redirect(0, "r", word)]
            case "<<<":
                return [Redirect(0, "here", word)]
            case ">":
                return [Redirect(fd, "w", word)]
            case ">>":
                return [Redirect(fd, "a", word)]
            case "&>":  # stderr goes wherever stdout does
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
        value must be exactly one string.
        """
        words = [
            w for item in argv for w in ([item] if isinstance(item, str) else item)
        ]
        if not words:
            raise ExpansionError("the command expands to no word")
        prefixes: dict[str, str] = {}
        for name, value in env:
            values = [value] if isinstance(value, str) else value
            prefixes[name] = self.one_word(name, values)
        flat = tuple(r for group in redirects for r in group)
        owners = [*words, *prefixes.values(), *(r.target for r in flat)]
        temps = tuple(t for w in owners if isinstance(w, Owning) for t in w.temps)
        if temps:  # the command owns the files; its words are plain strings
            words = [str(w) for w in words]
            prefixes = {name: str(value) for name, value in prefixes.items()}
            flat = tuple(
                replace(r, target=str(r.target)) if isinstance(r.target, Owning) else r
                for r in flat
            )
        return Command(tuple(words), flat, prefixes, temps=temps)

    def test(
        self,
        script: str,
        operands: Sequence[Sequence[Part]],
        *,
        ints: Sequence[int] = (),
        redirects: Sequence[list[Redirect]] = (),
    ) -> Command:
        """`[[ … ]]` as a command that runs it in bash (``runtime.conditional``).
        ``script`` is the expression with a placeholder for each operand; an operand
        is ``(context, part…)``, and each of ``ints`` (numbers from 1) must expand to
        an integer. ``redirects`` are the results of ``redir``."""
        return conditional.command(
            self._expansion_env, script, operands, ints, redirects
        )

    def run(
        self,
        cmds: Sequence[Command],
        *,
        joins: Sequence[Literal["|", "|&"]] = (),
        capture: Literal["", "out", "err", "both"] = "",
        stdin: object = NO_STDIN,
        bang: bool = False,
    ) -> Result:
        """Run a pipeline to completion and set ``$?`` (``semantics.run``)."""
        return semantics.run(self._session, cmds, joins, capture, stdin, bang)

    def start(
        self,
        cmds: Sequence[Command],
        *,
        joins: Sequence[Literal["|", "|&"]] = (),
        capture: Literal["", "out", "err", "both"] = "",
        announce: bool = False,
    ) -> Job:
        """`p &`, `!(p)`: the pipeline in the background (``semantics.start``)."""
        return semantics.start(self._session, cmds, joins, capture, announce)

    def feed(
        self,
        value: object,
        cmds: Sequence[Command],
        *,
        joins: Sequence[Literal["|", "|&"]] = (),
        capture: Literal["", "out", "err", "both"] = "",
        bang: bool = False,
    ) -> Result:
        """`v |$ p`: the pipeline with ``value`` as its stdin (``semantics.feed``)."""
        return semantics.feed(self._session, value, cmds, joins, capture, bang)

    def capture(
        self,
        *thunks: Callable[[], object],
        streams: Literal["out", "err", "both"] = "out",
        subshell: bool = True,
    ) -> str:
        """`$(L)`, `${ L }`: what the lists write, as text (``semantics.capture``)."""
        return semantics.capture(self._session, thunks, streams, subshell)

    def procsub(self, *thunks: Callable[[], object]) -> str:
        """`<(L)`: the path of a temp file that holds what the lists write
        (``semantics.procsub``)."""
        return semantics.procsub(self._session, thunks)

    def result(
        self,
        *thunks: Callable[[], object],
        capture: Literal["", "out", "err", "both"] = "",
    ) -> object:
        """`![L]`: the ``Result`` of the lists, never raising (``semantics.result``)."""
        return semantics.result(self._session, thunks, capture)

    def uncaptured(self, *thunks: Callable[[], object]) -> object:
        """`$[L]`: the lists on the session's own streams (``semantics.uncaptured``)."""
        return semantics.uncaptured(self._session, thunks)

    def stage(
        self,
        *thunks: Callable[[], object],
        shown: str,
        redirects: Sequence[list[Redirect]] = (),
    ) -> Command:
        """`( L ; M )` or `{ L ; M }` as an element of a pipeline: a command that
        the backend runs as a function alias stage (``semantics.stage``)."""
        command = self.cmd([shown], redirects=redirects)
        return replace(command, shown=shown, stage=semantics.stage(thunks))

    def subshell(
        self,
        *thunks: Callable[[], object],
        redirects: Sequence[list[Redirect]] = (),
        stdin: object = NO_STDIN,
        capture: Literal["", "out", "err", "both"] = "",
        bang: bool = False,
    ) -> object:
        """`( L ; M )` (``semantics.subshell``)."""
        return semantics.subshell(
            self._session, thunks, redirects, stdin, capture, bang
        )

    def block(
        self,
        *thunks: Callable[[], object],
        redirects: Sequence[list[Redirect]] = (),
        stdin: object = NO_STDIN,
        capture: Literal["", "out", "err", "both"] = "",
        bang: bool = False,
    ) -> object:
        """`{ L ; M }` (``semantics.block``)."""
        return semantics.block(self._session, thunks, redirects, stdin, capture, bang)

    def redirected(
        self, redirects: Sequence[list[Redirect]]
    ) -> AbstractContextManager[None]:
        """The redirections of a `{ … }` lowered inline, around its statements
        (``semantics.redirected``)."""
        return semantics.redirected(self._session, redirects)

    def check[T](self, value: T) -> T:
        """``value``, or a ``CommandError`` when it is a failed ``Result``."""
        return semantics.check(value)

    def text(self, result: Result) -> str:
        """The text of a pipeline that ran to give a value (``semantics.text``)."""
        return semantics.text(result)

    def path(self, text: str) -> pathlib.Path:
        """The path a p-string stands for (``semantics.path``)."""
        return semantics.path(self._session, text)

    def display(self, value: object, raises: bool = True) -> None:
        """What the REPL shows for an expression statement (``semantics.display``)."""
        semantics.display(value, raises)

    def reset(self) -> Result:
        """A top-level P statement ended normally, or a body that ends in Python:
        `$?` is a success, which is returned (language reference, The Python side)."""
        result = Result(0, (0,))
        self._session.last_result = result
        return result

    def last(self) -> Result:
        """The result of the last pipeline: ``$?``."""
        return self._session.last_result
