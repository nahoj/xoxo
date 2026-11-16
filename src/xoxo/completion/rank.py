"""Matching and ordering of candidates (ARCHITECTURE.md §13.6)."""

from collections.abc import Iterable

from xoxo.completion.results import Candidate

_HIDDEN = ("_", ".")


def rank(
    candidates: Iterable[Candidate], prefix: str, *, ordered: bool = False
) -> list[Candidate]:
    """The candidates that start with ``prefix``, in a total order.

    Matching is case-sensitive; no fuzzy tier. A name that starts with `_` or `.` is
    shown only when the prefix is not empty (it then starts the same way). The order is
    ``(hidden, provider_rank, name.casefold(), name)``: with ``ordered`` the provider
    declares an order (carapace) and its own is kept. Of two candidates with one name,
    the first stays.
    """
    seen: dict[str, tuple[int, Candidate]] = {}
    for position, candidate in enumerate(candidates):
        name = candidate.name
        if not name.startswith(prefix) or name in seen:
            continue
        if name.startswith(_HIDDEN) and not prefix:
            continue
        seen[name] = (position if ordered else 0, candidate)
    ranked = sorted(
        seen.values(),
        key=lambda pair: (
            pair[1].name.startswith(_HIDDEN),
            pair[0],
            pair[1].name.casefold(),
            pair[1].name,
        ),
    )
    return [candidate for _, candidate in ranked]
