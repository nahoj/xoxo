# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Tasks `[[ … ]]` through bash (decision 165) and `((` as an error (166) are done and ticked `[x]` in TASKS.md (not reviewed). 1 new decision: 167.

- Deviation: the tasks have no id and no checkbox, so the commits are titled `T-cond:` and `T-arith:`, and `[x]` was added to the bullets.
- Not implemented, an error ("not implemented yet" or the parser's): `NAME=v [[ … ]]`, `[[ … ]] &` (a background list takes commands only).
- Baseline failures, not from these tasks: 3 in `tests/completion/test_carapace.py` (real carapace) and `tests/e2e/test_pty.py::test_atuin_records_each_input_with_its_status` (atuin), on this host before and after. `test_scan_time_grows_linearly` (perf) failed once under load, then passed 3 times alone.
- `uv run` rewrites `uv.lock` here (a global `exclude-newer`): the agent ran `.venv/bin/python tools/test.py` and restored the file.

## I need from you

- Decision 167: quoting of `[[ … ]]` operands, my own choice (quoted parts of a mixed word escaped); is that the reading you want?
