r"""Ancestor paths of `cd` (decisions 181 and 183): `cd \⇥` gives `\src`, Tab again
`\src\me`.

Only a bare word that starts with `\` is answered here; any other goes to the provider
it replaces. The one candidate is the typed names, completed or followed by one more
level, with no trailing `\` and no space.
"""

import os
from collections.abc import Callable

from xoxo.completion.contexts import CmdArg
from xoxo.completion.rank import matches
from xoxo.completion.results import Candidate, ProviderResult
from xoxo.completion.sources import Sources
from xoxo.runtime.ancestor_path import ancestors

Provider = Callable[[CmdArg, Sources], ProviderResult]


def provide(ctx: CmdArg, sources: Sources, *, otherwise: Provider) -> ProviderResult:
    """The ancestor path that the word leads to; ``otherwise`` for any other word."""
    if ctx.quote or ctx.raw or ctx.brace_head is not None:
        return otherwise(ctx, sources)
    if not ctx.prefix.startswith("\\"):
        return otherwise(ctx, sources)
    pwd = _pwd(sources)
    typed = ctx.prefix[1:].split("\\")
    full, partial = typed[:-1], typed[-1]
    ups = ancestors(pwd)
    k = len(full)
    none = ProviderResult(marker=f"ancestors: no ancestor of {pwd} matches")
    if full != ups[:k] or k >= len(ups):
        return none
    if partial == ups[k]:
        chain = ups[: k + 2]
        if k + 1 >= len(ups):
            return _result(pwd, chain, f"ancestors: nothing above {_up(pwd, k + 1)}")
    elif matches(ups[k], partial):
        chain = ups[: k + 1]
    else:
        return none
    return _result(pwd, chain, None)


def _result(pwd: str, chain: list[str], marker: str | None) -> ProviderResult:
    candidate = Candidate(
        "\\" + "\\".join(chain), "ancestor", meta=_up(pwd, len(chain)), nospace=True
    )
    return ProviderResult((candidate,), marker=marker)


def _pwd(sources: Sources) -> str:
    """The logical working directory when it is the current one, else the current."""
    cwd = sources.cwd()
    logical = sources.env_str("PWD")
    try:
        if logical and os.path.isabs(logical) and os.path.samefile(logical, cwd):
            return logical
    except OSError:
        pass
    return cwd


def _up(pwd: str, levels: int) -> str:
    """The absolute directory ``levels`` above ``pwd``."""
    path = os.path.normpath(pwd)
    for _ in range(levels):
        path = os.path.dirname(path)
    return path
