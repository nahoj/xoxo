# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (M14 review, 2026-11-19):
- M14 accepted: bash habits (`for …; do`, `if [ ]; then`, `$((1+2))`, `<<EOF`, `type ls`,
  `d["a"]`) get one message and one hint. A ^C lost at a script's start is fixed (T14.0a).
- M15 done so far: T15.0a–e, braces, `failglob`, `shopt`, `command` (T15.1–T15.7). Planned
  at your request: brace completion (T15.8–9, A§13.10): `ls src/{co⇥` lists `src/co…`.
- Python 3.13 supported again (your call, 2026-11-19): suite on 3.13 and 3.14, perf on 3.14.

## What I need from you

- `uv run python tools/gen_docs.py --pending` lists every doc section and
  `../docs/differences_from_xonsh.toml` row tagged `[open]` or `[agent]`: approve one by changing its tag
  to `[PO]`. Count today: 67 (10 `[open]`, 57 `[agent]`).
- **103**: how far is the block after a nested line indented? Interim: past the
  innermost header's column (24 spaces after `with open(p) as fh: for line in fh:`).
  Option: anything past the line (4 spaces), at the cost of T12.3b.
- **94**: the mode after a colon (Python now). Also open: 85, 67, 68 (`ARCHITECTURE.md` §17).
- Interims you may change: atuin off by default and no Up binding (106); the six
  reason names of `../docs/differences_from_xonsh.toml` (107); the four tags (108).
- By hand: scenario 11 of `../tests/e2e/README.md` (toolbar markers) in a real terminal.

## Resuming (for agents)

- Loop: `../.claude/workflows/xoxo-milestones.js`; next: T15.8, T15.9 (one session, in
  order), then the M15 review. Then stop (the author's request); T16.1 waits for it.
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`); agent-tui:
  variables inside the command, `echo $HOME` first. `-m perf` for budgeted paths and at a
  milestone's end; seeds 1-6 after a scanner change; `pytest -n auto` (`-m perf` serial);
  the 3.13 suite at a milestone's end (TASKS Conventions).
