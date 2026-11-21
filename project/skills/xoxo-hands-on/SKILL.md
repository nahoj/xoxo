---
name: xoxo-hands-on
description: "Notes for trying xoxo by hand (xoxo -c, the REPL through agent-tui) without touching the real home. Draft: notes only, not a process."
---

DRAFT, deliberately incomplete. Scenarios are in `tests/e2e/README.md` (Setup).

- Give a temp `HOME`/`XDG_*`/`TMPDIR` to xoxo only: `uv run env HOME=… xoxo`, never
  `HOME=… uv run` (uv would lose the user's global config and rewrite `uv.lock`, M9).
- In agent-tui put the variables inside the command and run `echo $HOME` first, to prove
  the temp home is the one in use. Mtime of the real atuin or history file proves nothing
  (the agent's own shell writes it, M13).
- Try the language as a user would: it found a third of the M6 defects. Try each form the
  way scripts write it, and with the spacing people use (M14).
- A scenario names the exact text to see ("`jobs` lists it" passed on a Python repr, M7).
- Kill the session afterwards and check no `xoxo-*` is left in its TMPDIR.
- Scenario 11 (bottom toolbar) cannot be drawn by agent-tui: the PO checks it.
