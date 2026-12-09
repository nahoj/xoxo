# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

T36 open (T36.1–T36.10 done); T36.5–T36.10 planned 2026-12-08. Decisions 33, 115, 137, 176 (rewritten) and 197 (new) state their design ahead of the code (TASKS.md, T36's intro).
- T36.4 (agent's choice): decisions pruned from 197 to 42 entries (18 kB); the other facts live in docs, tests and code. Citations of deleted numbers were dropped, not rewritten. Some entries merge several (28 holds 50; 123 holds 124 and 167–172, 178; 135 holds 159; 188 holds 189; 148 and 150 hold what they cited). Glance at the kept list for one you want back.
- T36.2 (agent's choice): the prefill for a lone `@name` is `$ @(name)`, not `$ @name` as the task says: the first word of a statement stays literal (decorators), so `$ @name` runs a command named `@name`. A lone `$NAME` or `@name` is read as complete on Enter (`repl/keys.py`), displayed as `@ …` (`repl/loop.py`, `syntax.lone_value`).
- T36.3 (agent's choice): only the string-prefix hint (`f"…"`, `p"…"`, `g"…"` glued in a word) was ambiguous; it now also gives the text reading (`'f'"…"`). The other hints were left: one reading, or both already (`at_name_hint`, parser's `$ @(x)` / `@ x`).
- T36.9: `L1 & L2` built as the reference said; decision 33 rewritten. `ls &1` is now `ls &` then `1` (valid); the typo `2> &1` gives the redirection's message in any form.
- T36.7 (agent's choice): `interpreter/builtins/` with `alias`, `help`, `options` (`set` and `shopt`), `source`; xonsh's wrapped builtins stay in `runtime.xonsh_builtins` (decision 115).
- T36.8: per-thread descriptors (`Threaded.fds`), given to commands as `/dev/fd/N` and to `print` through xonsh's dispatchers (decision 176); built as the task says.
- T36.10, PO: `<(L)` built as a temp file (decision 197: `L` ends before the command starts, its failure raises; `Owning` words carry the files to their command). Keep it, or bash's stream (a FIFO fed by a thread, `L`'s status lost)? A `<(L)` in `[[ … ]]` is not removed until the session ends.
- T36.11, PO: a completer per command: `project/notes/2026-12-08_custom-completers.md`. (a) `config.completers`, (b) xonsh's protocol, or (c) carapace specs only? Recommended: (a), with (c) documented.
- Decision 185: `help` shows a builtin's section of `docs/builtin_unix_commands.md`, not its docstring. Keep it, or (a)?
- `uv run` rewrites `uv.lock` here (global `exclude-newer`): not committed.
- T36.1 (agent's choice, decision 198): `@x.y`, `@x[0]`, a second call and bare text after the name are errors with an `@(…)` hint; `@` alone stays literal, but at the end of a completion prefix it opens the form; no `NAME=v @x` or pipe-stage `@x`.
