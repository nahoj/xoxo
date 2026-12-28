# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

- T78 to T81 are done, not reviewed; T82 and T83 are next; nothing in them waits for an answer. The two notes left in "To plan" (jobs without a pid; `local -x PATH="$PATH:/x"`) are for a following unit.
- **Choices**: `TZ = ZoneInfo(…)` is refused at the assignment, but `EDITOR = [1]`, a global that is a variable by its name alone, still only when a command starts (decision 213); a sourced file's function that reads `__file__` later gets its caller's (decision 214); `r.check_returncode(ok=(1,))` on a status 0 stops the script with status 1, not 0 (`CommandError.exit_status`).
- **Polish candidates**: three taken (T81 to T83). The others stay in `backlog/agent-proposed.md`: rare, or set aside there for their cost.
- **Question** (T78, blocks nothing): is the late error for `EDITOR = [1]` enough? Decision 213 has the options.
- **To check** (M77): the README on GitHub and the gif (`vhs tools/demo.tape`). "Not POSIX-compatible" is said once, under "What xoxo is not", not in the intro.
- **Question** (M77, blocks nothing): should `from xoxo import …` give `ExpansionError` too? T78 makes it more frequent in user code. Options in `backlog/agent-proposed.md`, "Errors importable from `xoxo`".
- **Question** (M76, blocks nothing): does a lambda that is a stage end at the next value pipe (what is built), or take the rest of the chain, as in Coconut? Decision 39 has the options.
