"""The documents the client has open."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlparse

from xoxo.compiler.file_shadow import FileShadow
from xoxo.syntax import Diagnostic
from xoxo.syntax.scan_cache import ScanCache
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import ScanResult

if TYPE_CHECKING:
    from xoxo.completion.engine import Engine


@dataclass(slots=True)
class Document:
    """An open document: its URI, its name, its latest text and version, and the
    scan of that text (made on first use, once per version, through its own cache).

    ``compiled`` is the compile error last found and ``warnings`` Python's warnings
    (decision 173). ``shadow`` is the file shadow of the latest text that the compile
    check parsed, and ``shadow_version`` that text's version (decision 168).
    ``analysed`` is the version whose compile check has been stored here (a pull answers
    "unchanged" from it, decision 172)."""

    uri: str
    name: str
    text: str
    version: int
    compiled: Diagnostic | None = None
    warnings: tuple[Diagnostic, ...] = ()
    shadow: FileShadow | None = None
    shadow_version: int = -1
    analysed: int = -1
    _cache: ScanCache = field(default_factory=ScanCache, repr=False)
    _scanned: tuple[str, SourceFile, ScanResult] | None = field(
        default=None, repr=False
    )
    _engine: "Engine | None" = field(default=None, repr=False)
    _spliced: tuple[str, FileShadow] | None = field(default=None, repr=False)

    @property
    def src(self) -> SourceFile:
        """The text as a ``SourceFile`` (lines end at ``\\n`` only)."""
        return self._scan()[1]

    @property
    def path(self) -> str | None:
        """The file's path for a ``file:`` URI, else None (jedi's ``path``)."""
        parsed = urlparse(self.uri)
        return unquote(parsed.path) if parsed.scheme == "file" else None

    def current_shadow(self) -> FileShadow | None:
        """The shadow of the latest text: the stored one when it is of this text, else
        its splice with this text (cached per text); None when there is no shadow."""
        shadow = self.shadow
        if shadow is None:
            return None
        if shadow.source == self.text:
            return shadow
        spliced = self._spliced
        if spliced is None or spliced[0] != self.text or spliced[1].source != self.text:
            spliced = self._spliced = (self.text, shadow.splice(self.text))
        return spliced[1]

    def scan(self) -> ScanResult:
        """The scan of the latest text, as ``xoxo FILE`` reads it (mode U)."""
        return self._scan()[2]

    def engine(self, root: str | None) -> "Engine":
        """The completion engine of this document, with a scan cache of its own (its
        ``analyze`` scans ``text[:cursor]``, which would replace the full scan's
        snapshot). Imported on first use: the tokens do not pay for ``completion``."""
        if self._engine is None:
            from xoxo.completion.engine import Engine
            from xoxo.lsp.sources import EditorSources

            self._engine = Engine(EditorSources(root), ScanCache())
        return self._engine

    def _scan(self) -> tuple[str, SourceFile, ScanResult]:
        scanned = self._scanned
        if scanned is None or scanned[0] != self.text:
            scanned = self._scanned = (
                self.text,
                SourceFile(self.name, self.text),
                self._cache.scan(self.text),
            )
        return scanned


def document_name(uri: str) -> str:
    """The URI's path for ``file:``, else the URI itself."""
    parsed = urlparse(uri)
    if parsed.scheme == "file":
        return unquote(parsed.path)
    return uri
