"""The capture flags after `$(`, `![` and `!(` (ARCHITECTURE.md §13.3, SPEC §4.3)."""

from xoxo.completion.contexts import CaptureFlags
from xoxo.completion.results import Candidate, ProviderResult
from xoxo.completion.sources import Sources

_FLAGS = (
    ("o", "capture stdout (adds it)"),
    ("e", "capture stderr (adds it)"),
    ("O", "do not capture stdout (removes it)"),
    ("E", "do not capture stderr (removes it)"),
)


def provide(ctx: CaptureFlags, sources: Sources) -> ProviderResult:
    """The four flag letters, each with a one-line description; a letter is added at
    the cursor, so none is filtered by what is typed."""
    return ProviderResult(
        tuple(Candidate(letter, "flag", meta, nospace=True) for letter, meta in _FLAGS),
        ordered=True,
    )
