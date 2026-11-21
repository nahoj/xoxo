---
name: xoxo-runtime
description: "Notes for work on xoxo's runtime, xonsh backend, jobs, signals, jedi and third-party seams. Draft: notes only, not a process."
---

DRAFT, deliberately incomplete.

- Seams (`tests/test_layers.py`): xonsh only in `runtime/xonsh_backend.py` and the
  modules listed in `RESTRICTED`; prompt_toolkit only in `shell` and `completion/ptk.py`;
  jedi only in `completion/providers/jedi.py`, never before the first prompt (F5).
  User-facing text comes from xoxo's layers, not from the backend.
- A wrapper around one third-party function, pinned by a compat row, costs less than
  toggling global state and keeps the library's other duties (xonsh's `print_one_job`, M7).
- Two readers of one process (xonsh's thread and main thread) need one lock. CPython's
  `Popen` has one. A status lost to ECHILD reads 0, not an error (M11).
- A library's "safe mode" is a claim to test with a trap namespace before designing on
  it: jedi runs user code (M7, M8). "No import" needs the import system's rule that a
  submodule imports its packages first.
- A guard against an early signal covers the imports before it: the first line that runs
  decides (M10). A pty reaches EOF before the child is reapable: poll `waitpid` (M9).
- Test isolation that only some tests request leaks: make it autouse (M7).
- Measure on the real backend, not FakeBackend (see xoxo-perf).
