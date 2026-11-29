"""A whole file as Python text for the language server's jedi (decision 167).

The shadow is a preamble that types each placeholder, then the compiler's rewriting of
the module (``prewrite.rewrite`` with ``nested``): a hole that holds Python regions
(`@(…)`, a list's operands, `@ X`) is a call of its placeholder with those regions as
arguments, so that every P region of the file is at its place and jedi can name,
complete and find its names. A position map goes both ways. Nothing runs, and the text
is not parsed here (a hole where Python does not allow a call, `$(x) = 1`, leaves
jedi to recover).

A file that does not parse keeps the last shadow that did: ``FileShadow.splice`` copies
the text changed since into it (decision 168).
"""

import ast
import itertools
from collections.abc import Callable
from dataclasses import dataclass, field

from xoxo.compiler import abi
from xoxo.compiler.posmap import PosMap
from xoxo.compiler.prewrite import Rewritten, rewrite
from xoxo.syntax.nodes import (
    Capture,
    EnvRef,
    GlobString,
    Hole,
    JobForm,
    Module,
    regions_in,
)
from xoxo.syntax.source import Span

# The names the preamble binds, and the runtime types they name (text: the compiler
# imports no runtime).
_PATHLIB = "__xoxo_pathlib__"
_AT_SESSION = "__xoxo_at_session__"
_OPS = "__xoxo_ops__"
_TYPES = "__xoxo_types__"
_RESULT = f"{_TYPES}.Result"
_JOB = f"{_TYPES}.Job"

_HEAD = (
    f"import pathlib as {_PATHLIB}\n"
    f"import xoxo.runtime.at_session as {_AT_SESSION}\n"
    f"import xoxo.runtime.ops as {_OPS}\n"
    f"import xoxo.runtime.types as {_TYPES}\n"
    f"{abi.OPS}: {_OPS}.Ops\n"
    f"{abi.SESSION}: {_AT_SESSION}.AtSession\n"
)


def is_internal(name: str) -> bool:
    """Whether a name is the shadow's own (a placeholder, a name of the preamble), not
    one of the file."""
    return name.startswith(("__xh", "__xoxo"))


def changed(old: str, new: str) -> tuple[int, int, int]:
    """What differs between two texts: the length of their common prefix, and where
    the rest that differs ends in ``old`` and in ``new`` (the common suffix does not
    overlap the prefix)."""
    limit = min(len(old), len(new))
    prefix = 0
    while prefix < limit and old[prefix] == new[prefix]:
        prefix += 1
    suffix = 0
    while suffix < limit - prefix and old[-1 - suffix] == new[-1 - suffix]:
        suffix += 1
    return prefix, len(old) - suffix, len(new) - suffix


@dataclass(frozen=True, slots=True)
class FileShadow:
    """The Python text of a xoxo file and its positions. ``source`` is the xoxo text,
    ``text`` the preamble and the rewriting."""

    source: str
    text: str
    _preamble: int  # the length of the preamble
    _posmap: PosMap = field(repr=False)
    _memo: dict[str, ast.Module | None] = field(
        default_factory=dict, repr=False, compare=False
    )

    @property
    def tree(self) -> ast.Module | None:
        """``ast.parse(text)``, made on first use; None if Python does not parse it."""
        if "tree" not in self._memo:
            try:
                self._memo["tree"] = ast.parse(self.text)
            except (SyntaxError, ValueError):
                self._memo["tree"] = None
        return self._memo["tree"]

    @property
    def body(self) -> str:
        """``text`` after the preamble: the rewriting of the source."""
        return self.text[self._preamble :]

    def to_shadow(self, offset: int) -> int | None:
        """The offset in ``text`` of a source offset that lies in Python text copied as
        it is; None in what stands for a form."""
        inside = self._posmap.from_source(offset)
        return None if inside is None else self._preamble + inside

    def to_source(self, offset: int) -> int | None:
        """The source offset of an offset of ``text``; None in the preamble and in text
        that stands for a form."""
        if offset < self._preamble:
            return None
        return self._posmap.copied_to_source(offset - self._preamble)

    def span_to_source(self, start: int, end: int) -> Span | None:
        """The source span of a span of ``text``; a replaced piece counts as its whole
        source. None when ``start`` is in the preamble."""
        if start < self._preamble:
            return None
        first = self._posmap.to_source(start - self._preamble)
        last = self._posmap.to_source(max(end - self._preamble, 0), end=True)
        return Span(first, max(first, last))

    def splice(self, text: str) -> "FileShadow":
        """The shadow of ``text``, a change of ``source`` that need not parse: this
        shadow up to what differs, the new text copied as it is, this shadow after it
        (decision 168). What differs is widened to whole pieces: a form that is touched
        is copied."""
        start, old_end, new_end = changed(self.source, text)
        posmap = self._posmap
        around = posmap.replaced_around(start)
        if around is None:
            inside_start, src_start = posmap.boundary(start), start
        else:
            inside_start, _, src_start, _ = around
        around = posmap.replaced_around(old_end)
        if around is None:
            inside_end, src_end = posmap.boundary(old_end), old_end
        else:
            _, inside_end, _, src_end = around
        new_end += src_end - old_end
        body = text[src_start:new_end]
        spliced = posmap.spliced(
            inside_start, inside_end, src_start, len(text) - len(self.source), len(body)
        )
        cut, resume = self._preamble + inside_start, self._preamble + inside_end
        return FileShadow(
            text, self.text[:cut] + body + self.text[resume:], self._preamble, spliced
        )


def file_shadow(
    module: Module,
    src: str,
    is_sequence: Callable[[str], bool] = lambda name: False,
) -> FileShadow:
    """The shadow of a file that parsed as ``module``; ``is_sequence`` says which
    environment variables hold a list (`$PATH`)."""
    rewritten = rewrite(module.body, itertools.count(), nested=True)
    preamble = _HEAD + _declarations(rewritten, is_sequence)
    return FileShadow(src, preamble + rewritten.text, len(preamble), rewritten.posmap)


def _declarations(rewritten: Rewritten, is_sequence: Callable[[str], bool]) -> str:
    """A line per placeholder, in number order: its name and type, or a function
    that returns it when the placeholder is written as a call."""
    lines = []
    for name, hole in sorted(rewritten.holes.items(), key=_number):
        type_ = _type(hole, is_sequence)
        if regions_in(hole.node):
            lines.append(f"def {name}(*_: object) -> {type_}: ...\n")
        else:
            lines.append(f"{name}: {type_}\n")
    return "".join(lines)


def _number(item: tuple[str, Hole]) -> int:
    return int(item[0].removeprefix("__xh").removesuffix("__"))


def _type(hole: Hole, is_sequence: Callable[[str], bool]) -> str:
    """What a form evaluates to, as text of the preamble."""
    match hole.node:
        case Capture():
            return "str"
        case JobForm():
            return _JOB
        case EnvRef(name=name):
            return "list[str]" if is_sequence(name) else "str"
        case GlobString(paths=paths):
            return f"list[{_PATHLIB}.Path]" if paths else "list[str]"
        case _:  # UList, UPipeline, UPipeRHS, ResultForm, StatusRef
            return _RESULT
