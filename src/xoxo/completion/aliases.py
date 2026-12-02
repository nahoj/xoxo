"""An alias's arguments are completed as those of what it expands to (decision 174).

Only the text of an alias is read, as the completion analyzer reads it: nothing runs, no
`$X` or `@(…)` is evaluated (a word with one has no value).
"""

import dataclasses
import functools
import re
import threading

from xoxo.completion.analyze import Analyzer
from xoxo.completion.contexts import CmdArg, CmdName, Word
from xoxo.completion.sources import Sources

MAX_STEPS = 100

_ANALYZER = Analyzer()
_LOCK = threading.Lock()


@functools.lru_cache(maxsize=64)
def words(text: str) -> tuple[Word, ...] | None:
    """The words of the last command of an alias's ``text``; `()` when it ends in an
    operator (`cd .. &&`: the user's words are the command); None when it ends in
    something else (`ls >`)."""
    with _LOCK:
        ctx = _ANALYZER.analyze(text + " ", len(text) + 1)
    if isinstance(ctx, CmdArg):
        return ctx.argv[:-1]
    if isinstance(ctx, CmdName):
        return ()
    return None


def expand(ctx: CmdArg, sources: Sources) -> CmdArg:
    """``ctx`` with the command's alias replaced by its words, so that it is routed as
    what it expands to; ``ctx`` itself when nothing applies."""
    argv = list(ctx.argv)
    steps = 0
    position = 0
    while position < len(argv) - 1:
        seen: set[str] = set()
        run: list[tuple[str, int]] = []  # (text, number of words) of each expansion
        while steps < MAX_STEPS and position < len(argv) - 1:
            name = argv[position].value
            text = None if name is None else sources.alias_text(name)
            found = None if text is None else words(text)
            if name is None or text is None or found is None or name in seen:
                break
            argv[position : position + 1] = found
            if len(argv) == 1:  # only the word being typed is left
                return ctx
            seen.add(name)
            run.append((text, len(found)))
            steps += 1
        if not run or run[-1][1] == 0 or not _chains(run):
            break
        position += run[-1][1]
    return dataclasses.replace(ctx, argv=tuple(argv))


def inner(ctx: CmdArg, text: str) -> tuple[str, int] | None:
    """The alias text typed so far and its offset in the buffer ``text``, when the word
    is `NAME='TEXT` or `NAME="TEXT` of an `alias` command and the buffer reads the text
    as typed (no escape, no `$`); else None."""
    if ctx.argv[0].value != "alias" or ctx.index < 1 or ctx.value_start <= 0:
        return None
    if ctx.quote not in ("'", '"') or ctx.brace_head is not None or ctx.glob:
        return None
    if ctx.raw:
        return None
    typed = ctx.prefix[ctx.value_start :]
    start = ctx.span.end - len(typed)
    if start < 1 or text[start : ctx.span.end] != typed or text[start - 1] != ctx.quote:
        return None
    return typed, start


def escape(text: str, quote: str) -> str:
    """``text`` as it is written inside ``quote`` (`'` or `"`)."""
    if quote == "'":
        return text.replace("'", "'\\''")
    return re.sub(r"([\\\"$`])", r"\\\1", text)


def _chains(run: list[tuple[str, int]]) -> bool:
    """Whether the word after the last replacement is expanded too: the last text ends
    in a blank, or so does an outer one whose replacement was that last one alone."""
    for index in range(len(run) - 1, -1, -1):
        if run[index][0][-1:] in (" ", "\t"):
            return True
        if index and run[index - 1][1] != 1:
            return False
    return False
