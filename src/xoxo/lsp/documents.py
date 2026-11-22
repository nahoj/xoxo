"""The documents the client has open (A§21 "Documents")."""

from dataclasses import dataclass, field
from urllib.parse import unquote, urlparse

from xoxo.syntax.scan_cache import ScanCache
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import ScanResult


@dataclass(slots=True)
class Document:
    """An open document: its URI, its name, its latest text and version, and the
    scan of that text (made on first use, once per version, through its own cache)."""

    uri: str
    name: str
    text: str
    version: int
    _cache: ScanCache = field(default_factory=ScanCache, repr=False)
    _scanned: tuple[str, SourceFile, ScanResult] | None = field(
        default=None, repr=False
    )

    @property
    def src(self) -> SourceFile:
        """The text as a ``SourceFile`` (lines end at ``\\n`` only)."""
        return self._scan()[1]

    def scan(self) -> ScanResult:
        """The scan of the latest text, as ``xoxo FILE`` reads it (mode U)."""
        return self._scan()[2]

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
