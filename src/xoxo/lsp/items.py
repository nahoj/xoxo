"""Completions as LSP completion items (A§21 "Completion")."""

from collections.abc import Iterable

from lsprotocol import types

from xoxo.completion.results import Completion
from xoxo.lsp.positions import Encoding, to_position
from xoxo.syntax.source import SourceFile


def to_items(
    completions: Iterable[Completion], src: SourceFile, cursor: int, enc: Encoding
) -> list[types.CompletionItem]:
    """One item per completion, in xoxo's order (``sortText`` is the rank, five digits).
    LSP wants an edit on one line that contains the cursor: another is dropped."""
    items = []
    for rank, completion in enumerate(completions):
        start, end = completion.start, completion.end
        if not start <= cursor <= end or "\n" in src.text[start:end]:
            continue
        line, first = to_position(src, start, enc)
        _, last = to_position(src, end, enc)
        items.append(
            types.CompletionItem(
                label=completion.display,
                text_edit=types.TextEdit(
                    range=types.Range(
                        types.Position(line, first), types.Position(line, last)
                    ),
                    new_text=completion.text,
                ),
                filter_text=completion.text,
                sort_text=f"{rank:05d}",
                detail=completion.meta or None,
            )
        )
    return items
