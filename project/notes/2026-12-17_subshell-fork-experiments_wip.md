# Subshells by fork: experiments and opinions — 2026-12-17

Follow-up to [2026-12-16_subshells-and-threads.md](2026-12-16_subshells-and-threads.md). A study, not a decision. Checkout `d93b599`, Python 3.14, xonsh 0.25.0. The prototype is a monkeypatch of `semantics._in_context` (`../../../ws-xoxo/scratch/forksub.py`, untracked): when `subshell=True` it forks, the child runs the thunks under `destination(redirects)`, pickles the last value (or the exception) to a pipe and calls `os._exit`; the parent skips the snapshot/restore.

## Results

- **Semantics, script mode.** A function alias defined in the script (`$(build 1)`, `( build 2 )`) runs in the child with its closure; `profiles.append(…)` and `cd` inside stay in the child; a failing `$(echo partial; false)` still raises `CommandError` with `.out == "partial\n"`; nested `$(…)` works. Same printed text as today, except the list mutation.
- **Threads, script mode.** xonsh starts a `YaccLoader` thread at load; it is gone by the first statement, but nothing guarantees it: join it before the first fork. After that the process has one thread, also after `$(…)`. A group stage of a pipeline brings it to 4 (decision 203).
- **Threads, REPL** (`/proc/PID/task/*/comm`). At the first idle prompt: `xoxo`, `xoxo-jedi` (started by the warm-up). During/after completion: plus `asyncio_N` executor threads, gone at the next command. So at execution time the only persistent thread xoxo owns is the jedi worker (plus the warm-up while it runs, and Xonsh's drain thread for some background jobs).
- **REPL stress.** With fork forced despite `xoxo-jedi`, 300 `$(echo …)` after a jedi completion: correct result, no hang; CPython prints its `DeprecationWarning` (multi-threaded fork). Not a proof: the worker was idle in `queue.get`, which holds no lock.
- **Cost** (ms per call, 100 calls):
  - bare `fork` + `_exit` + `waitpid`: 2.4 (60 MB RSS), 4.8 (220 MB)
  - `$ true`: 8.1; `${ true }`: 8.4
  - `$(true)` today: 16.8; forked: 16.2 (60 MB), 20.9 (220 MB)
- **Today's snapshot is the cost.** Of the ~8 ms `$(…)` adds to `${ … }`, most is `subshell._restore_env`: comparing `EnvPath` values goes through xonsh's `expandpath` (cProfile: 24k `_expandpath` calls for 50 substitutions). Worth fixing whatever is decided (compare the detyped strings, or keep the copies' identity).

## Opinions

**Names** (rewritten 2026-12-18 after the PO's goal: one set of variables; P `x` and U `$x` are the same variable, exported ones typed as xonsh types them). Lookup is Python's, with the environment as the outermost scope: locals, closures, session globals, builtins, then exported variables.

- **Reads.** `exec` uses the session dict as globals, unchanged, with a `__builtins__` dict whose `__missing__` reads the environment (`../../../ws-xoxo/scratch/onens.py`). It works in functions, lambdas, comprehensions and class bodies. Session globals keep their speed (13 ns per read); an environment read costs ~100 ns. Imported `.py` modules have their own globals and do not see the environment as names. `_` must still come from `builtins` (the displayhook writes there).
- **U `$x`** is lowered to the Python name `x` (a thunk the word reads when it expands), so `def f(n): echo $n` works lexically; a `NameError` is "`$x` is not set". In a word, `$x` is the detyped string, the one a child would see; `@x` is the Python value (a list gives several words).
- **Writes.** A plain `x = v` lands in the session dict. After each top-level statement and before each command starts, a global whose name is exported is moved into the environment, which types it. That costs one intersection of keys (~µs). A custom locals mapping would type it at once, but makes top-level loops 4.3× slower (`onens2.py`). The leak: within one statement, the value read back is not typed yet.
- **`$x = v`** in P or U is "assign and export" (an implicit `global` in a function). `del $x` removes it. `del x` of an exported name needs a lowering (Python would raise `NameError`).
- **Not bash.** A function's local named `PATH` does not reach its children (bash's `local` keeps the export). `NAME=v cmd` and `@.env.swap` do that.
- **Collisions.** A plain assignment to an exported name updates it, typed, as in bash. Capitals for Python constants and for the environment are both only conventions, and bash has the same collision (its scripts use lowercase to avoid it). Here it is narrower: only the session namespace (scripts and the prompt), only names the user's environment already exports, and not a function's local. Set aside: an error, or a global that shadows the variable (two variables again).
- **Subshells, independently of fork.** With one namespace, `( x=…; … )` must restore variables too. A shallow copy of the session dict's bindings (µs) gives bash's behaviour for assignments; only in-place mutation (`l.append`) would still leak. So unification does not wait for the fork work.

**Isolation.** Decide the promise, then pick the mechanism; never let it depend on the thread count.

- Proposal: `( … )`, `$(…)` and `<(…)` isolate the Python heap too, always, by fork. A shell user expects `( x=1 )` not to leak; the cost is no higher than today's snapshot, and the snapshot code goes away for these forms.
- For that the REPL must be fork-safe at execution time by construction: join the warm-up, and either move jedi to a helper process (option of decision 88; decision 85 already keeps live objects out of jedi, so it loses nothing) or a barrier (the worker holds a lock while it works, the fork takes it: waits up to one jedi job). Then an unknown thread (user, library) gets a warning once, and the fork happens anyway, as the PO wished.
- `( … )` returning its last value needs the value back from the child: pickle; an unpicklable value is an error naming the type. Exceptions come back pickled with their formatted traceback.
- Remaining work before it is real: SIGINT (the parent must wait for the child after `KeyboardInterrupt`), job control (`( sleep 100 )` then ^Z: the child should be a job with its own process group, as in bash), `exit` status, Xonsh's job table in the child, the CPython warning silenced on purpose.
- Pipelines with group stages (decision 203) come last: fork each group stage before `_start` and give its neighbours `/dev/fd/N`; that means xoxo owns part of the wiring Xonsh does now.

## Questions for the PO

1. Should `( … )`/`$(…)` promise Python heap isolation (fork), or only the shell state as today?
2. Jedi: helper process or fork barrier?
