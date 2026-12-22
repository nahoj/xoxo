"""Routing and F7: only the routed provider runs, for every row of the table."""

from collections import Counter
from collections.abc import Iterator
from typing import Any

import pytest

from tests.completion.contexts import CURSOR, P_TABLE, U_TABLE
from tests.fakes import FakeSources
from xoxo.completion import aliases, routes
from xoxo.completion.analyze import analyze
from xoxo.completion.contexts import (
    CaptureFlags,
    CmdArg,
    CmdName,
    Context,
    EnvAssignVal,
    EnvVar,
    ExportName,
    Expr,
    GlobQualifiers,
    Nothing,
    Program,
    Py,
    PyStrPath,
    Redir,
    User,
)
from xoxo.completion.providers import carapace
from xoxo.completion.results import ProviderResult

NAMES = (
    "commands", "env", "users", "python", "paths", "directories", "executables",
    "carapace", "flags", "jedi", "exported", "programs", "qualifiers",
)  # fmt: skip


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> Counter[str]:
    """The providers replaced by fakes that count their calls."""
    counter: Counter[str] = Counter()

    def fake(name: str) -> routes.Provider:
        def provide(ctx: Context, sources: Any) -> ProviderResult:
            counter[name] += 1
            return ProviderResult()

        return provide

    fakes = {name: fake(name) for name in NAMES}
    for name in NAMES:
        monkeypatch.setattr(routes, name.upper(), fakes[name])
    monkeypatch.setattr(
        routes,
        "ROUTES",
        {
            CmdName: fakes["commands"],
            Redir: fakes["paths"],
            EnvAssignVal: fakes["paths"],
            PyStrPath: fakes["paths"],
            EnvVar: fakes["env"],
            ExportName: fakes["exported"],
            User: fakes["users"],
            Program: fakes["programs"],
            CaptureFlags: fakes["flags"],
            GlobQualifiers: fakes["qualifiers"],
            Py: fakes["python"],
            Nothing: None,
        },
    )
    monkeypatch.setattr(
        routes,
        "BUILTIN_SPECS",
        {"cd": fakes["directories"], "pushd": fakes["directories"]},
    )
    monkeypatch.setattr(carapace, "commands", lambda _s: frozenset({"git", "cd"}))
    return counter


def expected_provider(ctx: Context) -> str | None:
    """The name of the one provider that may answer ``ctx`` (as a table)."""
    match ctx:
        case CmdName():
            return "executables" if "/" in ctx.prefix else "commands"
        case CmdArg():
            command = str(ctx.argv[0].value)
            if command in ("cd", "pushd"):
                return "directories"
            if (
                ctx.raw
                or ctx.brace_head is not None
                or (ctx.prefix.startswith("~") and not ctx.word.tilde)
            ):
                return "paths"  # carapace cannot read the word as typed
            return "carapace" if command == "git" else "paths"
        case Redir() | EnvAssignVal() | PyStrPath():
            return "paths"
        case EnvVar():
            return "env"
        case ExportName():
            return "exported"
        case User():
            return "users"
        case Program():
            return "programs"
        case CaptureFlags():
            return "flags"
        case GlobQualifiers():
            return "qualifiers"
        case Py():
            return "jedi" if isinstance(ctx.base, Expr) else "python"
    return None


def rows() -> Iterator[tuple[str, str]]:
    for row, marked, _ in [*U_TABLE, *P_TABLE]:
        yield row, marked
    for command in ("cd", "pushd", "git", "ls", "$EDITOR", "'git'"):  # arguments
        yield command, f"{command} x{CURSOR}"
    for text in (
        "git $HOME/x", "git ${HOME}/x", "git \\~/x", "git '~'/x", "git ~/x", "git x/y",
        "cd $HOME/", "ls $HOME/x", "git --a=$HOME/x", "git @(x)/y", "git $(x)/y",
        "./run", "~/bin/x", ".venv/bin/py", "$HOME/bin/x", "'my dir/x", "ls | ./x",
        "FOO=1 ./x", "ls x/y", "git add src/{co", "git {a,b", "cd src/{co", "pushd {a,b",
    ):  # fmt: skip
        yield text, text + CURSOR


ROWS = list(rows())


@pytest.mark.parametrize(("row", "marked"), ROWS, ids=[f"{r}:{m}" for r, m in ROWS])
def test_only_the_routed_provider_runs(
    row: str, marked: str, calls: Counter[str]
) -> None:
    cursor = marked.index(CURSOR)
    ctx = analyze(marked.replace(CURSOR, ""), cursor)
    sources = FakeSources()
    if provider := routes.route(ctx, sources):
        provider(ctx, sources)
    expected = expected_provider(ctx)
    assert calls == (Counter() if expected is None else Counter({expected: 1}))


def test_every_kind_of_context_is_in_the_table() -> None:
    kinds = set()
    for _, marked in ROWS:
        kinds.add(type(analyze(marked.replace(CURSOR, ""), marked.index(CURSOR))))
    assert kinds == {
        CmdName,
        CmdArg,
        Redir,
        EnvAssignVal,
        EnvVar,
        ExportName,
        User,
        Program,
        CaptureFlags,
        GlobQualifiers,
        Py,
        PyStrPath,
        Nothing,
    }


def test_an_alias_is_routed_as_typed(calls: Counter[str]) -> None:
    """`ll` may stand for `ls -l`, but the route is chosen by the name, not rewritten."""
    ctx = analyze("ll x", 4)
    assert isinstance(ctx, CmdArg)
    sources = FakeSources(commands={"ll": "alias"})
    provider = routes.route(ctx, sources)
    assert provider is not None
    provider(ctx, sources)
    assert calls == Counter({"paths": 1})


def test_the_real_tables() -> None:
    assert routes.ROUTES[CmdName] is routes.COMMANDS
    assert set(routes.BUILTIN_SPECS) == {"cd", "pushd"}
    assert routes.route(Nothing("x"), FakeSources()) is None


def test_an_alias_is_routed_by_what_it_expands_to(calls: Counter[str]) -> None:
    sources = FakeSources(aliases={"c": "cd", "g": "git"})
    for buffer, expected in (
        ("c ", "directories"),
        ("g ", "carapace"),
        ("h ", "paths"),
    ):
        ctx = analyze(buffer, len(buffer))
        assert isinstance(ctx, CmdArg)
        provider = routes.route(aliases.expand(ctx, sources), sources)
        assert provider is not None
        provider(ctx, sources)
        assert calls == Counter({expected: 1})
        calls.clear()
