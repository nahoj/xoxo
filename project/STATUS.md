# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (M16 review, 2026-11-22):
- M16 accepted: `@.env`, `@.imp`, `@.lastcmd` in xonsh's spelling (decision 119), and
  the M15 fixes (`ls {..}/s⇥`; `for f in *` ⏎ alone gets the bash hint).
- The review fixed `@.⇥` at a line's start (it offered nothing). Next, T17.0a–g:
  `match @.x:`, `@.imp` modules that pass for modules, `@.env` errors, 3 flaky rows.
- M17's scope after these fixes is open (the direction session's, or yours).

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

- Loop: `../.claude/workflows/xoxo-milestones.js`; next: T17.0a–g (TASKS.md M17).
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`); agent-tui:
  variables inside the command, `echo $HOME` first. `-m perf` for budgeted paths and at a
  milestone's end; seeds 1-6 after a scanner or analysis change; `tools/test.py -n auto`
  (`-m perf` serial); the 3.13 suite in the sandbox too, from `.venv-py313` (Conventions).
