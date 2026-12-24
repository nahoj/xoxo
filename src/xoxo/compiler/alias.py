"""A string alias's text to its kind and code (language reference, Aliases).

The text is xoxo U, what `![…]` may hold, or such a text cut after an operator that
needs a command (`|`, `|&`, `&&`, `||`, `;`): the alias's user's words are then that
command (an *open* alias). Its shape gives the kind; it compiles to a module that
defines ``abi.ALIAS``. Standard library and
``syntax`` only; the facade (``xoxo.compiler``) registers the source.
"""

import ast
import re
from dataclasses import dataclass
from types import CodeType
from typing import Literal

from xoxo.compiler import abi
from xoxo.compiler.bash_forms import explain
from xoxo.compiler.guard import guard_reads
from xoxo.compiler.lower import lower_alias, lower_alias_list
from xoxo.compiler.posmap import source_syntax_error
from xoxo.syntax import Mode, SourceFile, Span, XoxoSyntaxError, parse
from xoxo.syntax.diagnostics import Diagnostic
from xoxo.syntax.nodes import (
    Assigns,
    Compound,
    Exports,
    Hole,
    Module,
    PySubst,
    Text,
    UCommand,
    UList,
    UPipeline,
    UPipeRHS,
    UTest,
)

__all__ = ["AliasCode", "alias_kind", "build_alias"]

Kind = Literal["command", "pipeline", "list"]

_COMMENT = re.compile(r"#[^\n]*")
# A text that ends in an operator needing a command; the user's words take the place of
# the placeholder (`$ ` after `;`, where `@(…)` would start a Python statement).
_OPEN_END = re.compile(r"(?:\|&?|&&|;)[ \t]*\Z")
_PLACEHOLDER = f"@({abi.ALIAS_ARGS})"
_FUNCTION_HINT = (
    'Python code is a function alias: `def name(args): …` and `aliases["name"] = name`'
)


@dataclass(frozen=True, slots=True)
class AliasCode:
    """A compiled alias: its kind, whether the command's words can be added to it,
    whether they are its last command (``open``), and the module that defines
    ``abi.ALIAS``."""

    kind: Kind
    takes_args: bool
    code: CodeType
    open: bool = False


def alias_kind(src: SourceFile) -> Kind:
    """The kind of the alias text ``src``; raises ``XoxoSyntaxError`` for a text that
    cannot be an alias (language reference, Aliases)."""
    return _analyse(src)[0]


def build_alias(src: SourceFile) -> AliasCode:
    """Compile the alias text ``src`` (nothing is registered or executed)."""
    kind, lists, opened = _analyse(src)
    if opened:  # the lowering reads the placeholder's text
        src = SourceFile(src.name, _with_placeholder(src.text))
    takes_args = True
    try:
        if kind == "list":
            last = _last_element(lists[-1])
            takes_args = opened or isinstance(last, UCommand)
            target = last if isinstance(last, UCommand) and not opened else None
            tree = lower_alias_list(lists, target, src)
        else:
            pipeline = _single_pipeline(lists[0])
            assert pipeline is not None
            tree = lower_alias(pipeline, src, append=not opened)
    except XoxoSyntaxError as error:
        raise explain(error) from None
    ast.fix_missing_locations(tree)
    guard_reads(tree)
    try:
        code = compile(tree, src.name, "exec")
    except SyntaxError as error:
        raise source_syntax_error(error, src) from None
    return AliasCode(kind, takes_args, code, opened)


def _last_element(
    ulist: UList,
) -> UCommand | Compound | UTest | Assigns | Exports | None:
    """The last command, subshell or group of the list's last operand: where the
    words of the alias's user go. None for an operand that does not end in one."""
    for piece in reversed(ulist.operands[-1].pieces):
        if isinstance(piece, Text) and not piece.text.strip():
            continue
        if not isinstance(piece, Hole):
            return None
        node = piece.node.pipeline if isinstance(piece.node, UPipeRHS) else piece.node
        return node.elements[-1] if isinstance(node, UPipeline) else None
    return None


def _error(
    src: SourceFile, span: Span, message: str, hint: str | None = None
) -> XoxoSyntaxError:
    return XoxoSyntaxError(Diagnostic(span, message, hint), src)


def _analyse(src: SourceFile) -> tuple[Kind, tuple[UList, ...], bool]:
    """The kind and the lists of the text, and whether it is open (its lists then end
    in the placeholder command)."""
    module = _open_module(src)
    opened = module is not None
    if module is None:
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
            return kind, tuple(lists), opened
    return "list", tuple(lists), opened


def _with_placeholder(text: str) -> str:
    return text + (" $ " if text.rstrip().endswith(";") else " ") + _PLACEHOLDER


def _open_module(src: SourceFile) -> Module | None:
    """The module of the text and the placeholder, when the text ends in an operator
    that the placeholder completes as a command of its own; else None."""
    if _OPEN_END.search(src.text) is None:
        return None
    try:
        module = parse(SourceFile(src.name, _with_placeholder(src.text)))
    except XoxoSyntaxError:
        return None
    last = module.body.pieces[-1] if module.body.pieces else None
    if not (isinstance(last, Hole) and isinstance(last.node, UList)):
        return None
    command = _last_element(last.node)
    if not isinstance(command, UCommand) or command.assigns or command.redirects:
        return None
    match command.words:
        case (word,) if word.span.start >= len(src.text):
            match word.parts:
                case (PySubst(),):
                    return module
    return None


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
