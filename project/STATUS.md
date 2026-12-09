# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

T36 reviewed and closed, except T36.11 (your choice first). Review fixes made in the review commit: a lone `$x # c` followed by more lines ran only `$x`; five docstrings broken by T36.4's citation removal.
- T36.4 (agent's choice): decisions pruned from 197 to 42 entries (18 kB); citations of deleted numbers dropped. Some entries merge several (28 holds 50; 123 holds 124, 167–172, 178; 135 holds 159; 188 holds 189). Glance at the kept list for one you want back.
- T36.1 (decision 198): `@x.y`, `@x[0]`, a second call and bare text after the name are errors with an `@(…)` hint (`curl -d @data.json` too: its hint gives the quoted text). `@` alone stays literal; the first word of a statement stays literal.
- T36.2 (agent's choice): the prefill for a lone `@name` is `$ @(name)`, not `$ @name` as the task said: `$ @name` runs a command named `@name` (first word literal).
- T36.3 (agent's choice): only the glued string-prefix hint (`f"…"`) was ambiguous; it now also gives the text (`'f'"…"`).
- T36.9: `ls &1` is now `ls &` then `1`; the typo `2> &1` gives the redirection's error.
- T36.10, PO: `<(L)` is a temp file (decision 197). Keep it, or bash's stream (a FIFO fed by a thread, `L`'s status lost)?
- T36.11, PO: a completer per command: `project/notes/2026-12-08_custom-completers.md`. (a) `config.completers`, (b) xonsh's protocol, or (c) carapace specs only? Recommended: (a), with (c) documented.
- Decision 185: `help` shows a builtin's section of `docs/builtin_unix_commands.md`, not its docstring. Keep it?
- `uv run` rewrites `uv.lock` here (global `exclude-newer`): not committed.
