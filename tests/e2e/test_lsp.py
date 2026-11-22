"""``xoxo-lsp`` over stdio (A§21): the server as a subprocess, driven by pygls's own
client under ``asyncio.run`` (no pytest-asyncio)."""

import asyncio
import subprocess
import sys

import pytest
from lsprotocol import types
from pygls.lsp.client import LanguageClient

from xoxo import __version__
from xoxo.lsp.positions import Encoding
from xoxo.lsp.tokens import encode
from xoxo.syntax.highlight import spans
from xoxo.syntax.scan_cache import ScanCache
from xoxo.syntax.source import SourceFile


async def initialize(
    encodings: list[types.PositionEncodingKind | str] | None,
) -> tuple[types.InitializeResult, int | None]:
    """Start the server, ``initialize``, ``shutdown``, ``exit``: the result and the
    server's exit status (None when it was still running 5 s after ``exit``)."""
    client = LanguageClient("test-client", "0")
    status: int | None = None
    await client.start_io(sys.executable, "-m", "xoxo.lsp")
    try:
        general = (
            types.GeneralClientCapabilities(position_encodings=encodings)
            if encodings is not None
            else None
        )
        result = await asyncio.wait_for(
            client.initialize_async(
                types.InitializeParams(
                    capabilities=types.ClientCapabilities(general=general),
                    root_uri=None,
                )
            ),
            timeout=30,
        )
        client.initialized(types.InitializedParams())
        await client.shutdown_async(None)
        client.exit(None)
        process = client._server
        assert process is not None
        try:
            status = await asyncio.wait_for(process.wait(), timeout=5)
        except TimeoutError:
            status = None
    finally:
        await client.stop()
    return result, status


def run_initialize(
    encodings: list[types.PositionEncodingKind | str] | None,
) -> tuple[types.InitializeResult, int | None]:
    return asyncio.run(initialize(encodings))


@pytest.mark.parametrize(
    ("offered", "chosen"),
    [
        (None, types.PositionEncodingKind.Utf16),
        ([types.PositionEncodingKind.Utf16], types.PositionEncodingKind.Utf16),
        (
            [types.PositionEncodingKind.Utf8, types.PositionEncodingKind.Utf16],
            types.PositionEncodingKind.Utf8,
        ),
    ],
    ids=["none offered", "utf-16 only", "utf-8 first"],
)
def test_initialize(
    offered: list[types.PositionEncodingKind | str] | None,
    chosen: types.PositionEncodingKind,
) -> None:
    result, status = run_initialize(offered)
    assert result.server_info is not None
    assert result.server_info.name == "xoxo-lsp"
    assert result.server_info.version == __version__
    assert result.capabilities.position_encoding == chosen
    sync = result.capabilities.text_document_sync
    assert isinstance(sync, types.TextDocumentSyncOptions)
    assert sync.change == types.TextDocumentSyncKind.Incremental
    assert sync.open_close is True
    assert sync.save  # the compile check runs at once on save
    assert status == 0


def test_without_the_extra() -> None:
    code = "import sys; sys.modules['pygls'] = None; from xoxo.lsp.__main__ import run; run()"
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=30
    )
    assert done.returncode == 1
    assert done.stdout == ""
    assert done.stderr == (
        "xoxo-lsp: the language server needs the lsp extra: uv tool install 'xoxo[lsp]'\n"
    )


@pytest.mark.parametrize(
    ("args", "status", "stdout"),
    [
        (["--version"], 0, f"xoxo-lsp {__version__}\n"),
        (["--bogus"], 2, ""),
    ],
    ids=["version", "unknown argument"],
)
def test_command_line(args: list[str], status: int, stdout: str) -> None:
    done = subprocess.run(
        [sys.executable, "-m", "xoxo.lsp", *args],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert (done.returncode, done.stdout) == (status, stdout)


async def tokens_session() -> tuple[list[int], list[int]]:
    """Open a three-line file, ask for its tokens, edit it, ask again."""
    client = LanguageClient("test-client", "0")
    await client.start_io(sys.executable, "-m", "xoxo.lsp")
    uri = "file:///tmp/x.xo"
    try:
        await asyncio.wait_for(
            client.initialize_async(
                types.InitializeParams(
                    capabilities=types.ClientCapabilities(), root_uri=None
                )
            ),
            timeout=30,
        )
        client.initialized(types.InitializedParams())
        client.text_document_did_open(
            types.DidOpenTextDocumentParams(
                text_document=types.TextDocumentItem(
                    uri=uri, language_id="xoxo", version=1, text=TEXT
                )
            )
        )
        ident = types.TextDocumentIdentifier(uri=uri)
        first = await asyncio.wait_for(
            client.text_document_semantic_tokens_full_async(
                types.SemanticTokensParams(text_document=ident)
            ),
            timeout=30,
        )
        client.text_document_did_change(
            types.DidChangeTextDocumentParams(
                text_document=types.VersionedTextDocumentIdentifier(uri=uri, version=2),
                content_changes=[
                    types.TextDocumentContentChangePartial(
                        range=types.Range(types.Position(1, 2), types.Position(1, 2)),
                        text="é ",
                    )
                ],
            )
        )
        second = await asyncio.wait_for(
            client.text_document_semantic_tokens_full_async(
                types.SemanticTokensParams(text_document=ident)
            ),
            timeout=30,
        )
        await client.shutdown_async(None)
        client.exit(None)
    finally:
        await client.stop()
    assert first is not None and second is not None
    return list(first.data), list(second.data)


TEXT = "ls -la | grep py\necho 'hi' # c\nx = 1\n"


def test_semantic_tokens_follow_the_edits() -> None:
    first, second = asyncio.run(tokens_session())
    edited = "ls -la | grep py\nec" + "é " + "ho 'hi' # c\nx = 1\n"
    assert first == encode(
        SourceFile("x", TEXT), spans(TEXT, ScanCache().scan(TEXT)), Encoding.UTF16
    )
    assert second == encode(
        SourceFile("x", edited), spans(edited, ScanCache().scan(edited)), Encoding.UTF16
    )
    assert first != second


async def diagnostics_session(
    first: str, second: str | None
) -> tuple[list[types.Diagnostic], list[types.Diagnostic]]:
    """Open ``first`` and wait for the compile check's publication (the last one, 10 s
    at most); then, if ``second`` is given, replace the text by it and wait again."""
    client = LanguageClient("test-client", "0")
    published: list[types.PublishDiagnosticsParams] = []

    @client.feature(types.TEXT_DOCUMENT_PUBLISH_DIAGNOSTICS)
    def collect(params: types.PublishDiagnosticsParams) -> None:
        published.append(params)

    async def settle(version: int) -> list[types.Diagnostic]:
        """The diagnostics of ``version``, once the compile check had its say: the
        scanner's publish comes first, the check's at least as long after."""
        deadline = asyncio.get_running_loop().time() + 10
        seen = 0
        while asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(0.2)
            mine = [p for p in published if p.version == version]
            # Two publications for a version: the scanner's, then the check's.
            if len(mine) >= 2 and len(mine) == seen:
                return list(mine[-1].diagnostics)
            seen = len(mine)
        mine = [p for p in published if p.version == version]
        assert mine, "no diagnostics published"
        return list(mine[-1].diagnostics)

    await client.start_io(sys.executable, "-m", "xoxo.lsp")
    uri = "file:///tmp/d.xo"
    try:
        await asyncio.wait_for(
            client.initialize_async(
                types.InitializeParams(
                    capabilities=types.ClientCapabilities(), root_uri=None
                )
            ),
            timeout=30,
        )
        client.initialized(types.InitializedParams())
        client.text_document_did_open(
            types.DidOpenTextDocumentParams(
                text_document=types.TextDocumentItem(
                    uri=uri, language_id="xoxo", version=1, text=first
                )
            )
        )
        one = await settle(1)
        two: list[types.Diagnostic] = []
        if second is not None:
            client.text_document_did_change(
                types.DidChangeTextDocumentParams(
                    text_document=types.VersionedTextDocumentIdentifier(
                        uri=uri, version=2
                    ),
                    content_changes=[
                        types.TextDocumentContentChangeWholeDocument(text=second)
                    ],
                )
            )
            two = await settle(2)
        await client.shutdown_async(None)
        client.exit(None)
    finally:
        await client.stop()
    return one, two


# pygls's client calls the deprecated asyncio.iscoroutinefunction for each handler
# it dispatches to (pygls 2.1); the warning is its, not ours.
PYGLS_WARNING = pytest.mark.filterwarnings(
    "ignore:'asyncio.iscoroutinefunction' is deprecated:DeprecationWarning"
)


@PYGLS_WARNING
def test_scanner_error_is_published() -> None:
    found, _ = asyncio.run(diagnostics_session("ls >\n", None))
    assert len(found) == 1
    diagnostic = found[0]
    assert diagnostic.range == types.Range(types.Position(0, 3), types.Position(0, 4))
    assert diagnostic.message.startswith("`>` needs a target")
    assert diagnostic.source == "xoxo"
    assert diagnostic.severity == types.DiagnosticSeverity.Error


@PYGLS_WARNING
def test_compile_error_and_its_repair() -> None:
    found, repaired = asyncio.run(
        diagnostics_session(
            "for i in range(2): echo hi\n", "for i in range(2): $ echo hi\n"
        )
    )
    assert len(found) == 1
    assert "$ " in found[0].message
    assert "\nhint: " in found[0].message
    assert repaired == []
