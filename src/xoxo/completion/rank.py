"""Matching and ordering of candidates (ARCHITECTURE.md §13.6)."""

from collections.abc import Iterable

from xoxo.completion.results import Candidate

_HIDDEN = ("_", ".")


def tier(name: str, prefix: str) -> int | None:
    """How ``name`` matches ``prefix``: 0 for an exact-case prefix, 1 when only the case
    differs, None for no match. Smart case (decision 86): a prefix with no uppercase
    letter also matches case-insensitively; one with an uppercase letter matches
    exactly."""
    if name.startswith(prefix):
        return 0
    if prefix == prefix.lower() and name.casefold().startswith(prefix.casefold()):
        return 1
    return None


def matches(name: str, prefix: str) -> bool:
    """Whether ``name`` is a candidate for ``prefix`` (the providers filter with it)."""
    return tier(name, prefix) is not None


def rank(
    candidates: Iterable[Candidate], prefix: str, *, ordered: bool = False
) -> list[Candidate]:
    """The candidates that match ``prefix``, in a total order.

    Smart case, no fuzzy tier (``tier``). A name that starts with `_` or `.` is shown
    only when the prefix is not empty (it then starts the same way). The order is
    ``(tier, hidden, provider_rank, name.casefold(), name)``. With ``ordered`` the
    provider declares an order and does its own matching (carapace): its values are
    matched exactly, as typed, except those it marks ``caseless`` (file names: smart
    case, in tier 1), and its own order is kept. Of two
    candidates with one name, the first stays.
    """
    seen: dict[str, tuple[int, int, Candidate]] = {}
    for position, candidate in enumerate(candidates):
        name = candidate.name
        if name in seen:
            continue
        if ordered and not candidate.caseless:
            found = 0 if name.startswith(prefix) else None
        else:
            found = tier(name, prefix)
        if found is None or (name.startswith(_HIDDEN) and not prefix):
            continue
        seen[name] = (found, position if ordered else 0, candidate)
    ranked = sorted(
        seen.values(),
        key=lambda item: (
            item[0],
            item[2].name.startswith(_HIDDEN),
            item[1],
            item[2].name.casefold(),
            item[2].name,
        ),
    )
    return [candidate for _, _, candidate in ranked]
