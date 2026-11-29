# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Milestone T30 (the language server's noted features) planned in TASKS.md; nothing built yet. Next: T30.1.

- 7 new decisions: 167–173. No question for the PO.
- Two homes disagreed: the old TASKS.md outline called the whole-file shadow "decision 96 (c)"; 96 (c) is the REPL completion's enclosing headers (still in the backlog). The file shadow is decision 167; 96 is unchanged.
- Found while planning: `compiler/lower.py` swaps the process-wide `catch_warnings` "on the main thread", but the server's compile checks run it in pygls's pool, where two checks can overlap. T30.10 fixes it (decision 173).
- Ideas left for later: `backlog/agent-proposed.md`, "Language server".
- Baseline failures on this host, not from a task: 3 in `tests/completion/test_carapace.py` (real carapace), `tests/e2e/test_pty.py::test_atuin_records_each_input_with_its_status` (atuin).
- `uv run` rewrites `uv.lock` here (a global `exclude-newer`): agents ran `.venv/bin/python tools/test.py`.
