---
name: xoxo-testing
description: "Notes for writing, fixing or judging tests in xoxo (flaky rows, timeouts, test hygiene, what a row must prove). Draft: notes only, not a process."
---

DRAFT, deliberately incomplete: lessons kept from the M2–M14 reviews, no procedure yet. Origin of each note: `git show eb8d8bb:TASKS.md` (the "Lessons" paragraphs).

## Where a row goes

- A lowering row (source → Python) or an `xoxo -c` row (source → stdout, status) goes in a case file, `tests/cases/<topic>.xo` (format: the docstring of `tests/xocases.py`), not in a Python table. Python-only checks (hypothesis, fakes with state) stay in Python.

## Flaky rows

- A flaky row is a measurement to make, not a verdict. Run the case alone, in a loop, under load, before calling it noise. (`(2, 0, 0)` was a real lost exit status, M11.)
- A pty row finds and kills its processes by command line, machine-wide: the full run beside a loop must leave out the looped rows (`--ignore=tests/e2e/test_pty.py`), or each run kills the other's.
- Repeating the full suite on a quiet machine does not find load-dependent failures: M19's sixteen full runs found nothing, while M18's jedi deadline failed 2 times out of 3 at load 16–18 and passed at load 5. Check a flaky fix by looping the row itself with a full run beside it (Conventions, "Flaky tests").
- A thread a test starts and does not wait for is state shared with the next test. A timeout in a test leaves such a thread: the answer is late, not cancelled (M12).
- A guard added to a fixture for one race can reopen the race it was for: rerun the fixture's own criterion after changing it (M13).
- A timing row promises only what the code controls. Excuse the rest by evidence (the files named in a traceback), not by a longer delay (M10).
- Real-tool rows (carapace, atuin) get a long timeout; budget rows measure speed (M9).

## What a row must prove

- A row that asserts the state the test process already has tests nothing: start from another state (SIGINT handler, M10).
- A check that a file was not touched must first be shown to fail when something else touches it (the agent's own shell writes the PO's atuin database, M13).
- An exit criterion's own example is the row. Swapping it for a case that passes hides the gap (a file instead of a directory, M11). Check a task's example numbers against the program before they become rows (M12).
- A table of forms planned from one-line examples tests one layout. Try the way scripts write it too (one keyword per line), and the spacing people use (M14).
- When a node kind becomes legal in a new position, add one row per keyword of that position (M6).
- Traps: put the trap on every object the code inspects, and cover every protocol a check can reach (`==` through a metaclass, `isinstance` through `__class__`), not only attributes (M4, M8).
- A round trip is only as good as its typed-prefix table (no `\~/`, M4).
- A rule about loaders needs one row per kind of loader (`os` is frozen, `pathlib` is not). A per-statement cost is tested with the worst statement (M8).

## Warnings and fuzzing

- A warning seen once under another flag is a finding: trace it now. `ResourceWarning` is hidden by default (M14).
- Property "compiles or raises `XoxoSyntaxError`" finds crashes tables miss (M3); make it check messages too (M6).
- e2e dominates suite time: one `xoxo -c` per behaviour that needs a real process, several statements per run (M3).
- A scratch script that imports the repo runs from its own new folder, with `python -P`: a `tests.py` left in the shared scratchpad was imported instead of `tests` and edited case files (T58).
