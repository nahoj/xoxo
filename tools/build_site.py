"""Build the documentation site: each `docs/**/*.md` to an `.html` page, the other files copied.

    uv run python tools/build_site.py [OUT]     OUT defaults to `_site`

Code blocks: `xoxo` is colored by xoxo's own scanner (`xoxo.syntax.highlight`), with the
prompt's classes and default colors (`repl.lexer.DEFAULT_STYLE`). `xoxosession` is a
transcript: a line `$ …` is typed, and so is each next line that starts with two
spaces; any other line is output. Other languages go to Pygments. The colors follow
the system's light or dark theme.

A page with an `.html` beside it is not rendered: that file is the page.

Links: `x.md` becomes `x.html`, and one that leaves `docs/` points to the file on GitHub.
Anchors are GitHub's, so links work both here and on github.com.
"""

from __future__ import annotations

import html
import os
import re
import shutil
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from markdown_it import MarkdownIt
from pygments import highlight as pygments_highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

from xoxo.repl.lexer import DEFAULT_STYLE
from xoxo.syntax.highlight import spans
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile

if TYPE_CHECKING:
    from markdown_it.token import Token

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
REPO = "https://github.com/nahoj/xoxo"
BLOB = f"{REPO}/blob/main"

# The terminal colors `DEFAULT_STYLE` names, as GitHub's light and dark palettes.
ANSI = {
    "ansired": ("#cf222e", "#ff7b72"),
    "ansigreen": ("#116329", "#3fb950"),
    "ansiyellow": ("#9a6700", "#d29922"),
    "ansiblue": ("#0550ae", "#58a6ff"),
    "ansimagenta": ("#8250df", "#bc8cff"),
    "ansicyan": ("#1b7c83", "#39c5cf"),
    "ansibrightblack": ("#6e7781", "#8b949e"),
}


def css_class(cls: str) -> str:
    return "x-" + cls.replace(".", "-")


def xoxo_html(text: str) -> str:
    out: list[str] = []
    at = 0
    for s in spans(text, scan(SourceFile("<docs>", text))):
        out.append(html.escape(text[at : s.start]))
        out.append(
            f'<span class="{css_class(s.cls)}">{html.escape(text[s.start : s.end])}</span>'
        )
        at = s.end
    out.append(html.escape(text[at:]))
    return "".join(out)


def session_html(text: str) -> str:
    """A transcript: typed text colored as xoxo, behind a `$` prompt; output plain."""
    lines = text.rstrip("\n").split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not (line == "$" or line.startswith("$ ")):
            out.append(f'<span class="go">{html.escape(line)}</span>')
            i += 1
            continue
        typed = [line[2:]]
        i += 1
        while i < len(lines) and lines[i].startswith("  "):
            typed.append(lines[i][2:])
            i += 1
        colored = xoxo_html("\n".join(typed)).split("\n")
        out.append('<span class="gp">$</span> ' + colored[0])
        out.extend("  " + c for c in colored[1:])
    return "\n".join(out) + "\n"


_FORMATTER = HtmlFormatter(nowrap=True)
# Pygments' `ebnf` is ISO's (`=`, `(* *)`); the reference's grammar uses `:=` and `#`.
_LEXER = {"ebnf": "peg"}


def code_html(code: str, lang: str, _attrs: object) -> str:
    if lang == "xoxo":
        body = xoxo_html(code)
    elif lang == "xoxosession":
        body = session_html(code)
    elif lang:
        try:
            body = pygments_highlight(
                code, get_lexer_by_name(_LEXER.get(lang, lang)), _FORMATTER
            )
        except ClassNotFound:
            print(f"build_site: unknown language {lang!r}", file=sys.stderr)
            body = html.escape(code)
    else:
        body = html.escape(code)
    cls = f' class="language-{html.escape(lang)}"' if lang else ""
    return f'<pre class="highlight"><code{cls}>{body}</code></pre>\n'


def slug(heading: str) -> str:
    """GitHub's anchor for a heading (as `tests/test_docs.py` checks the links)."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)  # a link keeps its text
    text = text.replace("`", "").replace("*", "")
    text = re.sub(r"<[^>]+>", "", text).strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def link(href: str, page: Path) -> str:
    """``href`` as written in ``page`` (a file of `docs/`), for the site."""
    if re.match(r"[a-z][a-z0-9+.-]*:", href) or href.startswith("#"):
        return href
    name, hash_, fragment = href.partition("#")
    target = (page.parent / name).resolve()
    if not target.is_relative_to(DOCS):
        return f"{BLOB}/{target.relative_to(ROOT).as_posix()}{hash_}{fragment}"
    if target.suffix == ".md":
        name = name[: -len(".md")] + ".html"
    return f"{name}{hash_}{fragment}"


def render(page: Path) -> tuple[str, str]:
    """The HTML body of ``page`` and its title."""
    md = MarkdownIt("commonmark", {"html": True, "highlight": code_html})
    md.enable(["table", "strikethrough"])
    tokens = md.parse(page.read_text(encoding="utf-8"))
    seen: dict[str, int] = {}
    title = ""
    for i, token in enumerate(tokens):
        if token.type == "heading_open":
            inline = tokens[i + 1]
            s = slug(inline.content)
            n = seen.get(s, 0)
            seen[s] = n + 1
            token.attrSet("id", s if n == 0 else f"{s}-{n}")
            if not title and token.tag == "h1":
                title = "".join(
                    c.content
                    for c in inline.children or []
                    if c.type in ("text", "code_inline")
                )
        if token.type == "inline":
            for child in _walk(token.children or []):
                if child.type == "link_open":
                    child.attrSet("href", link(str(child.attrGet("href")), page))
    return md.renderer.render(tokens, md.options, {}), title


def _walk(tokens: list[Token]) -> list[Token]:
    return [t for tok in tokens for t in (tok, *_walk(tok.children or []))]


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{title}</title>
<link rel="stylesheet" href="{root}assets/site.css">
</head>
<body>
<header><a href="{root}index.html">xoxo</a> · <a href="{repo}">GitHub</a></header>
<main>
{body}</main>
<footer><a href="{source}">Source of this page</a></footer>
</body>
</html>
"""

BASE_CSS = """\
:root {
  --bg: #ffffff; --fg: #1f2328; --muted: #59636e; --line: #d1d9e0; --accent: #0969da;
  --code: #f6f8fa; --inline: rgba(129, 139, 152, .15);
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #0d1117; --fg: #e6edf3; --muted: #9198a1; --line: #3d444d; --accent: #4493f8;
    --code: #151b23; --inline: rgba(101, 108, 118, .3);
  }
}
body { margin: 0; background: var(--bg); color: var(--fg);
  font: 16px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", Helvetica, Arial, sans-serif; }
header, main, footer { max-width: 60rem; margin: 0 auto; padding: 0 1rem; }
header { padding-top: 1rem; font-weight: 600; }
footer { padding: 2rem 1rem; color: var(--muted); font-size: .9rem; }
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
h1, h2 { border-bottom: 1px solid var(--line); padding-bottom: .3em; }
h1, h2, h3, h4, h5, h6 { font-weight: 600; line-height: 1.25; margin: 1.5em 0 1em; }
h1 { font-size: 2em; } h2 { font-size: 1.5em; } h3 { font-size: 1.25em; }
h4 { font-size: 1em; } h5 { font-size: .875em; } h6 { font-size: .85em; }
code, pre { font: .875em/1.45 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
:not(pre) > code { background: var(--inline); padding: .1em .35em; border-radius: 6px; }
pre { background: var(--code); padding: 1rem; border-radius: 6px; overflow-x: auto; }
pre code { font-size: inherit; }
table { border-collapse: collapse; display: block; overflow-x: auto; }
th, td { border: 1px solid var(--line); padding: .35rem .8rem; }
blockquote { margin: 0; padding: 0 1em; color: var(--muted); border-left: .25em solid var(--line); }
.gp { color: var(--muted); user-select: none; }
.go { color: var(--muted); }
"""


def _declarations(style: str, dark: bool) -> str:
    out = []
    for word in style.split():
        if word in ANSI:
            out.append(f"color: {ANSI[word][dark]}")
        elif word == "bold":
            out.append("font-weight: bold")
        elif word == "italic":
            out.append("font-style: italic")
        elif word == "underline":
            out.append("text-decoration: underline")
    return "; ".join(out)


def site_css() -> str:
    parts = [BASE_CSS]
    for dark in (False, True):
        rules = [
            f".{css_class(cls)} {{ {_declarations(style, dark)} }}"
            for cls, style in DEFAULT_STYLE.items()
            if _declarations(style, dark)
        ]
        rules.append(
            HtmlFormatter(style="github-dark" if dark else "default").get_style_defs(
                "pre.highlight"
            )
        )
        block = "\n".join(rules)
        parts.append(
            f"@media (prefers-color-scheme: dark) {{\n{block}\n}}" if dark else block
        )
    parts.append("pre.highlight { background: var(--code); }  /* over Pygments' */")
    return "\n".join(parts) + "\n"


def build(out: Path) -> None:
    if out.exists():
        shutil.rmtree(out)
    for path in sorted(DOCS.rglob("*")):
        if path.is_dir():
            continue
        dest = out / path.relative_to(DOCS)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix != ".md":
            shutil.copyfile(path, dest)
            continue
        # differences_from_xonsh.g.md: its .g.html is the page
        if path.with_suffix(".html").exists():
            continue
        body, title = render(path)
        root = os.path.relpath(DOCS, path.parent).replace(os.sep, "/") + "/"
        dest.with_suffix(".html").write_text(
            PAGE.format(
                title=html.escape(f"{title} · xoxo" if title else "xoxo"),
                root="" if root == "./" else root,
                repo=REPO,
                body=body,
                source=f"{BLOB}/{path.relative_to(ROOT).as_posix()}",
            ),
            encoding="utf-8",
        )
    (out / "assets").mkdir(exist_ok=True)
    (out / "assets" / "site.css").write_text(site_css(), encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "_site")
