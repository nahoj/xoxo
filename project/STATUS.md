# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (M21 review, 2026-11-23):
- M21 is built and accepted: `)` inside `![`, bash globs through wcmatch (`[^a]`, `[[:alpha:]]`, `globfollow`, `dotglob`, `nocaseglob`), string aliases as xoxo U, `alias`/`unalias` (`source-xoxo aliases.sh` works, Ubuntu's default aliases too), function aliases on the main thread when alone.
- The review found five defects, planned as T22.0a–e (TASKS.md M22). The worst: a function alias that runs its own name (`def myls(args): $ ls -d @(args)`) is called three times, and a user's `cd` wrapper cannot reach the real `cd` (xonsh's "Recursive calls" error). Also `which ll` crashes on a text alias, and `f &` with a function alias prints nothing (older than M21).
- Your T21.10 (`$PWD`) and T21.11 (`$?` after a P statement) are not started: they come after the fixes. The review added a row to T21.10 (a `mkcd` function alias) and a pitfall to T21.11.
- All checks green: both suites, `-m perf`, seeds 1–6.

## What I need from you

- 142 (light, new): inside a user's alias named like a builtin (`aliases["cd"] = mycd`, `alias cd='cd /tmp && pwd'`), the name runs the builtin it replaced; so does `command cd` (interim, built by T22.0a). (b) the program of that name (xonsh's reading: `cd` not found); (c) bash's function rule (it calls itself; needs a `builtin` command).
- 135 (light): an alias of several commands used as a stage of a pipeline (`up | wc`), with `&` or in `!(…)` is an error (interim). bash reads the text into the line (`cd .. && ls | wc`). Also: arguments always go at the end (no `$args`); a list alias's words are never expanded again (xonsh expands `$HOME` in them); `@(x)` in an alias reads the top-level namespace.
- 137 (light): a function alias alone gets `spec=None`, `stack=None`. In a pipeline it stays in xonsh's thread, whose commands are not piped. (c) would fix that (T21.9).
- 138 (light): the names `globfollow`, `dotglob`, `nocaseglob`; `globfollow` on by default (today's behaviour; bash ≥ 4.3 does not follow).
  - in `../docs/language.md` groupe ce qui concerne le glob dans une section et note les différences avec bash, zsh et xonsh et les options.
- 139: you asked for an `extglob` option, but an option cannot change how a line is scanned (rule 1), and `@(` is Python. Interim: no extended globs. (b): `?(…)`, `*(…)`, `+(…)`, `!(…)` always on, no `@(…)`, no option (T21.8).
  - PO: ok
- 141 (light): your commit 8d3dcb6 tagged `xontrib` `[provisional]`; it is now a fifth tag ("your choice for now", not listed by `--pending`). Rename or drop it if you meant something else.
  - PO: ok
- T21.10 and T21.11 have "to decide" items with interims in TASKS.md (`on_chdir` not fired by the `$PWD` sync; `x = $(false)`, a compound P statement and scripts reset `$?` to 0).
- `uv run python tools/gen_docs.py --pending` (M21's rows are tagged `[open]` or `[agent]`). Still open: decisions 85, 67.
- Optional: atuin's xonsh script never keeps an inherited `$ATUIN_SESSION` (xonsh has the same bug). (a) leave it (interim); (b) report it to atuin.
  - PO: wats the effect?
- By hand, when you can: `xoxo-lsp` in your IDE (LSP4IJ), with `docs/editors/jetbrains.md`.
  - PO: works great

## Resuming (for agents)

- Loop: `../.claude/workflows/xoxo-milestones.js`; next: T22.0a–e (TASKS.md M22), in order, two or three per session; then T21.10, T21.11; then the direction session (M22's scope). T21.8/T21.9 only on an answer.
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). With agent-tui, put the variables inside the command and type `echo $HOME` first. The suite is `tools/test.py -n auto` (`-m perf` serial); the 3.13 suite from `.venv-py313` (Conventions).
- `docs/differences_from_xonsh.md` and `.html` are generated from the toml: edit the toml, then run `tools/gen_docs.py`.
