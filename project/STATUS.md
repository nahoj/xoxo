# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

T34.1, T34.2 done (decisions 188–194 are T34's design; 7 new decisions before this run). Next: T34.3.

- T34.2 deviates from decision 188's text: the lists of a group are checked as the statement holding the group is, not always (`(false; echo in) || echo x` prints `in`, as bash and the osh row `test_osh_rows`). Decision 188 amended.
- T34.1: every non-constant P expression statement is `O.check(…)` (about 60 ns); lowering rows in `tests/` gained the wrapper. `![false]` at the start of a row now raises: rows that read `$?` after it use `print(![false], $?)` or `||`.
- A bare `![a] and ![b]` statement is accepted by `check_effect` (a `ResultForm` last operand); a bare tuple `![a], ![b]` still is "must be a call" (as before).
- Moved to the backlog (Upstream): xonsh's `cd -L`.
- Decision 185: `help` shows a builtin's section of `docs/builtin_unix_commands.md`, not its docstring. Keep it, or (a)?
- `uv run` rewrites `uv.lock` here (global `exclude-newer`): not committed.
