# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

T34 and T35 done (decisions 188–196). Nothing queued.
- T35.1: `mise.xo` hooks `mise hook-env` on `config.after_command` (xoxo fires no `on_pre_prompt`); tested with a fake `mise`, not typed at a real prompt.
- T35.3: the hints too ("write arithmetic as `@(…)`", "write a variable as …") lost "is Python's"; decision 196 revokes the rule (no earlier decision rested on it).

- T34.2 deviates from decision 188's text: the lists of a group are checked as the statement holding the group is (`(false; echo in) || echo x` prints `in`, as bash and the osh row `test_osh_rows`). Decision 188 amended.
- T34.3: a displayed `Result` is checked by `display` itself. A shown `A and B` checks its last operand before the display (`display(…, raises=False)`): `![true] and ![false]` raises without showing. A failure in a module-level block (`if True: ![false]`) is silent like a top-level one; only a function keeps its message.
- T34.9: in a block at the prompt, shell text that is valid Python (`if a:` then `make`, `ls -la`, `wc -l @(f)`) is now displayed and fails at run time (NameError) instead of the compile error with the `$ ` hint (decision 194's consequence; tour and reference say so). A hint for the NameError in blocks would be a follow-up.
- T34.6/T34.7: tests that read `!(…)` output now see it captured (`aliases.xo`, the spec example script). A stream a flag removes still reaches the terminal. No xoxo builtin had a bash option to accept (`jobs` ignores its arguments already, `cd -L` is xonsh's).
- T34.4: tests use `sh -c 'exit 3'`, not `exit 3 | …`: `exit` in a pipeline ends the shell (as before). `set -ex` is only unit-tested: `-c` traces oddly (every line number printed), not touched.
- T34.1: every non-constant P expression statement is `O.check(…)`; a bare `![a] and ![b]` is accepted by `check_effect`.
- `tests/backend/test_xonsh_backend.py::test_jobs_output_goes_through_a_pipe` failed once in a full parallel run (0 for 1), passes alone: flaky under load, not touched.
- Moved to the backlog (Upstream): xonsh's `cd -L`.
- Decision 185: `help` shows a builtin's section of `docs/builtin_unix_commands.md`, not its docstring. Keep it, or (a)?
- `uv run` rewrites `uv.lock` here (global `exclude-newer`): not committed.
