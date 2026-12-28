# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

- T78 to T83 are done and reviewed. Next: the two notes in "To plan" of TASKS.md (jobs without a pid; `local -x PATH="$PATH:/x"`), to be made tasks.
- **Fixed in their review**, both older than the unit and met with `check_returncode(ok=…)`: `![make].check_returncode()` was a syntax error (a one-word body followed by a call); at the prompt, a status refused on a later line than its command left `$?` at 0, with nothing printed.
- **Moved to `backlog/agent-proposed.md`**: `![[[ -f x ]]]` needs a blank before its last `]`.
- **Choices**: `TZ = ZoneInfo(…)` is refused at the assignment, but `EDITOR = [1]`, a global that is a variable by its name alone, still only when a command starts (decision 213); a sourced file's function that reads `__file__` later gets its caller's (decision 214); `r.check_returncode(ok=(1,))` on a status 0 stops the script with status 1, not 0 (`CommandError.exit_status`).
- **Question** (T78, blocks nothing): is the late error for `EDITOR = [1]` enough? Decision 213 has the options.
- **To check** (M77): the README on GitHub and the gif (`vhs tools/demo.tape`). "Not POSIX-compatible" is said once, under "What xoxo is not", not in the intro.
- **Question** (M77, blocks nothing): should `from xoxo import …` give `ExpansionError` too? T78 makes it more frequent in user code. Options in `backlog/agent-proposed.md`, "Errors importable from `xoxo`".
- **Question** (M76, blocks nothing): does a lambda that is a stage end at the next value pipe (what is built), or take the rest of the chain, as in Coconut? Decision 39 has the options.
