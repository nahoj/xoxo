"""The documentation's generated files (`gen_docs.py`, `gen_api.py`) and links."""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from types import ModuleType

ROOT = Path(__file__).resolve().parent.parent
COMMAND = "uv run python tools/gen_docs.py"


def _load_tool(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # where `dataclass` looks its annotations up
    spec.loader.exec_module(module)
    return module


gen = _load_tool("gen_docs")
site = _load_tool("build_site")
api = _load_tool("gen_api")


def test_the_toml_is_sound() -> None:
    data = gen.load()
    assert gen.validate(data) == []
    assert data["row"], "no rows"


@pytest.mark.parametrize("name", sorted(gen.OUTPUTS))
def test_generated_file_is_current(name: str) -> None:
    expected = gen.render_all()[name]
    actual = (ROOT / name).read_text(encoding="utf-8")
    assert actual == expected, f"{name} is stale: run `{COMMAND}`"


def _bad(row_change: dict[str, object]) -> list[str]:
    data = gen.load()
    data["row"] = [{**data["row"][0], **row_change}]
    return [e for e in gen.validate(data) if e.startswith("row 0")]


@pytest.mark.parametrize(
    "change, fragment",
    [
        ({"reasons": ["fun"]}, "unknown reason"),
        ({"reasons": []}, "at least one"),
        ({"status": "soon"}, "unknown status"),
        ({"domain": "nowhere"}, "unknown domain"),
        ({"decisions": ["x"]}, "list of numbers"),
        ({"colour": "red"}, "unknown keys"),
        ({"xoxo": ""}, "non-empty"),
    ],
)
def test_validation_rejects(change: dict[str, object], fragment: str) -> None:
    assert any(fragment in e for e in _bad(change)), _bad(change)


def test_a_missing_field_is_reported() -> None:
    data = gen.load()
    del data["row"][0]["reasons"]
    assert any("missing reasons" in e for e in gen.validate(data))


class _Scripts(HTMLParser):
    """The page's script elements by id, and a count of unclosed tags."""

    def __init__(self) -> None:
        super().__init__()
        self.scripts: dict[str, str] = {}
        self._id: str | None = None
        self.has_style = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script":
            self._id = dict(attrs).get("id") or ""
            self.scripts.setdefault(self._id, "")
        if tag == "style":
            self.has_style = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._id = None

    def handle_data(self, data: str) -> None:
        if self._id is not None:
            self.scripts[self._id] += data


def test_html_parses_and_carries_every_row() -> None:
    text = (ROOT / "docs" / "language" / "differences_from_xonsh.g.html").read_text(
        encoding="utf-8"
    )
    parser = _Scripts()
    parser.feed(text)
    parser.close()
    assert parser.has_style
    payload = json.loads(parser.scripts["data"])
    toml_rows = gen.load()["row"]
    assert [r["xoxo"] for r in payload["rows"]] == [r["xoxo"] for r in toml_rows]
    assert not re.search(r"""(?:src|href)=["']https?:""", text), (
        "the page must not use the network"
    )


# --- the Python API page -------------------------------------------------------------


def test_the_api_page_is_current() -> None:
    actual = (ROOT / api.OUTPUT).read_text(encoding="utf-8")
    assert actual == api.render(), f"{api.OUTPUT} is stale: run `{api.COMMAND}`"
    assert "decision" not in actual


def _section(body: str) -> str:
    source = f'class C:\n    """A class."""\n\n{body}'
    return str(api.render_class(source, "C", "`C`", "How."))


@pytest.mark.parametrize(
    "body, expected",
    [
        pytest.param(
            '''    a: int\n    """An attribute."""\n''',
            "### `a`: `int`\n\nAn attribute.",
            id="attribute",
        ),
        pytest.param(
            '''    @property\n    def p(self) -> str:\n        """A property."""\n''',
            "### `p`: `str`\n\nA property.",
            id="property",
        ),
        pytest.param(
            """    def m(self, x: str | None = None, *a, k=1) -> object:\n"""
            '''        """A method."""\n''',
            "### `m(x: str | None = None, *a, k=1)` → `object`\n\nA method.",
            id="method",
        ),
        pytest.param(
            """    @contextmanager\n    def w(self, **k: int) -> Iterator[int]:\n"""
            '''        """A block."""\n''',
            "### `w(**k: int)`\n\nA block.",
            id="context-manager",
        ),
        pytest.param(
            '''    a: int\n    """One\n    two.\n\n    - an ``item``\n'''
            '''      of two lines\n    - another\n    """\n''',
            "### `a`: `int`\n\nOne two.\n\n- an `item` of two lines\n- another",
            id="hard-wrapped",
        ),
        pytest.param(
            '''    a: int\n    """Text:\n\n    ```xoxo\n    if x:\n'''
            '''        ``y``\n\n    z\n    ```\n    """\n''',
            "### `a`: `int`\n\nText:\n\n```xoxo\nif x:\n    ``y``\n\nz\n```",
            id="fence",
        ),
        pytest.param(
            """    _a: int\n\n    def __init__(self) -> None: ...\n\n"""
            """    def _m(self) -> None: ...\n""",
            "",
            id="private",
        ),
    ],
)
def test_api_section(body: str, expected: str) -> None:
    head = "## `C`\n\nHow.\n\nA class."
    assert _section(body) == (f"{head}\n\n{expected}" if expected else head)


def test_api_refuses_a_missing_docstring() -> None:
    with pytest.raises(api.UndocumentedError, match=r"C\.a has no docstring"):
        _section("    a: int\n")


# --- links ---------------------------------------------------------------------------

_FENCE = re.compile(r"^(```|~~~)")
_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def _prose(path: Path) -> list[str]:
    """The lines of a Markdown file outside fenced code blocks."""
    lines: list[str] = []
    fenced = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if _FENCE.match(line.strip()):
            fenced = not fenced
            continue
        if not fenced:
            lines.append(line)
    return lines


def anchors(path: Path) -> set[str]:
    seen: dict[str, int] = {}
    found: set[str] = set()
    for line in _prose(path):
        m = _HEADING.match(line)
        if not m:
            continue
        slug = site.slug(m.group(2))
        n = seen.get(slug, 0)
        seen[slug] = n + 1
        found.add(slug if n == 0 else f"{slug}-{n}")
    return found


def link_errors(path: Path) -> list[str]:
    errors: list[str] = []
    for line in _prose(path):
        line = re.sub(r"`[^`]*`", "", line)  # a link inside a code span is an example
        for target in _LINK.findall(line):
            if re.match(r"[a-z][a-z0-9+.-]*:", target):  # http:, mailto:
                continue
            name, _, fragment = target.partition("#")
            dest = (path.parent / name).resolve() if name else path
            if not dest.exists():
                errors.append(f"{path.name}: {target}: no such file")
            elif fragment and dest.suffix == ".md" and fragment not in anchors(dest):
                errors.append(f"{path.name}: {target}: no such heading")
    return errors


def _doc_files() -> list[Path]:
    return [
        ROOT / "README.md",
        *sorted((ROOT / "docs").glob("**/*.md")),
    ]


@pytest.mark.parametrize("path", _doc_files(), ids=lambda p: p.name)
def test_relative_links_resolve(path: Path) -> None:
    assert link_errors(path) == []


@pytest.mark.parametrize(
    "heading, slug",
    [
        ("Things to unlearn", "things-to-unlearn"),
        ("1. Things to unlearn", "1-things-to-unlearn"),
        ("`config` fields", "config-fields"),
        ("Words and strings (U side)", "words-and-strings-u-side"),
        ("Modes: how a line is read", "modes-how-a-line-is-read"),
        ("The [open] case", "the-open-case"),
    ],
)
def test_slug_follows_github(heading: str, slug: str) -> None:
    assert site.slug(heading) == slug


def test_link_check_finds_dangling_links(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text(
        "# A\n\n[x](b.md) [y](#nope) [z](#a) [w](b.md#b) [v](b.md#c) [u](gone.md) ![i](gone.gif) `[no](c.md)`\n"
    )
    (tmp_path / "b.md").write_text("# B\n")
    assert link_errors(tmp_path / "a.md") == [
        "a.md: #nope: no such heading",
        "a.md: b.md#c: no such heading",
        "a.md: gone.md: no such file",
        "a.md: gone.gif: no such file",
    ]


def _pages() -> list[Path]:
    return sorted((ROOT / "docs").glob("*.md"))


def test_every_page_of_the_index_exists_and_is_listed() -> None:
    index = (ROOT / "docs" / "index.md").read_text(encoding="utf-8")
    for page in _pages():
        if page.name != "index.md":
            assert f"]({page.name})" in index, f"{page.name} is not in docs/index.md"


def test_status_stays_short() -> None:
    lines = (ROOT / "project/STATUS.md").read_text(encoding="utf-8").splitlines()
    assert len(lines) <= 15, f"STATUS.md has {len(lines)} lines, the limit is 15"


def test_keywords_paragraph_is_the_statement_keywords() -> None:
    from xoxo.syntax.keywords import SOFT_STATEMENT_KEYWORDS, STATEMENT_KEYWORDS

    text = (ROOT / "docs/language/reference.md").read_text(encoding="utf-8")
    paragraph = next(p for p in text.splitlines() if p.startswith("**Keywords.**"))
    listed = paragraph.split("`False`", 1)[1].split("`yield`", 1)[0]
    words = {"False", "yield"} | set(re.findall(r"`(\w+)`", listed))
    assert words == STATEMENT_KEYWORDS
    soft = paragraph.split("soft keywords", 1)[1]  # listed apart
    assert set(re.findall(r"`(\w+)`", soft)) == SOFT_STATEMENT_KEYWORDS


def test_site_builds(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    site.build(tmp_path)
    assert capsys.readouterr().err == ""  # no unknown language
    page = (tmp_path / "language" / "tour.html").read_text(encoding="utf-8")
    assert 'href="reference.html#model"' in page
    assert '<span class="x-u-command">ls</span>' in page


def test_session_marks_typed_lines() -> None:
    out = site.session_html("$ for f in fs:\n      $ ls\nout\n  not typed\n")
    lines = out.splitlines()
    assert lines[0].startswith(
        '<span class="gp">$</span> <span class="x-p-keyword">for'
    )
    assert '<span class="x-u-command">ls</span>' in lines[1]
    assert lines[2:] == [
        '<span class="go">out</span>',
        '<span class="go">  not typed</span>',
    ]
