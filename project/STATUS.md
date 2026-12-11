# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

The wish list of 2026-12-12 is T38–T48 in TASKS.md (planned, nothing built). Its designs are decisions 200–204 and the rewritten 115, 135, 150.

- Deviations: `=(cmd)` is an error with the hint `<(cmd)`, not a synonym (decision 200). Python statements inside groups and `$(…)`, a pager for big values and completion after `=` went to `backlog/agent-proposed.md`. Builtins: only xoxo's own move to the package; Xonsh's wrapped ones (`cd`, `disown`, …) stay (decision 115). `backlog/nahoj.md` is untracked: its lines on bytes/streaming and jc (now T45–T47) are yours to delete.
- Notable choices: a compound after `;` takes its keyword's column for clauses, as after `@ ` (T43); a group stage changes the process's cwd while it runs (decision 203); closing `Job.lines()` early terminates the job (decision 204).
- PO questions:
  - T39: rich as a new dependency for the prompt's display, and the table rule (decision 201)?
  - T40: dicts and dict/list elements fed to stdin as JSON lines (decision 202)?
  - T42: `export`, `unset` and a logical `pwd` as builtins (today hints and `/usr/bin/pwd`)?
  - T47: `.parse()` raising `LookupError`, rather than your `outval` returning `None` (decision 204)?
