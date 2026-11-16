"""Completion: contexts from the scanner, candidates from providers (A§13)."""

from xoxo.completion.engine import Engine
from xoxo.completion.results import Completions
from xoxo.completion.sources import Sources


def complete(text: str, cursor: int, sources: Sources) -> Completions:
    """The completions at ``cursor``, from scratch (the CLI and tests use this)."""
    return Engine(sources).complete(text, cursor)


__all__ = ["Completions", "Engine", "Sources", "complete"]
