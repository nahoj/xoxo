# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

T34 reviewed: one fix left, R1 in TASKS.md (the `$ ` hint for a NameError in a prompt block). T35 done, not yet reviewed. Decisions 188–196.
- T34.2 deviates from decision 188's text: the lists of a group are checked as the statement holding it is (`(false; echo in) || echo x` prints `in`, as bash); decision 188 amended. Accepted.
- T34.3: a shown `A and B` checks its last operand before the display: `![true] and ![false]` raises without showing. A failure in a module-level block at the prompt is silent like a top-level one; only a function keeps its message. Accepted.
- T34.4: tests use `sh -c 'exit 3' | …` (`exit` in a pipeline ends the shell). `set -ex` is only unit-tested: under `-c` the trace is the backlog's "`trace` outside a file".
- T35.1: `mise.xo` hooks `mise hook-env` on `config.after_command`; tested with a fake `mise`, not typed at a real prompt.
- T35.2: decision 195 is an agent's (splice the old entries, rather than an error).
- T35.3: the hints lost "is Python's" too; decision 196 revokes the rule.
- Decision 185: `help` shows a builtin's section of `docs/builtin_unix_commands.md`, not its docstring. Keep it, or (a)?
- `uv run` rewrites `uv.lock` here (global `exclude-newer`): not committed.
