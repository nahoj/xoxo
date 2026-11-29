# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Milestone T30 (the language server's noted features): T30.1–T30.6 done (the file shadow; the server keeps it per document; hover; definition; references; symbols). Next: T30.7.

- 7 new decisions: 167–173. No question for the PO.
- Two homes disagreed: the old TASKS.md outline called the whole-file shadow "decision 96 (c)"; 96 (c) is the REPL completion's enclosing headers (still in the backlog). The file shadow is decision 167; 96 is unchanged.
- Found while planning: `compiler/lower.py` swaps the process-wide `catch_warnings` "on the main thread", but the server's compile checks run it in pygls's pool, where two checks can overlap. T30.10 fixes it (decision 173).
- T30.1 deviations: `PosMap` got helpers the task did not name (`copied_to_source`, `replaced_around`, `boundary`, `spliced`); `splice` puts text typed at the end of a form's region before the `)` that closes it (`boundary`), not at other borders. `FileShadow.body` is the text after the preamble and its declarations. The ast.parse property row covers the sources that compile (an invalid `pp"a"` is not Python in the shadow either).
- T30.2: a text that parses for xoxo but not for Python (`a.up(`) still gets a shadow (`analyse` returns the module when only the compilation failed); only a xoxo parse error leaves the previous shadow.
- T30.3: the task's hover rows had a bare name on a line (`out`, `os`, `r`, `p`, `f`, `x`): in a xoxo file that is a command, so the rows read `print(out)`. A variable's hover also shows its type's docstring (`out: str` then `str`'s), as the task says: noisy for builtins, useful for `Result`; a one-line change in `lsp/python._markdown` if the PO prefers it only for functions, classes and modules.
- T30.4: `lsp.python` finds a name when the cursor is at the end of a word inside `@(…)` (`@(x¦)`; the shadow's map is half-open, so it found nothing there): the task's row needs it; hover and references use it too.
- T30.6: the task's row `a, b = 1, 2` is not xoxo (a target with spaces needs `@ `, language reference, Assignments): the rows read `@ a, b = 1, 2` and `@ x: int = 1`. A stale outline keeps a symbol whose `def` keyword was edited with its old start (the range is exact again after the next check); `FileShadow.tree` caches the `ast.parse`.
- Ideas left for later: `backlog/agent-proposed.md`, "Language server".
- Baseline failures on this host, not from a task: 3 in `tests/completion/test_carapace.py` (real carapace), `tests/e2e/test_pty.py::test_atuin_records_each_input_with_its_status` (atuin).
- `uv run` rewrites `uv.lock` here (a global `exclude-newer`): agents ran `.venv/bin/python tools/test.py`.
