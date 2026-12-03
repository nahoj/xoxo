"""What providers return and the engine gives back."""

from dataclasses import dataclass
from typing import Literal

Kind = Literal[
    "command", "keyword", "alias", "file", "dir", "env", "user", "py", "value", "flag",
    "ancestor",
]  # fmt: skip


@dataclass(frozen=True, slots=True)
class Candidate:
    """A name a provider offers, unquoted. Quoting is the engine's concern."""

    name: str
    kind: Kind
    meta: str = ""  # a description shown beside it
    display: str | None = None  # shown instead of ``name`` when set
    nospace: bool = False  # the provider says no space follows it
    caseless: bool = False  # an ordered provider lets smart case match it (file names)


@dataclass(frozen=True, slots=True)
class ProviderResult:
    """The candidates of one provider; ``marker`` says why there are none, or fewer.

    ``ordered``: the provider's own order is the one to show (carapace's tags).
    ``prefix``: the part of the typed word that the names continue (the last component
    of a path); None when it is the whole word.
    """

    candidates: tuple[Candidate, ...] = ()
    marker: str | None = None
    ordered: bool = False
    prefix: str | None = None


@dataclass(frozen=True, slots=True)
class Completion:
    """A candidate in its context: ``text`` replaces ``buffer[start:end]``."""

    text: str
    start: int
    end: int
    display: str
    meta: str = ""


@dataclass(frozen=True, slots=True)
class Completions:
    """What the engine returns: ordered items and the markers to show beside them."""

    items: tuple[Completion, ...] = ()
    markers: tuple[str, ...] = ()
