# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

M70 is planned (TASKS.md, T70.1–T70.10), not built. No question waits for you.

- T70.1: the CI failure is the test's. It needs `XDG_DATA_DIRS` in the environment, which the runner does not set.
- `test_words_round_trip` ("text glued to @A") left the backlog without a task: I could not make it fail (24 seeds and 90,000 random names with `@` today; 6 seeds on 2ee4fce, the commit that noted it). If you see it again, keep the `Falsifying example`.
- New in `backlog/agent-proposed.md`: `$?` is 0 after `( @ sys.exit(5) )`.
- Choices you may want to change:
  - `ls =⇥` alone does not list every program, as zsh does: one letter first (T70.3).
  - `$ @ x` gets a hint; `@ ` does not switch to Python there (T70.8).
  - Backspace in the indentation goes back to the previous level of the lines above (T70.10).
