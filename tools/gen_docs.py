"""Generate the files that come from `docs/differences_from_xonsh.toml`.

    uv run python tools/gen_docs.py            write docs/differences_from_xonsh.g.md and docs/differences_from_xonsh.g.html
    uv run python tools/gen_docs.py --check    exit 1 and name the stale files
    uv run python tools/gen_docs.py --pending  what waits for the PO

The TOML is the source (ARCHITECTURE.md section 16.1). Standard library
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
SOURCE = ROOT / "docs" / "differences_from_xonsh.toml"
OUTPUTS = ("docs/differences_from_xonsh.g.md", "docs/differences_from_xonsh.g.html")
COMMAND = "uv run python tools/gen_docs.py"

# id -> (what it means). The order is the legend's order.
REASONS: dict[str, str] = {
    "intent": "what xoxo is for: lexical modes, left-to-right typing, predictable completion",
    "robustness": "fail loudly instead of guessing",
    "bash": "bash's or POSIX's way, judged better than xonsh's for that case",
    "python": "Python's own rule, kept",
    "runtime": "forced by (or kept from) running on the xonsh runtime",
    "simplicity": "one way where xonsh has several",
}
STATUSES: dict[str, str] = {
    "mvp": "built",
    "later": "planned",
    "open": "undecided",
    "no": "not planned",
}
TAGS: dict[str, str] = {
    "PO": "the PO wrote or chose it",
    "PO-via-agent": "an agent proposed it, the PO said yes or chose among options",
    "agent": "an agent's decision the PO has not confirmed",
    "open": "waits for the PO (the text gives the interim)",
    "provisional": "the PO's choice for now, which they may revisit",
}

ROW_KEYS = {
    "domain", "topic", "xonsh", "xoxo", "notes", "reasons", "decisions", "status", "tag",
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
        if "tag" in row and row["tag"] not in TAGS:
            errors.append(f"{where}: unknown tag {row['tag']!r}")
        if "unlearn" in row and not isinstance(row["unlearn"], bool):
            errors.append(f"{where}: unlearn must be true or false")
    return errors


# --- docs/differences_from_xonsh.g.md ---------------------------------------------------------------------


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def _why(row: dict[str, Any]) -> str:
    return ", ".join(row["reasons"])


def _decisions(row: dict[str, Any]) -> str:
    return " ".join(f"#{n}" for n in row["decisions"])


def _table(rows: list[dict[str, Any]]) -> list[str]:
    topics = any(r.get("topic") for r in rows)
    head = ["xonsh", "xoxo", "why", "decisions", "tag"]
    if topics:
        head.insert(0, "")
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        xoxo = _cell(r["xoxo"])
        if r.get("notes"):
            xoxo += "<br>" + _cell(r["notes"])
        cells = [
            _cell(r["xonsh"]),
            xoxo,
            _cell(_why(r)),
            _decisions(r),
            f"[{r['tag']}]" if r.get("tag") else "",
        ]
        if topics:
            cells.insert(0, _cell(r.get("topic", "")))
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def render_md(data: dict[str, Any]) -> str:
    meta = data["meta"]
    rows = data["row"]
    out = [
        f"# {meta['title']}",
        "",
        f"*Generated from `docs/differences_from_xonsh.toml` by `tools/gen_docs.py`; do not edit. "
        f"Edit the TOML, then run `{COMMAND}`.* "
        "The same rows can be sorted by reason and filtered in "
        "[differences_from_xonsh.g.html](differences_from_xonsh.g.html).",
        "",
        meta["intro"],
        "",
        "**Decisions** gives the numbers (`#n`) of the decisions the row comes from.",
        "",
        "**Why** gives the reasons:",
        "",
    ]
    out += [f"- **{rid}**: {text}" for rid, text in REASONS.items()]
    out += [
        "",
        "**Tag** says who decided; no tag means xonsh's or Python's behaviour kept, or a detail:",
        "",
    ]
    out += [f"- **[{tag}]**: {text}" for tag, text in TAGS.items()]
    out += [
        "",
        "A row marked `[later]`, `[no]` or `[open]` in its text is not built.",
        "",
        "",
        "## 1. Things to unlearn",
        "",
    ]
    out += _table([r for r in rows if r.get("unlearn")])
    out.append("")
    number = 1
    for dom in data["domain"]:
        mine = [r for r in rows if r["domain"] == dom["id"] and not r.get("unlearn")]
        if dom.get("parent"):
            out += ["", f"### {dom['title']}", ""]
        else:
            number += 1
            out += ["", f"## {number}. {dom['title']}", ""]
        if dom.get("intro"):
            out += [dom["intro"], ""]
        if mine:
            out += _table(mine)
            out.append("")
        if dom.get("note"):
            out += [dom["note"], ""]
    return "\n".join(out).rstrip("\n") + "\n"


# --- docs/differences_from_xonsh.g.html --------------------------------------------------------------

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
  --t-PO: #1d7a3a; --t-via: #1f5fbf; --t-agent: #9a6700; --t-open: #b3261e;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #15171a; --fg: #e4e6e8; --muted: #9aa1a9; --card: #1d2024; --line: #343840;
    --accent: #7db0ff; --chip: #262a30; --code: #2a2f36;
    --t-PO: #5fd283; --t-via: #7db0ff; --t-agent: #e0b04a; --t-open: #ff8a80;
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
.row > .label { color: var(--muted); font-size: .85rem; min-width: 4.5rem; }
button.chip, label.chip { border: 1px solid var(--line); background: var(--chip); color: var(--fg);
  border-radius: 999px; padding: .15rem .7rem; font: inherit; font-size: .85rem; cursor: pointer; }
button.chip[aria-pressed="true"], label.chip:has(input:checked) {
  background: var(--accent); border-color: var(--accent); color: var(--bg); }
label.chip input { position: absolute; opacity: 0; pointer-events: none; }
input[type="search"] { font: inherit; padding: .25rem .6rem; border: 1px solid var(--line);
  border-radius: 8px; background: var(--card); color: var(--fg); width: 100%; max-width: 22rem; }
.reason-note { margin: .2rem 0 1rem; }
article { background: var(--card); border: 1px solid var(--line); border-radius: 8px;
  padding: .6rem .8rem; margin: .6rem 0; }
article header { display: flex; flex-wrap: wrap; gap: .4rem; align-items: baseline;
  margin-bottom: .3rem; }
article .topic { font-weight: 600; }
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: .2rem 1rem; }
.cols .h { color: var(--muted); font-size: .8rem; text-transform: uppercase; letter-spacing: .04em; }
.cols div { overflow-wrap: anywhere; min-width: 0; }
.meta { margin-top: .4rem; display: flex; flex-wrap: wrap; gap: .3rem .6rem; font-size: .85rem;
  color: var(--muted); }
.tag { font-weight: 600; }
.tag-PO { color: var(--t-PO); } .tag-PO-via-agent { color: var(--t-via); }
.tag-agent { color: var(--t-agent); } .tag-open { color: var(--t-open); }
.badge { border: 1px solid var(--line); border-radius: 4px; padding: 0 .35rem; }
.empty { color: var(--muted); }
@media (max-width: 40rem) { .cols { grid-template-columns: 1fr; } .cols .h.second { margin-top: .4rem; } }
</style>
</head>
<body>
<main>
<h1 id="title"></h1>
<p id="intro" class="muted"></p>
<p class="muted">Generated from <code>docs/differences_from_xonsh.toml</code> by <code>tools/gen_docs.py</code>; do not edit.</p>
<div class="controls">
  <div class="row"><span class="label">Group by</span>
    <button class="chip" type="button" data-group="domain" aria-pressed="true">domain</button>
    <button class="chip" type="button" data-group="reason" aria-pressed="false">reason</button>
  </div>
  <div class="row" id="statuses"><span class="label">Status</span></div>
  <div class="row" id="tags"><span class="label">Tag</span></div>
  <div class="row"><span class="label">Search</span>
    <input id="q" type="search" placeholder="text in a row" aria-label="Search the rows"></div>
  <div class="muted" id="count"></div>
</div>
<div id="out"></div>
</main>
<script type="application/json" id="data">__DATA__</script>
<script>
"use strict";
const DATA = JSON.parse(document.getElementById("data").textContent);
const state = { group: "domain", status: new Set(Object.keys(DATA.statuses)),
  tags: new Set([...Object.keys(DATA.tags), ""]), q: "" };
const $ = (id) => document.getElementById(id);
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const md = (s) => esc(s).replace(/`([^`]+)`/g, "<code>$1</code>");

$("title").textContent = DATA.meta.title;
$("intro").innerHTML = md(DATA.meta.intro);

function chips(box, items, set, extra) {
  for (const [key, label] of items) {
    const l = document.createElement("label");
    l.className = "chip";
    const i = document.createElement("input");
    i.type = "checkbox"; i.checked = true;
    i.addEventListener("change", () => {
      if (i.checked) set.add(key); else set.delete(key);
      render();
    });
    l.append(i, label);
    if (extra) l.title = extra[key] || "";
    box.append(l);
  }
}
chips($("statuses"), Object.entries(DATA.statuses), state.status, DATA.statuses);
chips($("tags"), [...Object.keys(DATA.tags).map((t) => [t, t]), ["", "no tag"]], state.tags, DATA.tags);
for (const b of document.querySelectorAll("button[data-group]")) {
  b.addEventListener("click", () => {
    state.group = b.dataset.group;
    for (const o of document.querySelectorAll("button[data-group]"))
      o.setAttribute("aria-pressed", String(o === b));
    render();
  });
}
$("q").addEventListener("input", (e) => { state.q = e.target.value.toLowerCase(); render(); });

function visible(r) {
  if (!state.status.has(r.status)) return false;
  if (!state.tags.has(r.tag || "")) return false;
  if (!state.q) return true;
  return [r.topic, r.xonsh, r.xoxo, r.notes].join(" ").toLowerCase().includes(state.q);
}

function card(r) {
  const a = document.createElement("article");
  const dom = DATA.domains.find((d) => d.id === r.domain);
  const tag = r.tag ? `<span class="tag tag-${r.tag}">[${r.tag}]</span>` : "";
  const topic = r.topic ? `<span class="topic">${md(r.topic)}</span>` : "";
  const notes = r.notes ? `<div class="meta">${md(r.notes)}</div>` : "";
  a.innerHTML = `<header>${topic}${r.unlearn ? '<span class="badge">to unlearn</span>' : ""}</header>
    <div class="cols"><div class="h">xonsh</div><div class="h second">xoxo</div>
    <div>${md(r.xonsh)}</div><div>${md(r.xoxo)}</div></div>${notes}
    <div class="meta">${tag}<span>${esc(DATA.statuses[r.status])}</span>
    <span>${esc(dom ? dom.title : r.domain)}</span><span>${r.reasons.map(esc).join(", ")}</span>
    ${r.decisions.length ? `<span title="decisions">${r.decisions.map((n) => "#" + n).join(" ")}</span>` : ""}</div>`;
  return a;
}

function groups(rows) {
  if (state.group === "domain")
    return DATA.domains.map((d) => ({ title: d.title, note: d.intro || "",
      rows: rows.filter((r) => r.domain === d.id) }));
  return Object.entries(DATA.reasons).map(([id, text]) => ({ title: id, note: text,
    rows: rows.filter((r) => r.reasons.includes(id)) }));
}

function render() {
  const rows = DATA.rows.filter(visible);
  const out = $("out");
  out.replaceChildren();
  for (const g of groups(rows)) {
    if (!g.rows.length) continue;
    const h = document.createElement("h2");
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
        "tags": TAGS,
        "rows": [
            {"topic": "", "notes": "", "tag": "", "unlearn": False} | row
            for row in data["row"]
        ],
    }
    # `<` as an escape keeps the JSON from closing its own <script> element.
    text = json.dumps(payload, ensure_ascii=False, indent=None).replace("<", "\\u003c")
    return _PAGE.replace("__TITLE__", _html_text(data["meta"]["title"])).replace(
        "__DATA__", text
    )


def _html_text(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# --- command line -----------------------------------------------------------------


def render_all(data: dict[str, Any] | None = None) -> dict[str, str]:
    """Output path (relative to the repository root) -> its content."""
    data = load() if data is None else data
    return {
        "docs/differences_from_xonsh.g.md": render_md(data),
        "docs/differences_from_xonsh.g.html": render_html(data),
    }


# --- what waits for the PO ---------------------------------------------------

PENDING_TAGS = ("open", "agent")  # [open] first
_HEADING = re.compile(r"^###\s+(.*?)\s+\[([a-z][a-z-]*)\]\s*$")
_ROW_TAG = re.compile(r"\|\s*\[([a-z][a-z-]*)\]\s*\|\s*$")
_DECISIONS = re.compile(r"\bdecisions?\s+(\d+(?:(?:,\s*|\s+and\s+)\d+)*)")


def _numbers(text: str) -> list[int]:
    found = {int(n) for m in _DECISIONS.findall(text) for n in re.findall(r"\d+", m)}
    return sorted(found)


def _entry(page: str, label: str, tag: str, numbers: list[int]) -> tuple[str, str]:
    refs = " (" + " ".join(f"#{n}" for n in numbers) + ")" if numbers else ""
    return tag, f"{page}: {label} [{tag}]{refs}"


def pending_pages(pages: dict[str, str]) -> list[tuple[str, str]]:
    """(tag, line) for every ``[agent]`` and ``[open]`` section (a ``###`` heading
    ending with the tag) and table row (a last cell with the tag) of the given pages
    (name -> text). Decision numbers are those the section's own text names."""
    found: list[tuple[str, str]] = []
    for name, text in pages.items():
        label: str | None = None
        tag = ""
        body: list[str] = []
        fence = False
        for line in [*text.splitlines(), "# end"]:
            if line.startswith(("```", "~~~")):
                fence = not fence
            if fence:
                continue
            if line.startswith("#"):
                if label is not None and tag in PENDING_TAGS:
                    found.append(_entry(name, label, tag, _numbers(" ".join(body))))
                m = _HEADING.match(line)
                label, tag, body = (m.group(1), m.group(2), []) if m else (None, "", [])
            elif line.startswith("|") and (m := _ROW_TAG.search(line)):
                if m.group(1) in PENDING_TAGS:
                    cell = line.strip().strip("|").split("|")[0].strip()
                    found.append(_entry(name, cell, m.group(1), _numbers(line)))
            else:
                body.append(line)
    return found


def pending_rows(data: dict[str, Any]) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for row in data.get("row", []):
        tag = row.get("tag")
        if tag in PENDING_TAGS:
            label = str(row.get("topic") or row["xoxo"]).replace("\n", " ")
            if len(label) > 60:
                label = label[:57] + "..."
            found.append(
                _entry(
                    "docs/differences_from_xonsh.toml",
                    label,
                    tag,
                    list(row["decisions"]),
                )
            )
    return found


def pending(data: dict[str, Any]) -> list[str]:
    """The lines of ``--pending``: [open] first, then [agent], then the count."""
    pages = {
        f"docs/{p.name}": p.read_text(encoding="utf-8")
        for p in sorted((ROOT / "docs").glob("*.md"))
        if f"docs/{p.name}" not in OUTPUTS  # generated: its rows come from the TOML
    }
    entries = pending_pages(pages) + pending_rows(data)
    lines = [line for t in PENDING_TAGS for tag, line in entries if tag == t]
    counts = {t: sum(1 for tag, _ in entries if tag == t) for t in PENDING_TAGS}
    lines.append(
        f"{len(entries)} waiting: {counts['open']} [open], {counts['agent']} [agent]"
    )
    return lines


def main(argv: list[str]) -> int:
    check = "--check" in argv
    show_pending = "--pending" in argv
    unknown = [a for a in argv if a not in ("--check", "--pending", "xonsh")]
    if unknown or (check and show_pending):
        print(f"usage: {COMMAND} [--check | --pending]", file=sys.stderr)
        return 2
    data = load()
    errors = validate(data)
    if errors:
        print("docs/differences_from_xonsh.toml:", *errors, sep="\n  ", file=sys.stderr)
        return 1
    if show_pending:
        print(*pending(data), sep="\n")
        return 0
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
