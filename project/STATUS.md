# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (M15 review, 2026-11-21):
- M15 accepted: braces, `failglob`, `shopt`, `command`, brace completion (`ls src/{co⇥`
  lists `common/` `compiler/`; `cp f{,.b⇥` writes `.bak`). Suite ten times clean, perf,
  3.13 (now in the sandbox too) and seeds pass. Stopped, as you asked.
- Planned before `@.` (T16.1): `ls {..}/x⇥` wrongly gives the marker, one duplicated
  helper, and `for f in *` ⏎ alone at the prompt gets no hint (T16.0a–c).

## What I need from you

- `uv run python tools/gen_docs.py --pending` lists every doc section and
  `../docs/differences_from_xonsh.toml` row tagged `[open]` or `[agent]`: approve one by changing its tag
  to `[PO]`. Count today: 65 (7 `[open]`, 58 `[agent]`).
- **103**: how far is the block after a nested line indented? Interim: past the
  innermost header's column (24 spaces after `with open(p) as fh: for line in fh:`).
  Option: anything past the line (4 spaces), at the cost of T12.3b.
- **94**: the mode after a colon (Python now). Also open: 85, 67, 68 (`ARCHITECTURE.md` §17).
- Interims you may change: atuin off by default and no Up binding (106); the six
  reason names of `../docs/differences_from_xonsh.toml` (107); the four tags (108).
- By hand: scenario 11 of `../tests/e2e/README.md` (toolbar markers) in a real terminal,
  and `ls {a,b}/x⇥` (bottom line: "not completed after a closed `{…}`").

## Resuming (for agents)

- Loop: `../.claude/workflows/xoxo-milestones.js`; next, when the PO restarts it: T16.0a–c, T16.1.
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`); agent-tui:
  variables inside the command, `echo $HOME` first. `-m perf` for budgeted paths and at a
  milestone's end; seeds 1-6 after a scanner or analysis change; `tools/test.py -n auto`
  (`-m perf` serial); the 3.13 suite in the sandbox too, from `.venv-py313` (Conventions).
