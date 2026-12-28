"""``lsp.python``: jedi's queries over a file shadow, with the real jedi."""

import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.programs import file_text
from xoxo.compiler.file_shadow import FileShadow, file_shadow
from xoxo.config import config
from xoxo.lsp.python import (
    Here,
    There,
    definition,
    hover,
    references,
    rename_spans,
    signature,
)
from xoxo.syntax import SourceFile, Span, parse

CURSOR = "¦"


@pytest.fixture(autouse=True)
def fresh() -> Iterator[None]:
    saved = config.jedi, config.completion_timeout
    config.jedi = True
    config.completion_timeout = 30.0  # a cold jedi under load
    yield
    config.jedi, config.completion_timeout = saved


def shadow_of(src: str, sequences: frozenset[str] = frozenset()) -> FileShadow:
    return file_shadow(parse(SourceFile("t", src)), src, lambda name: name in sequences)


def hover_at(marked: str, sequences: frozenset[str] = frozenset()) -> str | None:
    src = marked.replace(CURSOR, "")
    return hover(shadow_of(src, sequences), marked.index(CURSOR), None)


def block(head: str) -> str:
    return f"```python\n{head}\n```"


# (text with the cursor, a fragment the hover must contain, or None for no hover)
ROWS: list[tuple[str, str | None]] = [
    ("out = $(git status)\nprint(ou¦t)", block("out: str")),
    (
        'def greet(name: str, n=1):\n    """Say hello."""\n    return name\ngr¦eet("a")',
        block("def greet(name: str, n=1)") + "\n\nSay hello.",
    ),
    ("import os\nprint(o¦s)", block("module os")),
    ("def f(name: str):\n    g = x => na¦me", block("name: str")),
    ("f = (n=1) => n¦", block("n: int")),
    ("r = ![make]\nprint(r¦)", block("r: Result")),
    ('p = p"~/a"\nprint(p¦)', block("p: Path")),
    ('for f in g"*.md":\n    print(f¦)', block("f: str")),
    ("def f(name: str):\n    $ echo @(na¦me)", block("name: str")),
    ("def f(name: str):\n    $ echo @(name¦)", block("name: str")),
    ("l¦s -l", None),
    ("x = $(l¦s)", None),
    ("x = 1 +¦ 2", None),
    # at a form's start: its placeholder is not a name of the file
    ("x = ¦$(ls)", None),
    ("j = ¦!(make)", None),
    ("print(¦$HOME)", None),
]


@pytest.mark.parametrize(("marked", "expected"), ROWS, ids=[r[0] for r in ROWS])
def test_hover(marked: str, expected: str | None) -> None:
    found = hover_at(marked)
    if expected is None:
        assert found is None
    else:
        assert found is not None
        assert found.startswith(expected)


def test_hover_on_a_variable_that_holds_a_list() -> None:
    found = hover_at("x = $PATH\nprint(x¦)", frozenset({"PATH"}))
    assert found is not None
    assert found.startswith(block("x: list"))


def test_hover_with_jedi_off() -> None:
    config.jedi = False
    assert hover_at("import os\nprint(o¦s)") is None


def test_hover_in_a_stale_shadow() -> None:
    """The shadow of the last text that parsed, spliced with the text now."""
    old = shadow_of("a = 1\nb = a\n")
    new = old.splice("a = 1\nb = a\nc = (\n")
    found = hover(new, new.source.index("a\nc"), None)
    assert found is not None
    assert found.startswith(block("a: int"))


def test_hover_runs_no_module_of_the_directory(tmp_path: Path) -> None:
    """P2: the file's directory is on jedi's path, and a module in it is read, never
    imported."""
    marker = tmp_path / "ran"
    (tmp_path / "trap.py").write_text(f"open({str(marker)!r}, 'w').close()\n")
    src = "import trap\nprint(trap)"
    found = hover(shadow_of(src), len(src) - 1, str(tmp_path / "t.xo"))
    assert found is not None
    assert found.startswith(block("module trap"))
    assert not marker.exists()


def test_file_text_parses() -> None:
    text = file_text(3_000)
    assert 3_000 <= len(text) < 4_000
    assert shadow_of(text).source == text


def spans_of(src: str, needle: str) -> list[Span]:
    """The spans of every occurrence of ``needle`` in ``src``."""
    found, at = [], src.find(needle)
    while at >= 0:
        found.append(Span(at, at + len(needle)))
        at = src.find(needle, at + 1)
    return found


def definition_at(
    marked: str, sequences: frozenset[str] = frozenset(), path: str | None = None
) -> tuple[str, list[Here | There]]:
    src = marked.replace(CURSOR, "")
    return src, definition(shadow_of(src, sequences), marked.index(CURSOR), path)


# (text with the cursor, the offset of the definition's name; its length is the word's)
HERE_ROWS: list[tuple[str, int]] = [
    ("def f(): pass\nf¦()", 4),
    ("x = $(ls)\nprint(x¦)", 0),
    ("x = 1\n$ echo @(x¦)", 0),
    ("def f(name: str):\n    $ echo @(na¦me)", 6),
    ("x = $PATH\nprint(x¦)", 0),
]


@pytest.mark.parametrize(("marked", "start"), HERE_ROWS, ids=[r[0] for r in HERE_ROWS])
def test_definition_in_the_file(marked: str, start: int) -> None:
    src, found = definition_at(marked, frozenset({"PATH"}))
    length = len(re.match(r"\w+", src[start:]).group())  # type: ignore[union-attr]
    assert found == [Here(Span(start, start + length))]


def test_definition_in_another_file() -> None:
    _, found = definition_at("import os\nprint(os.path.jo¦in)")
    assert len(found) == 1
    place = found[0]
    assert isinstance(place, There)
    assert place.path.endswith("path.py")
    assert place.length == len("join")
    assert place.line >= 1


def test_definition_of_a_builtin_is_in_its_stub() -> None:
    _, found = definition_at("pri¦nt(1)")
    assert len(found) == 1
    place = found[0]
    assert isinstance(place, There)
    assert place.path.endswith("builtins.pyi")


@pytest.mark.parametrize("marked", ["l¦s -l", "x = $(l¦s)", "x = 1 +¦ 2", "x = ¦$(ls)"])
def test_no_definition_of_a_command(marked: str) -> None:
    assert definition_at(marked)[1] == []


def test_definition_with_jedi_off() -> None:
    config.jedi = False
    assert definition_at("x = 1\nprint(x¦)")[1] == []


def test_definition_in_a_file_with_a_path(tmp_path: Path) -> None:
    src = "def f(): pass\nf()"
    found = definition(shadow_of(src), len(src) - 2, str(tmp_path / "t.xo"))
    assert found == [Here(Span(4, 5))]


def references_at(
    marked: str, include_declaration: bool = True, path: str | None = None
) -> tuple[str, list[Span]]:
    src = marked.replace(CURSOR, "")
    shadow = shadow_of(src)
    return src, references(shadow, marked.index(CURSOR), path, include_declaration)


def test_references() -> None:
    marked = "x = 1\nprint(x¦)\n$ echo @(x)\ny = x"
    src, found = references_at(marked)
    xs = [Span(at, at + 1) for at in (0, 12, 24, 31)]
    assert {src[at] for at in (0, 12, 24, 31)} == {"x"}
    assert found == xs
    assert references_at(marked, False)[1] == xs[1:]


def test_no_references_of_a_placeholder() -> None:
    assert references_at("x = ¦$(ls)\ny = $(ls)")[1] == []


def test_references_of_a_parameter_used_in_a_command_line() -> None:
    marked = "def f(na¦me):\n    $ echo @(name)\n    return name"
    src, found = references_at(marked)
    assert found == spans_of(src, "name")
    assert references_at(marked, False)[1] == spans_of(src, "name")[1:]


def test_references_of_a_for_target() -> None:
    marked = 'for f¦ in g"*.md":\n    print(f)\n    $ ls @(f)'
    src, found = references_at(marked)
    assert found == [Span(4, 5), *[s for s in spans_of(src, "f") if s.start > 20]]
    assert len(found) == 3
    assert references_at(marked, False)[1] == found[1:]


def test_references_in_a_stale_shadow() -> None:
    old = shadow_of("a = 1\nb = a\n")
    text = "a = 1\nb = a\nc = (a, a\n"
    new = old.splice(text)
    found = references(new, text.index("a\nc"), None, True)
    assert found == [Span(at, at + 1) for at in (0, 10, 17, 20)]


@pytest.mark.parametrize("marked", ["l¦s -l", "x = $(l¦s)"])
def test_no_references_of_a_command(marked: str) -> None:
    assert references_at(marked)[1] == []


GREET = 'def greet(name: str, n=1):\n    """Say hello."""\n\n'


def test_signature_help() -> None:
    marked = GREET + 'greet("a", ¦)'
    src = marked.replace(CURSOR, "")
    (found,) = signature(shadow_of(src), marked.index(CURSOR), None)
    assert found.label == "greet(name: str, n=1)"
    assert found.parameters == ("name: str", "n=1")
    assert found.active == 1
    assert found.documentation == "Say hello."


def test_signature_help_while_the_call_does_not_parse() -> None:
    """The shadow of the full text, spliced with the text cut after the comma."""
    full = GREET + 'greet("a", 2)'
    text = GREET + 'greet("a", '
    shadow = shadow_of(full).splice(text)
    (found,) = signature(shadow, len(text), None)
    assert found.label == "greet(name: str, n=1)"
    assert found.active == 1


def test_signature_help_in_a_region() -> None:
    marked = "$ echo @(len(¦))"
    src = marked.replace(CURSOR, "")
    (found,) = signature(shadow_of(src), marked.index(CURSOR), None)
    assert found.label.startswith("len(")
    assert found.active == 0


@pytest.mark.parametrize("marked", ["x = 1¦", "l¦s -l", "ls -l¦", "x = (1,¦ 2)"])
def test_no_signature_help_outside_a_call(marked: str) -> None:
    src = marked.replace(CURSOR, "")
    assert signature(shadow_of(src), marked.index(CURSOR), None) == []


def test_signature_help_with_jedi_off() -> None:
    config.jedi = False
    marked = GREET + 'greet("a", ¦)'
    src = marked.replace(CURSOR, "")
    assert signature(shadow_of(src), marked.index(CURSOR), None) == []


def rename_at(marked: str) -> tuple[str, list[Span] | str]:
    src = marked.replace(CURSOR, "")
    return src, rename_spans(shadow_of(src), marked.index(CURSOR), None)


@pytest.mark.parametrize(
    ("marked", "word"),
    [
        ("x = 1\nprint(x¦)\n$ echo @(x)\ny = x", "x"),
        ("def fn¦(): pass\nfn()\nz = fn", "fn"),
        ("def f(na¦me):\n    $ echo @(name)\n    return name", "name"),
        ("class C:\n    attr¦ = 1\n\nprint(C.attr)", "attr"),
    ],
)
def test_rename_spans(marked: str, word: str) -> None:
    src, found = rename_at(marked)
    assert found == spans_of(src, word)


@pytest.mark.parametrize(
    ("marked", "reason"),
    [
        ("import o¦s\nprint(os)", "`os` comes from an import"),
        ("from m import x\nprint(x¦)", "`x` comes from an import"),
        ("pri¦nt(1)", "`print` is defined in another file"),
        ("l¦s -l", "no Python name here"),
    ],
)
def test_rename_refused(marked: str, reason: str) -> None:
    assert rename_at(marked)[1] == reason
