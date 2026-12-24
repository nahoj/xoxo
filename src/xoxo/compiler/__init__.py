"""xoxo AST to Python AST to code. Standard library and ``syntax`` only."""

import ast
import linecache
from collections.abc import Collection, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from types import CodeType

from xoxo.compiler import pywarnings
from xoxo.compiler.alias import AliasCode, alias_kind, build_alias
from xoxo.compiler.bash_forms import explain
from xoxo.compiler.guard import guard_reads
from xoxo.compiler.lower import lower_module
from xoxo.compiler.posmap import source_syntax_error
from xoxo.compiler.unresolved import unresolved_names
from xoxo.compiler.variables import rewrite_variables
from xoxo.syntax import (
    Diagnostic,
    Module,
    SourceFile,
    Span,
    XoxoSyntaxError,
    parse,
    scan,
)
from xoxo.syntax.tokens import BODY_OPENERS, Tok, Token

__all__ = [
    "AliasCode",
    "Checked",
    "alias_kind",
    "analyse",
    "check",
    "compile_alias",
    "compile_xoxo",
    "is_compiled",
    "source_of",
]

# The source of every compiled input, by name: tracebacks name them, and so do the
# error reports that draw carets under the source.
_SOURCES: dict[str, SourceFile] = {}
# The code object of each input that was compiled, by the same name (not the aliases').
_CODES: dict[str, CodeType] = {}


def source_of(filename: str) -> SourceFile | None:
    """The xoxo source compiled under ``filename``, or None for any other file."""
    return _SOURCES.get(filename)


def is_compiled(code: CodeType) -> bool:
    """Whether ``code`` is the code of an input that ``compile_xoxo`` compiled, or of
    one of its functions and classes. Not for the other code that bears its name."""
    top = _CODES.get(code.co_filename)
    return top is not None and any(each is code for each in _nested(top))


def _nested(code: CodeType) -> Iterator[CodeType]:
    yield code
    for const in code.co_consts:
        if isinstance(const, CodeType):
            yield from _nested(const)


def compile_xoxo(src: SourceFile, *, interactive: bool) -> CodeType:
    """Compile xoxo source to a code object; raises ``XoxoSyntaxError``.

    The source is registered in ``linecache`` under its name, so tracebacks show xoxo
    lines.
    """
    with _nesting_reported(src):
        code = _build(src, interactive=interactive)
    _register_source(src)
    _SOURCES[src.name] = src
    _CODES[src.name] = code
    return code


def compile_alias(src: SourceFile) -> AliasCode:
    """Compile the text of a string alias (language reference, Aliases); raises
    ``XoxoSyntaxError`` at a span of ``src``, whose name is `<alias NAME>`. The source
    is registered like an input's, so that tracebacks show it."""
    with _nesting_reported(src):
        alias = build_alias(src)
    _register_source(src)
    _SOURCES[src.name] = src
    return alias


@dataclass(frozen=True, slots=True)
class Checked:
    """What ``analyse`` found: the error of the compilation, if any, the parse when
    it succeeded (a file can parse and still not compile: `return` at the top) and, when
    asked for warnings, those and the names read from the environment."""

    error: XoxoSyntaxError | None
    module: Module | None
    warnings: tuple[Diagnostic, ...] = ()
    environment: tuple[Span, ...] | None = None
    """The reads of names that the file does not bind (``unresolved``); None when not
    asked for, or when the file could not be lowered."""


def analyse(
    src: SourceFile, *, warnings: bool = False, provided: Collection[str] = ()
) -> Checked:
    """``check``, and the parse it made. The source is registered nowhere.

    With ``warnings``: the names that are read from the environment or defined nowhere
    (``provided``: those that the session defines), and as diagnostics Python's
    `SyntaxWarning`s of the check, each on its line, and one for each such name with a
    lowercase letter. It needs ``pywarnings.install()``."""
    if not warnings:
        return _analyse(src, None)
    assert pywarnings.installed(), "analyse(warnings=True) needs pywarnings.install()"
    with pywarnings.collecting() as caught:
        checked = _analyse(src, provided)
    found = tuple(
        _warning(src, message, line)
        for message, name, line in caught
        if name == src.name
    )
    undefined = tuple(
        Diagnostic(
            span,
            f"`{name}` is not defined here: it would be read from the environment",
        )
        for span in checked.environment or ()
        # an uppercase name is meant to come from the environment
        if any(map(str.islower, name := src.text[span.start : span.end]))
    )
    return Checked(
        checked.error, checked.module, found + undefined, checked.environment
    )


def _analyse(src: SourceFile, provided: Collection[str] | None) -> Checked:
    """``provided``: None when the names read from the environment are not asked for."""
    try:
        with _nesting_reported(src):
            return _parsed_and_compiled(src, provided)
    except XoxoSyntaxError as error:
        # too deeply nested or too long: no parse, which its readers would recurse over
        return Checked(error, None)


def _parsed_and_compiled(src: SourceFile, provided: Collection[str] | None) -> Checked:
    try:
        module = _parse(src)
    except XoxoSyntaxError as error:
        return Checked(error, None)
    environment = None
    try:
        tree = _lower(module, src, interactive=False)
        if provided is not None:  # before the tree is rewritten
            found = unresolved_names(tree, src, provided)
            environment = tuple(span for _, span in found)
        _finish(tree, src)
    except XoxoSyntaxError as error:
        return Checked(error, module, environment=environment)
    return Checked(None, module, environment=environment)


def _warning(src: SourceFile, message: str, line: int) -> Diagnostic:
    """A warning at ``line`` of ``src``: from its first non-blank character to the
    line's end (the whole line when it is out of range)."""
    if not 1 <= line <= src.line_count:
        return Diagnostic(Span(0, 0), message)
    text = src.line_text(line)
    start = src.offset(line, len(text) - len(text.lstrip()))
    return Diagnostic(Span(start, src.offset(line, len(text))), message)


def check(src: SourceFile) -> XoxoSyntaxError | None:
    """The error ``compile_xoxo(src, interactive=False)`` raises, or None; the source is
    registered nowhere (for editors). Never executes anything."""
    return analyse(src).error


_OPENERS = BODY_OPENERS | {Tok.PSUBST_OPEN, Tok.JOB_OPEN, Tok.PY_OPEN}
_CLOSERS = frozenset({Tok.CLOSE, Tok.PY_CLOSE})
# Fewer nested brackets than this are not why the parse was too deep (`f(1 + 1 + …)`).
_DEEP = 20
# A line with fewer characters is not why it was (`1+1+…` takes hundreds of terms).
_LONG = 200


@contextmanager
def _nesting_reported(src: SourceFile) -> Iterator[None]:
    """A ``RecursionError`` of the body, which only parses, lowers and compiles ``src``,
    as an error of the source: Python's for its own limit, at the deepest opener, or
    else that of a long expression (`1+1+…`), at the longest line."""
    try:
        yield
    except RecursionError:
        # Python's recursion limit is not raised for the compilation, though Python
        # itself compiles longer expressions: the readers of the tree of ``analyse``
        # (highlighting, completion) recurse over it too.
        span = _deepest_opener(src)
        if span is not None:
            diagnostic = Diagnostic(span, "too many nested parentheses")
        elif (start := _long_line_start(src)) is not None:
            diagnostic = Diagnostic(
                start,
                "expression too long to compile",
                "split it into several statements",
            )
        else:  # the caller's stack is what is deep (a file that sources itself)
            raise
        raise XoxoSyntaxError(diagnostic, src) from None


def _long_line_start(src: SourceFile) -> Span | None:
    """The first token of the logical line that has the most tokens; None when that
    line is short."""
    lines: list[list[Token]] = [[]]
    for token in scan(src).tokens:
        if token.kind is Tok.NEWLINE:
            lines.append([])
        elif token.end > token.start and token.kind is not Tok.INDENT:
            lines[-1].append(token)
    longest = max(lines, key=len)
    if not longest or longest[-1].end - longest[0].start < _LONG:
        return None
    return Span(longest[0].start, longest[0].end)


def _deepest_opener(src: SourceFile) -> Span | None:
    """None when nothing is deeply nested. Found in the tokens: ``scan`` does not
    recurse."""
    depth = deepest = 0
    span = None
    for token in scan(src).tokens:
        if token.kind in _OPENERS:
            depth += 1
            if depth > deepest:
                deepest, span = depth, Span(token.start, token.end)
        elif token.kind in _CLOSERS:
            depth -= 1
    return span if deepest >= _DEEP else None


def _build(src: SourceFile, *, interactive: bool) -> CodeType:
    """The code object of ``src``, with no side effect (both callers use it)."""
    return _compile(_parse(src), src, interactive=interactive)


def _parse(src: SourceFile) -> Module:
    try:
        return parse(src)
    except XoxoSyntaxError as error:
        raise explain(error) from None


def _compile(module: Module, src: SourceFile, *, interactive: bool) -> CodeType:
    return _finish(_lower(module, src, interactive=interactive), src)


def _lower(module: Module, src: SourceFile, *, interactive: bool) -> ast.Module:
    try:
        return lower_module(module, src, interactive=interactive, reset=True)
    except XoxoSyntaxError as error:
        raise explain(error) from None


def _finish(tree: ast.Module, src: SourceFile) -> CodeType:
    """The code object of the lowered ``tree``, which it rewrites in place."""
    rewrite_variables(tree, src)
    guard_reads(tree)
    try:
        return compile(tree, src.name, "exec")
    except SyntaxError as error:  # `return` outside a function, `nonlocal` at top
        raise source_syntax_error(error, src) from None


def _register_source(src: SourceFile) -> None:
    lines = [line + "\n" for line in src.text.split("\n")]
    if src.text.endswith("\n") or not src.text:
        lines.pop()
    # An `mtime` of None keeps the entry through `linecache.checkcache`.
    linecache.cache[src.name] = (len(src.text), None, lines, src.name)
