# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Unit T31 planned in TASKS.md from the six "To do" items: seven one-session tasks; T31.1, T31.2 built.

- 5 new decisions: 174–178. No question for the PO.
- Item 2 (trailing blank) was decided in 159 and built, but its chain differs from bash (`e e ll`, `e x ll`): T31.1 fixed it (no new decision).
- Item 4: an error, not a destination per thread (decision 176); the per-thread option went to `backlog/agent-proposed.md`.
- Item 5 (held Enter): judged clean, built as no echo while the prompt is computed (177), not as reusing the last prompt.
- Two homes disagree, fixed by T31.5: `docs/language_reference.md` says a threaded function alias's commands write to the shell's streams; they write to the stage's.
- Two homes disagree: AGENTS.md says STATUS.md holds at most 20 lines, `tests/test_docs.py::test_status_stays_short` 15 (your commit 0ff6231). Agents keep to 15; fix whichever is wrong.
- Baseline failures on this host: 3 in `tests/completion/test_carapace.py`, `tests/e2e/test_pty.py::test_atuin_records_each_input_with_its_status`.
- `uv run` rewrites `uv.lock` here (global `exclude-newer`): agents ran `.venv/bin/python tools/test.py`.
