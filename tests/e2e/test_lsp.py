"""``xoxo-lsp`` over stdio (A§21): the server as a subprocess, driven by pygls's own
client under ``asyncio.run`` (no pytest-asyncio)."""

import asyncio
import subprocess
import sys

import pytest
from lsprotocol import types
from pygls.lsp.client import LanguageClient

from xoxo import __version__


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
