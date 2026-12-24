Issues and changes considered for submission to Xonsh.


## Open pull requests
### roian6's: fix(procs): bind subprocess error checks to their own pipeline

https://github.com/xonsh/xonsh/pull/6634 (issue 6632)

Not ours: the first merge of `xoxo_patches_rolling_rebase`, at b23b9076. When the PR moves or is merged, the stack is rebuilt on it.

### fix: function aliases in a pipeline lose their output

https://github.com/xonsh/xonsh/pull/6703

Found through the flaky `aliases.xo` case `g | g2 | cat` (2026-12-10); plain Xonsh shows it too. Branch `fix/proxy-redirect-refcount` in `../xonsh`.

### fix: keep swap values to their thread

fix/swap-process-wide-effects
https://github.com/xonsh/xonsh/pull/6706

fix/swap-thread-local-leftover ≈ Commit 1 without the rest = keep until PR merged just in case.

The cases it leaves are fixed apart: T74, below.

### test: don't read real rc files, and use C locale

https://github.com/xonsh/xonsh/pull/6707

fixes 5 out of 11 tests that fail on main on this machine.

### fix(commands_cache): predict versioned Pythons like python3

https://github.com/xonsh/xonsh/issues/6708
https://github.com/xonsh/xonsh/pull/6709

fixes 6 out of 11 tests that fail on main on this machine.


## To submit

The branches of T73.10 to T73.18, then T74 and T75, are stacked in that order in `xoxo_patches_rolling_rebase` (2026-12-24), one merge each: each starts from the merge before it, no longer from `upstream/main`. To open a PR: `git rebase --onto upstream/main BRANCH~1 BRANCH`.

xoxo depends on a tag of that branch (decision 212) and no longer works around what it fixes. When the branch changes: a new tag `xoxo-DATE` (`xoxo-DATE-2` for a second one that day), pushed, then the tag in `pyproject.toml` and `uv lock`.

#### What each fix is worth to xoxo

xoxo on a Xonsh without a fix (its runtime tests, on `main` plus only the three fixes of the first group, 2026-12-24):

- Worse than for Xonsh, because xoxo's code calls what the fix adds:
  - variable patterns (T73.14): xoxo does not start.
  - `swap` (PR 6706): xoxo does not start (`Var.apply_to_process`). Without that call, an `LC_…` variable set in a subshell, which is a thread, would change the whole shell's locale.
  - `source-sh` (T73.18): every `source-bash`, `source-zsh`, etc. that brings aliases fails.
- Bad for both:
  - the shell's end of a pipe (T73.12): 50 to 110 ms more per short pipeline, and `a | b &` in a script stays `Running`. A pipeline also hung once in the tests, not traced.
  - `$PATH = "$PATH:/x"` (T73.13): `RecursionError` at every command after it.
  - the suspend key (T73.11): with atuin, whose handler runs a `$(…)` of Xonsh, ^Z never works.
  - function aliases in a pipeline (PR 6703): output lost now and then.
  - the lost exit status (T75): serious but rare. A last command that fails reads as a success, silently (`$?`, `&&`, `if`): 16 of about 5,000 pipelines on an overloaded machine, 0 of 452 on a quiet one.
  - what a swap leaves (T74): serious but unusual. After one `RAISE_SUBPROC_ERROR=1 cmd`, every command that fails raises `CalledProcessError`; after a `FOO=1 XONSH_HISTORY_SIZE='x y' cmd`, refused, `$FOO` stays 1.
- Little or nothing for xoxo: the others.

### fix+perf: `source` through the script cache (2026-12-19)

`source FILE` parses the file at every run, while the rc files and `.xsh` imports and xontribs use `$XONSH_CACHE_SCRIPTS` (xonsh PR #6167, 0.23.0, which closed issue #5276 "Cache xonshrc and imports"; no issue or PR covers `source`). Xonsh's parser is slow: with the PO's rc, the two `source-xonsh` files cost about 140 ms of a 750 ms terminal start; cached, 6 ms. Branch `perf/source-script-cache` (worktree `../xonsh-source-cache`, from `upstream/main`), two commits, with tests in `tests/aliases/test_source_llm.py`:

- `fix(source)`: a bug found on the way. `source` compiles without `locs`, so its own local variables (`env`, `files`, `name`, `ctx`) count as names the file defines: a sourced line `env` raises `NameError` instead of running `env`.
- `perf(source)`: `source` compiles a file once and reads it from the script cache until it changes (key: path and mtime, as for the rc files).
- xoxo needs no change: `source-xonsh` is Xonsh's `source`, and xoxo leaves `$XONSH_CACHE_SCRIPTS` on. Its xonsh's 11 failing tests fail on `upstream/main` too.
- Next step: the PR (one, or the fix alone first).


### test: `test_tracer.py` leaks `XONSH_SHOW_TRACEBACK` (T73.10)

`test_trace_in_script` wrote into the test process's `os.environ`, so every later test saw the variable. Branch `test/tracer-env-leak` (worktree `../xonsh-tracer-env-leak`, from `upstream/main`), one commit. After the file's tests, the variable is in `os.environ` before the change and not after. Xonsh's suite (3.13, temporary HOME) fails the same 13 tests on the branch and on `upstream/main`.

- Nothing to remove from xoxo.
- Next step: the PR.


### bug: ^Z does nothing after a `$(…)` (T73.11)

`CommandPipeline` saved the terminal's state after `PopenThread` had disabled the suspend key, and `_return_terminal` put that state back. Branch `fix/suspend-key-after-capture` (worktree `../xonsh-suspend-key`, from `upstream/main`), one commit, which saves the state before the start. Its test fails on `upstream/main`; by hand, `sleep 30` stops at ^Z after a `$(…)`. Xonsh's suite (3.14, temporary HOME) has 12 failures, the same tests as without the change.

- Next step: the PR.


### perf: a pipeline waits up to 100 ms (T73.12)

The shell kept its copy of a pipe's write end until it saw the writing program ended, which it polls every 100 ms. Branch `perf/close-pipe-at-start` (worktree `../xonsh-close-pipe`, from `upstream/main`), one commit, which closes it right after the start. Plain Xonsh `--no-rc -c`, over `-c true`, before → after: `echo hi | cat | cat` 134 → 30 ms, `sleep 0.05 | cat` 117 → 49 ms (`sleep 0.005 | cat` and `yes | head -1` unchanged, about 20 ms). No time bound in its tests: a reader that ends with nobody polling says it. Xonsh's suite (3.14, temporary HOME) fails the same 13 tests as `upstream/main`.

- Next step: the PR.

### bug: `$PATH = "$PATH:…"` recurses forever (T73.13)

An entry `$PATH` was stored as text and expanded to itself at each read. Branch `fix/path-self-reference` (worktree `../xonsh-path-self-reference`, from `upstream/main`), one commit, which replaces such an entry by those held, a list default included (`$CDPATH`). `$PATH="$PATH:/x" cmd` recursed too, and no longer does. A variable not set yet (`$MYPATH = "$MYPATH:/x"`) still recurses. Xonsh's suite (3.14, temporary HOME) fails the same 12 tests as `upstream/main`.

- Next step: the PR.


### perf: `Env`'s variable-pattern lookup scans every variable (T73.14)

Since `VarPattern` (#6223, 0.23.0), each typed read, write or detype of a variable outside the defaults scanned every value and default. Branch `perf/env-var-patterns` (worktree `../xonsh-env-var-patterns`, from `upstream/main`), one commit, where `Env` keeps the names of its pattern variables. `Env()` with 100 variables, before → after: `Env()` 11.3 → 0.8 ms, one write 164 → 7 µs, `detype()` 5.7 → 0.2 ms. Xonsh's suite (3.14, temporary HOME) fails 11 tests: the 8 of `upstream/main`, and 3 of `test_pip_completer.py` that fail in that worktree without the change too.

- Next step: the PR.


### bug: `detype()` shares a thread's own values (T73.15)

`Env.detype()` cached a thread's swapped values for every thread, and gave the shared ones to a thread that had values of its own. Branch `fix/detype-per-thread` (worktree `../xonsh-detype-per-thread`, from `upstream/main`), one commit: only a thread with neither overlay nor local values reads or fills the cache. Xonsh's suite (3.14, temporary HOME) fails the same 13 tests as `upstream/main`.

- `$A=1 true` in a loop (100 more variables), before → after: 5.8 → 5.8 ms with T73.14's branch, 38 → 38 ms without (every command detypes anyway).
- Until PR 6706 is merged, a thread that has swapped keeps local values, so it no longer uses the cache.
- Merges: `environ.py` merges cleanly with PR 6706 (its tests and ours pass) and with `perf/env-var-patterns`; `tests/test_environ_llm.py` conflicts with both, each appending at its end (keep both).
- Not done: a cache per layer (global, each swap frame), updated per key and merged in `detype()`: faster for a thread with local values, but a full `detype()` is 2.2 ms after T73.14. It must not cache values that change in place (`EnvPath`, lists, dicts, overlays; `$PATH` also expands by the thread's variables), and registering a `Var` or `VarPattern` must invalidate every layer.
- Nothing to remove from xoxo.
- Next step: the PR (its commit lacks the `Co-Authored-By` line the others have).


### feat: `disown`, `fg` and `bg` take `%N`, `%+`, `%-`, `%%` (T73.16)

`disown` took numbers only, and `fg` and `bg` only `N`, `+` and `-`. Branch `feat/job-specs` (worktree `../xonsh-job-specs`, from `upstream/main`), one commit: one function reads a job for the three, and `disown` reads all its arguments before it removes a job. By hand in plain Xonsh (pty), `disown %1 %+`, `%%`, `%9` and `--help` answer as expected. Xonsh's suite (3.14, temporary HOME) fails the same 12 tests as `upstream/main`.

- xoxo's `fg` and `bg` pass a number: nothing changes for them.
- Next step: the PR.


### bug: an alias's `env` did not reach the threads it starts (T73.17)

A callable alias started in a thread from inside an alias with `env` did not see its values, while an external command did. Branch `fix/overlay-in-threads` (worktree `../xonsh-overlay-in-threads`, from `upstream/main`), one commit: `get_swapped_values` carries the overlay stack. By hand in plain Xonsh, `inner: <unset>` → `inner: 1`. Xonsh's suite (3.14, temporary HOME) fails the same 13 tests as `upstream/main`, and xoxo's passes on both.

- To say in the PR: inside such an alias, `$X=2 other-alias | cat` now prints the overlay's `X`, not 2, as `$X=2 sh -c …` already did there (an overlay shadows a command's prefix; not changed).
- Next step: the PR.


### bug: `source-sh` loses aliases (T73.18)

dash and `bash --posix` print `name='value'` without the word `alias`, and `parse_aliases` dropped such lines. Branch `fix/source-sh-aliases` (worktree `../xonsh-source-sh-aliases`, from `upstream/main`), one commit: for the `sh` family the output is read as shell words, so a value may hold quotes or span lines. By hand in plain Xonsh, `source-sh` of `alias zz='echo ran'` then `zz`: command not found → `ran`. Xonsh's suite (3.14, temporary HOME) fails the same 12 tests as `upstream/main`, and xoxo's passes on the branch.

- Next step: the PR.


### bug: a swap leaves values in its thread (T74)

`Env.swap` restored only the names it was given. Stayed in the thread, hiding later changes: the variable a name is synced with (`$RAISE_SUBPROC_ERROR` and `$XONSH_SUBPROC_CMD_RAISE_ERROR`, both ways, so after each `check_output()` too), the variables set before one whose value cannot be converted, and a name given both in the dict and as a keyword. Branch `fix/swap-leftovers` (worktree `../xonsh-swap-leftovers`), one commit. Xonsh's suite (3.14, temporary HOME): nothing new fails (run with T75).

- Needs PR 6706, whose `swap` it changes: open it once that one is merged, or add the commit to it.
- Rebased on `upstream/main`, `tests/test_environ_llm.py` conflicts (keep only the tests of the commit).
- Next step: the PR.


### bug: the exit status of a pipeline's last command is lost (T75)

`proc_untraced_waitpid` called `os.waitpid` without the lock of the `Popen`: a `poll()` of another thread, before the return code was set, set it to 0. Known upstream with no fix (PR 6634's last commit, "Lost exit status"). Branch `fix/waitpid-lock` (worktree `../xonsh-waitpid-lock`), one commit, which holds the lock over both. `sh -c 'exit 0' | cat | sh -c 'exit 5'` through xoxo, 12 processes at once on 8 cores, before → after: 16 wrong of about 5,000 → 0 of about 4,900, in the same time. Xonsh's suite (3.14, temporary HOME): nothing new fails (run with T74).

- Rebased on `upstream/main`, `tests/procs/test_jobs_llm.py` conflicts (keep only the tests of the commit).
- Next step: the PR.


## To do


## Ideas

### `cd -L`**

Xonsh's `cd` takes `-P` but not `-L`, bash's default (`cd -L /tmp`: no such directory). Propose that it accept `-L` (T42 has xoxo drop it meanwhile).

### Xonsh's coreutils** (`pwd`, `tee`, …)

differences from bash and the system's found in `../notes/2026-11/2026-11-23_xoreutils-comparison.md` (`$PWD` not checked against `getcwd()`, `tee` not streaming and text-only, options read loosely). Not sorted into proposals yet.


### `disown`'s messages run together

`disown` of two jobs prints `Removed job 1 (running)Removed job 3 (running)`: its messages are joined without newlines (seen in T73.16, not changed).


## Runtime, xoxo not affected
### fix: proxy-thread-stderr-uncaptured

after "function aliases in a pipeline lose their output"

1-line bug fix, xoxo-ws Shelf + agent session

### bug: Concurrent `$()` in function-alias threads (found 2026-12-10; no effect on xoxo, whose `$()` is its own)

in plain Xonsh, `def g(args): x = $(echo hi)`, the same in `g2`, then `g | g2 | cat` fails about 1 run in 4 ("I/O operation on closed file" in `_read_all`, `procs/pipelines.py`, or an empty capture). The capture's pipe is closed before it is read; who closes it is not traced (maybe the global job wait, `procs/jobs.py`). No Xonsh test covers it. To report once traced.
