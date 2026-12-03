# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Unit T31 closed. Next: write and build T32.1 (TASKS.md).

- 5 new decisions: 174–178. No question for the PO.
- Item 4: an error, not a destination per thread (decision 176); the per-thread option went to `backlog/agent-proposed.md`.
- Item 5 (held Enter): built as no echo while the prompt is computed (177), not as reusing the last prompt. Your "reuse for 250 ms" idea is in `backlog/nahoj.md`.
- Held Enter still flakes: the T31.6 pty row failed 1 of 20 runs under load at the close, from the gap after prompt_toolkit's exit that R2 left out of scope. Moved to T32.1.
- T31.5's implementer ran `xoxo -c` twice with your real HOME: `~/.local/share/xoxo` (history) may hold its probes.
- `uv run` rewrites `uv.lock` here (global `exclude-newer`): agents ran `.venv/bin/python tools/test.py`.
