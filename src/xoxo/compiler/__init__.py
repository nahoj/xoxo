"""xoxo AST to Python AST to code. Standard library and ``syntax`` only."""

import linecache
from dataclasses import dataclass
from types import CodeType

from xoxo.compiler import pywarnings
from xoxo.compiler.alias import AliasCode, alias_kind, build_alias
from xoxo.compiler.bash_forms import explain
from xoxo.compiler.guard import guard_reads
from xoxo.compiler.lower import lower_module
from xoxo.compiler.posmap import source_syntax_error
from xoxo.compiler.variables import rewrite_variables
from xoxo.syntax import Diagnostic, Module, SourceFile, Span, XoxoSyntaxError, parse

__all__ = [
    "AliasCode",
    "Checked",
    "alias_kind",
    "analyse",
    "check",
    "compile_alias",
    "compile_xoxo",
    "source_of",
]

# The source of every compiled input, by name: tracebacks name them, and so do the
# error reports that draw carets under the source.
_SOURCES: dict[str, SourceFile] = {}


def source_of(filename: str) -> SourceFile | None:
    """The xoxo source compiled under ``filename``, or None for any other file."""
    return _SOURCES.get(filename)


def compile_xoxo(src: SourceFile, *, interactive: bool) -> CodeType:
    """Compile xoxo source to a code object; raises ``XoxoSyntaxError``.

    The source is registered in ``linecache`` under its name, so tracebacks show xoxo
    lines.
    """
    code = _build(src, interactive=interactive)
    _register_source(src)
    _SOURCES[src.name] = src
    return code


def compile_alias(src: SourceFile) -> AliasCode:
    """Compile the text of a string alias (language reference, Aliases); raises
    ``XoxoSyntaxError`` at a span of ``src``, whose name is `<alias NAME>`. The source
    is registered like an input's, so that tracebacks show it."""
    alias = build_alias(src)
    _register_source(src)
    _SOURCES[src.name] = src
    return alias


@dataclass(frozen=True, slots=True)
class Checked:
    """What ``analyse`` found: the error of the compilation, if any, the parse when
    it succeeded (a file can parse and still not compile: `return` at the top) and, when
    asked, Python's warnings of the source."""

    error: XoxoSyntaxError | None
    module: Module | None
    warnings: tuple[Diagnostic, ...] = ()


def analyse(src: SourceFile, *, warnings: bool = False) -> Checked:
    """``check``, and the parse it made. The source is registered nowhere. With
    ``warnings``, Python's `SyntaxWarning`s of the check come back as diagnostics, each
    on its line; it needs ``pywarnings.install()``."""
    if not warnings:
        return _analyse(src)
    assert pywarnings.installed(), "analyse(warnings=True) needs pywarnings.install()"
    with pywarnings.collecting() as caught:
        checked = _analyse(src)
    found = tuple(
        _warning(src, message, line)
        for message, name, line in caught
        if name == src.name
    )
    return Checked(checked.error, checked.module, found)


def _analyse(src: SourceFile) -> Checked:
    try:
        module = _parse(src)
    except XoxoSyntaxError as error:
        return Checked(error, None)
    try:
        _compile(module, src, interactive=False)
    except XoxoSyntaxError as error:
        return Checked(error, module)
    return Checked(None, module)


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


def _build(src: SourceFile, *, interactive: bool) -> CodeType:
    """The code object of ``src``, with no side effect (both callers use it)."""
    return _compile(_parse(src), src, interactive=interactive)


def _parse(src: SourceFile) -> Module:
    try:
        return parse(src)
    except XoxoSyntaxError as error:
        raise explain(error) from None


def _compile(module: Module, src: SourceFile, *, interactive: bool) -> CodeType:
    try:
        tree = lower_module(module, src, interactive=interactive, reset=True)
    except XoxoSyntaxError as error:
        raise explain(error) from None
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
