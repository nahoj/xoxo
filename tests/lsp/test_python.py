"""``lsp.python``: jedi's queries over a file shadow, with the real jedi (decision 169)."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.programs import file_text
from xoxo.compiler.file_shadow import FileShadow, file_shadow
from xoxo.config import config
from xoxo.lsp.python import hover
from xoxo.syntax import SourceFile, parse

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
