# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Milestone T30 (the language server's noted features): T30.1–T30.10 built, awaiting review and fixes. No next step beyond that.

- 7 new decisions: 167–173. No question for the PO.
- Two homes disagreed: the old TASKS.md outline called the file shadow "decision 96 (c)" (the REPL completion's headers, still in the backlog). The file shadow is decision 167.
- T30.1: `PosMap` got helpers the task did not name (`copied_to_source`, `replaced_around`, `boundary`, `spliced`); `splice` puts text typed at the end of a form's region before its closing `)`.
- T30.2: a text that parses for xoxo but not Python (`a.up(`) still gets a shadow; only a xoxo parse error keeps the previous one.
- T30.3: the hover rows' bare names are commands in xoxo, so they read `print(out)`. A variable's hover shows its type's docstring too (one line in `lsp/python._markdown` to restrict it). T30.4, T30.7: `_to_shadow` finds the end of copied text (`@(x¦)`); each signature has its own `activeParameter`.
- T30.6: the row `a, b = 1, 2` is not xoxo (a target with spaces needs `@ `): rows read `@ a, b = 1, 2`. A stale outline keeps the old start of a symbol whose `def` was edited.
- T30.9: a client that pulls gets its file shadow only when it pulls (the check no longer runs on open and change), so hover and the like wait for its first pull.
- T30.10: `analyse_document` always collects warnings, so tests of the `lsp` package install the hook in an autouse fixture (`tests/lsp/conftest.py`). A `SyntaxWarning`'s text depends on the Python version (3.14: `"\d" is an invalid escape sequence…`): rows match "invalid escape sequence".
- Ideas left for later: `backlog/agent-proposed.md`, "Language server".
- Baseline failures on this host: 3 in `tests/completion/test_carapace.py`, `tests/e2e/test_pty.py::test_atuin_records_each_input_with_its_status`.
- `uv run` rewrites `uv.lock` here (global `exclude-newer`): agents ran `.venv/bin/python tools/test.py`.
