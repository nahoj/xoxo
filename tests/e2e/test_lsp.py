"""``xoxo-lsp`` over stdio: the server as a subprocess, driven by pygls's own
client under ``asyncio.run`` (no pytest-asyncio)."""

import asyncio
import os
import subprocess
import sys
from collections.abc import Awaitable, Callable
from pathlib import Path

import pytest
from lsprotocol import types
from pygls.lsp.client import LanguageClient as _LanguageClient

from xoxo import __version__
from xoxo.lsp.positions import Encoding
from xoxo.lsp.tokens import TOKEN_TYPES, encode
from xoxo.syntax.highlight import spans
from xoxo.syntax.scan_cache import ScanCache
from xoxo.syntax.source import SourceFile


class LanguageClient(_LanguageClient):
    """pygls's client with every wait bounded. A step that times out kills the
    server and fails the test with the step's name and the server's stderr, instead of
    leaving the 240 s guard to say nothing. The server's stderr is read as it comes, so a
    full pipe cannot block the server."""

    _stderr = b""
    _drain: asyncio.Task[None] | None = None

    async def start_io(self, cmd: str, *args: str, **kwargs: object) -> None:
        await super().start_io(cmd, *args, **kwargs)
        server = self._server
        assert server is not None and server.stderr is not None
        stream = server.stderr

        async def drain() -> None:
            while chunk := await stream.read(4096):
                self._stderr += chunk

        self._drain = asyncio.create_task(drain())

    async def bounded[T](self, awaitable: Awaitable[T], timeout: float = 30) -> T:
        """``await awaitable``, or kill the server and fail after ``timeout`` s."""
        try:
            return await asyncio.wait_for(awaitable, timeout=timeout)
        except TimeoutError:
            step = getattr(awaitable, "__qualname__", repr(awaitable))
            self._kill()
            pytest.fail(
                f"{step} did not finish in {timeout} s; server stderr:\n"
                + self._stderr.decode(errors="replace"),
                pytrace=False,
            )

    def _kill(self) -> None:
        if self._server is not None and self._server.returncode is None:
            self._server.kill()

    async def shutdown_async(
        self, params: None, *args: object, **kwargs: object
    ) -> None:  # type: ignore[override]
        await self.bounded(super().shutdown_async(params, *args, **kwargs), timeout=10)  # type: ignore[arg-type]

    async def stop(self) -> None:
        """Stop the client; a server that does not exit is killed."""
        try:
            await asyncio.wait_for(super().stop(), timeout=10)
        except TimeoutError:
            self._kill()
            raise


@pytest.fixture(autouse=True)
def private_jedi_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Each test's servers get a cache of their own. A server that exits while its
    warm-up thread writes jedi's cache leaves a truncated pickle; the jedi worker clears
    it and retries (T21.0a), so this only isolates the tests from each other and from
    the REPL rows."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))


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
        result = await client.bounded(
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
    completion = result.capabilities.completion_provider
    assert completion is not None
    assert "-" in (completion.trigger_characters or [])  # `ls --` lists at once
    assert status == 0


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
        await client.bounded(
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
        first = await client.bounded(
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
        second = await client.bounded(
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


def test_semantic_tokens_range_is_advertised() -> None:
    result, _ = run_initialize(None)
    options = result.capabilities.semantic_tokens_provider
    assert options is not None
    assert options.range is True
    assert options.full is True


def test_semantic_tokens_range() -> None:
    async def ask(client: LanguageClient, uri: str) -> list[int] | None:
        found = await client.text_document_semantic_tokens_range_async(
            types.SemanticTokensRangeParams(
                text_document=types.TextDocumentIdentifier(uri=uri),
                range=types.Range(types.Position(1, 0), types.Position(2, 0)),
            )
        )
        return list(found.data) if found is not None and found.data else None

    answer = asyncio.run(jedi_session(TEXT, ask))
    expected = encode(
        SourceFile("x", TEXT),
        spans(TEXT, ScanCache().scan(TEXT), 17, 31),
        Encoding.UTF16,
    )
    assert answer == expected
    assert answer is not None and answer[0] == 1  # the first token is on line 1


async def pulling_session(
    first: str, second: str
) -> tuple[list[types.PublishDiagnosticsParams], list[types.Diagnostic], str | None]:
    """A client that pulls: open ``first``, change it to ``second``, pull. The pushes it
    got, the pulled diagnostics and the result id; the same pull again must be
    unchanged."""
    client = LanguageClient("test-client", "0")
    published: list[types.PublishDiagnosticsParams] = []

    @client.feature(types.TEXT_DOCUMENT_PUBLISH_DIAGNOSTICS)
    def collect(params: types.PublishDiagnosticsParams) -> None:
        published.append(params)

    await client.start_io(sys.executable, "-m", "xoxo.lsp")
    uri = "file:///tmp/p.xo"
    ident = types.TextDocumentIdentifier(uri=uri)
    try:
        init = await client.bounded(
            client.initialize_async(
                types.InitializeParams(
                    capabilities=types.ClientCapabilities(
                        text_document=types.TextDocumentClientCapabilities(
                            diagnostic=types.DiagnosticClientCapabilities()
                        )
                    ),
                    root_uri=None,
                )
            ),
            timeout=30,
        )
        assert init.capabilities.diagnostic_provider is not None
        client.initialized(types.InitializedParams())
        client.text_document_did_open(
            types.DidOpenTextDocumentParams(
                text_document=types.TextDocumentItem(
                    uri=uri, language_id="xoxo", version=1, text=first
                )
            )
        )
        client.text_document_did_change(
            types.DidChangeTextDocumentParams(
                text_document=types.VersionedTextDocumentIdentifier(uri=uri, version=2),
                content_changes=[
                    types.TextDocumentContentChangeWholeDocument(text=second)
                ],
            )
        )
        await asyncio.sleep(1)  # a push, if any, would have come (delay 0.25 s)
        report = await client.bounded(
            client.text_document_diagnostic_async(
                types.DocumentDiagnosticParams(text_document=ident)
            ),
            timeout=30,
        )
        assert isinstance(report, types.RelatedFullDocumentDiagnosticReport)
        again = await client.bounded(
            client.text_document_diagnostic_async(
                types.DocumentDiagnosticParams(
                    text_document=ident, previous_result_id=report.result_id
                )
            ),
            timeout=30,
        )
        assert isinstance(again, types.RelatedUnchangedDocumentDiagnosticReport)
        assert again.result_id == report.result_id
        await client.shutdown_async(None)
        client.exit(None)
    finally:
        await client.stop()
    return published, list(report.items), report.result_id


def test_a_client_that_pulls_gets_no_push() -> None:
    published, items, result_id = asyncio.run(
        pulling_session("ls\n", "for i in range(2): echo hi\n")
    )
    assert published == []
    assert result_id == "2"
    assert len(items) == 1 and "$ " in items[0].message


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
        await client.bounded(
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


def test_scanner_error_is_published() -> None:
    found, _ = asyncio.run(diagnostics_session("ls >\n", None))
    assert len(found) == 1
    diagnostic = found[0]
    assert diagnostic.range == types.Range(types.Position(0, 3), types.Position(0, 4))
    assert diagnostic.message.startswith("`>` needs a target")
    assert diagnostic.source == "xoxo"
    assert diagnostic.severity == types.DiagnosticSeverity.Error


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


def test_a_python_warning_is_published_as_a_warning() -> None:
    found, _ = asyncio.run(diagnostics_session('x = "\\d"\n', None))
    assert [(d.severity, d.range.start.line) for d in found] == [
        (types.DiagnosticSeverity.Warning, 0)
    ]
    assert "invalid escape sequence" in found[0].message


def test_the_compile_error_stays_while_it_lies_before_the_edit() -> None:
    asyncio.run(_kept_error_session())


async def _kept_error_session() -> None:
    client = LanguageClient("test-client", "0")
    published: list[types.PublishDiagnosticsParams] = []

    @client.feature(types.TEXT_DOCUMENT_PUBLISH_DIAGNOSTICS)
    def collect(params: types.PublishDiagnosticsParams) -> None:
        published.append(params)

    async def wait(predicate: Callable[[], bool]) -> None:
        deadline = asyncio.get_running_loop().time() + 10
        while not predicate():
            assert asyncio.get_running_loop().time() < deadline, published
            await asyncio.sleep(0.05)

    def lines(version: int) -> list[list[tuple[int, int, int]]]:
        return [
            [
                (d.range.start.line, d.range.start.character, d.range.end.character)
                for d in p.diagnostics
                if "invalid syntax" in d.message
            ]
            for p in published
            if p.version == version
        ]

    def insert(version: int, line: int, character: int, text: str) -> None:
        position = types.Position(line, character)
        client.text_document_did_change(
            types.DidChangeTextDocumentParams(
                text_document=types.VersionedTextDocumentIdentifier(
                    uri=uri, version=version
                ),
                content_changes=[
                    types.TextDocumentContentChangePartial(
                        range=types.Range(position, position), text=text
                    )
                ],
            )
        )

    await client.start_io(sys.executable, "-m", "xoxo.lsp")
    uri = "file:///tmp/k.xo"
    try:
        await client.bounded(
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
                    uri=uri,
                    language_id="xoxo",
                    version=1,
                    text="print(a b)\nls\n",
                )
            )
        )
        await wait(lambda: any(r for r in lines(1)))
        insert(2, 1, 2, "x")  # after the error: it stays at once
        await wait(lambda: bool(lines(2)))
        assert lines(2)[0] == [(0, 6, 9)]
        insert(3, 0, 0, "y")  # before it: dropped at once, back after the check
        await wait(lambda: len(lines(3)) >= 2)
        assert lines(3)[0] == []
        assert lines(3)[-1] == [(0, 7, 10)]
    finally:  # also after a failed assertion: stop() waits for the server to exit
        await client.shutdown_async(None)
        client.exit(None)
        await client.stop()


async def completion_session(
    text: str,
    *,
    path_dir: Path,
    jedi: bool = False,
) -> tuple[list[str], list[str]]:
    """Open ``text``, complete at its end: the inserted texts and the log messages of
    the answer. With ``jedi`` the request is asked again until the log has no `jedi
    timed out` (T19.0a's deadline), 30 s at most."""
    client = LanguageClient("test-client", "0")
    logs: list[str] = []

    @client.feature(types.WINDOW_LOG_MESSAGE)
    def collect(params: types.LogMessageParams) -> None:
        logs.append(params.message)

    @client.feature(types.TEXT_DOCUMENT_PUBLISH_DIAGNOSTICS)
    def ignore(params: types.PublishDiagnosticsParams) -> None:
        pass

    env = dict(os.environ, PATH=f"{path_dir}{os.pathsep}{os.environ['PATH']}")
    await client.start_io(sys.executable, "-m", "xoxo.lsp", env=env)
    uri = "file:///tmp/c.xo"
    lines = text.split("\n")
    position = types.Position(len(lines) - 1, len(lines[-1]))
    try:
        await client.bounded(
            client.initialize_async(
                types.InitializeParams(
                    capabilities=types.ClientCapabilities(),
                    root_uri=None,
                    initialization_options={"carapace": False, "unknown": 1},
                )
            ),
            timeout=30,
        )
        client.initialized(types.InitializedParams())
        client.text_document_did_open(
            types.DidOpenTextDocumentParams(
                text_document=types.TextDocumentItem(
                    uri=uri, language_id="xoxo", version=1, text=text
                )
            )
        )
        deadline = asyncio.get_running_loop().time() + 30
        while True:
            logs.clear()
            answer = await client.bounded(
                client.text_document_completion_async(
                    types.CompletionParams(
                        text_document=types.TextDocumentIdentifier(uri=uri),
                        position=position,
                    )
                ),
                timeout=30,
            )
            await asyncio.sleep(0.3)  # the log messages travel on their own
            if (
                not jedi
                or not any("jedi timed out" in m for m in logs)
                or asyncio.get_running_loop().time() > deadline
            ):
                break
        await client.shutdown_async(None)
        client.exit(None)
    finally:
        await client.stop()
    assert isinstance(answer, types.CompletionList)
    texts = []
    for item in answer.items:
        assert isinstance(item.text_edit, types.TextEdit)
        texts.append(item.text_edit.new_text)
    return texts, list(logs)


@pytest.fixture
def probe_dir(tmp_path: Path) -> Path:
    directory = tmp_path / "bin"
    directory.mkdir()
    probe = directory / "xoxo-lsp-probe"
    probe.write_text("#!/bin/sh\n")
    probe.chmod(0o755)
    return directory


@pytest.mark.parametrize(
    ("text", "expected", "jedi"),
    [
        ("xoxo-lsp-pr", "xoxo-lsp-probe", False),
        ("echo $HO", "HOME", False),
        ("@ $(ls).spl", "split", False),
        ("import o", "os", False),
        ('@ "a b".upper().spl', "split", True),
    ],
    ids=["command on PATH", "variable", "static attribute", "module", "jedi"],
)
def test_completion(probe_dir: Path, text: str, expected: str, jedi: bool) -> None:
    texts, logs = asyncio.run(completion_session(text, path_dir=probe_dir, jedi=jedi))
    # a lone match adds a space
    assert expected in [text.strip() for text in texts], logs


def test_completion_of_an_undefined_name_says_so(probe_dir: Path) -> None:
    texts, logs = asyncio.run(
        completion_session("import json\n@ json.du", path_dir=probe_dir)
    )
    assert texts == []
    assert any("`json` is not defined" in message for message in logs)


async def jedi_session[T](
    text: str, ask: Callable[[LanguageClient, str], Awaitable[T | None]]
) -> T | None:
    """Open ``text``, then ``ask`` until it answers. The file shadow comes with the
    compile check, so the request is asked again until it answers (30 s at most)."""
    client = LanguageClient("test-client", "0")

    @client.feature(types.TEXT_DOCUMENT_PUBLISH_DIAGNOSTICS)
    def ignore(params: types.PublishDiagnosticsParams) -> None:
        pass

    await client.start_io(sys.executable, "-m", "xoxo.lsp")
    uri = "file:///tmp/h.xo"
    answer: T | None = None
    try:
        await client.bounded(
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
                    uri=uri, language_id="xoxo", version=1, text=text
                )
            )
        )
        deadline = asyncio.get_running_loop().time() + 30
        while not answer and asyncio.get_running_loop().time() < deadline:
            answer = await client.bounded(ask(client, uri))
            if not answer:
                await asyncio.sleep(0.3)
        await client.shutdown_async(None)
        client.exit(None)
    except BaseException:
        client._kill()  # `exit` was not sent: `stop` would wait and hide this error
        raise
    finally:
        await client.stop()
    return answer


def test_hover() -> None:
    async def ask(client: LanguageClient, uri: str) -> types.Hover | None:
        return await client.text_document_hover_async(
            types.HoverParams(
                text_document=types.TextDocumentIdentifier(uri=uri),
                position=types.Position(1, 8),
            )
        )

    answer = asyncio.run(jedi_session("out = $(git status)\nprint(out)", ask))
    assert answer is not None
    contents = answer.contents
    assert isinstance(contents, types.MarkupContent)
    assert contents.kind == types.MarkupKind.Markdown
    assert "out: str" in contents.value


def test_definition() -> None:
    async def ask(client: LanguageClient, uri: str) -> list[types.Location] | None:
        found = await client.text_document_definition_async(
            types.DefinitionParams(
                text_document=types.TextDocumentIdentifier(uri=uri),
                position=types.Position(1, 11),
            )
        )
        return found if isinstance(found, list) and found else None  # type: ignore[return-value]

    answer = asyncio.run(jedi_session("name = 'é'\n$ echo @(name)", ask))
    assert answer is not None
    (location,) = answer
    assert location.uri == "file:///tmp/h.xo"
    assert location.range == types.Range(types.Position(0, 0), types.Position(0, 4))


def test_references() -> None:
    async def ask(client: LanguageClient, uri: str) -> list[types.Location] | None:
        return await client.text_document_references_async(
            types.ReferenceParams(
                text_document=types.TextDocumentIdentifier(uri=uri),
                position=types.Position(1, 11),
                context=types.ReferenceContext(include_declaration=False),
            )
        )

    answer = asyncio.run(jedi_session("name = 'é'\n$ echo @(name)\nprint(name)", ask))
    assert answer is not None
    assert [location.range.start.line for location in answer] == [1, 2]


def rename_session(new_name: str, text: str = "name = 'é'\n$ echo @(name)") -> str:
    """The new text of the rename, or the error's message."""

    async def ask(client: LanguageClient, uri: str) -> str | None:
        try:
            edit = await client.text_document_rename_async(
                types.RenameParams(
                    text_document=types.TextDocumentIdentifier(uri=uri),
                    position=types.Position(1, 11),
                    new_name=new_name,
                )
            )
        except Exception as error:
            # a jedi late under load (`config.completion_timeout`): ask again
            return None if "jedi gave no answer" in str(error) else str(error)
        if edit is None:  # the document's shadow is not built yet (under load)
            return None
        assert edit.changes is not None
        return ",".join(
            f"{e.range.start.line}:{e.new_text}"
            for edits in edit.changes.values()
            for e in edits
        )

    return asyncio.run(jedi_session(text, ask)) or ""


def test_prepare_rename_and_rename() -> None:
    async def prepare(client: LanguageClient, uri: str) -> types.Range | None:
        found = await client.text_document_prepare_rename_async(
            types.PrepareRenameParams(
                text_document=types.TextDocumentIdentifier(uri=uri),
                position=types.Position(1, 11),
            )
        )
        return found if isinstance(found, types.Range) else None

    text = "name = 'é'\n$ echo @(name)\nprint(name)"
    assert asyncio.run(jedi_session(text, prepare)) == types.Range(
        types.Position(1, 9), types.Position(1, 13)
    )
    assert rename_session("title", text) == "0:title,1:title,2:title"


def test_rename_to_an_invalid_name_is_an_error() -> None:
    assert "not a valid name" in rename_session("class")


def test_signature_help() -> None:
    async def ask(client: LanguageClient, uri: str) -> types.SignatureHelp | None:
        return await client.text_document_signature_help_async(
            types.SignatureHelpParams(
                text_document=types.TextDocumentIdentifier(uri=uri),
                position=types.Position(1, 10),
            )
        )

    text = "def greet(name: str, n=1): pass\ngreet('a', )\n"
    answer = asyncio.run(jedi_session(text, ask))
    assert answer is not None
    (info,) = answer.signatures
    assert info.label == "greet(name: str, n=1)"
    assert answer.active_signature == 0
    assert answer.active_parameter == 1


def test_signature_help_is_advertised() -> None:
    result, _ = run_initialize(None)
    options = result.capabilities.signature_help_provider
    assert options is not None
    assert list(options.trigger_characters or []) == ["(", ","]
    assert list(options.retrigger_characters or []) == [")"]


def test_document_symbols() -> None:
    async def ask(
        client: LanguageClient, uri: str
    ) -> list[types.DocumentSymbol] | None:
        found = await client.text_document_document_symbol_async(
            types.DocumentSymbolParams(
                text_document=types.TextDocumentIdentifier(uri=uri)
            )
        )
        return found if isinstance(found, list) and found else None  # type: ignore[return-value]

    text = "é = 1\nclass C:\n    def m(self): pass\n"
    answer = asyncio.run(jedi_session(text, ask))
    assert answer is not None
    variable, klass = answer
    assert (variable.name, variable.kind) == ("é", types.SymbolKind.Variable)
    assert klass.kind == types.SymbolKind.Class
    assert klass.range == types.Range(types.Position(1, 0), types.Position(2, 21))
    assert klass.selection_range == types.Range(
        types.Position(1, 6), types.Position(1, 7)
    )
    assert klass.children is not None
    (method,) = klass.children
    assert (method.name, method.kind) == ("m", types.SymbolKind.Method)


def test_the_server_imports_no_session_code(tmp_path: Path) -> None:
    script = """
import sys, time
from xoxo import compiler
from xoxo.lsp.server import semantic_data, complete_document
from xoxo.lsp.documents import Document
from xoxo.lsp.positions import Encoding
from xoxo.syntax.source import SourceFile

def ask(text):
    document = Document("file:///t.xo", "/t.xo", text, 1)
    deadline = time.monotonic() + 30
    while True:
        logs = []
        answer = complete_document(document, 0, len(text), Encoding.UTF16, None, logs.append)
        if not any("jedi timed out" in m for m in logs) or time.monotonic() > deadline:
            return answer

from xoxo.config import config
config.carapace = False
document = Document("file:///t.xo", "/t.xo", "ls -la\\n", 1)
semantic_data(document, Encoding.UTF16)
compiler.check(SourceFile("t", "ls >"))
ask("ls -")
ask('"a".upper().spl')
bad = [m for m in ("xonsh", "prompt_toolkit", "xoxo.interpreter", "xoxo.repl",
                   "xoxo.runtime.xonsh_backend") if m in sys.modules]
print("BAD", bad)
"""
    done = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, timeout=120
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip().endswith("BAD []"), done.stdout


async def refreshing_session(text: str, pulls: bool) -> list[list[int]]:
    """A client that takes a semantic tokens refresh opens ``text`` (and pulls its
    diagnostics when it ``pulls``), then waits for the refresh: its tokens then."""
    client = LanguageClient("test-client", "0")
    refreshed = asyncio.Event()

    @client.feature(types.WORKSPACE_SEMANTIC_TOKENS_REFRESH)
    def refresh(params: None) -> None:
        refreshed.set()

    await client.start_io(sys.executable, "-m", "xoxo.lsp")
    uri = "file:///tmp/r.xo"
    ident = types.TextDocumentIdentifier(uri=uri)
    try:
        diagnostic = types.DiagnosticClientCapabilities() if pulls else None
        await client.bounded(
            client.initialize_async(
                types.InitializeParams(
                    capabilities=types.ClientCapabilities(
                        workspace=types.WorkspaceClientCapabilities(
                            semantic_tokens=types.SemanticTokensWorkspaceClientCapabilities(
                                refresh_support=True
                            )
                        ),
                        text_document=types.TextDocumentClientCapabilities(
                            diagnostic=diagnostic
                        ),
                    ),
                    root_uri=None,
                )
            ),
            timeout=30,
        )
        client.initialized(types.InitializedParams())
        client.text_document_did_open(
            types.DidOpenTextDocumentParams(
                text_document=types.TextDocumentItem(
                    uri=uri, language_id="xoxo", version=1, text=text
                )
            )
        )
        if pulls:
            await client.bounded(
                client.text_document_diagnostic_async(
                    types.DocumentDiagnosticParams(text_document=ident)
                ),
                timeout=30,
            )
        await client.bounded(refreshed.wait(), timeout=30)
        found = await client.bounded(
            client.text_document_semantic_tokens_full_async(
                types.SemanticTokensParams(text_document=ident)
            ),
            timeout=30,
        )
        assert found is not None
        await client.shutdown_async(None)
        client.exit(None)
    finally:
        await client.stop()
    data = list(found.data)
    return [data[i : i + 5] for i in range(0, len(data), 5)]


@pytest.mark.parametrize("pulls", [False, True], ids=["push", "pull"])
def test_the_tokens_are_refreshed_once_the_names_are_known(pulls: bool) -> None:
    tokens = asyncio.run(refreshing_session("@ print(foo)\n", pulls))
    # `foo`, one character after `(`: a property
    assert [0, 1, 3, TOKEN_TYPES.index("property"), 0] in tokens
