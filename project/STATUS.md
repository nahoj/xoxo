# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Unit T31 built, reviewed, R1 fixed and checked. The check found R2 (TASKS.md): the T31.6 pty row flaked once in the 3.13 full run; ECHO comes back before prompt_toolkit's raw mode. Next: fix R2, then check again.

- 5 new decisions: 174–178. No question for the PO.
- Item 4: an error, not a destination per thread (decision 176); the per-thread option went to `backlog/agent-proposed.md`.
- Item 5 (held Enter): built as no echo while the prompt is computed (177), not as reusing the last prompt. Your "reuse for 250 ms" idea moved from here to `backlog/nahoj.md`.
- The T31.6 pty row failed because its commit left a debug write to `out_t` in the repo; removed in the review, the row passes (10 runs under load).
- T31.5's implementer ran `xoxo -c` twice with your real HOME: `~/.local/share/xoxo` (history) may hold its probes.
- `uv run` rewrites `uv.lock` here (global `exclude-newer`): agents ran `.venv/bin/python tools/test.py`.
