# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

M73 is planned in TASKS.md (19 tasks); T73.1–T73.17 are done, not yet reviewed.

- **Flaky**, for T73.3's review: `test_pty.py::test_ctrl_z_and_fg_of_a_pipeline_whose_first_stage_runs` failed 1 of 2 full runs and 1 of 30 runs under load: after `^Z`, only `^Z` shows within 2 s. Slow or a lost `^Z`: not checked.
- **Closed**: "a script that ends while a thread job writes aborts" was fixed by T72.5 (0 bad runs in 12, 12 in 12 before it); T73.1 added a test.
- **Set aside**, reasons in `backlog/agent-proposed.md`: `os.write` of a thread job, a job that sees later assignments, a callee's write of an exported variable in a subshell.
- **Left as is** (T73.4): `command exit 3 &` and `command exit 3 | cat` still end the shell.
- **Found on the way**: `source b.sh`, with no `/` nor `#!`, is not found by `sh` (`backlog/agent-proposed.md`); ^Z was broken by any Xonsh `$(…)`, atuin's included (T73.2; fixed on a Xonsh branch, T73.11); `source-sh` loses aliases (T73.18).
- **Choices**: a pipeline ends when all its stages have, as in bash, so `sleep 5 | true` takes 5 s (T73.3); `exit` and `source…` as a stage or a job act in a subshell (T73.4); `dirs` as a stage runs in a subshell, as `cd` does (T73.6); the trace of `set -x` goes to standard error (T73.7); `export` after `&&`/`||` in a function is the statement's, so it writes the environment where `X` is no local, unlike `X=1` (T73.9, `reference.md`); `$X = "$X:/y"` of an unset path variable still recurses in Xonsh (T73.13, `backlog_xonsh`); in an alias with `env`, a nested alias's `$X=2` prefix now loses to the overlay, as an external command's does (T73.17, `backlog_xonsh`); Xonsh's `detype()` gets the small fix, not a cache per layer (T73.15; a full one takes 2 ms in a session after T73.14).
- **Your atuin block in the default `rc.xo`** (8bbabf6) failed when `~/.config/xoxo` did not exist, and skipped the rest of the file: it now creates the directory. Path kept, though it ignores `$XDG_CONFIG_HOME`. `docs/interactive.md` § atuin still shows the older `execx` form.
- **Question** (blocks nothing; no task): should `p"$x/a"` and `p"~"` expand as a word does (Python names, the `$HOME` set in xoxo)? Decision 152, yours, follows Xonsh. Options in `backlog/agent-proposed.md`.
