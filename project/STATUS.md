# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

## What I need from you

- `uv run python tools/gen_docs.py --pending` lists every doc section and `../docs/differences_from_xonsh.toml` row tagged `[open]` or `[agent]`. To approve one, change its tag to `[PO]`. Count today: 57 (4 `[open]`, 53 `[agent]`).
- Still open: decisions 85, 67.
- Optional: atuin's xonsh script never keeps an inherited `$ATUIN_SESSION` (a str `$ATUIN_SHLVL` against xonsh's int `$SHLVL`; xonsh has the same bug). (a) leave it (interim); (b) report it to atuin.

## Resuming (for agents)

- Loop: `../.claude/workflows/xoxo-milestones.js`; next: the M20 review (TASKS.md M20).
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). With agent-tui, put the variables inside the command and type `echo $HOME` first. Run `-m perf` for budgeted paths and at a milestone's end, and seeds 1-6 after a scanner or analysis change. The suite is `tools/test.py -n auto` (`-m perf` serial). Run the 3.13 suite in the sandbox too, from `.venv-py313` (Conventions).
