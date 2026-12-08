# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

T36 open (T36.1–T36.3 done); T36.5–T36.10 planned 2026-12-08. Decisions 33, 115, 137, 176 (rewritten) and 197 (new) state their design ahead of the code (TASKS.md, T36's intro).
- T36.2 (agent's choice): the prefill for a lone `@name` is `$ @(name)`, not `$ @name` as the task says: the first word of a statement stays literal (decorators), so `$ @name` runs a command named `@name`. A lone `$NAME` or `@name` is read as complete on Enter (`repl/keys.py`), displayed as `@ …` (`repl/loop.py`, `syntax.lone_value`).
- T36.3 (agent's choice): only the string-prefix hint (`f"…"`, `p"…"`, `g"…"` glued in a word) was ambiguous; it now also gives the text reading (`'f'"…"`). The other hints were left: one reading, or both already (`at_name_hint`, parser's `$ @(x)` / `@ x`).
- T36.5: `$(mise doctor | head)` captures the whole output too (not 10 lines). Cause: xonsh's threadable predictor refuses a command named by its path (`_MISE`), which then writes to the process's fd 1. A prototype of the fix passed the suite.
- T36.6: `not` is P at the top level (checked); only `and`, `as`, `in`, `is`, `or` are wrong in the doc.
- T36.9: the language reference already said "`&` ends a statement like `;` does"; decision 33 refused text after `&`. The task builds the reference's reading.
- T36.7 (agent's choice): `interpreter/builtins/` with `alias`, `help`, `options` (`set` and `shopt`), `source`; xonsh's wrapped builtins stay in `runtime.xonsh_builtins` (decision 115).
- T36.8 (agent's choice): per-thread descriptors, given to commands as `/dev/fd/N` and to `print` through xonsh's dispatchers (decision 176).
- T36.10, PO: `<(L)` is planned as a temp file (decision 197: `L` ends before the command starts, its failure raises). Keep it, or bash's stream (a FIFO fed by a thread, `L`'s status lost)?
- T36.11, PO: a completer per command: `project/notes/2026-12-08_custom-completers.md`. (a) `config.completers`, (b) xonsh's protocol, or (c) carapace specs only? Recommended: (a), with (c) documented.
- Decision 185: `help` shows a builtin's section of `docs/builtin_unix_commands.md`, not its docstring. Keep it, or (a)?
- `uv run` rewrites `uv.lock` here (global `exclude-newer`): not committed.
- T36.1 (agent's choice, decision 198): `@x.y`, `@x[0]`, a second call and bare text after the name are errors with an `@(…)` hint; `@` alone stays literal, but at the end of a completion prefix it opens the form; no `NAME=v @x` or pipe-stage `@x`.
