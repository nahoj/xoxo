"""Expansion of an alias's arguments for completion (decision 174)."""

import pytest

from tests.fakes import FakeSources
from xoxo.completion import aliases
from xoxo.completion.analyze import analyze
from xoxo.completion.contexts import CmdArg

# (aliases, buffer, the `argv` values `expand` gives: None is a word with a substitution)
TABLE: list[tuple[dict[str, str], str, tuple[str | None, ...]]] = [
    ({"ll": "ls -l"}, "ll -", ("ls", "-l", "-")),
    ({"ls": "ls --color=auto"}, "ls -", ("ls", "--color=auto", "-")),
    ({"sudo": "sudo ", "ll": "ls -l"}, "sudo ll ", ("sudo", "ls", "-l", "")),
    ({"s": "sudo", "ll": "ls -l"}, "s ll ", ("sudo", "ll", "")),
    ({"g": "git log | less"}, "g ", ("less", "")),
    ({"up": "cd .. &&"}, "up ls -", ("ls", "-")),
    ({"up": "cd .. &&"}, "up ", ("up", "")),
    ({"e": "echo $HOME"}, "e ", ("echo", None, "")),
    ({"x": "ls >"}, "x ", ("x", "")),
    ({}, "f ", ("f", "")),  # a function alias or no alias
    ({"t": "s ", "s": "echo S", "ll": "ls -l"}, "t ll ", ("echo", "S", "ls", "-l", "")),
    ({"a": "a"}, "a ", ("a", "")),  # each name once
    ({"a": "b", "b": "a"}, "a ", ("a", "")),
]


@pytest.mark.parametrize(
    ("table", "buffer", "argv"), TABLE, ids=[f"{b!r} {sorted(t)}" for t, b, _ in TABLE]
)
def test_expand(
    table: dict[str, str], buffer: str, argv: tuple[str | None, ...]
) -> None:
    ctx = analyze(buffer, len(buffer))
    assert isinstance(ctx, CmdArg)
    expanded = aliases.expand(ctx, FakeSources(aliases=table))
    assert tuple(w.value for w in expanded.argv) == argv
    assert (expanded.prefix, expanded.span) == (ctx.prefix, ctx.span)
