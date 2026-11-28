"""User names after `~`."""

import pwd
from functools import cache

from xoxo.completion.contexts import User
from xoxo.completion.rank import matches
from xoxo.completion.results import Candidate, ProviderResult
from xoxo.completion.sources import Sources


@cache
def _users() -> tuple[tuple[str, str], ...]:
    """
    The (name, home) of every user, read once per process (macOS lists `root` twice).
    """
    homes = {entry.pw_name: entry.pw_dir for entry in reversed(pwd.getpwall())}
    return tuple(reversed(homes.items()))


def provide(ctx: User, sources: Sources) -> ProviderResult:
    """The users whose name starts with the prefix, with their home as the meta."""
    return ProviderResult(
        tuple(
            Candidate(name, "user", home)
            for name, home in _users()
            if matches(name, ctx.prefix)
        )
    )
