"""The capture flags after `$(`, `![` and `!(` (ARCHITECTURE.md §13.3; language
reference, Capture flags)."""

from xoxo.completion.contexts import CaptureFlags
from xoxo.completion.results import Candidate, ProviderResult
from xoxo.completion.sources import Sources

_FLAGS = (
    ("o", "capture stdout (adds it)"),
    ("e", "capture stderr (adds it)"),
    ("O", "do not capture stdout (removes it)"),
    ("E", "do not capture stderr (removes it)"),
)
# The letter that undoes another: not offered after it, it would cancel what was typed.
_OPPOSITE = {"o": "O", "O": "o", "e": "E", "E": "e"}


def _captured(opener: str, letters: str) -> tuple[bool, bool]:
    """Whether stdout and stderr are captured after ``letters``: `$(` captures stdout,
    `![` and `!(` capture nothing, and each letter then adds or removes one stream."""
    out, err = opener == "$(", False
    for letter in letters:
        if letter in "oO":
            out = letter == "o"
        elif letter in "eE":
            err = letter == "e"
    return out, err


def provide(ctx: CaptureFlags, sources: Sources) -> ProviderResult:
    """The letters that would change something, each with a one-line description: not
    one already typed, nor the opposite of one, nor one that restates the state (`o`
    after `$(`). A letter is added at the cursor, so none is filtered by the prefix."""
    out, err = _captured(ctx.opener, ctx.typed)
    state = {"o": out, "O": not out, "e": err, "E": not err}
    offered = tuple(
        Candidate(letter, "flag", meta, nospace=True)
        for letter, meta in _FLAGS
        if not state[letter]
        and letter not in ctx.typed
        and _OPPOSITE[letter] not in ctx.typed
    )
    return ProviderResult(offered, ordered=True)
