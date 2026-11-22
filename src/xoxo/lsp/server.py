"""The pygls glue of the language server (A§21).

Nothing here writes to stdout, which carries the protocol; logging goes to stderr.
"""

import logging
import sys

from lsprotocol import types
from pygls.lsp.server import LanguageServer

from xoxo import __version__
from xoxo.lsp.documents import Document, document_name


class XoxoLanguageServer(LanguageServer):
    """``LanguageServer`` that keeps a ``Document`` per open URI."""

    def __init__(self) -> None:
        super().__init__(
            "xoxo-lsp",
            __version__,
            text_document_sync_kind=types.TextDocumentSyncKind.Incremental,
        )
        self.documents: dict[str, Document] = {}

    def refresh(self, uri: str, version: int | None = None) -> Document:
        """Store pygls's current text of ``uri`` (its edits are already applied)."""
        text = self.workspace.get_text_document(uri)
        document = self.documents.get(uri)
        if document is None:
            document = self.documents[uri] = Document(uri, document_name(uri), "", 0)
        document.text = text.source
        document.version = version if version is not None else (text.version or 0)
        return document


server = XoxoLanguageServer()


@server.feature(types.TEXT_DOCUMENT_DID_OPEN)
def did_open(params: types.DidOpenTextDocumentParams) -> None:
    item = params.text_document
    server.refresh(item.uri, item.version)


@server.feature(types.TEXT_DOCUMENT_DID_CHANGE)
def did_change(params: types.DidChangeTextDocumentParams) -> None:
    server.refresh(params.text_document.uri, params.text_document.version)


@server.feature(types.TEXT_DOCUMENT_DID_CLOSE)
def did_close(params: types.DidCloseTextDocumentParams) -> None:
    server.documents.pop(params.text_document.uri, None)


def start() -> None:
    """Serve on stdio until the client sends ``exit``."""
    logging.basicConfig(stream=sys.stderr, level=logging.WARNING)
    server.start_io()
