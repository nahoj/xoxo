# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (M20 review, 2026-11-22):
- M20 accepted: `xoxo-lsp` gives semantic tokens, diagnostics and completion. Your later changes (pygls a normal dependency, `-` as a trigger, `docs/xoxo-lsp.md` and `docs/editors/`) are recorded in decisions 123, 131 and 132. I took 124, 125 and 127 as confirmed, since you removed them from this page.
- Your commit 4a37ac5 edited the generated `differences_from_xonsh.md`/`.html` but not the toml, so 3 docs rows failed. I put your words (", not urgent (notes)") into the toml and fixed the `editor support` row (it still said "extra `lsp`"); you committed both as 3bd858d.
- Found by hand: if a process exits while jedi writes its cache, the truncated file breaks Python completion for good, in the REPL too (T21.0a). The compile error blinks off at every keystroke (T21.0b). A check that raises is never reported (T21.0c). Also, a `# (` comment hid T20.0a's hint: I fixed that in the review.
- Suite on 3.14 and 3.13, `-m perf` 45/45 and the LSP rows (12 times under load) all pass. Seeds 1–6 pass, but seed 3 failed one unknown row once and then passed 7 times.

## What I need from you

- `uv run python tools/gen_docs.py --pending` lists every doc section and `../docs/differences_from_xonsh.toml` row tagged `[open]` or `[agent]`. To approve one, change its tag to `[PO]`.
- Still open: decisions 85, 67.
- M21's scope after the fixes T21.0a–c (a direction session).
- Optional: atuin's xonsh script never keeps an inherited `$ATUIN_SESSION` (a str `$ATUIN_SHLVL` against xonsh's int `$SHLVL`; xonsh has the same bug). (a) leave it (interim); (b) report it to atuin.
- By hand, when you can: `xoxo-lsp` in your IDE (LSP4IJ), with `docs/editors/jetbrains.md`. The Neovim and Helix snippets were not run (neither tool is installed).

## Resuming (for agents)

- Loop: `../.claude/workflows/xoxo-milestones.js`; next: T21.0a–c (TASKS.md M21), one session, in order; then the review of the fixes and a direction session for M21's scope.
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). With agent-tui, put the variables inside the command and type `echo $HOME` first. Run `-m perf` for budgeted paths and at a milestone's end, and seeds 1-6 after a scanner or analysis change. The suite is `tools/test.py -n auto` (`-m perf` serial). Run the 3.13 suite in the sandbox too, from `.venv-py313` (Conventions).
- `docs/differences_from_xonsh.md` and `.html` are generated from the toml: edit the toml, then run `tools/gen_docs.py`.
