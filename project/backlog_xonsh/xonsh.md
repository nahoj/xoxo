Issues and changes considered for submission to Xonsh.


## Open pull requests
### fix: function aliases in a pipeline lose their output

https://github.com/xonsh/xonsh/pull/6703

Found through the flaky `aliases.xo` case `g | g2 | cat` (2026-12-10); plain Xonsh shows it too. Branch `fix/proxy-redirect-refcount` in `../xonsh`. Until a Xonsh release has it, the case keeps failing now and then (2 runs in 200 locally).

### fix: keep swap values to their thread

fix/swap-process-wide-effects
https://github.com/xonsh/xonsh/pull/6706

fix/swap-thread-local-leftover ≈ Commit 1 without the rest = keep until PR merged just in case.

### test: don't read real rc files, and use C locale

https://github.com/xonsh/xonsh/pull/6707

fixes 5 out of 11 tests that fail on main on this machine.

### fix(commands_cache): predict versioned Pythons like python3

https://github.com/xonsh/xonsh/issues/6708
https://github.com/xonsh/xonsh/pull/6709

fixes 6 out of 11 tests that fail on main on this machine.


## To submit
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

- Once a Xonsh release has it: remove `install_suspend_key` (T73.2).
- Next step: the PR.


## To do
### feat: disown args

Accept the same % args as bg/fg: `disown %N`, `%+`, `%-`, `%%`.

### bug: `$PATH = "$PATH:…"` recurses forever (T35.2, decision 195; reproduced in plain Xonsh 2026-12-20)

`$PATH = "$PATH:/x"` then `echo hi`: `RecursionError`, and every later command too, the prompt's completion included. Xonsh stores the entry `$PATH` as text and expands it at each read (`_expandpath`), so it reads itself. The bash habit (`$PATH = "/opt/bin:$PATH"`) breaks the shell. `$PATH = ["/opt/bin", "${PATH}"]` too.

- Fix (what xoxo does in `Env._set_item`): in a path variable (an `EnvPath`) assigned a string or a list, an entry that is only `$NAME` or `${NAME}` is replaced by the entries the variable held, as stored, not expanded. Other embedded references (`"$PATH/x"`) stay as they are. Alternative: an error at the assignment.
- Once a Xonsh release has it: remove `_without_self_reference` and `_set_item` from `runtime/xonsh_env.py`; with the pattern fix also released, the whole module and its rows in `../../tests/backend/test_xonsh_env.py`. Keep `tests/e2e/test_repl.py::test_a_path_assigned_itself_keeps_its_entries`.

### perf: `Env`'s variable-pattern lookup scans every variable (T25.2, decision 151)

A performance regression since `VarPattern` (#6223, `c100c593`, in 0.23.0 and later). Its answers are right. `Env._find_var_pattern` scans every value of `_d` and every default (159) for each typed read, write or detype of a variable outside the defaults, several times per write, and `Env()` scans once per inherited variable. Measured under xoxo before its patch: `Env()` 15 ms, one write 385 µs; patched, 1.3 ms and 9 µs. `_find_var_pattern_name` scans the same way, but only for the error message when a write fails to convert: fix it in the same change, for consistency.

- Fix: `Env` keeps the names of its pattern variables up to date where `_vars` and `_d` change, and scans only those (option (a)). xoxo patches it another way (option (b)): a cached list of the defaults that are a pattern, and `_d` scanned only once a `VarPattern` was stored in it.
- Once a Xonsh release has it: remove the pattern part of `runtime/xonsh_env.py` and its compat rows.

### bug: `Env._detyped` ignores per-thread values (found 2026-12-20, reproduced 2026-12-24)

`Env.detype()` (`environ.py`) skips the cache only under an overlay. It reads `dict(self._d)`, which includes the calling thread's `swap` values, and stores the result for every thread. Leaks: another thread calling `detype()` during a swap; `set_swapped_values` (`procs/proxies.py`, `procs/posix.py`) changes the per-thread layer without emptying the cache.

- Fix: one detyped dict per layer (global, each swap frame), updated one key at a time on write; `detype()` merges the layers bottom up, `DELETE_VAR` removing its key. Carry each layer's cache along in `get_swapped_values`/`set_swapped_values`.
- Trap: `EnvPath` items are expanded at read time from `XSH.env` (`_expandpath`: `$EXPAND_ENV_VARS`, `~`), so the detyped `$PATH` depends on other variables and on the calling thread's layers. Don't cache values that can change in place (`EnvPath`, lists, dicts) or overlays (the alias may mutate its dict): detype them at each merge. That also removes the empty-on-read of `__getitem__`.
- Trap: registering a `Var` or `VarPattern` changes how existing keys are detyped in every layer: global generation counter.

### perf: Pipelines wait up to 100 ms** (found 2026-12-13, `../../docs/technical/performance.md`)

when a stage before the last is still running when the last one ends, the pipeline takes about 100 ms more (`sleep 0.005 | cat`: 117 ms; `echo hi | cat | cat`: 118 ms, bash 4 ms). Cause: for `a | b` the shell keeps the pipe's write end (`procs/specs.py`, the `"|"` redirect) and closes it in `_prev_procs_done()` (`procs/pipelines.py`) only once it sees that `a` has exited; `PrevProcCloser` checks that every `min(1000 × $XONSH_PROC_FREQUENCY, 0.1)` s, so `b` gets end of file up to 100 ms late. `$XONSH_PROC_FREQUENCY = 1e-5` gives about 10 ms, but it is not the fix: the same variable paces `iterraw`'s reading loop and the readers' timeouts (more wake-ups for every running command; CPU cost not measured), and a delay remains.

  - Proposed fix: as bash does, close the shell's write end right after starting a stage that is a real program (plain `Popen`); the child has its copy. A function alias run in a thread writes to the fd itself, so its end stays open until the thread ends (`procs/proxies.py` closes it then). Smaller alternative: `PrevProcCloser` blocks on each previous stage and closes its pipe at once, with no sleep.
  - Next step: prototype in `../xonsh`, run it under xoxo, re-run `tools/bench_vs_shells.py A5 A6 B2 B12` and Xonsh's tests; then the PR.

### bug: `source-sh` loses aliases (found 2026-12-24)

dash's `alias` prints `zz='ls'` without the word `alias`, and `parse_aliases` (`foreign_shells.py`) keeps only lines that start with it (T73.18).


## Ideas

### `cd -L`**

Xonsh's `cd` takes `-P` but not `-L`, bash's default (`cd -L /tmp`: no such directory). Propose that it accept `-L` (T42 has xoxo drop it meanwhile).

### Xonsh's coreutils** (`pwd`, `tee`, …)

differences from bash and the system's found in `../notes/2026-11/2026-11-23_xoreutils-comparison.md` (`$PWD` not checked against `getcwd()`, `tee` not streaming and text-only, options read loosely). Not sorted into proposals yet.


## Runtime, xoxo not affected
### fix: proxy-thread-stderr-uncaptured

after "function aliases in a pipeline lose their output"

1-line bug fix, xoxo-ws Shelf + agent session

### bug: Overlay values not copied to new threads

```xonsh
def inner(args):
    print("inner:", ${...}.get("X", "<unset>"))
    aliases["al-inner"] = inner
def outer(args, env):
    env["X"] = "1"
    print("outer:", $X)
    al-inner | cat
    sh -c 'echo "child: ${X-<unset>}"'
aliases["al-outer"] = outer
al-outer

outer: 1
inner: <unset>
child: 1
```

- The documented meaning: the docstring in aliases.py says the env overlay is active "during the function body" and affects "subprocesses the alias runs inline". The nested al-inner is one of those, yet it doesn't see X, while the external sh does.
- Two features written years apart: copying swap values into new threads dates from 2021 (#4465, "Env swap thread safety"). The overlay was added in April 2026 (#6245), and that change didn't extend get_swapped_values/set_swapped_values to the overlay stack.

The fix:
- Have get_swapped_values return the overlay stack too, and set_swapped_values install it in the new thread. Both are used in procs/proxies.py and procs/posix.py.
- Copy the stack itself, but keep the same dicts inside it. The alias may change its env dict during the call, and the docstring says those changes should be seen.

### bug: Concurrent `$()` in function-alias threads (found 2026-12-10; no effect on xoxo, whose `$()` is its own)

in plain Xonsh, `def g(args): x = $(echo hi)`, the same in `g2`, then `g | g2 | cat` fails about 1 run in 4 ("I/O operation on closed file" in `_read_all`, `procs/pipelines.py`, or an empty capture). The capture's pipe is closed before it is read; who closes it is not traced (maybe the global job wait, `procs/jobs.py`). No Xonsh test covers it. To report once traced.
