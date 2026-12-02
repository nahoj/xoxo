# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Unit T31 planned in TASKS.md from the six "To do" items: seven one-session tasks; T31.1–T31.3 built.

- 5 new decisions: 174–178. No question for the PO.
- Item 2 (trailing blank) was decided in 159 and built, but its chain differs from bash (`e e ll`, `e x ll`): T31.1 fixed it (no new decision).
- Item 4: an error, not a destination per thread (decision 176); the per-thread option went to `backlog/agent-proposed.md`.
- Item 5 (held Enter): judged clean, built as no echo while the prompt is computed (177), not as reusing the last prompt.
- Two homes disagree, fixed by T31.5: `docs/language_reference.md` says a threaded function alias's commands write to the shell's streams; they write to the stage's.
- Baseline failures (3 in `test_carapace.py` `test_real_*`, `test_atuin_records_each_input_with_its_status`): cause found, not fixed. `carapace` and `atuin` are mise shims; under the tests' temp HOME mise tries to install them, so they answer nothing. Fix: resolve the shim to the real binary (`mise which`) before the HOME swap, in the tests and in `tools/test.py`'s mounts.
- `uv run` rewrites `uv.lock` here (global `exclude-newer`): agents ran `.venv/bin/python tools/test.py`.
- PO idea (not decided): reuse the prompt for eg. 250 ms after an empty input, as a complement to 177 (held Enter instant; first slow prompt still needs 177). Needs an injectable clock; invalidate on command, cwd or env change.
