"""Generate the files that come from `docs/language/differences_from_xonsh.toml`.

    uv run python tools/gen_docs.py            write docs/language/differences_from_xonsh.g.md and docs/language/differences_from_xonsh.g.html
    uv run python tools/gen_docs.py --check    exit 1 and name the stale files

The TOML is the source (`docs/language/differences_from_xonsh.toml`). Standard library
only: this script is run by hand and by `tests/test_docs.py`, with nothing to install.
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "docs" / "language" / "differences_from_xonsh.toml"
OUTPUTS = (
    "docs/language/differences_from_xonsh.g.md",
    "docs/language/differences_from_xonsh.g.html",
)
COMMAND = "uv run python tools/gen_docs.py"
# The hand-written page for a newcomer, beside the outputs: both link to it.
INTRO = "coming_from_xonsh"
INTRO_TITLE = "Coming from Xonsh"

# id -> (what it means; empty when the id says it). The order is the legend's order.
REASONS: dict[str, str] = {
    "intent": "what xoxo is for: lexical modes, left-to-right typing, predictable completion",
    "robustness": "fail loudly instead of guessing",
    "bash/zsh compatibility": "",
    "python": "Python's own rule, kept",
    "runtime": "forced by (or kept from) running on the xonsh runtime",
    "simplicity": "one way where xonsh has several",
}
STATUSES: dict[str, str] = {
    "built": "built",
    "later": "in the backlog",
    "open": "undecided",
    "no": "not planned",
}

ROW_KEYS = {
    "domain", "topic", "xonsh", "xoxo", "notes", "reasons", "decisions", "status",
    "unlearn",
}  # fmt: skip
ROW_REQUIRED = ("domain", "xonsh", "xoxo", "reasons", "decisions", "status")
DOMAIN_KEYS = {"id", "title", "intro", "note", "parent"}


def load(path: Path = SOURCE) -> dict[str, Any]:
    with path.open("rb") as fh:
        return tomllib.load(fh)


def validate(data: dict[str, Any]) -> list[str]:
    """Every problem of the data, one line each (empty when it is sound)."""
    errors: list[str] = []
    meta = data.get("meta", {})
    for key in ("title", "intro"):
        if not isinstance(meta.get(key), str) or not meta[key]:
            errors.append(f"meta.{key} is missing")
    domains = data.get("domain", [])
    ids: list[str] = []
    for i, dom in enumerate(domains):
        unknown = set(dom) - DOMAIN_KEYS
        if unknown:
            errors.append(f"domain {i}: unknown keys {sorted(unknown)}")
        if not isinstance(dom.get("id"), str) or not isinstance(dom.get("title"), str):
            errors.append(f"domain {i}: id and title are required")
            continue
        ids.append(dom["id"])
    if len(set(ids)) != len(ids):
        errors.append("domain ids are not unique")
    for dom in domains:
        parent = dom.get("parent")
        if parent is not None and parent not in ids:
            errors.append(f"domain {dom.get('id')}: unknown parent {parent!r}")
    for i, row in enumerate(data.get("row", [])):
        where = f"row {i} ({str(row.get('xoxo', ''))[:40]!r})"
        unknown = set(row) - ROW_KEYS
        if unknown:
            errors.append(f"{where}: unknown keys {sorted(unknown)}")
        for key in ROW_REQUIRED:
            if key not in row:
                errors.append(f"{where}: missing {key}")
        if row.get("domain") not in ids:
            errors.append(f"{where}: unknown domain {row.get('domain')!r}")
        for key in ("xonsh", "xoxo"):
            if not isinstance(row.get(key), str) or not row.get(key):
                errors.append(f"{where}: {key} must be a non-empty string")
        for key in ("topic", "notes"):
            if key in row and not isinstance(row[key], str):
                errors.append(f"{where}: {key} must be a string")
        reasons = row.get("reasons", [])
        if not isinstance(reasons, list) or not reasons:
            errors.append(f"{where}: reasons needs at least one entry")
        else:
            errors += [
                f"{where}: unknown reason {r!r}" for r in reasons if r not in REASONS
            ]
        decisions = row.get("decisions", [])
        if not isinstance(decisions, list) or not all(
            isinstance(n, int) and not isinstance(n, bool) for n in decisions
        ):
            errors.append(f"{where}: decisions must be a list of numbers")
        if row.get("status") not in STATUSES:
            errors.append(f"{where}: unknown status {row.get('status')!r}")
        if "unlearn" in row and not isinstance(row["unlearn"], bool):
            errors.append(f"{where}: unlearn must be true or false")
    return errors


# --- docs/language/differences_from_xonsh.g.md ---------------------------------------------------------------------


_SENTENCE_END = re.compile(r"(?<=[.?!]) (?=[A-Z`@\[$(])")


def _cell(text: str) -> str:
    """One table cell: a new sentence of a long cell starts on a new line (`<br>`), so it renders readably."""
    if len(text) > 70:
        text = _SENTENCE_END.sub("<br>", text)
    return text.replace("|", "\\|").replace("\n", "<br>")


def _why(row: dict[str, Any]) -> str:
    return ", ".join(row["reasons"])


def _decisions(row: dict[str, Any]) -> str:
    return " ".join(f"#{n}" for n in row["decisions"])


def _xoxo(row: dict[str, Any]) -> str:
    """The xoxo cell's text, after the status of a row that is not built."""
    if row["status"] == "built":
        return row["xoxo"]
    return f"**[{STATUSES[row['status']]}]** {row['xoxo']}"


def _slug(text: str) -> str:
    """GitHub's anchor of a heading (`build_site.slug`)."""
    return re.sub(r"[^\w\- ]", "", text.lower()).replace(" ", "-")


def _table(rows: list[dict[str, Any]]) -> list[str]:
    topics = any(r.get("topic") for r in rows)
    head = ["xonsh", "xoxo", "why", "decisions"]
    if topics:
        head.insert(0, "")
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        xoxo = _cell(_xoxo(r))
        if r.get("notes"):
            xoxo += "<br>" + _cell(r["notes"])
        cells = [
            _cell(r["xonsh"]),
            xoxo,
            _cell(_why(r)),
            _decisions(r),
        ]
        if topics:
            cells.insert(0, _cell(r.get("topic", "")))
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def render_md(data: dict[str, Any]) -> str:
    meta = data["meta"]
    rows = data["row"]
    headings = ["1. Habit traps"]
    contents = []
    number = 1
    for dom in data["domain"]:
        if not dom.get("parent"):
            number += 1
        heading = dom["title"] if dom.get("parent") else f"{number}. {dom['title']}"
        headings.append(heading)
    for heading in headings:
        title = re.sub(r"^\d+\. ", "", heading)
        contents.append(f"[{title}](#{_slug(heading)})")
    page = "differences_from_xonsh.g.html"
    reasons = [
        f"- [{rid}]({page}#reason-{_slug(rid)})" + (f": {text}" if text else "")
        for rid, text in REASONS.items()
    ]
    out = [
        f"# {meta['title']}",
        "",
        f"New to xoxo? Start with [{INTRO_TITLE}]({INTRO}.md).",
        "",
        f"*Generated from `docs/language/differences_from_xonsh.toml` by `tools/gen_docs.py`; do not edit. "
        f"Edit the TOML, then run `{COMMAND}`.* "
        "The same rows can be grouped by reason and filtered in "
        f"[{page}]({page}).",
        "",
        f"**Domains:** {' · '.join(contents)}",
        "",
        "**Reasons**, given in the **why** column (the links group the rows of the HTML page):",
        "",
        *reasons,
        "",
        meta["intro"],
        "",
        "**Decisions** gives the numbers (`#n`) of the decisions the row comes from.",
        "",
        "A row that is not built starts its xoxo cell with its status: "
        + ", ".join(f"**[{v}]**" for k, v in STATUSES.items() if k != "built")
        + ".",
        "",
        "",
        f"## {headings[0]}",
        "",
    ]
    out += _table([r for r in rows if r.get("unlearn")])
    out.append("")
    for dom, heading in zip(data["domain"], headings[1:], strict=True):
        mine = [r for r in rows if r["domain"] == dom["id"] and not r.get("unlearn")]
        out += ["", f"{'###' if dom.get('parent') else '##'} {heading}", ""]
        if dom.get("intro"):
            out += [dom["intro"], ""]
        if mine:
            out += _table(mine)
            out.append("")
        if dom.get("note"):
            out += [dom["note"], ""]
    return "\n".join(out).rstrip("\n") + "\n"


# --- docs/language/differences_from_xonsh.g.html --------------------------------------------------------------

_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root {
  color-scheme: light dark;
  --bg: #fbfbfa; --fg: #1d1f21; --muted: #62676d; --card: #ffffff; --line: #dcdedf;
  --accent: #1f5fbf; --chip: #eef1f5; --code: #eceff3;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #15171a; --fg: #e4e6e8; --muted: #9aa1a9; --card: #1d2024; --line: #343840;
    --accent: #7db0ff; --chip: #262a30; --code: #2a2f36;
  }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--fg);
  font: 16px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 64rem; margin: 0 auto; padding: 16px; }
h1 { font-size: 1.5rem; margin: .5rem 0; }
h2 { font-size: 1.2rem; margin: 2rem 0 .5rem; border-bottom: 1px solid var(--line); padding-bottom: .25rem; }
p { margin: .5rem 0; }
.muted { color: var(--muted); font-size: .9rem; }
code { background: var(--code); padding: .05em .3em; border-radius: 4px; font-size: .9em;
  overflow-wrap: anywhere; }
.controls { display: grid; gap: .6rem; margin: 1rem 0; position: sticky; top: 0; z-index: 1;
  background: var(--bg); padding: .5rem 0; border-bottom: 1px solid var(--line); }
.row { display: flex; flex-wrap: wrap; gap: .4rem; align-items: center; }
[hidden] { display: none !important; }
.row > .label { color: var(--muted); font-size: .85rem; min-width: 4.5rem; }
button.chip, label.chip { border: 1px solid var(--line); background: var(--chip); color: var(--fg);
  border-radius: 999px; padding: .15rem .7rem; font: inherit; font-size: .85rem; cursor: pointer; }
button.chip[aria-pressed="true"], label.chip:has(input:checked) {
  background: var(--accent); border-color: var(--accent); color: var(--bg); }
label.chip input { position: absolute; opacity: 0; pointer-events: none; }
nav { margin: 1rem 0; display: grid; gap: .4rem; }
nav a { font-size: .9rem; color: var(--accent); margin-right: .4rem; }
nav ul { list-style: none; margin: 0; padding: 0; font-size: .9rem; }
select { font: inherit; font-size: .85rem; padding: .2rem .4rem; border: 1px solid var(--line);
  border-radius: 8px; background: var(--card); color: var(--fg); max-width: 100%; }
input[type="search"] { font: inherit; padding: .25rem .6rem; border: 1px solid var(--line);
  border-radius: 8px; background: var(--card); color: var(--fg); width: 100%; max-width: 22rem; }
.reason-note { margin: .2rem 0 1rem; }
article { background: var(--card); border: 1px solid var(--line); border-radius: 8px;
  padding: .6rem .8rem; margin: .6rem 0; }
article header { display: flex; flex-wrap: wrap; gap: .4rem; align-items: baseline;
  margin-bottom: .3rem; }
article .topic { font-weight: 600; }
.badge { border: 1px solid var(--accent); color: var(--accent); border-radius: 4px; padding: 0 .35rem;
  font-size: .8rem; }
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: .2rem 1rem; }
.cols .h { color: var(--muted); font-size: .8rem; text-transform: uppercase; letter-spacing: .04em; }
.cols div { overflow-wrap: anywhere; min-width: 0; }
.notes, .meta { margin-top: .4rem; font-size: .85rem; color: var(--muted); }
.meta { display: flex; flex-wrap: wrap; gap: .4rem; border-top: 1px solid var(--line); padding-top: .5rem; }
.meta span { border: 1px solid var(--line); background: var(--chip); border-radius: 4px; padding: 0 .5rem; }
.empty { color: var(--muted); }
@media (max-width: 40rem) { .cols { grid-template-columns: 1fr; } .cols .h.second { margin-top: .4rem; } }
</style>
</head>
<body>
<main>
<h1 id="title"></h1>
<p>New to xoxo? Start with <a href="__INTRO__.html">__INTRO_TITLE__</a>.</p>
<p id="intro" class="muted"></p>
<p class="muted">Generated from <code>docs/language/differences_from_xonsh.toml</code> by <code>tools/gen_docs.py</code>; do not edit.</p>
<nav>
  <div><span class="muted">Reasons</span><ul id="to-reason"></ul></div>
</nav>
<div class="controls">
  <div class="row"><span class="label">Group by</span>
    <button class="chip" type="button" data-group="domain" aria-pressed="true">domain</button>
    <button class="chip" type="button" data-group="reason" aria-pressed="false">reason</button>
    <button class="chip" type="button" data-group="status" aria-pressed="false">status</button>
  </div>
  <div class="row"><span class="label">Only</span>
    <select id="domain" aria-label="Filter by domain"><option value="">all domains</option></select>
    <select id="reason" aria-label="Filter by reason"><option value="">all reasons</option></select>
    <select id="status" aria-label="Filter by status"><option value="">all statuses</option></select>
    <input id="q" type="search" placeholder="text in a row" aria-label="Search the rows"></div>
  <div class="muted" id="count"></div>
</div>
<nav>
  <div class="row" id="to-domain"><span class="label">Domains</span></div>
  <div class="row" id="to-status"><span class="label">Statuses</span></div>
</nav>
<div id="out"></div>
</main>
<script type="application/json" id="data">__DATA__</script>
<script>
"use strict";
const DATA = JSON.parse(document.getElementById("data").textContent);
const state = { group: "domain", domain: "", reason: "", status: "", q: "" };
const $ = (id) => document.getElementById(id);
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const md = (s) => esc(s).replace(/`([^`]+)`/g, "<code>$1</code>");

$("title").textContent = DATA.meta.title;
$("intro").innerHTML = md(DATA.meta.intro);

function setGroup(group) {
  state.group = group;
  for (const o of document.querySelectorAll("button[data-group]"))
    o.setAttribute("aria-pressed", String(o.dataset.group === group));
  // Domains and statuses are listed only when grouped by them; reasons are also the legend.
  for (const kind of ["domain", "status"]) $(`to-${kind}`).hidden = kind !== group;
}
for (const b of document.querySelectorAll("button[data-group]"))
  b.addEventListener("click", () => { setGroup(b.dataset.group); render(); });

const slug = (s) => s.toLowerCase().replace(/[^\\w\\- ]/g, "").replace(/ /g, "-");
const titles = {
  domain: DATA.domains.map((d) => [d.id, d.title]),
  reason: Object.keys(DATA.reasons).map((id) => [id, id]),
  status: Object.entries(DATA.statuses),
};
for (const [kind, items] of Object.entries(titles)) {
  for (const [id, title] of items) {
    $(kind).add(new Option(title, id));
    const a = document.createElement("a");
    a.href = `#${kind}-${slug(id)}`;
    a.textContent = title;
    if (kind === "reason") {
      const li = document.createElement("li");
      li.append(a, DATA.reasons[id]);
      $(`to-${kind}`).append(li);
    } else $(`to-${kind}`).append(a);
  }
  $(kind).addEventListener("change", (e) => { state[kind] = e.target.value; render(); });
}

setGroup(state.group);

// `#domain-ID`, `#reason-ID` or `#status-ID`: group that way and go to the heading.
function jump() {
  const kind = location.hash.slice(1).split("-")[0];
  if (!(kind in titles)) return;
  setGroup(kind);
  render();
  const h = document.getElementById(location.hash.slice(1));
  if (!h) return;
  h.style.scrollMarginTop = `${document.querySelector(".controls").offsetHeight}px`;
  h.scrollIntoView();
}
window.addEventListener("hashchange", jump);
// A click on the link of the current hash fires no `hashchange`.
for (const nav of document.querySelectorAll("nav"))
  nav.addEventListener("click", (e) => {
    if (e.target.hash === location.hash) { e.preventDefault(); jump(); }
  });
$("q").addEventListener("input", (e) => { state.q = e.target.value.toLowerCase(); render(); });

function visible(r) {
  if (state.status && state.status !== r.status) return false;
  // A domain holds the rows of its subdomains.
  const dom = DATA.domains.find((d) => d.id === r.domain);
  if (state.domain && state.domain !== r.domain && state.domain !== dom.parent) return false;
  if (state.reason && !r.reasons.includes(state.reason)) return false;
  if (!state.q) return true;
  return [r.topic, r.xonsh, r.xoxo, r.notes].join(" ").toLowerCase().includes(state.q);
}

function card(r) {
  const a = document.createElement("article");
  const dom = DATA.domains.find((d) => d.id === r.domain);
  const topic = r.topic ? `<span class="topic">${md(r.topic)}</span>` : "";
  const notes = r.notes ? `<div class="notes">${md(r.notes)}</div>` : "";
  const badge = r.unlearn ? '<span class="badge">habit trap</span>' : "";
  a.innerHTML = `${topic || badge ? `<header>${topic}${badge}</header>` : ""}
    <div class="cols"><div class="h">xonsh</div><div class="h second">xoxo</div>
    <div>${md(r.xonsh)}</div><div>${md(r.xoxo)}</div></div>${notes}
    <div class="meta"><span>${esc(DATA.statuses[r.status])}</span>
    <span>${esc(dom ? dom.title : r.domain)}</span>${r.reasons.map((x) => `<span>${esc(x)}</span>`).join("")}
    ${r.decisions.length ? `<span title="decisions">${r.decisions.map((n) => "#" + esc(String(n))).join(" ")}</span>` : ""}</div>`;
  return a;
}

function groups(rows) {
  if (state.group === "domain")
    return DATA.domains.map((d) => ({ id: d.id, title: d.title, note: d.intro || "",
      rows: rows.filter((r) => r.domain === d.id) }));
  if (state.group === "status")
    return Object.entries(DATA.statuses).map(([id, title]) => ({ id, title, note: "",
      rows: rows.filter((r) => r.status === id) }));
  return Object.entries(DATA.reasons).map(([id, text]) => ({ id, title: id, note: text,
    rows: rows.filter((r) => r.reasons.includes(id)) }));
}

function render() {
  const rows = DATA.rows.filter(visible);
  const out = $("out");
  out.replaceChildren();
  for (const g of groups(rows)) {
    if (!g.rows.length) continue;
    // A filtered reason shows one group, not the other reasons of its rows.
    if (state.group === "reason" && state.reason && g.id !== state.reason) continue;
    const h = document.createElement("h2");
    h.id = `${state.group}-${slug(g.id)}`;
    h.textContent = `${g.title} (${g.rows.length})`;
    out.append(h);
    if (g.note) {
      const p = document.createElement("p");
      p.className = "muted reason-note"; p.innerHTML = md(g.note);
      out.append(p);
    }
    for (const r of g.rows) out.append(card(r));
  }
  $("count").textContent = `${rows.length} of ${DATA.rows.length} rows`;
  if (!rows.length) out.innerHTML = '<p class="empty">No row matches.</p>';
}
render();
jump();
</script>
</body>
</html>
"""


def render_html(data: dict[str, Any]) -> str:
    payload = {
        "meta": data["meta"],
        "domains": data["domain"],
        "reasons": REASONS,
        "statuses": STATUSES,
        "rows": [
            {"topic": "", "notes": "", "unlearn": False} | row for row in data["row"]
        ],
    }
    # `<` as an escape keeps the JSON from closing its own <script> element.
    text = json.dumps(payload, ensure_ascii=False, indent=None).replace("<", "\\u003c")
    page = _PAGE.replace("__INTRO__", INTRO).replace("__INTRO_TITLE__", INTRO_TITLE)
    return page.replace("__TITLE__", _html_text(data["meta"]["title"])).replace(
        "__DATA__", text
    )


def _html_text(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# --- command line -----------------------------------------------------------------


def render_all(data: dict[str, Any] | None = None) -> dict[str, str]:
    """Output path (relative to the repository root) -> its content."""
    data = load() if data is None else data
    return {
        "docs/language/differences_from_xonsh.g.md": render_md(data),
        "docs/language/differences_from_xonsh.g.html": render_html(data),
    }


def main(argv: list[str]) -> int:
    check = "--check" in argv
    unknown = [a for a in argv if a not in ("--check", "xonsh")]
    if unknown:
        print(f"usage: {COMMAND} [--check]", file=sys.stderr)
        return 2
    data = load()
    errors = validate(data)
    if errors:
        print(
            "docs/language/differences_from_xonsh.toml:",
            *errors,
            sep="\n  ",
            file=sys.stderr,
        )
        return 1
    files = render_all(data)
    if check:
        stale = [
            name
            for name, text in files.items()
            if not (ROOT / name).exists()
            or (ROOT / name).read_text(encoding="utf-8") != text
        ]
        if stale:
            print(f"stale: {', '.join(stale)}; run `{COMMAND}`", file=sys.stderr)
            return 1
        return 0
    for name, text in files.items():
        (ROOT / name).write_text(text, encoding="utf-8")
        print(f"wrote {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
