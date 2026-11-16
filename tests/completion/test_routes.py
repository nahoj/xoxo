"""Routing (A§13.3) and F7: only the routed provider runs, for every row of the table."""

from collections import Counter
from collections.abc import Iterator
from typing import Any

import pytest

from tests.completion.contexts import CURSOR, P_TABLE, U_TABLE
from tests.fakes import FakeSources
from xoxo.completion import routes
from xoxo.completion.analyze import analyze
from xoxo.completion.contexts import (
    CmdArg,
    CmdName,
    Context,
    EnvAssignVal,
    EnvVar,
    Nothing,
    Py,
    PyStrPath,
    Redir,
    User,
)
from xoxo.completion.providers import carapace
from xoxo.completion.results import ProviderResult

NAMES = ("commands", "env", "users", "python", "paths", "directories", "carapace")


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
            CmdName: (fakes["commands"],),
            Redir: (fakes["paths"],),
            EnvAssignVal: (fakes["paths"],),
            PyStrPath: (fakes["paths"],),
            EnvVar: (fakes["env"],),
            User: (fakes["users"],),
            Py: (fakes["python"],),
            Nothing: (),
        },
    )
    monkeypatch.setattr(
        routes,
        "BUILTIN_SPECS",
        {"cd": fakes["directories"], "pushd": fakes["directories"]},
    )
    monkeypatch.setattr(carapace, "commands", lambda: frozenset({"git", "cd"}))
    return counter


def expected_provider(ctx: Context) -> str | None:
    """The name of the one provider that may answer ``ctx``."""
    match ctx:
        case CmdName():
            return "commands"
        case CmdArg():
            return {"cd": "directories", "pushd": "directories", "git": "carapace"}.get(
                str(ctx.argv[0].value), "paths"
            )
        case Redir() | EnvAssignVal() | PyStrPath():
            return "paths"
        case EnvVar():
            return "env"
        case User():
            return "users"
        case Py():
            return "python"
    return None


def rows() -> Iterator[tuple[str, str]]:
    for row, marked, _ in [*U_TABLE, *P_TABLE]:
        yield row, marked
    for command in ("cd", "pushd", "git", "ls", "$EDITOR", "'git'"):  # arguments
        yield command, f"{command} x{CURSOR}"


ROWS = list(rows())


@pytest.mark.parametrize(("row", "marked"), ROWS, ids=[f"{r}:{m}" for r, m in ROWS])
def test_only_the_routed_provider_runs(
    row: str, marked: str, calls: Counter[str]
) -> None:
    cursor = marked.index(CURSOR)
    ctx = analyze(marked.replace(CURSOR, ""), cursor)
    sources = FakeSources()
    for provider in routes.route(ctx):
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
        User,
        Py,
        PyStrPath,
        Nothing,
    }


# (command, provider), by the precedence of A§13.3: builtin spec > carapace > paths
ARG_ROUTES = [
    ("cd", "directories"),
    ("pushd", "directories"),
    ("git", "carapace"),
    ("ls", "paths"),
    (None, "paths"),
]


@pytest.mark.parametrize(("command", "name"), ARG_ROUTES)
def test_arg_route(command: str | None, name: str, calls: Counter[str]) -> None:
    routes.arg_route(command)(None, FakeSources())
    assert calls == Counter({name: 1})


def test_an_alias_is_routed_as_typed(calls: Counter[str]) -> None:
    """`ll` may stand for `ls -l`, but the route is chosen by the name, not rewritten."""
    ctx = analyze("ll x", 4)
    assert isinstance(ctx, CmdArg)
    sources = FakeSources(commands={"ll": "alias"})
    for provider in routes.route(ctx):
        provider(ctx, sources)
    assert calls == Counter({"paths": 1})


def test_the_real_tables() -> None:
    assert routes.ROUTES[CmdName] == (routes.COMMANDS,)
    assert set(routes.BUILTIN_SPECS) == {"cd", "pushd"}
    assert routes.route(Nothing("x")) == ()
