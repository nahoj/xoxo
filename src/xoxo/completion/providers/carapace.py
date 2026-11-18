"""Arguments from carapace (ARCHITECTURE.md §13.4).

`carapace CMD export CMD ARGV… PREFIX` in a subprocess, with the words as the user
typed them, decoded, in the session's directory and environment, with no stdin. Its
values are whole words, unquoted (an `--opt=` value comes back as `--opt=value`), in
the order it wants them shown. A timeout or a failure is a marker, never an error; so
is a missing binary.
"""

import json
import shutil
import subprocess
from collections.abc import Mapping
from typing import Any

from xoxo.completion.contexts import CmdArg
from xoxo.completion.results import Candidate, ProviderResult
from xoxo.completion.sources import Sources
from xoxo.config import config

TIMED_OUT = "carapace: timed out"
FAILED = "carapace: failed"


def executable(sources: Sources) -> str | None:
    """The carapace binary on the session's `$PATH`, unless the user turned it off or
    it is missing."""
    if not config.carapace:
        return None
    return shutil.which("carapace", path=sources.child_env().get("PATH", ""))


_LISTS: dict[str, frozenset[str]] = {}  # per binary: what it lists does not change


def _read_list(binary: str, sources: Sources) -> frozenset[str]:
    """The commands carapace has a completer for. Raises when it cannot say, which is
    not remembered."""
    if binary not in _LISTS:
        done = _run([binary, "--list"], cwd=None, env=sources.child_env())
        _LISTS[binary] = frozenset(json.loads(done.stdout))
    return _LISTS[binary]


def commands(sources: Sources) -> frozenset[str]:
    """The commands that carapace completes: read once per binary (the warm-up does
    it); empty when carapace is off, missing or fails (it is then asked again later)."""
    binary = executable(sources)
    if binary is None:
        return frozenset()
    try:
        return _read_list(binary, sources)
    except (OSError, subprocess.SubprocessError, ValueError):
        return frozenset()


def provide(ctx: CmdArg, sources: Sources) -> ProviderResult:
    """The values carapace offers for the word being typed."""
    binary = executable(sources)
    if binary is None:
        return ProviderResult(marker="carapace: not available")
    words = [word.value for word in ctx.argv]  # the last is the one being typed
    if None in words:
        return ProviderResult(
            marker="carapace: not asked about a word with `$` or `@(`"
        )
    command, *arguments = (str(word) for word in words)
    argv = [binary, command, "export", command, *arguments]
    env = dict(sources.child_env())
    prefix = str(arguments[-1]) if arguments else ""
    smart = bool(prefix) and prefix == prefix.lower()
    if smart:  # carapace's own case-insensitive matching, for file names (A§13.6)
        env["CARAPACE_MATCH"] = "1"
    try:
        done = _run(argv, cwd=sources.cwd(), env=env)
        document = json.loads(done.stdout)
        return _result(document, prefix if smart else None)
    except subprocess.TimeoutExpired:
        return ProviderResult(marker=TIMED_OUT)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return ProviderResult(marker=FAILED)


def _run(
    argv: list[str], *, cwd: str | None, env: Mapping[str, str]
) -> "subprocess.CompletedProcess[str]":
    """Run carapace; ``subprocess`` kills and reaps the child when the time is up."""
    return subprocess.run(
        argv,
        stdin=subprocess.DEVNULL,
        env=dict(env),
        capture_output=True,
        text=True,
        timeout=config.completion_timeout,
        check=True,
        cwd=cwd,
    )


_FILE_TAGS = ("files", "directories")


def _sorted_file_lists(values: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The values in carapace's order, except that each run of one file tag is sorted
    by the key of A§13.6 (`cat ~/⇥` came by codepoint, `cd ~/⇥` by casefold): the
    other tags keep the order carapace chose, which may mean something."""
    out: list[dict[str, Any]] = []
    run: list[dict[str, Any]] = []

    def flush() -> None:
        run.sort(key=_path_key)
        out.extend(run)
        run.clear()

    for value in values:
        if run and value.get("tag") != run[0].get("tag"):
            flush()
        if _is_file(value):
            run.append(value)
        else:
            flush()
            out.append(value)
    flush()
    return out


def _path_key(value: dict[str, Any]) -> tuple[bool, str, str]:
    name = str(value["value"])
    return name.startswith(("_", ".")), name.casefold(), name


def _is_file(value: dict[str, Any]) -> bool:
    return str(value.get("tag", "")).startswith(_FILE_TAGS)


def _result(
    document: dict[str, Any], smart_prefix: str | None = None
) -> ProviderResult:
    """The candidates of carapace's JSON document, or its messages when it has none.

    With ``smart_prefix`` (a prefix with no uppercase letter, which carapace matched
    case-insensitively) a value whose case differs from it is kept only when it is a
    file, and then marked ``caseless`` so that ``rank`` puts it after the exact ones."""
    nospace = document.get("nospace") or ""
    values = _sorted_file_lists(document["values"])
    if smart_prefix is not None:
        values = [
            value
            for value in values
            if _is_file(value)
            or not str(value["value"]).casefold().startswith(smart_prefix)
            or str(value["value"]).startswith(smart_prefix)
        ]
    found = tuple(
        Candidate(
            value["value"],
            "value",
            value.get("description", ""),
            value.get("display") if value.get("display") != value["value"] else None,
            nospace=value["value"][-1:] in nospace
            if isinstance(nospace, str)
            else bool(nospace),
            caseless=smart_prefix is not None and _is_file(value),
        )
        for value in values
        if value["value"]
    )
    messages = [str(m) for m in document.get("messages") or []]
    if not found and messages:
        return ProviderResult(marker="carapace: " + "; ".join(messages))
    return ProviderResult(found, ordered=bool(found))
