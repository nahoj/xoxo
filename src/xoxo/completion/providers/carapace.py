"""Arguments from carapace (ARCHITECTURE.md §13.4).

`carapace CMD export CMD ARGV… PREFIX` in a subprocess, with the words as the user
typed them, decoded. Its values are whole words, unquoted (an `--opt=` value comes back
as `--opt=value`), in the order it wants them shown. A timeout or a failure is a
marker, never an error; so is a missing binary.
"""

import json
import shutil
import subprocess
from functools import cache
from typing import Any

from xoxo.completion.contexts import CmdArg
from xoxo.completion.results import Candidate, ProviderResult
from xoxo.completion.sources import Sources
from xoxo.config import config

TIMED_OUT = "carapace: timed out"
FAILED = "carapace: failed"


def executable() -> str | None:
    """The carapace binary, unless the user turned it off or it is missing."""
    return shutil.which("carapace") if config.carapace else None


@cache
def _read_list(binary: str) -> frozenset[str]:
    """The commands carapace has a completer for. Raises when it cannot say, which
    ``cache`` does not remember."""
    done = _run([binary, "--list"], cwd=None)
    return frozenset(json.loads(done.stdout))


def commands() -> frozenset[str]:
    """The commands that carapace completes: read once (the warm-up does it); empty
    when carapace is off, missing or fails (it is then asked again later)."""
    binary = executable()
    if binary is None:
        return frozenset()
    try:
        return _read_list(binary)
    except (OSError, subprocess.SubprocessError, ValueError):
        return frozenset()


def provide(ctx: CmdArg, sources: Sources) -> ProviderResult:
    """The values carapace offers for the word being typed."""
    binary = executable()
    if binary is None:
        return ProviderResult(marker="carapace: not available")
    words = [word.value for word in ctx.argv]  # the last is the one being typed
    if None in words:
        return ProviderResult(
            marker="carapace: not asked about a word with `$` or `@(`"
        )
    command, *arguments = (str(word) for word in words)
    argv = [binary, command, "export", command, *arguments]
    try:
        document = json.loads(_run(argv, cwd=sources.cwd()).stdout)
        return _result(document)
    except subprocess.TimeoutExpired:
        return ProviderResult(marker=TIMED_OUT)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return ProviderResult(marker=FAILED)


def _run(argv: list[str], *, cwd: str | None) -> "subprocess.CompletedProcess[str]":
    """Run carapace; ``subprocess`` kills and reaps the child when the time is up."""
    return subprocess.run(
        argv,
        capture_output=True,
        text=True,
        timeout=config.completion_timeout,
        check=True,
        cwd=cwd,
    )


def _result(document: dict[str, Any]) -> ProviderResult:
    """The candidates of carapace's JSON document, or its messages when it has none."""
    nospace = document.get("nospace") or ""
    found = tuple(
        Candidate(
            value["value"],
            "value",
            value.get("description", ""),
            value.get("display") if value.get("display") != value["value"] else None,
            nospace=value["value"][-1:] in nospace
            if isinstance(nospace, str)
            else bool(nospace),
        )
        for value in document["values"]
        if value["value"]
    )
    messages = [str(m) for m in document.get("messages") or []]
    if not found and messages:
        return ProviderResult(marker="carapace: " + "; ".join(messages))
    return ProviderResult(found, ordered=bool(found))
