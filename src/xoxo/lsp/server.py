"""The pygls glue of the language server.

Nothing here writes to stdout, which carries the protocol; logging goes to stderr.
"""

import asyncio
import keyword
import linecache
import logging
import sys
import threading
from collections.abc import Callable
from pathlib import Path

from lsprotocol import types
from pygls.exceptions import JsonRpcInvalidParams, JsonRpcInvalidRequest
from pygls.lsp.server import LanguageServer

from xoxo import __version__
from xoxo.compiler import pywarnings
from xoxo.config import Config, config
from xoxo.lsp.diagnostics import (
    CheckScheduler,
    kept,
    kept_warnings,
    merged,
    pull_report,
    scanner_diagnostics,
)
from xoxo.lsp.documents import Document, document_name
from xoxo.lsp.items import to_items
from xoxo.lsp.positions import Encoding, to_offset, to_position, units
from xoxo.lsp.python import (
    Here,
    There,
    definition,
    hover,
    references,
    rename_spans,
    signature,
)
from xoxo.lsp.sources import root_for
from xoxo.lsp.symbols import Symbol, symbols
from xoxo.lsp.tokens import TOKEN_MODIFIERS, TOKEN_TYPES, encode, marked
from xoxo.syntax import Diagnostic
from xoxo.syntax.highlight import spans
from xoxo.syntax.source import SourceFile, Span


class XoxoLanguageServer(LanguageServer):
    """``LanguageServer`` that keeps a ``Document`` per open URI."""

    def __init__(self) -> None:
        super().__init__(
            "xoxo-lsp",
            __version__,
            text_document_sync_kind=types.TextDocumentSyncKind.Incremental,
        )
        self.documents: dict[str, Document] = {}
        self.main_loop: asyncio.AbstractEventLoop | None = None
        self.completion_lock = threading.Lock()
        self.checks = CheckScheduler(
            self.documents, self.publish, executor=None, recolor=self.refresh_tokens
        )
        self.initial_options: dict[str, bool] = {}
        self.pulls = False  # the client pulls diagnostics: nothing is pushed
        self.refreshes_tokens = False  # the client takes a semantic tokens refresh

    @property
    def encoding(self) -> Encoding:
        """The position encoding negotiated at ``initialize`` (UTF-16 before it)."""
        chosen = self.server_capabilities.position_encoding
        return _ENCODINGS.get(str(getattr(chosen, "value", chosen)), Encoding.UTF16)

    def refresh(self, uri: str, version: int | None = None) -> Document:
        """Store pygls's current text of ``uri`` (its edits are already applied)."""
        text = self.workspace.get_text_document(uri)
        document = self.documents.get(uri)
        if document is None:
            document = self.documents[uri] = Document(uri, document_name(uri), "", 0)
        document.text = text.source
        document.version = version if version is not None else (text.version or 0)
        return document

    def refresh_tokens(self) -> None:
        """Ask the client for its semantic tokens again (called on the loop)."""
        if self.refreshes_tokens:
            self.workspace_semantic_tokens_refresh(None)

    def lsp_diagnostics(
        self,
        document: Document,
        found: list[Diagnostic],
        warnings: tuple[Diagnostic, ...] = (),
    ) -> list[types.Diagnostic]:
        """``found`` (errors) and ``warnings`` as LSP diagnostics of ``document`` in the
        negotiated encoding."""
        out = []
        for severity, group in (
            (types.DiagnosticSeverity.Error, found),
            (types.DiagnosticSeverity.Warning, warnings),
        ):
            for diagnostic in group:
                start = to_position(document.src, diagnostic.span.start, self.encoding)
                end = to_position(document.src, diagnostic.span.end, self.encoding)
                message = diagnostic.message
                if diagnostic.hint:
                    message += f"\nhint: {diagnostic.hint}"
                out.append(
                    types.Diagnostic(
                        range=types.Range(types.Position(*start), types.Position(*end)),
                        message=message,
                        severity=severity,
                        source="xoxo",
                    )
                )
        return out

    def publish(
        self,
        uri: str,
        version: int,
        found: list[Diagnostic],
        warnings: tuple[Diagnostic, ...] = (),
    ) -> None:
        """Send ``found`` and ``warnings`` for ``version`` of ``uri`` (called on the
        loop)."""
        document = self.documents.get(uri)
        if document is None:
            return
        self.text_document_publish_diagnostics(
            types.PublishDiagnosticsParams(
                uri=uri,
                version=version,
                diagnostics=self.lsp_diagnostics(document, found, warnings),
            )
        )


_ENCODINGS = {enc.value: enc for enc in Encoding}

server = XoxoLanguageServer()

LEGEND = types.SemanticTokensLegend(
    token_types=list(TOKEN_TYPES), token_modifiers=list(TOKEN_MODIFIERS)
)


def semantic_data(document: Document, enc: Encoding) -> list[int]:
    """The ``data`` of the document's semantic tokens (its scan is cached)."""
    found = spans(document.text, document.scan())
    return encode(document.src, marked(found, document.environment_spans()), enc)


def semantic_range_data(
    document: Document, start: int, end: int, enc: Encoding
) -> list[int]:
    """The ``data`` of the tokens that touch ``text[start:end]``, encoded from the
    document's start, as LSP says."""
    found = spans(document.text, document.scan(), start, end)
    return encode(document.src, marked(found, document.environment_spans()), enc)


@server.feature(types.TEXT_DOCUMENT_DID_OPEN)
def did_open(params: types.DidOpenTextDocumentParams) -> None:
    item = params.text_document
    document = server.refresh(item.uri, item.version)
    if server.pulls:
        return
    server.publish(item.uri, document.version, scanner_diagnostics(document.scan()))
    server.checks.start(item.uri, 0)


@server.feature(types.TEXT_DOCUMENT_DID_CHANGE)
def did_change(params: types.DidChangeTextDocumentParams) -> None:
    uri = params.text_document.uri
    old = server.documents[uri].text if uri in server.documents else ""
    document = server.refresh(uri, params.text_document.version)
    if server.pulls:
        return
    document.compiled = kept(document.compiled, old, document.text)
    document.warnings = kept_warnings(document.warnings, old, document.text)
    server.publish(
        uri,
        document.version,
        merged(scanner_diagnostics(document.scan()), document.compiled),
        document.warnings,
    )
    server.checks.start(uri)


@server.feature(types.TEXT_DOCUMENT_DID_SAVE)
def did_save(params: types.DidSaveTextDocumentParams) -> None:
    if not server.pulls and params.text_document.uri in server.documents:
        server.checks.start(params.text_document.uri, 0)


@server.feature(types.TEXT_DOCUMENT_DID_CLOSE)
def did_close(params: types.DidCloseTextDocumentParams) -> None:
    uri = params.text_document.uri
    server.checks.cancel(uri)
    if server.documents.pop(uri, None) is not None and not server.pulls:
        server.text_document_publish_diagnostics(
            types.PublishDiagnosticsParams(uri=uri, diagnostics=[])
        )


@server.feature(
    types.TEXT_DOCUMENT_DIAGNOSTIC,
    types.DiagnosticOptions(
        identifier="xoxo", inter_file_dependencies=False, workspace_diagnostics=False
    ),
)
@server.thread()
def diagnostic_pull(
    params: types.DocumentDiagnosticParams,
) -> types.DocumentDiagnosticReport:
    document = server.documents.get(params.text_document.uri)
    if document is None:
        return types.RelatedFullDocumentDiagnosticReport(items=[])
    served = document.environment_spans()
    report = pull_report(document, params.previous_result_id)
    loop = server.main_loop  # this is a worker thread
    if loop is not None and document.environment_spans() != served:
        loop.call_soon_threadsafe(server.refresh_tokens)
    if report.found is None:
        return types.RelatedUnchangedDocumentDiagnosticReport(
            result_id=report.result_id
        )
    return types.RelatedFullDocumentDiagnosticReport(
        items=server.lsp_diagnostics(document, report.found, report.warnings),
        result_id=report.result_id,
    )


@server.feature(types.TEXT_DOCUMENT_SEMANTIC_TOKENS_FULL, LEGEND)
def semantic_tokens_full(params: types.SemanticTokensParams) -> types.SemanticTokens:
    document = server.documents.get(params.text_document.uri)
    if document is None:
        return types.SemanticTokens(data=[])
    return types.SemanticTokens(data=semantic_data(document, server.encoding))


@server.feature(types.TEXT_DOCUMENT_SEMANTIC_TOKENS_RANGE, LEGEND)
def semantic_tokens_range(
    params: types.SemanticTokensRangeParams,
) -> types.SemanticTokens:
    document = server.documents.get(params.text_document.uri)
    if document is None:
        return types.SemanticTokens(data=[])
    enc = server.encoding
    first, last = params.range.start, params.range.end
    start = to_offset(document.src, first.line, first.character, enc)
    end = to_offset(document.src, last.line, last.character, enc)
    return types.SemanticTokens(data=semantic_range_data(document, start, end, enc))


@server.feature(types.INITIALIZE)
def initialize(params: types.InitializeParams) -> None:
    server.main_loop = asyncio.get_running_loop()
    capability = params.capabilities.text_document
    server.pulls = capability is not None and capability.diagnostic is not None
    workspace = params.capabilities.workspace
    tokens = workspace.semantic_tokens if workspace is not None else None
    server.refreshes_tokens = bool(tokens and tokens.refresh_support)
    server.initial_options = options_from(params.initialization_options)
    apply_options(server.initial_options)


@server.feature(types.WORKSPACE_DID_CHANGE_CONFIGURATION)
def did_change_configuration(params: types.DidChangeConfigurationParams) -> None:
    """The options under the ``xoxo`` key of the settings, which are the client's whole
    configuration: an option they leave out goes back to its value at ``initialize``.
    The next completion reads them."""
    settings = params.settings
    section = settings.get("xoxo") if isinstance(settings, dict) else None
    apply_options(server.initial_options | options_from(section))


OPTIONS = {name: getattr(Config(), name) for name in ("carapace", "jedi")}


def options_from(raw: object) -> dict[str, bool]:
    """The booleans of ``raw`` among ``OPTIONS``; other keys and values are ignored."""
    if not isinstance(raw, dict):
        return {}
    return {name: raw[name] for name in OPTIONS if isinstance(raw.get(name), bool)}


def apply_options(options: dict[str, bool]) -> None:
    """Set each option of ``config``: from ``options``, else its default."""
    for name, default in OPTIONS.items():
        setattr(config, name, options.get(name, default))


@server.feature(types.INITIALIZED)
def initialized(params: types.InitializedParams) -> None:
    threading.Thread(target=warm_up, name="xoxo-lsp-warm", daemon=True).start()


def warm_up() -> None:
    """Build the slow indexes once, off the loop."""
    from xoxo.completion.engine import Engine
    from xoxo.lsp.sources import EditorSources

    Engine(EditorSources(None)).warm_up()


def complete_document(
    document: Document,
    line: int,
    character: int,
    enc: Encoding,
    root: str | None,
    log: Callable[[str], None] = lambda message: None,
) -> types.CompletionList:
    """The completion list at an LSP position of ``document``'s text as it is now. One
    request at a time (ptk's rule); a document that moved while this one waited
    for its turn gets an empty, incomplete list: the client asks again."""
    version, text = document.version, document.text
    with server.completion_lock:
        if document.version != version:
            return types.CompletionList(is_incomplete=True, items=[])
        src = SourceFile(document.name, text)
        cursor = to_offset(src, line, character, enc)
        result = document.engine(root).complete(text, cursor)
    for marker in result.markers:
        log(marker)
    return types.CompletionList(
        is_incomplete=False, items=to_items(result.items, src, cursor, enc)
    )


def log_from_thread(message: str) -> None:
    """``window/logMessage`` from a worker thread: sent by the loop."""
    loop = server.main_loop
    if loop is not None:
        loop.call_soon_threadsafe(
            server.window_log_message,
            types.LogMessageParams(type=types.MessageType.Log, message=message),
        )


@server.feature(
    types.TEXT_DOCUMENT_COMPLETION,
    types.CompletionOptions(trigger_characters=[".", "/", "$", "-"]),
)
@server.thread()
def completion(params: types.CompletionParams) -> types.CompletionList:
    document = server.documents.get(params.text_document.uri)
    if document is None:
        return types.CompletionList(is_incomplete=False, items=[])
    root = root_for(document.uri, server.workspace.folders)
    position = params.position
    return complete_document(
        document,
        position.line,
        position.character,
        server.encoding,
        root,
        log_from_thread,
    )


@server.feature(types.TEXT_DOCUMENT_HOVER)
@server.thread()
def hover_at(params: types.HoverParams) -> types.Hover | None:
    document = server.documents.get(params.text_document.uri)
    if document is None:
        return None
    shadow = document.current_shadow()
    if shadow is None:
        return None
    position = params.position
    offset = to_offset(document.src, position.line, position.character, server.encoding)
    markdown = hover(shadow, offset, document.path)
    if markdown is None:
        return None
    return types.Hover(
        contents=types.MarkupContent(types.MarkupKind.Markdown, markdown)
    )


def location_here(document: Document, span: Span) -> types.Location:
    """A span of ``document``'s text as an LSP location in the negotiated encoding."""
    start = to_position(document.src, span.start, server.encoding)
    end = to_position(document.src, span.end, server.encoding)
    return types.Location(
        document.uri, types.Range(types.Position(*start), types.Position(*end))
    )


def location_there(place: There) -> types.Location:
    """A name of another file as an LSP location. The columns are code points: they
    are converted with the line as read from the file (as they are when it is
    unreadable)."""
    line = place.line - 1
    text = linecache.getline(place.path, place.line).rstrip("\n")
    start, end = place.column, place.column + place.length
    if text:
        enc = server.encoding
        start = units(text[: place.column], enc)
        end = start + units(text[place.column : place.column + place.length], enc)
    return types.Location(
        Path(place.path).as_uri(),
        types.Range(types.Position(line, start), types.Position(line, end)),
    )


@server.feature(types.TEXT_DOCUMENT_DEFINITION)
@server.thread()
def definition_at(params: types.DefinitionParams) -> list[types.Location] | None:
    document = server.documents.get(params.text_document.uri)
    if document is None:
        return None
    shadow = document.current_shadow()
    if shadow is None:
        return None
    position = params.position
    offset = to_offset(document.src, position.line, position.character, server.encoding)
    return [
        location_here(document, place.span)
        if isinstance(place, Here)
        else location_there(place)
        for place in definition(shadow, offset, document.path)
    ]


@server.feature(types.TEXT_DOCUMENT_REFERENCES)
@server.thread()
def references_at(params: types.ReferenceParams) -> list[types.Location] | None:
    document = server.documents.get(params.text_document.uri)
    if document is None:
        return None
    shadow = document.current_shadow()
    if shadow is None:
        return None
    position = params.position
    offset = to_offset(document.src, position.line, position.character, server.encoding)
    spans = references(
        shadow, offset, document.path, params.context.include_declaration
    )
    return [location_here(document, span) for span in spans]


def lsp_range(document: Document, span: Span) -> types.Range:
    """A span of ``document``'s text as an LSP range in the negotiated encoding."""
    start = to_position(document.src, span.start, server.encoding)
    end = to_position(document.src, span.end, server.encoding)
    return types.Range(types.Position(*start), types.Position(*end))


def rename_target(
    uri: str, position: types.Position
) -> tuple[Document, list[Span] | str, int] | None:
    """The document, the spans to rewrite (or the refusal) and the offset for a rename
    request; None when the document or its shadow is unknown."""
    document = server.documents.get(uri)
    shadow = document.current_shadow() if document is not None else None
    if document is None or shadow is None:
        return None
    offset = to_offset(document.src, position.line, position.character, server.encoding)
    return document, rename_spans(shadow, offset, document.path), offset


@server.feature(types.TEXT_DOCUMENT_PREPARE_RENAME)
@server.thread()
def prepare_rename_at(params: types.PrepareRenameParams) -> types.Range | None:
    found = rename_target(params.text_document.uri, params.position)
    if found is None:
        return None
    document, spans, offset = found
    if isinstance(spans, str):
        return None
    for span in spans:
        if span.start <= offset <= span.end:
            return lsp_range(document, span)
    return None


@server.feature(types.TEXT_DOCUMENT_RENAME, types.RenameOptions(prepare_provider=True))
@server.thread()
def rename_at(params: types.RenameParams) -> types.WorkspaceEdit | None:
    new = params.new_name
    if not new.isidentifier() or keyword.iskeyword(new):
        raise JsonRpcInvalidParams(f"`{new}` is not a valid name")
    found = rename_target(params.text_document.uri, params.position)
    if found is None:
        return None
    document, spans, _ = found
    if isinstance(spans, str):
        raise JsonRpcInvalidRequest(spans)
    edits = [types.TextEdit(lsp_range(document, span), new) for span in spans]
    return types.WorkspaceEdit(changes={document.uri: edits})


@server.feature(
    types.TEXT_DOCUMENT_SIGNATURE_HELP,
    types.SignatureHelpOptions(
        trigger_characters=["(", ","], retrigger_characters=[")"]
    ),
)
@server.thread()
def signature_help_at(params: types.SignatureHelpParams) -> types.SignatureHelp | None:
    document = server.documents.get(params.text_document.uri)
    if document is None:
        return None
    shadow = document.current_shadow()  # a call being typed does not parse (168)
    if shadow is None:
        return None
    position = params.position
    offset = to_offset(document.src, position.line, position.character, server.encoding)
    found = signature(shadow, offset, document.path)
    if not found:
        return None
    return types.SignatureHelp(
        signatures=[
            types.SignatureInformation(
                label=item.label,
                documentation=item.documentation or None,
                parameters=[
                    types.ParameterInformation(label=p) for p in item.parameters
                ],
                active_parameter=item.active,
            )
            for item in found
        ],
        active_signature=0,
        active_parameter=found[0].active,
    )


_SYMBOL_KINDS = {
    "function": types.SymbolKind.Function,
    "method": types.SymbolKind.Method,
    "class": types.SymbolKind.Class,
    "variable": types.SymbolKind.Variable,
}


def document_symbol(document: Document, symbol: Symbol) -> types.DocumentSymbol:
    """``symbol`` and its children as an LSP symbol in the negotiated encoding."""

    def range_of(span: Span) -> types.Range:
        start = to_position(document.src, span.start, server.encoding)
        end = to_position(document.src, span.end, server.encoding)
        return types.Range(types.Position(*start), types.Position(*end))

    return types.DocumentSymbol(
        name=symbol.name,
        kind=_SYMBOL_KINDS[symbol.kind],
        range=range_of(symbol.span),
        selection_range=range_of(symbol.name_span),
        children=[document_symbol(document, child) for child in symbol.children],
    )


@server.feature(types.TEXT_DOCUMENT_DOCUMENT_SYMBOL)
@server.thread()
def document_symbols(
    params: types.DocumentSymbolParams,
) -> list[types.DocumentSymbol] | None:
    document = server.documents.get(params.text_document.uri)
    shadow = document.shadow if document is not None else None
    if document is None or shadow is None:
        return None
    text = document.src.text
    return [document_symbol(document, s) for s in symbols(shadow, text)]


def start() -> None:
    """Serve on stdio until the client sends ``exit``."""
    logging.basicConfig(stream=sys.stderr, level=logging.WARNING)
    pywarnings.install()  # before any thread of the pool checks a text
    server.start_io()
