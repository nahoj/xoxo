"""``lsp.python``: jedi's queries over a file shadow, with the real jedi (decision 169)."""

import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.programs import file_text
from xoxo.compiler.file_shadow import FileShadow, file_shadow
from xoxo.config import config
from xoxo.lsp.python import Here, There, definition, hover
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
    ("r = ![make]\nprint(r¦)", block("r: Result")),
    ('p = p"~/a"\nprint(p¦)', block("p: Path")),
    ('for f in g"*.md":\n    print(f¦)', block("f: str")),
    ("def f(name: str):\n    $ echo @(na¦me)", block("name: str")),
    ("def f(name: str):\n    $ echo @(name¦)", block("name: str")),
    ("l¦s -l", None),
    ("x = $(l¦s)", None),
    ("x = 1 +¦ 2", None),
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


@pytest.mark.parametrize("marked", ["l¦s -l", "x = $(l¦s)", "x = 1 +¦ 2"])
def test_no_definition_of_a_command(marked: str) -> None:
    assert definition_at(marked)[1] == []


def test_definition_with_jedi_off() -> None:
    config.jedi = False
    assert definition_at("x = 1\nprint(x¦)")[1] == []


def test_definition_in_a_file_with_a_path(tmp_path: Path) -> None:
    src = "def f(): pass\nf()"
    found = definition(shadow_of(src), len(src) - 2, str(tmp_path / "t.xo"))
    assert found == [Here(Span(4, 5))]
