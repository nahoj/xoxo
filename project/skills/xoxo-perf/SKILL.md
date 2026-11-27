---
name: xoxo-perf
description: "Notes on measuring and defending xoxo's latency budgets (completion, scanner, highlighting, jedi). Draft: notes only, not a process."
---

DRAFT, deliberately incomplete. What latency matters and how much: `ARCHITECTURE.md`, Principles; the budgets (F1–F8, L1, L2): Latency budgets; when to run `-m perf`: `project/TASKS.md`, Conventions.

- Measure in the process as the user has it: F2 passed alone and failed with jedi warmed up beside it (M8). Jedi's heap slows every later in-process completion (GC: `gc.freeze()` after its import and warm-ups).
- Thresholds at 3× hide a budget already missed: read the measured p95, not only the verdict (M4).
- Measure state copies on the real backend: xonsh has 277 variables, FakeBackend has five (M5: subshell snapshot 9.3 ms).
- A cost "per statement" is tested with the worst statement, e.g. one 10 kB literal (M8).
- A version claim needs a run on that version.
- A test that calls a real tool with the keystroke timeout tests the machine's load.
