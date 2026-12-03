# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

T33.1–T33.5 done (implementer runs); next: T33's review. Decisions 180–185 were written at planning.

- Decision 181: the completion inserts `\src\me`, not your `\src\me\` (a trailing `\` makes Enter continue the line). Keep it, or (a)?
- Decision 185: `help` shows a builtin's section of `docs/builtin_unix_commands.md` (packaged), not its docstring as the wish said. Keep it, or (a)?
- T33.3: beyond the task's list, zsh differs on `cd -` (prints only interactively), `source` (a zsh script), a glob as command name (runs the first match), `((…))`, `[[ -o … ]]`: rows added.
- T33.4: `help` of an alias whose target is unknown prints nothing for it (no "not found" line); a file's help is `man`, else `--help`; checked by hand with `PAGER=cat`, not in agent-tui.
- Moved to the backlog: Alt-h and subcommand help (`nahoj.md`); three small follow-ups (`agent-proposed.md`, "From T33's plan").
- T31.5's implementer ran `xoxo -c` twice with your real HOME: `~/.local/share/xoxo` (history) may hold its probes.
- `uv run` rewrites `uv.lock` here (global `exclude-newer`): not committed.
