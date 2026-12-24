# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

M73 (19 tasks: 9 polishes of jobs, pipelines and subshells, 9 Xonsh branches) is done, reviewed and closed. The task numbers below: `git show 9693d33:project/TASKS.md`.

- **For you, the Xonsh branches**: nine commits, each on its branch and worktree from `upstream/main`, none pushed. What each does and its next step (the PR): `backlog_xonsh/xonsh.md`, "To submit".
- **Fixed in the review**: `cd` hung for good when an `on_chdir` handler waited for a stage that calls `cd` (since T73.6); `( command pushd /x ) | cat` changed the shell's directory stack; `source env.sh`, with no `/`, was not found by `sh`.
- **Flaky ^Z row** (T73.3): the test sent ^Z between the start of the two stages, which stops only the first, and the pipeline goes on (a few ms; 40 of 40 then, 0 of 20 once both run). It now waits for both.
- **Set aside**, reasons in `backlog/agent-proposed.md`: `os.write` of a thread job, a job that sees later assignments, a callee's write of an exported variable in a subshell.
- **Found, not fixed** (`backlog/agent-proposed.md`): typing `[[ -n $x ]]` at the prompt leaves an extra `]` (autopairing); `command exit 3 | cat` ends the shell.
- **Choices**: a pipeline ends when all its stages have, as in bash, so `sleep 5 | true` takes 5 s (T73.3); `exit`, `source…` and `dirs` as a stage or a job act in a subshell (T73.4, T73.6); the trace of `set -x` goes to standard error (T73.7); `export X=1` after `&&` or `||` in a function writes the environment when `X` is no local, as the statement does, unlike `X=1` (T73.9).
- **Your atuin block in the default `rc.xo`** (8bbabf6) failed when `~/.config/xoxo` did not exist, and skipped the rest of the file: it now creates the directory. Path kept, though it ignores `$XDG_CONFIG_HOME`. `docs/interactive.md` § atuin still shows the older `execx` form.
- **Question** (blocks nothing; no task): should `p"$x/a"` and `p"~"` expand as a word does (Python names, the `$HOME` set in xoxo)? Decision 152, yours, follows Xonsh. Options in `backlog/agent-proposed.md`.
