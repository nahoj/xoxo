# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

The wish list of 2026-12-12 (T38–T48, T42 skipped) is built and reviewed; its Review fixes R1–R3 are open in TASKS.md (R2: ^C left a thread stage running; R3: a flaky row, older than the unit). Its designs are decisions 200–204 and the rewritten 115, 135, 150.

- Deviations: `=(cmd)` is an error with the hint `<(cmd)`, not a synonym (decision 200). Python statements inside groups and `$(…)`, a pager for big values and completion after `=` went to `backlog/agent-proposed.md`. Builtins: only xoxo's own moved to the package; Xonsh's wrapped ones (`cd`, `disown`, …) stay (decision 115). T48: the LSP hang never reproduced; the test client now bounds every wait and drains the server's stderr (an unread pipe was the only blocking path found), so a new hang names its step. `backlog/nahoj.md` is untracked: its lines on bytes/streaming and jc (now T45–T47) are yours to delete.
- Notable choices: `=NAME` is a non-constant word for the compiler (`lower_u._constant`) (T38); a compound after `;` takes its keyword's column for clauses, as after `@ ` (T43); a group stage changes the process's cwd while it runs (decision 203), is a temporary `FuncAlias` `__xoxo_stage_N`, and `! ( L )` runs on the main thread (T44); closing `Job.lines()` early SIGTERMs the job's processes and their descendants (found in /proc, Linux) (T46); `decode` moved to `runtime/types` (T45); a value whose `repr` raises is shown by rich as `<repr-error …>` (T39); table columns of numbers are right-aligned, no outer edge (T39).
- Review: completion did not quote a file named `@x` (a splice since T36.1: the suite's one failure, not this unit's) or `=x` (T38's `=NAME`); fixed in the review commit.
- PO questions:
  - T39: rich as a new dependency for the prompt's display, and the table rule (decision 201)?
  - T40: dicts and dict/list elements fed to stdin as JSON lines (decision 202): built, say if not wanted?
  - T42: skipped per your note; `export`, `unset` and a logical `pwd` as builtins?
  - T47: `.parse()` raising `LookupError`, rather than your `outval` returning `None` (decision 204)?
