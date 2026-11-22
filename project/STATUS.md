# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (review of T19.0a–d, 2026-11-22):
- T19.0a–d accepted: the jedi row no longer depends on the 2 s deadline, a row checks where `on_ptk_create` bindings go, the ^R row checks the error text, and README's "A short session" has one line per command again (all indented code blocks restored, checked in every file 243204e touched).
- Your commit e1255d2 (T19.1 shell split, M20 language server) landed during the review, so M19 stays open until T19.1. Its closing review comes after that.
- Found by hand: inside a block, `for i in range(2): echo hi` prints a bare "invalid syntax" with no hint, while `ls -la` there gets "prefix with `$ `". Fix T20.0a is scheduled after T19.1 and before T20.1. Only the message changes.
- Suite: 16 runs on 3.14, all passed with no warnings summary. `-m perf` and seeds 1–6 pass. The first 3.13 run failed on a property row with a wrong oracle (`{1..1}` is a one-word expansion). I fixed that row, and 3.13 now passes.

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

- Loop: `../.claude/workflows/xoxo-milestones.js`; next: T19.1 (TASKS.md M19), then M19's closing review, then T20.0a, then the design session T20.1.
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). With agent-tui, put the variables inside the command and type `echo $HOME` first. Run `-m perf` for budgeted paths and at a milestone's end, and seeds 1-6 after a scanner or analysis change. The suite is `tools/test.py -n auto` (`-m perf` serial). Run the 3.13 suite in the sandbox too, from `.venv-py313` (Conventions).
