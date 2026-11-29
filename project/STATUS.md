# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Unit T-cond, T-arith (`[[ … ]]` through bash, `((` as an error) reviewed and closed; no new decision.

- Decision 167 (quoting of `[[` operands) was removed in review, with its question: it is bash's own reading (165), stated by `language_reference.md` and the tests.
- Review fixed: the bash that runs `[[` gets an empty `BASH_ENV` (it sourced that file at each test); the docs no longer say `[[ … ]] &` runs (an error, not implemented yet, as `NAME=v [[ … ]]`).
- The tasks had no id: the commits are titled `T-cond:` and `T-arith:`. The Language server task has none either.
- Baseline failures on this host, not from this unit: 3 in `tests/completion/test_carapace.py` (real carapace), `tests/e2e/test_pty.py::test_atuin_records_each_input_with_its_status` (atuin).
- `uv run` rewrites `uv.lock` here (a global `exclude-newer`): agents ran `.venv/bin/python tools/test.py`.
