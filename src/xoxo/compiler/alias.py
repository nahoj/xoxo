"""A string alias's text to its kind and code (ARCHITECTURE.md §10.8, SPEC §13.1).

The text is xoxo U, what `![…]` may hold. Its shape gives the kind; a command or a
pipeline compiles to a module that defines ``abi.ALIAS``. Standard library and
``syntax`` only; the facade (``xoxo.compiler``) registers the source.
"""

import ast
import re
from dataclasses import dataclass
from types import CodeType
from typing import Literal

from xoxo.compiler.bash_forms import explain
from xoxo.compiler.lower import lower_alias
from xoxo.compiler.posmap import source_syntax_error
from xoxo.syntax import Mode, SourceFile, Span, XoxoSyntaxError, parse
from xoxo.syntax.diagnostics import Diagnostic
from xoxo.syntax.nodes import Hole, Module, Text, UCommand, UList, UPipeline

__all__ = ["AliasCode", "alias_kind", "build_alias"]

Kind = Literal["command", "pipeline", "list"]

_COMMENT = re.compile(r"#[^\n]*")
_FUNCTION_HINT = (
    'Python code is a function alias: `def name(args): …` and `aliases["name"] = name`'
)


@dataclass(frozen=True, slots=True)
class AliasCode:
    """A compiled alias: its kind, whether the command's words can be added to it,
    and the module that defines ``abi.ALIAS``."""

    kind: Kind
    takes_args: bool
    code: CodeType


def alias_kind(src: SourceFile) -> Kind:
    """The kind of the alias text ``src``; raises ``XoxoSyntaxError`` for a text that
    cannot be an alias (SPEC §13.1)."""
    return _analyse(src)[0]


def build_alias(src: SourceFile) -> AliasCode:
    """Compile the alias text ``src`` (nothing is registered or executed).

    A list of commands is not implemented yet (T21.4)."""
    kind, node = _analyse(src)
    if kind == "list":
        raise XoxoSyntaxError(
            Diagnostic(node.span, "an alias of several commands: not implemented yet"),
            src,
        )
    assert isinstance(node, UPipeline)
    try:
        tree = lower_alias(node, src)
    except XoxoSyntaxError as error:
        raise explain(error) from None
    ast.fix_missing_locations(tree)
    try:
        code = compile(tree, src.name, "exec")
    except SyntaxError as error:
        raise source_syntax_error(error, src) from None
    return AliasCode(kind, True, code)


def _error(
    src: SourceFile, span: Span, message: str, hint: str | None = None
) -> XoxoSyntaxError:
    return XoxoSyntaxError(Diagnostic(span, message, hint), src)


def _analyse(src: SourceFile) -> tuple[Kind, UPipeline | UList]:
    """The kind, and the pipeline (command, pipeline) or the first list (list)."""
    try:
        module = parse(src)
    except XoxoSyntaxError as error:
        raise explain(error) from None
    lists = _lists(module, src)
    for ulist in lists:
        _check_list(ulist, src)
    if len(lists) == 1:
        pipeline = _single_pipeline(lists[0])
        if pipeline is not None:
            kind: Kind = "command" if len(pipeline.elements) == 1 else "pipeline"
            return kind, pipeline
    return "list", lists[0]


def _lists(module: Module, src: SourceFile) -> list[UList]:
    """The lists of the text; refuses what is not one."""
    whole = Span(0, len(src.text))
    if module.default is Mode.P:
        raise _error(src, Span(0, min(2, len(src.text))), "`@@` is not an alias text")
    lists: list[UList] = []
    for piece in module.body.pieces:
        if isinstance(piece, Hole) and isinstance(piece.node, UList):
            lists.append(piece.node)
        elif (
            isinstance(piece, Text)
            and not _COMMENT.sub("", piece.text).replace(";", "").strip()
        ):
            continue  # separators and comments
        else:
            raise _error(
                src, piece.span, "an alias is commands, not Python", _FUNCTION_HINT
            )
    if not lists:
        raise _error(src, whole, "an alias needs a command")
    return lists


def _check_list(ulist: UList, src: SourceFile) -> None:
    if ulist.background:
        raise _error(
            src,
            ulist.span,
            "an alias cannot end in `&`",
            "run it in the background where you use it: `NAME &`",
        )
    last = ulist.operands[-1]
    if ulist.tail is not None or not last.ends_in_u:
        raise _error(
            src,
            ulist.span,
            "an alias must end in a command, not in Python",
            _FUNCTION_HINT,
        )


def _single_pipeline(ulist: UList) -> UPipeline | None:
    """The pipeline of a list that is one plain pipeline of simple commands."""
    if ulist.ops or len(ulist.operands) != 1:
        return None
    match ulist.operands[0].pieces:
        case (Hole(node=UPipeline() as pipeline),):
            if pipeline.bang or not all(
                isinstance(e, UCommand) for e in pipeline.elements
            ):
                return None
            return pipeline
    return None
