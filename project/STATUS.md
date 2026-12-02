# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Unit T31 planned in TASKS.md from the six "To do" items: seven one-session tasks; T31.1–T31.8 built.

- 5 new decisions: 174–178. No question for the PO.
- Item 2 (trailing blank) was decided in 159 and built, but its chain differs from bash (`e e ll`, `e x ll`): T31.1 fixed it (no new decision).
- Item 4: an error, not a destination per thread (decision 176); the per-thread option went to `backlog/agent-proposed.md`.
- Item 5 (held Enter): judged clean, built as no echo while the prompt is computed (177), not as reusing the last prompt.
- `uv run` rewrites `uv.lock` here (global `exclude-newer`): agents ran `.venv/bin/python tools/test.py`.
- PO idea (not decided): reuse the prompt for eg. 250 ms after an empty input, as a complement to 177 (held Enter instant; first slow prompt still needs 177). Needs an injectable clock; invalidate on command, cwd or env change.
- `tests/e2e/test_pty.py::test_enter_typed_while_the_prompt_is_computed_is_not_echoed` (T31.6) fails here, also at HEAD without T31.8 (a `\r\n` not preceded by `\r` in the output): not investigated.
