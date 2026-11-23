"""The documentation's generated files and links (ARCHITECTURE.md section 16.1)."""

from __future__ import annotations

import importlib.util
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from types import ModuleType

ROOT = Path(__file__).resolve().parent.parent
COMMAND = "uv run python tools/gen_docs.py"


def _load_generator() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "gen_docs", ROOT / "tools" / "gen_docs.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gen = _load_generator()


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
        ({"tag": "boss"}, "unknown tag"),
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
    text = (ROOT / "docs" / "differences_from_xonsh.g.html").read_text(encoding="utf-8")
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


# --- links ---------------------------------------------------------------------------

_FENCE = re.compile(r"^(```|~~~)")
_LINK = re.compile(r"(?<!\!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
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


def _slug(heading: str) -> str:
    """GitHub's anchor for a heading: lower case, punctuation dropped, spaces to hyphens."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)  # a link keeps its text
    text = text.replace("`", "").replace("*", "")
    text = re.sub(r"<[^>]+>", "", text).strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def anchors(path: Path) -> set[str]:
    seen: dict[str, int] = {}
    found: set[str] = set()
    for line in _prose(path):
        m = _HEADING.match(line)
        if not m:
            continue
        slug = _slug(m.group(2))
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
        *sorted((ROOT / "docs").glob("*.md")),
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
    assert _slug(heading) == slug


def test_link_check_finds_dangling_links(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text(
        "# A\n\n[x](b.md) [y](#nope) [z](#a) [w](b.md#b) [v](b.md#c) [u](gone.md) `[no](c.md)`\n"
    )
    (tmp_path / "b.md").write_text("# B\n")
    assert link_errors(tmp_path / "a.md") == [
        "a.md: #nope: no such heading",
        "a.md: b.md#c: no such heading",
        "a.md: gone.md: no such file",
    ]


# --- tags ----------------------------------------------------------------------------

TAGS = frozenset(gen.TAGS)
_TAG_END = re.compile(r"\s\[([a-z][a-z-]*)\]\s*$")


def tag_of(heading: str) -> str | None:
    """The tag a heading ends with (``Words [agent]`` gives ``agent``), or None."""
    m = _TAG_END.search(heading)
    return m.group(1) if m else None


def tag_errors(path: Path) -> list[str]:
    """Headings of level 3 and table rows (a last cell that is a bracketed word) whose
    tag is not one of `gen.TAGS`."""
    errors: list[str] = []
    for line in _prose(path):
        m = _HEADING.match(line)
        if m and len(m.group(1)) == 3:
            tag = tag_of(m.group(2))
            if tag is not None and tag not in TAGS:
                errors.append(f"{path.name}: {m.group(2)!r}: unknown tag [{tag}]")
        elif line.startswith("|") and line.rstrip().endswith("|"):
            last = line.rstrip()[:-1].rsplit("|", 1)[-1].strip()
            if re.fullmatch(r"\[[a-z][a-z-]*\]", last) and last[1:-1] not in TAGS:
                errors.append(f"{path.name}: {line[:40]!r}: unknown tag {last}")
    return errors


def _pages() -> list[Path]:
    return sorted((ROOT / "docs").glob("*.md"))


@pytest.mark.parametrize("path", _pages(), ids=lambda p: p.name)
def test_tags_are_known(path: Path) -> None:
    assert tag_errors(path) == []


def test_every_page_of_the_index_exists_and_is_listed() -> None:
    index = (ROOT / "docs" / "README.md").read_text(encoding="utf-8")
    for page in _pages():
        if page.name != "README.md":
            assert f"]({page.name})" in index, f"{page.name} is not in docs/README.md"


@pytest.mark.parametrize(
    "text, errors",
    [
        ("### Words [agent]\n", []),
        ("### Words\n", []),
        ("### Words [PO-via-agent]\n", []),
        ("### Words [provisional]\n", []),
        ("### Words [agnet]\n", ["unknown tag [agnet]"]),
        ("### `![…]` forms\n", []),
        ("## Not a section [bogus]\n", []),
        (
            "| Enter | runs | [agent] |\n| Tab | x | [nope] |\n| a | b | |\n",
            ["unknown tag [nope]"],
        ),
    ],
)
def test_tag_check(tmp_path: Path, text: str, errors: list[str]) -> None:
    page = tmp_path / "p.md"
    page.write_text(text)
    assert [e.split(": ", 2)[-1] for e in tag_errors(page)] == errors


# --- --pending -----------------------------------------------------------------------

_FIXTURE = """\
# Page

### Fine [PO]

Text.

### Waits [agent]

Rules: decisions 12 and 34.

### Asks [open]

Interim; see decision 7.

### Plain

```
### Not a heading [open]
```

| Key | What | Tag |
|---|---|---|
| A | one | [PO] |
| B | two, decision 9 | [agent] |
"""


def test_pending_lists_open_first_then_agent() -> None:
    entries = gen.pending_pages({"docs/p.md": _FIXTURE})
    lines = [line for t in gen.PENDING_TAGS for tag, line in entries if tag == t]
    assert lines == [
        "docs/p.md: Asks [open] (#7)",
        "docs/p.md: Waits [agent] (#12 #34)",
        "docs/p.md: B [agent] (#9)",
    ]


def test_pending_rows_of_the_toml() -> None:
    data = {
        "row": [
            {"xoxo": "a", "topic": "T", "tag": "agent", "decisions": [3, 4]},
            {"xoxo": "b", "tag": "PO", "decisions": [1]},
            {"xoxo": "c", "decisions": []},
        ]
    }
    assert gen.pending_rows(data) == [
        ("agent", "docs/differences_from_xonsh.toml: T [agent] (#3 #4)")
    ]


def test_pending_ends_with_the_count() -> None:
    lines = gen.pending(gen.load())
    assert re.fullmatch(r"\d+ waiting: \d+ \[open\], \d+ \[agent\]", lines[-1])


@pytest.mark.parametrize("name, limit", [("README.md", 100), ("project/STATUS.md", 30)])
def test_short_files_stay_short(name: str, limit: int) -> None:
    lines = (ROOT / name).read_text(encoding="utf-8").splitlines()
    assert len(lines) <= limit, f"{name} has {len(lines)} lines, the limit is {limit}"
