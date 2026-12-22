# Subshells by fork: experiments and opinions — 2026-12-17

Follow-up to [2026-12-16_subshells-and-threads.md](2026-12-16_subshells-and-threads.md). A study, not a decision. Checkout `d93b599`, Python 3.14, xonsh 0.25.0. The prototype is a monkeypatch of `semantics._in_context` (`../../../../../ws-xoxo/scratch/forksub.py`, untracked): when `subshell=True` it forks, the child runs the thunks under `destination(redirects)`, pickles the last value (or the exception) to a pipe and calls `os._exit`; the parent skips the snapshot/restore.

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

**Names** (2026-12-18/19). The PO's goal: about one set of variables. P `x` and U `$x` read the same variable, and exported ones are typed as xonsh types them. "Session globals" below means the globals of the session's module (the prompt and an `.xo` script's top level); imported modules keep their own.

### The choices, and which depend on which

Independent, in any order:

1. **U `$x` reads** Python names (locals, closures, session globals), then `@.env`. It is lowered to the name `x` (a thunk the word reads when it expands), so `def f(n): echo $n` works; a `NameError` is "`$x` is not set". It is possible today, with the store unchanged. Gap until 6 and 8: after `HOME = "/x"`, `echo $HOME` prints `/x` but commands still get the real `HOME`.
2. **P `$x` reads** the environment only (today), or as U does (simpler to explain).
3. **`$x` in a word**, which 1 requires deciding: the detyped string a child would see (`$PATH` is `a:b`, `3` is `"3"`), while `@x` is the Python value (a list gives several words). Or an error with the hint `@x` for a value that is not a string or a number.
4. **What `( … )` restores**: cwd and environment (today), or the bindings of session globals too (a shallow copy, µs). That gives bash's behaviour for assignments; an in-place mutation (`l.append`) still leaks.
5. **Fork isolation** of the Python heap (Isolation, below).

Dependent:

6. **The store**: the environment separate in xonsh's `Env` (today), or the inherited environment as session globals with an export flag. 7 and 8 build on it.
7. **Bare P `x` reads the environment.** Needs 6, or the builtins mapping below.
8. **A plain `x = v` on an exported name updates the environment**, typed. Needs 6.
9. **`$x = v`** means export (today), or writes the variable a read would find (a local, an enclosing function's, a global), else creates an exported global. It works without 6, with the environment as the last scope; it is simpler with 6.
10. **Capitals mean exported**: an alternative to 9's export part and to 6's flag. It changes 8 and 9, and it is the only route to bash's `local -x`.

### Candidate (all of 1–9)

- The variables are the session globals; the inherited environment is part of them, flagged exported.
- U `$x`, P `$x` and P `x` read `x` by Python's lookup.
- `$x = v` writes the variable a read would find; if there is none, it creates an exported global. So `$CARAPACE_BRIDGES = "fish"` and `$EDITOR = …` keep xonsh's effect, and `x = 1; $x = 2` stays unexported. An explicit form (`export x`, `@.env[…]`) exports an existing global.
- A plain `x = v` is plain Python: a local in a function, an unexported global at top level, or an update of an exported global.
- Children get the exported names, detyped as xonsh does.

### Mechanisms measured

The scripts are in `../../../../../ws-xoxo/scratch` (untracked).

- **Environment as a scope after builtins** (`onens.py`): `exec` with the session dict as globals and a `__builtins__` dict whose `__missing__` reads the environment. It works in functions, lambdas, comprehensions and class bodies.
  - Costs: a session global read stays at 13 ns, an environment read is ~100 ns, and a builtin call in session code goes from 21 to 45 ns (`onens3.py`: Python's fast path needs the real builtins dict). Imported modules are unaffected.
  - `_` must still come from `builtins` (the displayhook writes there).
  - It is not needed if the environment is stored in the globals (6).
- **Typing a plain assignment**: before each command starts and after each top-level statement, a global whose name is exported moves into the environment, which types it (one intersection of keys, µs). The gap: within one statement, the value read back is not typed yet. A custom locals mapping would type it at once, but makes top-level loops 4.3× slower (`onens2.py`).
- **6 means two stores to keep in step**: xoxo writes the globals, and xonsh's own writes (`cd` sets `$PWD`) must come back, through the existing patch of xonsh's `Env`.
- **Only variables actually set** count, not xonsh's 153 registered settings with defaults (`TITLE`, `PROMPT`, `INDENT`, …), which `Env.__contains__` reports as present.
- **`del x` of an exported name** needs a lowering, else Python raises `NameError`.

### Worse than xonsh

Most of these come only with 7:

- Fewer `NameError`s: a typo or a name defined on one branch silently reads the environment. `try: X except NameError:` now depends on the environment.
- Static tools lose track of names: the language server cannot report undefined names, and jedi must be told the environment's names (the editor's environment is not the script's).
- The source no longer says where a value comes from.
- Ported xonsh scripts change meaning: a global `USER = …` now changes the environment of commands.
- `globals()` and `dir()` do not show the environment unless it is stored there (6).
- Completion after `$` mixes Python names with the environment.
- An untrusted environment (sudo, CI) can supply names a script forgot to define.

### Other considerations

- **Collisions.** Capitals for Python constants and for the environment are both only conventions. Bash has the same collision, and its scripts use lowercase to avoid it. Here it is narrower: only session globals, and only names the environment already exports.
- **Locals don't reach commands.** Bash exports `local -x FOO` to the function's children only, and a `local` that shadows an exported variable is exported too (checked). Without 10, a Python local never reaches a command; `NAME=v cmd` and `@.env.swap` cover it.
- **"Every global is exported" (bash's `set -a`), set aside.**
  - Secrets go into every child's environment (`/proc/PID/environ`, crash reports).
  - A string over 128 KiB makes every `exec` fail with "Argument list too long".
  - Modules, functions and loop variables need a rule.
  - Every global is detyped at each command.
- **10, capitals mean exported.**
  - For: visible at each read and write, so static tools work again and lowercase names keep `NameError`. No export state. Capitalised locals could be passed to the commands of their function, statically (`local -x`). Go has the precedent.
  - Against: Python's constant convention, often containers (`DEFAULTS = {…}`: skip silently, or an error). Pasted Python exports (`TIMEOUT = 30`). Inherited names that are not capitals (`npm_*`, `http_proxy`, two in the PO's environment) need a pass-through. The pattern needs pinning down (`X`, `_FOO`). Capitalised secrets leak.
- **9's trap.** Adding `for count in …` to a function silently turns an earlier `$count = $count + 1` from the global into the local. It is bash's rule, and stated simply. Stricter: a local only when it is a parameter.
- **The PO's first sketch.** Dynamic (caller) lookup for `$x` was set aside: completion, highlighting and jedi could not say what `$x` is. So was "P `$x` skips the current locals": three readings of one name.

**Isolation.** Decide the promise, then pick the mechanism; never let it depend on the thread count.

- Proposal: `( … )`, `$(…)` and `<(…)` isolate the Python heap too, always, by fork. A shell user expects `( x=1 )` not to leak; the cost is no higher than today's snapshot, and the snapshot code goes away for these forms.
- For that the REPL must be fork-safe at execution time by construction: join the warm-up, and either move jedi to a helper process (option of decision 88; decision 85 already keeps live objects out of jedi, so it loses nothing) or a barrier (the worker holds a lock while it works, the fork takes it: waits up to one jedi job). Then an unknown thread (user, library) gets a warning once, and the fork happens anyway, as the PO wished.
- `( … )` returning its last value needs the value back from the child: pickle; an unpicklable value is an error naming the type. Exceptions come back pickled with their formatted traceback.
- Remaining work before it is real: SIGINT (the parent must wait for the child after `KeyboardInterrupt`), job control (`( sleep 100 )` then ^Z: the child should be a job with its own process group, as in bash), `exit` status, Xonsh's job table in the child, the CPython warning silenced on purpose.
- Pipelines with group stages (decision 203) come last: fork each group stage before `_start` and give its neighbours `/dev/fd/N`; that means xoxo owns part of the wiring Xonsh does now.

## Questions for the PO

1. Should `( … )`/`$(…)` promise Python heap isolation (fork), or only the shell state as today?
2. Jedi: helper process or fork barrier?
3. Names: which of 1–10, starting with 1 and 3 (a small first task)?
