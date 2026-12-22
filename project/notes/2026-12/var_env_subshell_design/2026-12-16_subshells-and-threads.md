# Subshells, pipelines and ordinary Python — Astra — 2026-12-16

Discussion note, not a language decision or an implementation task. The question was whether xoxo can offer shell-like isolation without starting a fresh Python interpreter for every substitution or making users rewrite ordinary Python.

## Intent and open questions

The PO's baseline: a user who reads a file, prints something or calls an ordinary synchronous function should not make xoxo unsafe to run. Explicit user concurrency and third-party libraries that start native or Python threads could be documented as at the user's risk. Threads started by xoxo for completion or to run an ordinary pipeline are a different matter: the user did not opt into those. Where a risky fork remains possible, the PO prefers a warning, not a confirmation prompt. A thread count is diagnostic, not proof of safety or attribution to a library.

### One kind of function, two ways to read a name

The starting point was xonsh's split: bare `name` in Python denotes a Python binding, while `$name` denotes a typed environment entry. The PO's xoxo sketch does not add a second kind of function for U (Unix syntax). Instead, one Python function can contain both P and U code, and the spelling and mode determine where a read looks:

- P `name`: ordinary Python lookup, including lexical closures and the defining module's globals. At the prompt, that module is the session; imported modules still have their own globals.
- P `$name`: skip the current function's locals, then look in outer scopes, session globals, and finally `@.env`.
- U `$name`: start with the current function's locals, then follow the outer-scope, session-global and environment lookup. Thus with session `x = 1` and parameter `x = 2`, P `x` and U `$x` would read `2`, but P `$x` would read `1` in the absence of another outer binding.

“Outer” was initially described as `nonlocal`. The distinction shows up when `f` calls a separately defined `g`: Bash-style lookup lets `g` see `f`'s local, while Python lexical lookup does not. Dynamic caller lookup was the shell-like interpretation discussed, not a settled rule for both modes. Writes also need their own rule: if `g` assigns to `$x`, does it update the binding the read found, and where does a previously unknown `$x` go? The PO's analogy was “a function call acts like `{ ... }` for `$name`, like `( ... )` for bare `name`.” It captures shared shell bindings versus a fresh Python call frame, not heap isolation: a normal function can mutate a list passed by its caller.

### Export and subshells are different boundaries

The initial sketch made session globals and `@.env` disjoint: exporting `x` moves it from the former to the latter. A consequence worth deciding explicitly is whether bare P `x` should then stop finding that binding. A later idea was to use session globals as the top-level variable store. An export flag with `@.env` as a view could preserve bare `x` without keeping two values in sync; this was an alternative, not a decision. In either model, a value used by xoxo need not be representable as an environment string until it is exported to an external program.

For example, suppose `build` is a function defined at the prompt, `profiles` is an unexported Python list, and `CC` is exported. An external compiler gets `CC` in its environment; it does not need `build` or `profiles`. A shell-like `$(build ...)`, on the other hand, may need both the function and the list **on entry**, without exporting either. Whether `build` can append to the parent's `profiles` is a separate question about **exit**. Restoring global bindings in place would undo `profiles = []`, but not `profiles.append(...)`. Xonsh's `@.env.swap(CC=...)` is narrower still: it restores only the named key. This is why the choice between a live session child, a fresh interpreter and a temporary scope matters even before pipeline scheduling enters the picture.

## What a script could observe

- **On entry:** `(cd repo; build)` needs the caller's cwd, environment and working redirections. A traditional shell subshell can also see unexported variables and functions. The Python analogue is `$(...)` calling a closure just defined at the prompt. Whether that is a promise matters more than whether the implementation happens to use `fork`.
- **On exit:** changes to cwd, umask and variables should not leak if the construct promises shell isolation. For Python, a useful dividing line is whether an append to an ordinary list reaches the parent. Isolation is not a filesystem transaction: a written file remains written, and reads on an inherited open descriptor can advance its shared offset.
- **Output and failure:** capture is independent of isolation. Stream selection, trailing newlines, `exit`, errors and per-stage status affect ordinary scripts. A producer larger than the pipe buffer must still finish, readers must see EOF, and interrupting a foreground job must not kill the prompt. In contrast, exact Bash `$$` behaviour or its `errexit` inheritance would only matter for a specific compatibility goal. Whether the last pipeline stage changes parent variables is a visible choice on which Bash and zsh already differ.

## What was checked in xoxo

Static inspection of checkout `2d3b983`. `../../../../pyproject.toml` admits xonsh `0.25.*`; `uv.lock` selects `0.25.0`. No live thread counts, deadlock reproduction or performance measurements were obtained. Paths below are under `src/xoxo/` unless otherwise noted.

- **Standalone substitution:** `runtime/semantics.py` (`capture`, `_in_context`, `_captured`) runs the body under redirection to a parent-created temporary file. It already distinguishes `$(...)` from current-context `${ ... }`. The former expects a final `Result`, raises `CommandError` on failure and otherwise returns text without trailing newlines. There is no need for a new drain thread merely to capture that output.
- **Today's isolation:** `runtime/subshell.py` restores cwd, environment, directory stack and umask in place, excluding `LAST_RETURN_CODE`. It does not restore arbitrary Python objects. A standalone `( ... )` also returns its last thunk's value: `../../../../tests/runtime/test_ops.py` exercises integers and bytes. Inheriting a live closure *into* a forked child needs no serialization; returning an arbitrary new Python object *from* that child is a separate language question.
- **Pipeline stages:** `runtime/pipeline.py` (`Plan`, `_subshelled`) wraps a group stage. `runtime/xonsh_backend.py` (`_start`) turns it into a temporary `__xoxo_stage_N` function alias before handing the whole pipeline to `run_subproc`. The group body therefore runs inside xonsh's alias thread. [Decision 203](../../../decisions.md#203-groups-as-stages-of-a-pipeline) records the consequence: a concurrent stage can see the group's `cd` before it is undone. Forking inside the alias callback would already be too late.
- **Other thread owners:** `repl/completer.py` starts `xoxo-warm`; `repl/loop.py` enables threaded completion. `completion/providers/jedi.py` lazily starts `xoxo-jedi`, whose worker waits for further jobs indefinitely. An idle prompt is not necessarily a single-threaded process. `runtime/xonsh_backend.py` can start a background drain, and `runtime/xonsh_jobtable.py` handles a race involving xonsh's `PrevProcCloser`. Disabling threaded aliases alone would not establish a single-threaded runtime.

## Designs considered

**Fork without exec** most closely matches inherited session state on Unix: the child can call existing Python functions, while its ordinary heap and cwd are isolated. The difficulty is *which process forks, and when*. After a multithreaded fork, only the calling thread remains in the child; a vanished thread can have held a lock needed even by an unrelated `print()` or shutdown flush. `os.register_at_fork` can protect a module's own invariants, but neither resetting known locks nor pausing workers makes arbitrary Python safe in that child. A clean single-threaded execution path would address this specific hazard.

**A fresh xoxo, or a preloaded forkserver**, avoids continuing in a copy of the threaded REPL. A server could amortize startup, but its children inherit the server's state, not the user's live session. Either is viable for an explicitly transferable environment. Silently switching to it when a thread appears would make a closure work or disappear depending on completion or job activity.

**Cooperative tasks, greenlets or `async/await`** could suit filters designed around nonblocking reads and writes. They do not make an existing synchronous `stdin.read()` yield. Regular file I/O need not be changed to solve this fork issue; delegating it to a thread pool would add a thread. Generator filters are a useful optional Python interface, not a transparent replacement for Unix aliases. A different Python scheduler would not fix native threads started by an extension.

## Most informative next steps

A small **script-mode `$(...)` experiment** appears viable entirely on the xoxo side, at `_in_context` around execution of the thunks rather than inside the snapshot context manager. A known single-threaded caller, the existing capture file, and a narrow child-to-parent result channel would separate three questions: can the block call a live closure, does its list mutation stay private, and does failure retain captured output and `pipestatus`? The general `( ... )` return-value contract need not be settled to learn from this case.

For the **interactive path**, a Linux thread census at the actual fork point would distinguish a fresh prompt, a prompt after Jedi completion, a running background job and a substitution invoked from a pipeline alias. A synchronous completion configuration looks like a bounded experiment only if it includes warm-up and the Jedi worker, not just prompt_toolkit's flag. Its latency cost is unknown.

For **mixed pipelines**, the promising boundary is before `_start` converts stages into aliases. A process-backed Python stage could keep blocking `read()` and `print()` while reusing command planning and capture. The larger work is fd lifetime, process groups, interruption and status collection, not parsing. Forking the whole pipeline once would isolate it from the REPL but would not isolate two threaded stages from each other. A coordinated `(cd ...; ...) | ...` case that observes the sibling's cwd while the group is still active would distinguish the two designs without relying on a lucky scheduling race.

Background references: [Bash command execution environment](https://www.gnu.org/software/bash/manual/html_node/Command-Execution-Environment.html), [CPython on `os.fork` and fork hooks](https://docs.python.org/3/library/os.html#os.fork), [xonsh 0.25.0 process selection](https://github.com/xonsh/xonsh/blob/0.25.0/xonsh/procs/specs.py).
