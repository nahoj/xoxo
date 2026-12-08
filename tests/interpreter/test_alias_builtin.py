"""`alias` and `unalias` over a fake backend with the real compile hook (decision 136)."""

from collections.abc import Callable, Iterator

import pytest

from tests.fakes import FakeBackend
from xoxo.interpreter.aliases import AliasHooks
from xoxo.interpreter.builtins.alias import alias_builtin, unalias_builtin
from xoxo.runtime import Session
from xoxo.runtime.aliases import FunctionAlias, word_alias

Run = tuple[str | None, str | None, int]


@pytest.fixture
def table() -> Iterator[tuple[FakeBackend, Callable[..., Run], Callable[..., Run]]]:
    backend = FakeBackend()
    session = Session(backend, {})
    hooks = AliasHooks(session)
    backend.set_alias_hooks(hooks.compile, hooks.report)
    backend.builtins["cd"] = lambda args: (None, None, 0)
    try:
        yield (
            backend,
            lambda *args: alias_builtin(backend, list(args)),
            lambda *args: unalias_builtin(backend, list(args)),
        )
    finally:
        session.close()


def test_a_definition_defines_the_alias(table) -> None:  # type: ignore[no-untyped-def]
    backend, alias, _ = table
    assert alias("ll=ls -la") == (None, None, 0)
    entry = backend.alias("ll")
    assert entry is not None and str(entry) == "ls -la"


def test_an_empty_text_is_the_empty_text_error(table) -> None:  # type: ignore[no-untyped-def]
    backend, alias, _ = table
    out, err, status = alias("ll=")
    assert (out, status) == (None, 1)
    assert err is not None and "an alias needs a command" in err
    assert "<alias ll>" in err
    assert backend.alias("ll") is None


def test_the_other_arguments_are_still_done(table) -> None:  # type: ignore[no-untyped-def]
    backend, alias, _ = table
    out, err, status = alias("a=x", "b=")
    assert (out, status) == (None, 1)
    assert err is not None and "<alias b>" in err
    assert backend.alias("a") is not None and backend.alias("b") is None


def test_a_bad_name(table) -> None:  # type: ignore[no-untyped-def]
    backend, alias, _ = table
    assert alias("=x") == (None, "alias: : invalid alias name\n", 1)
    assert alias("a/b=x")[2] == 1
    assert backend.alias_entries() == {}


def test_a_name_may_start_with_a_dash_after_double_dash(table) -> None:  # type: ignore[no-untyped-def]
    backend, alias, _ = table
    assert alias("--", "-=cd -") == (None, None, 0)
    assert alias("..=cd ..", "l.=ls -d .*")[2] == 0
    assert sorted(backend.alias_entries()) == ["-", "..", "l."]
    out, _, _ = alias()
    assert out is not None and "alias -- -='cd -'\n" in out


def test_the_listing_is_sorted_and_quotes_a_single_quote(table) -> None:  # type: ignore[no-untyped-def]
    backend, alias, _ = table
    alias("zz=echo 'q'", "aa=ls")
    backend.aliases["lst"] = word_alias("lst", ["ls", "$HOME"], "ls '$HOME'")
    backend.aliases["fn"] = FunctionAlias("fn", lambda args, redirected: 0)
    expected = (
        "alias aa='ls'\n"
        "# fn: a Python function\n"
        "alias lst='ls '\\''$HOME'\\'''\n"
        "alias zz='echo '\\''q'\\'''\n"
    )
    assert alias() == (expected, None, 0)
    assert alias("-p") == (expected, None, 0)


def test_empty_table_prints_nothing(table) -> None:  # type: ignore[no-untyped-def]
    _, alias, _ = table
    assert alias() == (None, None, 0)


def test_lookup_prints_the_definition_and_reports_the_unknown(table) -> None:  # type: ignore[no-untyped-def]
    _, alias, _ = table
    alias("ll=ls -la")
    assert alias("ll", "nope") == ("alias ll='ls -la'\n", "alias: nope: not found\n", 1)


def test_options(table) -> None:  # type: ignore[no-untyped-def]
    _, alias, _ = table
    out, err, status = alias("-x")
    assert (out, status) == (None, 2)
    assert err is not None and err.startswith(
        "alias: -x: invalid option\nalias: usage:"
    )


def test_unalias(table) -> None:  # type: ignore[no-untyped-def]
    backend, alias, unalias = table
    alias("ll=ls -la", "gs=git status")
    assert unalias("ll") == (None, None, 0)
    assert sorted(backend.alias_entries()) == ["gs"]
    assert unalias("nope", "gs") == (None, "unalias: nope: not found\n", 1)
    assert backend.alias_entries() == {}


def test_unalias_refuses_a_builtin(table) -> None:  # type: ignore[no-untyped-def]
    backend, _, unalias = table
    assert unalias("cd") == (None, "unalias: cd: a builtin\n", 1)
    assert "cd" in backend.builtins


@pytest.mark.parametrize("args", [("-a",), ("-x", "ll"), ()])
def test_unalias_options_and_no_name_are_status_2(table, args) -> None:  # type: ignore[no-untyped-def]
    _, _, unalias = table
    out, err, status = unalias(*args)
    assert (out, status) == (None, 2)
    assert err is not None and "usage: unalias" in err


def test_brackets_are_allowed_in_a_name(table) -> None:  # type: ignore[no-untyped-def]
    backend, alias, _ = table
    assert alias("[=/usr/bin/test", "]]=x") == (None, None, 0)
    assert backend.alias("[") is not None and backend.alias("]]") is not None


def test_any_file_name_is_a_name(table) -> None:  # type: ignore[no-untyped-def]
    backend, alias, _ = table
    assert alias("a b=x", "$x=y", "{=z", "a=echo b=c") == (None, None, 0)
    assert backend.alias("a b") is not None and backend.alias("a") is not None
