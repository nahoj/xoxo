# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (M23 fixes, 2026-11-23):
- Your commit efcc7fe is applied: 139 and 141 are recorded as yours (no extended globs: T21.8 dropped). `docs/language.md` has a "Globs" section (patterns, options, bash/zsh/xonsh compared). The LSP item is gone.
- M22 is accepted (T22.0a–e, T21.10, T21.11) and its three fixes are done: T23.0a (the `$?` docs: `x = $(false)` raises, so `$?` is 1; the interim is its own `[open]` section, decision 144), T23.0b (`$PWD` is synced when xoxo reads it, in Python `$NAME` reads and writes, and before a command starts), T23.0c (`test_brace_alternatives`: 0 failures in 50 runs under load, no cause found, so no fix; its failures now print the whole result).
- Decision 145 (yours, 2026-11-23): `alias`, `unalias`, `shopt`, `source*`, `cd`, `pushd`, `popd`, `dirs`, `jobs`, `which`, `showcmd` alone skip xonsh's pipeline (2 ms each); your aliases file through `source-xoxo` went from 0.42 s to 0.24 s.
- No review of the M23 fixes was run (the run's goal stopped after them). Suites on 3.14 and 3.13 passed in each task's report (3.13: 6438).

## Your question: what does the atuin `$ATUIN_SESSION` bug do?

- atuin gives each shell a session id. Only its "session" filter uses it (`filter_mode = "session"` for ^R or Up): it shows that session's commands. Global and directory search don't care, and no history is lost.
- bash keeps an inherited id when `$ATUIN_SHLVL` equals `$SHLVL`, i.e. after `exec bash` or when the rc is read again in the same shell. A child shell gets a new id, in bash too.
- In xoxo (and xonsh) `$SHLVL` is a number and the inherited `$ATUIN_SHLVL` is text, so they never match: after `exec xoxo` the session filter starts empty. Reading the rc again in the same xoxo keeps the id.
- So almost no effect unless you use the session filter together with `exec`. (a) leave it (interim); (b) report it to atuin (one `str()` in their xonsh script).

## What I need from you

- 143 (light, new): the `$PWD` sync does not fire `on_chdir` (interim); (b) fire it with the old `$PWD`, for xontribs and prompt tools that load state on a directory change.
- 144 (light, new): a Python statement that ran commands without raising resets `$?` too: `r = ![false]`, `if $ false: …`, a caught `$(…)` give 0, in scripts too (interim). (b) bash's rule: the last command run outside a condition (`r = ![false]` gives 1).
  - →open
- 142 (light): inside a user's alias named like a builtin (`alias cd='cd /tmp && pwd'`), the name runs the builtin (interim); (b) the program of that name; (c) bash's function rule (needs a `builtin` command).
- 135 (light): an alias of several commands in a pipeline (`up | wc`), with `&` or in `!(…)` is an error (interim); bash reads the text into the line. Also: arguments always at the end; list alias words never expanded again; `@(x)` reads the top-level namespace.
- 137 (light): a function alias alone gets `spec=None`, `stack=None`; in a pipeline its commands are not piped. (c) would fix that (T21.9).
- 138 (light): the names `globfollow`, `dotglob`, `nocaseglob`; `globfollow` on by default (bash ≥ 4.3 does not follow). Now in `docs/language.md` "Glob options".
- `uv run python tools/gen_docs.py --pending` lists the rest. Still open: decisions 85, 67.

## Resuming (for agents)

- Loop: `../.claude/workflows/xoxo-milestones.js`; M23's fixes T23.0a–c are done; next: the direction session (M23's scope), after the PO's answers below. T21.9 only on an answer to 137.
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). With agent-tui, put the variables inside the command and type `echo $HOME` first. The suite is `tools/test.py -n auto` (`-m perf` serial); the 3.13 suite from `.venv-py313` (Conventions).
