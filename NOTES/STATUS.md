# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (M13 review, 2026-11-19):
- M13 accepted: `config.atuin = True` records each input, ^R is atuin's, Up stays xoxo's.
- Docs: `docs/` (tagged sections), `XONSH.md` + sortable `docs/xonsh.html`, short README.
- M14 built (awaiting its review): bash habits (`for …; do`, `if [ ]; then`, `$((…))`,
  `<<EOF`, `type ls`) get one message and one hint; nothing else changes.

## What I need from you

- `uv run python tools/gen_docs.py --pending` lists every doc section and
  `docs/xonsh.toml` row tagged `[open]` or `[agent]`: approve one by changing its tag
  to `[author]`. Count today: 67 (10 `[open]`, 57 `[agent]`).
- **103**: how far is the block after a nested line indented? Interim: past the
  innermost header's column (24 spaces after `with open(p) as fh: for line in fh:`).
  Option: anything past the line (4 spaces), at the cost of T12.3b.
- **94**: the mode after a colon (Python now). Also open: 85, 67, 68 (`ARCHITECTURE.md` §17).
- Interims you may change: atuin off by default and no Up binding (106); the six
  reason names of `docs/xonsh.toml` (107); the four tags (108).

## By hand

- Scenario 11 of `tests/e2e/README.md` (toolbar markers) in a real terminal.

## Resuming (for agents)

- Loop: `.claude/workflows/xoxo-milestones.js`; next: the M14 review (A§11 "Bash forms"; scenario 27 of `tests/e2e/README.md`).
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`); agent-tui:
  variables inside the command, `echo $HOME` first. `-m perf` for budgeted paths and at a
  milestone's end; seeds 1-6 after a scanner change; `pytest -n auto` (`-m perf` serial).
