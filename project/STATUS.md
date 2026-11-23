# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (M20 review, 2026-11-22):
- M20 accepted; its fixes T21.0a–c are built (jedi's truncated cache, the compile error that blinked, a check that raises).
- Your notes of 2026-11-22 are designed, no code yet: `project/notes/2026-11-22_aliases-globs-design.md`, decisions 135–140, SPEC §5.1, §5.3, §6.4, §13.1 (new), A§10.8 (new), tasks T21.1–T21.7 in TASKS.md M21.
- Aliases: a string alias is compiled as xoxo U when set. A one-command alias replaces the command, a pipeline alias is spliced in (`psg x | wc -l`), an alias of several commands runs alone as a group `{ … }` (so `cd` stays). `alias`/`unalias` are builtins, so `source-xoxo aliases.sh` works. A function alias alone runs on the main thread: I found that in xonsh's thread its commands write to the terminal, not to the pipe, and a program it starts gets no terminal.
- Globs: wcmatch replaces the stdlib glob (bash's `[^a]`, `[[:alpha:]]`), with `globfollow` (on), `dotglob`, `nocaseglob`. I kept bracex and xoxo's tilde: wcmatch's `BRACE` and `GLOBTILDE` only work inside a glob pattern, after substitution.

## What I need from you

- 135 (light): an alias of several commands used as a stage of a pipeline (`up | wc`), with `&` or in `!(…)` is an error (interim). bash reads the text into the line (`cd .. && ls | wc`). Also: arguments always go at the end (no `$args`); a list alias's words are never expanded again (xonsh expands `$HOME` in them); `@(x)` in an alias reads the top-level namespace.
- 137 (light): a function alias alone gets `spec=None`, `stack=None`. In a pipeline it stays in xonsh's thread, whose commands are not piped. (c) would fix that (T21.9).
- 138 (light): the names `globfollow`, `dotglob`, `nocaseglob`; `globfollow` on by default (today's behaviour; bash ≥ 4.3 does not follow).
- 139: you asked for an `extglob` option, but an option cannot change how a line is scanned (rule 1), and `@(` is Python. Interim: no extended globs. (b): `?(…)`, `*(…)`, `+(…)`, `!(…)` always on, no `@(…)`, no option (T21.8).
- 141 (light): your commit 8d3dcb6 tagged `xontrib` `[provisional]`, a tag the docs check did not know. I made it a fifth tag ("your choice for now", not listed by `--pending`) in `tools/gen_docs.py` and `docs/README.md`; rename or drop it if you meant something else.
- `uv run python tools/gen_docs.py --pending` (the new rows are tagged `[open]` or `[agent]`). Still open: decisions 85, 67.
- Optional: atuin's xonsh script never keeps an inherited `$ATUIN_SESSION` (xonsh has the same bug). (a) leave it (interim); (b) report it to atuin.
- By hand, when you can: `xoxo-lsp` in your IDE (LSP4IJ), with `docs/editors/jetbrains.md`.

## Resuming (for agents)

- Loop: `../.claude/workflows/xoxo-milestones.js`; next: T21.1–T21.7 (TASKS.md M21), in order, two or three per session; T21.8/T21.9 only on an answer. T21.1 and T21.2 change the scanner: seeds 1–6 and `-m perf`.
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). With agent-tui, put the variables inside the command and type `echo $HOME` first. The suite is `tools/test.py -n auto` (`-m perf` serial); the 3.13 suite from `.venv-py313` (Conventions).
- `docs/differences_from_xonsh.md` and `.html` are generated from the toml: edit the toml, then run `tools/gen_docs.py`.
