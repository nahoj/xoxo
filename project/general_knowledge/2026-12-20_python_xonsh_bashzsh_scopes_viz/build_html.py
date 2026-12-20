"""Build a self-contained HTML page of the scopes inventory (no IDE, no network).

Run with a Python that has pygments and xonsh (the xoxo tool env):
    ~/.local/share/uv/tools/xoxo/bin/python -I build_html.py OUTPUT.html
Needs graphviz's `dot` for the diagrams.
"""

import html
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_view as g
from pygments import highlight
from pygments.formatters import HtmlFormatter

try:
    from xonsh.pyghooks import XonshLexer as Lexer
except Exception:  # xonsh not importable: Python colours are close enough
    from pygments.lexers import PythonLexer as Lexer

NODE = {  # tone: (fill, border)
    "neutral": ("#262626", "#555555"),
    "info": ("#172036", "#3b5f9e"),
    "warning": ("#2e2610", "#8a6d1a"),
    "danger": ("#2e1616", "#8a3434"),
    "success": ("#10291a", "#2a8a4c"),
}
EDGE = {
    None: "#8a8a8a",
    "warning": "#e0a800",
    "success": "#22c55e",
    "info": "#4f8ff7",
    "danger": "#ef4444",
}
BADGE = {
    "info": "#3b82f6",
    "outline": "#9ca3af",
    "neutral": "#6b7280",
    "warning": "#d97706",
    "primary": "#8b5cf6",
    "danger": "#dc2626",
    "success": "#16a34a",
}


def dot_svg(diagram: dict) -> str:
    lines = [
        "digraph G {",
        'bgcolor="transparent"; rankdir=TB; nodesep=0.35; ranksep=0.45;',
        'node [shape=box style="rounded,filled" fontname="sans-serif" fontsize=11 fontcolor="#e5e5e5" margin="0.15,0.07"];',
        "edge [penwidth=1.4 arrowsize=0.7];",
    ]
    for n in diagram["nodes"]:
        fill, border = NODE[n.get("tone", "neutral")]
        label = f"<b>{html.escape(n['label'])}</b>"
        if n.get("detail"):
            label += f'<br/><font point-size="9" color="#a3a3a3">{html.escape(n["detail"])}</font>'
        lines.append(
            f'"{n["id"]}" [label=<{label}> fillcolor="{fill}" color="{border}"];'
        )
    for e in diagram["edges"]:
        lines.append(f'"{e["from"]}" -> "{e["to"]}" [color="{EDGE[e.get("tone")]}"];')
    lines.append("}")
    svg = subprocess.run(
        ["dot", "-Tsvg"],
        input="\n".join(lines),
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return svg[svg.index("<svg") :]


def badge(reach: str) -> str:
    color = BADGE[g.REACH_BADGES[reach]]
    return (
        f'<span class="badge" style="border-color:{color};color:{color}">{reach}</span>'
    )


def table(rows, cols) -> str:
    head = "".join(f"<th>{html.escape(label)}</th>" for _, label in cols)
    body = []
    for r in rows:
        cells = []
        for field, _ in cols:
            v = r[field]
            cells.append(f"<td>{badge(v) if field == 'reach' else html.escape(v)}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")
    return (
        f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"
    )


fmt = HtmlFormatter(noclasses=True, style="monokai", nobackground=True)


def examples() -> str:
    out = []
    for title, code in g.XO_EXAMPLES:
        out.append(
            f"<details><summary>{html.escape(title)}</summary>"
            f"<div class=code>{highlight(code, Lexer(), fmt)}</div></details>"
        )
    return "".join(out)


def card(key: str, title: str, extra: str = "") -> str:
    return (
        f"<section class=card><h3>{html.escape(title)}</h3>"
        f"<p class=legend>{html.escape(g.LEGENDS[key])}</p>"
        f"<div class=diagram>{dot_svg(g.diagrams[key])}</div>{extra}</section>"
    )


MECH = [("m", "Mechanism"), ("reach", "Reach"), ("what", "Effect")]
legend = html.escape(g.reach_legend.replace("**Reach:**", "Reach:"))

tabs = [
    (
        "Lookup chains",
        card("py", "Python: a bare name")
        + card("xo", "xonsh: $X", examples())
        + card("sh", "bash / zsh: $x"),
    ),
    (
        "Side by side",
        table(
            g.compare_rows,
            [("c", "Concept"), ("py", "Python"), ("xo", "xonsh"), ("sh", "bash / zsh")],
        ),
    ),
    ("Python", f"<p class=legend>{legend}</p>" + table(g.python_rows, MECH)),
    (
        "xonsh",
        f"<p class=legend>{legend} · Python mode also has every Python mechanism.</p>"
        + table(g.xonsh_rows, MECH),
    ),
    ("bash / zsh", f"<p class=legend>{legend}</p>" + table(g.sh_rows, MECH)),
]

buttons = "".join(
    f'<button data-i="{i}"{" class=on" if i == 0 else ""}>{html.escape(t)}</button>'
    for i, (t, _) in enumerate(tabs)
)
panels = "".join(
    f'<div class=panel data-i="{i}"{"" if i == 0 else " hidden"}>{c}</div>'
    for i, (_, c) in enumerate(tabs)
)

page = f"""<!DOCTYPE html>
<html lang=en><head><meta charset=utf-8>
<title>Variable scopes and name–value mechanisms: Python, xonsh 0.25, bash/zsh</title>
<style>
body {{ background:#171717; color:#e5e5e5; font:14px/1.45 system-ui, sans-serif; margin:24px auto; max-width:1000px; padding:0 16px; }}
h1 {{ font-size:18px; font-weight:600; }}
.tabs button {{ background:none; border:1px solid transparent; color:#a3a3a3; padding:4px 10px; border-radius:6px; font:inherit; cursor:pointer; }}
.tabs button.on {{ color:#fff; border-color:#525252; background:#262626; }}
.card {{ background:#1f1f1f; border:1px solid #333; border-radius:10px; padding:12px 16px; margin:14px 0; }}
.card h3 {{ margin:0 0 4px; font-size:15px; }}
.legend {{ color:#a3a3a3; font-size:12px; margin:4px 0 10px; }}
.diagram {{ background:#121212; border-radius:6px; padding:10px; text-align:center; overflow-x:auto; }}
.diagram svg {{ max-width:100%; height:auto; }}
details {{ border-top:1px solid #333; padding:6px 0; }}
summary {{ cursor:pointer; }}
.code pre {{ background:#121212; padding:10px 12px; border-radius:6px; overflow-x:auto; font:12.5px/1.45 ui-monospace, monospace; }}
table {{ border-collapse:collapse; width:100%; margin-top:8px; }}
th, td {{ text-align:left; vertical-align:top; padding:6px 8px; border-bottom:1px solid #2e2e2e; }}
th {{ color:#a3a3a3; font-weight:500; }}
td:first-child {{ font-family:ui-monospace, monospace; font-size:12.5px; }}
.badge {{ border:1px solid; border-radius:9px; padding:0 7px; font-size:11.5px; white-space:nowrap; }}
</style></head><body>
<h1>Variable scopes and name–value mechanisms: Python, xonsh 0.25, bash/zsh</h1>
<p>Python and xonsh's bare names are <b>lexical</b>; shell variables are <b>dynamic</b> (callees see a caller's locals). xonsh's <code>$X</code> is one process table with per-thread layers on top.</p>
<nav class=tabs>{buttons}</nav>
{panels}
<script>
document.querySelectorAll('.tabs button').forEach(b => b.onclick = () => {{
  document.querySelectorAll('.tabs button').forEach(x => x.classList.toggle('on', x === b));
  document.querySelectorAll('.panel').forEach(p => p.hidden = p.dataset.i !== b.dataset.i);
}});
</script>
</body></html>
"""

Path(sys.argv[1]).write_text(page, encoding="utf-8")
