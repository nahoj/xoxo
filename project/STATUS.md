# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (M20, 2026-11-22):
- T20.0a done: a command in a block that is not valid Python (`for i in range(2): echo hi`) gets the "prefix with `$ `" hint.
- T20.1 done (design, no code): the language server is `ARCHITECTURE.md` §21, decisions 123–132, the reasons in `notes/2026-11-22_language-server-design.md`. Tasks T20.2–T20.6 are written and none waits on you.
- Decision 133 (yes, light; T20.3): the L1/L1b tests assert 3× the budgets (60/120 ms) like every perf file; the budgets (20/40 ms p95) stay and §13.8 records the near miss (L1 p95 24–30 ms in pytest, median 11–13 ms). Undo: raise the budgets, or make `spans` incremental.
- M20 is built (T20.2–T20.6): `xoxo-lsp` with semantic tokens, diagnostics and completion; the user's page is `../docs/xoxo-lsp.md`. Next: the M20 review.

## What I need from you

- To confirm, light (each is built with its interim, cheap to change):
  - 124: M20 builds `initialize`, sync, semantic tokens (full), diagnostics, completion. Hover, definition, references, document symbols and signature help wait (§20): hover and definition need jedi on the whole file, a design of its own.
  - 125: the colours. Each highlighting class gets a standard LSP token type: commands `function`, keywords and `$ `/`@ ` `keyword`, `$(`/`@(` `macro`, strings `string`, escapes `regexp`, `$VARS` and `NAME=` `property` (IntelliJ's field colour; `variable` would be underlined), operators and pipes `operator`, comments `comment`; arguments and Python names stay plain.
  - 127: with no session, completion uses the IDE's environment (not your shell's), the workspace folder as the current directory, `$PATH` plus the 33 aliases of a session without rc (your rc's aliases are unknown), carapace and jedi on (both can be turned off from the client's initialization options).
- `uv run python tools/gen_docs.py --pending` lists every doc section and `../docs/differences_from_xonsh.toml` row tagged `[open]` or `[agent]`. To approve one, change its tag to `[PO]`. Count today: 57 (4 `[open]`, 53 `[agent]`).
- Still open: decisions 85, 67.
- Decision 122 (yes, light): the pre-commit hook runs the locked ruff and mypy through `uv run`, as CI does. To undo it, restore the mirror repos with current `rev`s.
- Interims you may change: the six reason names of `../docs/differences_from_xonsh.toml` (107); the four tags (108).
- Optional: atuin's xonsh script never keeps an inherited `$ATUIN_SESSION` (a str `$ATUIN_SHLVL` against xonsh's int `$SHLVL`; xonsh has the same bug). (a) leave it (interim); (b) report it to atuin.
- By hand (also: the Neovim and Helix snippets of `../docs/xoxo-lsp.md` were not run, the tools are not installed; Helix probably shows no semantic colours): scenario 11 of `../tests/e2e/README.md` (toolbar markers) in a real terminal, `ls {a,b}/x⇥` (bottom line: "not completed after a closed `{…}`"), Shift+Enter in your own terminal; `xoxo-lsp` in your IDE through LSP4IJ, with `../docs/xoxo-lsp.md`.
- `tools/unwrap_md.py` (yours, untracked) joins 4-space indented code blocks. Fix it before you use it again.

## Resuming (for agents)

- Loop: `../.claude/workflows/xoxo-milestones.js`; next: the M20 review (TASKS.md M20).
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). With agent-tui, put the variables inside the command and type `echo $HOME` first. Run `-m perf` for budgeted paths and at a milestone's end, and seeds 1-6 after a scanner or analysis change. The suite is `tools/test.py -n auto` (`-m perf` serial). Run the 3.13 suite in the sandbox too, from `.venv-py313` (Conventions).
