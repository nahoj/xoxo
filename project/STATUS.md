# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (M18 review, 2026-11-22):
- M18 accepted: T18.0a–b (the M17 fixes) and T18.1, your decision 120: the REPL fires `on_precommand`, `on_postcommand`, `on_ptk_create`; atuin is loaded by its own `atuin init xonsh` from the rc file; `shell.atuin` and `config.atuin` are gone.
- Tried by hand with the real atuin (temp home): inputs recorded with their status, a leading-blank one skipped, ^R ⏎ runs and Tab fills, Up stays xoxo's.
- The docs said the REPL fires "no other event": xonsh's runtime still fires `on_chdir`, `on_envvar_*`, `on_*_spec_run`. The review corrected the texts.
- Fixes T19.0a–d: a jedi marker row failed twice under load, a row for the order of the handlers' bindings, a weak ^R row, and T19.0d: your commit 243204e joined the lines of indented code blocks (README's "A short session" is one line). M19's scope after them is open.

## What I need from you

- `uv run python tools/gen_docs.py --pending` lists every doc section and `../docs/differences_from_xonsh.toml` row tagged `[open]` or `[agent]`: approve one by changing its tag to `[PO]`. Count today: 57 (4 `[open]`, 53 `[agent]`).
- Still open: decisions 85, 67.
- Interims you may change: the six reason names of `../docs/differences_from_xonsh.toml` (107); the four tags (108).
- Optional: atuin's xonsh script never keeps an inherited `$ATUIN_SESSION` (it compares a str `$ATUIN_SHLVL` with xonsh's int `$SHLVL`; xonsh has the same bug). Options: (a) leave it (interim); (b) report it to atuin. Nothing in xoxo depends on it.
- By hand: scenario 11 of `../tests/e2e/README.md` (toolbar markers) in a real terminal, `ls {a,b}/x⇥` (bottom line: "not completed after a closed `{…}`"), and Shift+Enter in your own terminal.
- `tools/unwrap_md.py` (yours, untracked) joins 4-space indented code blocks; fix it before its next use (T19.0d restores the blocks without it).
- M19's scope after T19.0a–d.

## Resuming (for agents)

- Loop: `../.claude/workflows/xoxo-milestones.js`; next: T19.0a–d (TASKS.md M19), then a direction session for M19's scope.
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`); agent-tui: variables inside the command, `echo $HOME` first. `-m perf` for budgeted paths and at a milestone's end; seeds 1-6 after a scanner or analysis change; `tools/test.py -n auto` (`-m perf` serial); the 3.13 suite in the sandbox too, from `.venv-py313` (Conventions).
- Under load (an IDE indexing beside the suite) jedi rows that start a fresh process can miss the 2 s deadline: T19.0a.
