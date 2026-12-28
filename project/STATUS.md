# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

- T84 and T85 are closed. Next: T86, then T87; none waits for an answer.
- **Choices**: `disown` of a job that is a thread works, with a warning that leaving xoxo still waits for it (`docs/builtin_unix_commands.md`), and no such warning for a mixed job (`cmd | f &`), which also waits for its threads; in a function, only the value of `local -x X = v` reads the outer `X`, not the lines before it (decision 216).
- **T84, beyond its text**: after ^Z the whole process group is continued, not the one command (its own children are stopped too), and also when xonsh waits in a `PopenThread`.
- **Question** (T84, blocks nothing): `fg` on `( … ) &`, then ^Z: the prompt comes back and the job goes on, as a thread cannot be stopped. Is that right? Decision 8 has the options.
- **Question** (T86, blocks nothing): in a subshell, a name has its outside value until it is assigned, for Python too: `( n = n + 1 )` works. It replaces Python's rule there (design §8.3). Is that right?
- **Moved to `backlog/agent-proposed.md`**: `jobs` shows every subshell job as `( … )`; `![[[ -f x ]]]` needs a blank before its last `]`; ^Z on a pipeline whose last stage is a thread, and in a script; ^C and ^Z misses under `fg` of a thread job on a loaded machine (two ^Z rows can be flaky then); no `Done` line for a job stopped by ^Z then continued by `bg`.
- **Choices** (T78 to T83): `TZ = ZoneInfo(…)` is refused at the assignment, but `EDITOR = [1]`, a global that is a variable by its name alone, still only when a command starts (decision 213); a sourced file's function that reads `__file__` later gets its caller's (decision 214); `r.check_returncode(ok=(1,))` on a status 0 stops the script with status 1, not 0 (`CommandError.exit_status`).
- **Question** (T78, blocks nothing): is the late error for `EDITOR = [1]` enough? Decision 213 has the options.
- **To check** (M77): the README on GitHub and the gif (`vhs tools/demo.tape`). "Not POSIX-compatible" is said once, under "What xoxo is not", not in the intro.
- **Question** (M77, blocks nothing): should `from xoxo import …` give `ExpansionError` too? T78 makes it more frequent in user code. Options in `backlog/agent-proposed.md`, "Errors importable from `xoxo`".
- **Question** (M76, blocks nothing): does a lambda that is a stage end at the next value pipe (what is built), or take the rest of the chain, as in Coconut? Decision 39 has the options.
