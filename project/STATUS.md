# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

The wish list of 2026-12-12 (T38–T48) is closed, T42 kept for you. Its designs are decisions 200–204 and the rewritten 115, 135, 150.

- Deviations: R3's fix (a shared save/restore of `sys.stdout` for function-alias stages) made `g | g2 | cat` hang about half the time, on a quiet machine too; the closing check reverted it. Its original flake (a stage's `print` on the terminal, about 1 run in 20 under load, from T36.8) is back and is T49. `=(cmd)` is an error with the hint `<(cmd)`, not a synonym (decision 200). Python statements inside groups and `$(…)`, a pager for big values and completion after `=` went to `backlog/agent-proposed.md`. Builtins: only xoxo's own moved to the package; Xonsh's wrapped ones (`cd`, `disown`, …) stay (decision 115). T48/R4: the LSP flake was the test's (a rename answered None before the document's shadow was built), not the server's. `backlog/nahoj.md` is untracked: its lines on bytes/streaming and jc (now T45–T47) are yours to delete.
- Notable choices: `=NAME` is a non-constant word for the compiler (`lower_u._constant`) (T38); a compound after `;` takes its keyword's column for clauses, as after `@ ` (T43); a group stage changes the process's cwd while it runs (decision 203), is a temporary `FuncAlias` `__xoxo_stage_N`, and `! ( L )` runs on the main thread (T44); closing `Job.lines()` early SIGTERMs the job's processes and their descendants (found in /proc, Linux) (T46); `decode` moved to `runtime/types` (T45); a value whose `repr` raises is shown by rich as `<repr-error …>` (T39); table columns of numbers are right-aligned, no outer edge (T39).
- PO questions:
  - T39: rich as a new dependency for the prompt's display, and the table rule (decision 201)?
  - T40: dicts and dict/list elements fed to stdin as JSON lines (decision 202): built, say if not wanted?
  - T42: skipped per your note; `export`, `unset` and a logical `pwd` as builtins?
  - T47: `.parse()` raising `LookupError`, rather than your `outval` returning `None` (decision 204)?
- Next for agents: T49.
