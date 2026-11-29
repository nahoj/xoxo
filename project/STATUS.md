# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Milestone T30 (the language server's noted features): built, reviewed, closed. No unit planned.

- 7 new decisions: 167–173. No question for the PO.
- Accepted deviations: rows with a bare name read `print(x)` (a bare name is a command); `@ a, b = 1, 2` for a target with spaces; a variable's hover shows its type's docstring too, as the task said (one line in `lsp/python._markdown` to restrict it); an empty token range gives no tokens.
- A client that pulls diagnostics gets its file shadow only when it pulls, so hover and the like wait for its first pull (decision 172).
- Review fix, in the review commit: hover, definition and references at a form's start (`x = ¦$(ls)`) answered for the shadow's placeholder (`def __xh0__…`); they now answer nothing.
- Two homes disagree: AGENTS.md says STATUS.md holds at most 20 lines, `tests/test_docs.py::test_status_stays_short` 15 (your commit 0ff6231). Agents keep to 15; fix whichever is wrong.
- Ideas left for later: `backlog/agent-proposed.md`, "Language server".
- Baseline failures on this host: 3 in `tests/completion/test_carapace.py`, `tests/e2e/test_pty.py::test_atuin_records_each_input_with_its_status`.
- `uv run` rewrites `uv.lock` here (global `exclude-newer`): agents ran `.venv/bin/python tools/test.py`.
