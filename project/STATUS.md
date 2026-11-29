# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Milestone T30 (the language server's noted features): T30.1–T30.2 done (the file shadow; the server keeps it per document). Next: T30.3.

- 7 new decisions: 167–173. No question for the PO.
- Two homes disagreed: the old TASKS.md outline called the whole-file shadow "decision 96 (c)"; 96 (c) is the REPL completion's enclosing headers (still in the backlog). The file shadow is decision 167; 96 is unchanged.
- Found while planning: `compiler/lower.py` swaps the process-wide `catch_warnings` "on the main thread", but the server's compile checks run it in pygls's pool, where two checks can overlap. T30.10 fixes it (decision 173).
- T30.1 deviations: `PosMap` got helpers the task did not name (`copied_to_source`, `replaced_around`, `boundary`, `spliced`); `splice` puts text typed at the end of a form's region before the `)` that closes it (`boundary`), not at other borders. `FileShadow.body` is the text after the preamble and its declarations. The ast.parse property row covers the sources that compile (an invalid `pp"a"` is not Python in the shadow either).
- T30.2: a text that parses for xoxo but not for Python (`a.up(`) still gets a shadow (`analyse` returns the module when only the compilation failed); only a xoxo parse error leaves the previous shadow.
- Ideas left for later: `backlog/agent-proposed.md`, "Language server".
- Baseline failures on this host, not from a task: 3 in `tests/completion/test_carapace.py` (real carapace), `tests/e2e/test_pty.py::test_atuin_records_each_input_with_its_status` (atuin).
- `uv run` rewrites `uv.lock` here (a global `exclude-newer`): agents ran `.venv/bin/python tools/test.py`.
