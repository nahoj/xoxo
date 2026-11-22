"""The documents the client has open (A§21 "Documents")."""

from dataclasses import dataclass
from urllib.parse import unquote, urlparse


@dataclass(slots=True)
class Document:
    """An open document: its URI, its name, its latest text and version."""

    uri: str
    name: str
    text: str
    version: int


def document_name(uri: str) -> str:
    """The URI's path for ``file:``, else the URI itself."""
    parsed = urlparse(uri)
    if parsed.scheme == "file":
        return unquote(parsed.path)
    return uri
