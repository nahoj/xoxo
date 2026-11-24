---
name: xoxo-perf
description: "Notes on measuring and defending xoxo's latency budgets (completion, scanner, highlighting, jedi). Draft: notes only, not a process."
---

DRAFT, deliberately incomplete. Completion latency is a requirement; execution speed is secondary: little effort and no complexity for it, but an easy win is still a win, and start-up time matters to an extent (ARCHITECTURE.md, Principles). Budgets are F1–F8, L1 and L2 in `ARCHITECTURE.md`, Latency budgets.

- Measure in the process as the user has it: F2 passed alone and failed with jedi warmed up beside it (M8). Jedi's heap slows every later in-process completion (GC: `gc.freeze()` after its import and warm-ups).
- Thresholds at 3× hide a budget already missed: read the measured p95, not only the verdict (M4).
- Measure state copies on the real backend: xonsh has 277 variables, FakeBackend has five (M5: subshell snapshot 9.3 ms).
- A cost "per statement" is tested with the worst statement, e.g. one 10 kB literal (M8).
- A version claim needs a run on that version.
- `-m perf` is serial (`-n` is refused). Run it on budgeted paths (scanner, completion, lexer, jedi provider) and in a milestone's last task, not on every task.
- A test that calls a real tool with the keystroke timeout tests the machine's load.
