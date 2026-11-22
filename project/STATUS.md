# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (closing review of M19, 2026-11-22):
- T19.1 accepted: `xoxo.shell` is now `xoxo.interpreter` and `xoxo.repl`, no behaviour change. The review fixed a few stale names and one assertion that could no longer fail; no new task. M19 is closed.
- Suite: 10 runs on 3.14 in a row, all passed with no warnings summary; the 3.13 suite, seeds 1–6 and `-m perf` pass.
- Next: T20.0a (inside a block, `for i in range(2): echo hi` prints a bare "invalid syntax"; it should get the "prefix with `$ `" hint, as `ls -la` does), then T20.1 (the language server design).

## What I need from you

- `uv run python tools/gen_docs.py --pending` lists every doc section and `../docs/differences_from_xonsh.toml` row tagged `[open]` or `[agent]`. To approve one, change its tag to `[PO]`. Count today: 57 (4 `[open]`, 53 `[agent]`).
- Still open: decisions 85, 67.
- Decision 122 (yes, light): the pre-commit hook you installed today pinned ruff 0.8.6 and mypy 1.14.1 from T1.1, so it rejected code no task touched. It now runs the locked ruff and mypy through `uv run`, as CI does. To undo it, restore the mirror repos with current `rev`s.
- Interims you may change: the six reason names of `../docs/differences_from_xonsh.toml` (107); the four tags (108).
- Optional: atuin's xonsh script never keeps an inherited `$ATUIN_SESSION` (it compares a str `$ATUIN_SHLVL` with xonsh's int `$SHLVL`; xonsh has the same bug). Options: (a) leave it (interim); (b) report it to atuin. Nothing in xoxo depends on it.
- By hand: scenario 11 of `../tests/e2e/README.md` (toolbar markers) in a real terminal, `ls {a,b}/x⇥` (bottom line: "not completed after a closed `{…}`"), and Shift+Enter in your own terminal.
- `tools/unwrap_md.py` (yours, untracked) joins 4-space indented code blocks. Fix it before you use it again.
- After T20.1 (the language server design): the confirmations it lists here.

## Resuming (for agents)

- Loop: `../.claude/workflows/xoxo-milestones.js`; next: T20.0a (TASKS.md M20), then the design session T20.1.
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). With agent-tui, put the variables inside the command and type `echo $HOME` first. Run `-m perf` for budgeted paths and at a milestone's end, and seeds 1-6 after a scanner or analysis change. The suite is `tools/test.py -n auto` (`-m perf` serial). Run the 3.13 suite in the sandbox too, from `.venv-py313` (Conventions).
