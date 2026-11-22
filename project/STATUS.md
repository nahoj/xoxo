# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (M17 review, 2026-11-22):
- M17 accepted: the M16 fixes, Python words in a nested `$ ` command (105, built),
  Alt+Enter runs and Shift+Enter is a newline (97, built; tried by hand in agent-tui).
- T17.0f was a real race (xonsh's shared detyped env copy); its fix costs 14 ms per
  env read from a thread, so each `ls ~/⇥`: T18.0a. T18.0b: two test rows made stronger.
- T17.0h (your CI failure) was the atuin row, fixed by T17.0e; CI checks it at your push.
- As you asked, the run stops after T18.0a–b. M18's scope after them is open.

## What I need from you

- `uv run python tools/gen_docs.py --pending` lists every doc section and
  `../docs/differences_from_xonsh.toml` row tagged `[open]` or `[agent]`: approve one by changing its tag
  to `[PO]`. Count today: 60 (5 `[open]`, 55 `[agent]`).
- Still open: decisions 85, 67, 68.
- Interims you may change: atuin off by default and no Up binding (106); the six
  reason names of `../docs/differences_from_xonsh.toml` (107); the four tags (108).
- By hand: scenario 11 of `../tests/e2e/README.md` (toolbar markers) in a real terminal,
  `ls {a,b}/x⇥` (bottom line: "not completed after a closed `{…}`"), and Shift+Enter in
  your own terminal (agent-tui could only send the raw sequences).
- The next milestone, once T18.0a–b are in.

## Resuming (for agents)

- Loop: `../.claude/workflows/xoxo-milestones.js`; next: T18.0a–b (TASKS.md M18), then stop.
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`); agent-tui:
  variables inside the command, `echo $HOME` first. `-m perf` for budgeted paths and at a
  milestone's end; seeds 1-6 after a scanner or analysis change; `tools/test.py -n auto`
  (`-m perf` serial); the 3.13 suite in the sandbox too, from `.venv-py313` (Conventions).
