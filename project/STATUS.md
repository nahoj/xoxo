# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

The wish list of 2026-12-12 is T38–T48 in TASKS.md; T38, T39, T40 and T41 are built. Its designs are decisions 200–204 and the rewritten 115, 135, 150.

- Deviations: `=(cmd)` is an error with the hint `<(cmd)`, not a synonym (decision 200). Python statements inside groups and `$(…)`, a pager for big values and completion after `=` went to `backlog/agent-proposed.md`. Builtins: only xoxo's own move to the package; Xonsh's wrapped ones (`cd`, `disown`, …) stay (decision 115); T41 removed `command_builtin.kind_of` (its rows moved to `tests/interpreter/test_jobs_builtins.py`) and `XonshBackend.define_builtin` keeps `command` out of the alone-builtin path, since `start` rewrites `command NAME …`. `backlog/nahoj.md` is untracked: its lines on bytes/streaming and jc (now T45–T47) are yours to delete.
- Notable choices: `=NAME` is also a non-constant word for the compiler (`lower_u._constant`), so it reaches expansion; `=(` opens a balanced list in the scanner so its `)` raises no second error (T38); the Expansion steps are renumbered (glob is step 5); a compound after `;` takes its keyword's column for clauses, as after `@ ` (T43); a group stage changes the process's cwd while it runs (decision 203); closing `Job.lines()` early terminates the job (decision 204); a value whose `repr` raises is shown by rich as `<repr-error …>`, not raised (T39: rich catches it); table columns of numbers are right-aligned, the table has no outer edge (T39).
- PO questions:
  - T39: rich as a new dependency for the prompt's display, and the table rule (decision 201)?
  - T40: dicts and dict/list elements fed to stdin as JSON lines (decision 202): built, say if not wanted?
  - T42: `export`, `unset` and a logical `pwd` as builtins (today hints and `/usr/bin/pwd`)?
  - T47: `.parse()` raising `LookupError`, rather than your `outval` returning `None` (decision 204)?
