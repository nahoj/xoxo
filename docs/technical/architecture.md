# xoxo architecture

What spans modules: the principles, the data flow, the processes and threads, the rules several modules must keep, the seam to Xonsh, the latency budgets, the risks and the experiments. Nothing else lives here: what xoxo does is in `..`, exact behaviour is in the tests, how a module works is in its docstring, why a choice was made is in `decisions.md`, what comes next is in `TASKS.md` (AGENTS.md, "Where each kind of fact lives"). The module layout is the tree under `src/xoxo/`: each package and module opens with a docstring that says what it is for.

Sections are cited by their heading, not by a number: "ARCHITECTURE.md, Latency budgets". Experiment and budget ids (E1…E10, F1…F8, L1, L1b, L1c, L2) are stable.

## Principles

1. **One scanner, two consumers.** The pushdown scanner in `xoxo.syntax` is the single source of truth for modes. The compiler, highlighting, completion and the language server all use it, so they cannot disagree (the main cause of Xonsh's unpredictable completion).
2. **Python parses Python.** P text is never parsed by xoxo. Each P region is rewritten by token substitution and handed to the running interpreter's `ast.parse` (E5). xoxo parses only U syntax.
3. **One seam to xonsh.** Only `runtime/xonsh_backend.py` and the `xonsh_*` modules it owns import `xonsh`. They implement the `Backend` protocol (below), which takes fully expanded argv lists and redirections to paths and returns exit statuses. Word expansion, captures, stdin values, the current destination and subshells are xoxo's own pure-Python code, so what xoxo needs from Xonsh stays small and visible.
4. **Xonsh is a library, not the front end.** xoxo does not replace `XSH.execer`, does not reuse `PromptToolkitShell`, and does not use Xonsh's completer chain. It uses Xonsh's process pipeline, environment, aliases and builtins (`cd`, `exit`, `jobs`, `fg`, …), job table and commands cache.
5. **Unimplemented means error, not "something else".** A construct of the language that is not implemented is a compile error ("not implemented yet"), never a silent different reading. Adding it later then changes no working program.
6. **Completion latency is a requirement.** The budgets are tested. Execution speed is not optimized: little development effort and no code complexity go into it, but an easy win is still taken (the PO, 2026-11-23; decision 145). Shell start-up time matters to an extent.
7. **Each fact has one home** (AGENTS.md). A module that needs a name another layer generates (`compiler.abi`) or a pattern another layer reads (`syntax.nodes.GLOB` and its copy in `runtime.expand`) has a test that keeps both equal, not a second description.

## Data flow

Execution:

```
source text ──▶ scanner ──────────▶ tokens + frame stack ──▶ parser ──▶ xoxo AST
 (SourceFile)   (modes)                                                  Program
                                                                          │
                                                                          ▼
                                    lowering: for each P region:
                                      rewrite P text (holes, sentinels) ──▶ ast.parse
                                      ──▶ substitute holes with lowered U nodes
                                      ──▶ value pipes, `it`, lists, checks, display
                                      ──▶ remap positions to the xoxo source
                                                                          │
                                                                          ▼
                                    Python ast.Module ──▶ compile() ──▶ exec(code, ns)
                                                                          │
                     generated code calls  __xoxo__.run / capture / …  (Ops)
                                                                          │
                     word expansion, temp files, fd swaps (pure Python)   ▼
                                    Backend.start(commands) ──▶ Xonsh run_subproc
```

Completion (the language server and `xoxo --complete` use the same engine):

```
text before cursor ──▶ scanner (same code, stops at cursor) ──▶ frame stack + last token
        ──▶ analyze() ──▶ typed Context (CmdName, CmdArg, Redir, EnvVar, Py, …)
        ──▶ ROUTES[type(context)] ──▶ providers (one fixed set per kind)
        ──▶ rank (total, documented key) ──▶ quote/insert (xoxo rules) ──▶ ptk menu
   runs in ptk's completion thread; external providers have a hard timeout
```

The scanner's contract for its three other consumers: it never raises (an unexpected character is an `ERROR` token plus a `Diagnostic`), and `scan(text, stop=n)` is `scan(text)` as far as `n`, except for the one declared look-ahead (a hypothesis test, `../../tests/syntax/test_rule1.py`). A prefix is not a whole text: where a rule looks at the next character, an unknown next character keeps the reading that more typing can still extend. `ScanCache` resumes a scan at the last checkpoint (a line start between statements) before the first changed character; the REPL's lexer and completion share one cache, which holds one snapshot replaced whole, so two threads can use it at once and the last writer wins.

Source positions: every Python node of a P region is remapped to the xoxo source (`compiler.posmap`, columns in UTF-8 bytes, E5); inputs are registered in `linecache` and in the compiler's registry of xoxo sources; `interpreter.errors` draws carets from `co_positions()` through the one renderer `syntax.diagnostics.location_lines`. A new place that reports an error uses them, not its own arithmetic.

## Layers

```
cli ──▶ repl ──▶ interpreter ──▶ compiler ──▶ syntax
 │                    │  └──▶ completion ──▶ syntax, runtime.types, config
 └──▶ interpreter     └─────▶ runtime ──▶ (stdlib)    runtime.xonsh_backend ──▶ Xonsh
```

`lsp` sits beside `repl`: it imports `syntax`, `compiler`, `completion` and little of `runtime`, never `interpreter`, `repl`, Xonsh or prompt_toolkit. The rules (who may import whom, which module may import Xonsh, prompt_toolkit, jedi, pygls, bracex, wcmatch, natsort) are the table at the top of `../../tests/test_layers.py`, which parses every module's imports and fails on a violation. `tools/test.py` runs it first. When a change does not fit the layers, restructure; do not add an exception without a decision.

Laziness is part of the rules: `import xoxo` loads nothing more; nothing of completion (and not jedi) is imported before the first prompt (F5); `bracex`, `wcmatch` and `natsort` are imported on first use.

## Processes and threads

One process. The main thread executes (the REPL loop calls `exec`). Other threads:

- **prompt_toolkit's completion thread** (`complete_in_thread=True`, E6) runs `Engine.complete`. ptk drops the results for a document that changed and runs one completion at a time, so two analyses never overlap. Completion never raises into the prompt: a failure is a marker.
- **The warm-up thread** (`repl.completer.LazyCompleter.start`, from the first prompt's `pre_run`): one daemon thread that imports the engine and warms the commands index, `carapace --list`, the module list and jedi. A step that fails is skipped silently (an exception in a thread would print over the prompt); the first Tab that needs it does it again.
- **The jedi worker** (`completion.providers.jedi`): one daemon thread with a queue (not a `ThreadPoolExecutor`, whose threads the interpreter joins at exit: ^D during the warm-up would wait for it). The caller waits up to `config.completion_timeout`; a late answer is kept for the next Tab on the same text; jedi cannot be cancelled. The language server's queries (hover, …) run on it too, through `submit`.
- **Xonsh's threads**: reader threads and `ProcProxyThread` for callable aliases, and a daemon drain thread that `XonshBackend.start` runs for a background pipeline whose last command is a callable alias.
- **The language server**: pygls's asyncio loop on the main thread (sync, scan, scanner diagnostics, semantic tokens); the compile check, a pull of diagnostics, completion, symbols and the jedi queries run in pygls's thread pool, one completion at a time (a lock). The compile check also builds the document's file shadow, from its own parse.
- **Stages and jobs that run Python code** (a subshell, a group or a function alias, in a pipeline or with `&`) run in Xonsh's `ProcProxyThread`, each in its own subshell (`subshell.Fork`): the context, the layers and the directory are taken on the thread that builds the pipeline, and on Linux the thread calls `unshare(CLONE_FS)`, so that its cwd and umask are its own, and those of the threads and processes it starts (a long-lived thread started there keeps them). Xonsh leaves a background pipeline of threads only out of its job table: xoxo adds it (`xonsh_jobtable.add_thread_job`), with no pid. Else `p &` is processes.

Rules for state shared between threads:

- xoxo's own threads only read `XSH.env` and the namespace. A stage's or job's thread writes its subshell's layer, not the environment's store, and its Python code can write the namespace (`global`), as any Python thread. Xonsh keeps one detyped copy of the environment for all threads and every write drops it: a reader that took its snapshot before a write stores the copy after the drop and then serves stale values. Only the main thread stores it; any thread reads it when it is built (T17.0f, T18.0a). The copy holds the store's variables only: what is on top of them is added at each call. Detyping the whole environment costs 14 ms (133 variables), so completion reads names and single values.
- A variable is looked up in Xonsh's thread-local ones (`NAME=v cmd`), then xoxo's layers (exported locals, `swap`s, subshells' variables; `runtime/variables.py`, decision 207), then the session's globals that are variables (`variables.Variables`), then the environment's store. The layers are a `contextvars` stack, so a new thread sees none unless it runs in a copy of the context. Xonsh's own reads and writes go the same way, through its patched dict (`runtime/xonsh_env.py`).
- A Python name and a shell variable are one lookup: `compiler/variables.py` turns the `$x` of a local or a closure into `x`; any other `$x` goes to `Session.variables` (layers, namespace, environment); a bare read of a global first asks the layers, only while some layer of the process holds such a name (`compiler/guard.py`); a bare name that the builtins lack reaches the environment through the namespace's `__builtins__` (`variables.Builtins`). It is a dict subclass, so CPython does not specialize global reads (budget: `../../tests/interpreter/test_variables_perf.py`).
- Xonsh's `CommandsCache` is not thread-safe (`update_cache` records the new `$PATH` mtimes before the new dict is built, so a second caller gets the old, possibly empty one). `XonshBackend.command_names` holds a lock; xoxo's own calls are the only concurrent ones, as its execution path never reaches the cache. A Xonsh that calls it from the main thread during execution would need the same lock.
- The scan cache: see Data flow. `functools.cache` lists in providers may be computed twice, never wrongly.
- jedi shares the GIL and the cycle collector with the prompt. On 3.12 a full collection during the warm-up held a keystroke up to 93 ms and the jedi heap (about 400k objects, 56 MB) slowed every later collection (decision 88, `gc.freeze()` after the warm-up). Python 3.12 is no longer supported; 3.14's incremental collector stays under 26 ms.
- jedi swaps `sys.path` while it looks a module up: a narrow race with user code running at the same time (warm-up, a timed-out job).
- A user thread that prints during `$(…)` writes into the capture: the destination is process-wide (Risks, 1).

Signals: SIGINT is at its default action until the session exists (a lost ^C before that would leave a script running); SIGTERM and SIGHUP close the session (temp directory) and re-raise with the default handler, SIGHUP at the REPL after hanging up Xonsh's jobs; SIGINT, SIGTSTP, SIGTTIN and SIGTTOU stay Xonsh's (`interpreter.startup.install_exit_signals`). A ^C also raises `KeyboardInterrupt` in the stages' threads, between any two bytecodes (`xonsh_jobtable.ThreadProcs`): what runs there releases what it holds with `with` or `finally`.

## Invariants across modules

**The destination is a swap of file descriptors 0, 1 and 2** for the dynamic extent of a capture, a subshell's or a group's redirections or a value fed to a command (`runtime.streams.destination`, the only code that touches them; E4). Child processes inherit it, so does Python's `os.write`. Python's buffered `sys.stdout` and `sys.stderr` are flushed before each pipeline starts and at every swap boundary (`flush_std`): without it the order is wrong. Redirections of a subshell or a group are applied by xoxo (bash's order for dups: `( … ) 2>&1 > f` leaves stderr on the terminal); a command's own redirections are applied by Xonsh (decision 28). `$[…]` swaps 1 and 2 back to the session's own (`Session.own_streams`, copies made at start). In a function alias that runs in Xonsh's thread nothing is swapped: `Threaded.fds` holds the descriptors that stand for 0–2 there (a capture, or a redirected subshell or group, changes that map, per thread; `Threaded.point` makes `sys.stdout`/`sys.stderr` follow), and `pipeline._inherit` gives each command of a pipeline it starts `/dev/fd/N` redirections for them (decision 176).

**Streams are wired with files, not pipes.** Captures, stdin values and `2>` over every command are redirections to temporary file paths; Xonsh's own capture modes are never used, and redirect tuples never carry int fds (E2: Xonsh's predictor reads them as argv). A command's `Redirect`s are `r`, `w`, `a` and `dup` only.

**Temp files** live in one private directory per session (`streams.TempDir`, created on first use, removed by `Session.close`, which `start_session` registers with `atexit` and the signal handlers call). A pipeline's files are made inside `run`/`start`, never while words are expanded, so an expansion error in a later word leaves nothing and a nested `$(…)` that runs during expansion cannot remove the outer pipeline's files. Each pipeline removes its own when it ends. `kill -9` leaves the directory.

**Words are expanded before any command starts**: Python evaluates `cmd`, `word` and `redir` left to right before `run` is called (review G12). The "exactly one string" checks live in `Ops.redir` and `Ops.cmd`.

**`$?` has one writer** (`Session.last_result`; the others call it): `semantics.run`, `Job.wait`, `Ops.reset`, and the REPL on ^C or a reported error. Its setter also sets `$LAST_RETURN_CODE`, which a subshell does not restore. A prompt callable runs with both saved and put back.

**Statuses are normalized by the backend**: a signal `n` is `128+n`, a command that did not start is 127, a stopped (^Z) pipeline is 148. The not-found message is written by `runtime.pipeline.report_not_found` (called by `semantics.run` and `start`), not by a backend: the backend says which command it could not find (`Proc.not_found`, `Proc.not_found_name` for `command NAME`) and starts nothing, so user-facing text comes from one layer and a second backend cannot word it differently.

**The compiler does not import the runtime**: the names generated code uses are `compiler/abi.py`, and a test checks that `runtime.ops.Ops` has each. `Ops` is the ABI; `runtime/semantics.py` defines what each form does, over `destination`, `subshell` and `TempFiles`.

**Aliases are resolved by xoxo, before the backend** (`runtime.aliases.resolve`), so that Xonsh's alias evaluation never sees a text alias. Xonsh keeps the one table (`runtime.xonsh_aliases.XoxoAliases`) and runs builtins and other callables.

**The subshell is fork-less**: its variables are layers above the environment (`runtime/variables.py`, `pushed_subshell`), a copy of each of the caller's then its own, so that no write reaches the store, the session's globals or the callers' cells. The session's exported globals that can change in place are copied when it starts, into a base layer under the others, for a change through the bare name to stay there; any other mutable value that it reads through the environment from under the layers is copied into its own first (`runtime/xonsh_env.py`). A copy of a global counts only while the session holds the object that was copied. In a thread of its own (above) it is the same, from copies taken before the thread started. On the calling thread the cwd, the umask and the directory stack are restored, also on an exception; in its own thread only the directory stack is. `exit` inside it is turned into a status. Compiled code reads the layers before a closure that a body writes, and before an exported local or a body's local from any scope but its own, and a body hands the runtime its locals' cells (`compiler/subshells.py`). A file that it sources binds in a dict of the subshell's own (`runtime/sourced.py`), which is the running namespace for `$NAME`, `export` and not-found hints, and to which the guarded reads of globals go; the file reads and assigns the body's locals through it.

**State owners** (a new mutable thing says where it lives and who changes it):

- The typed environment is `XSH.env` (through `backend.env`): its store is the main shell's, and a subshell writes its own layer above. The layers are `variables.STACK`. A session global that is a variable keeps its value in the namespace: it is one by its name being in the store, or by a flag (`Variables.flagged`).
- The cwd is the process's (a stage's or job's thread has its own on Linux, and elsewhere cannot change it: `subshell.own_cwd`), with `$PWD` synced by `Backend.sync_pwd` (before each prompt, by `cd` and the directory-stack builtins, and by `Ops` when a word or Python code reads `$PWD`; decision 143); the directory stack is Xonsh's `DIRSTACK`.
- `os.environ`, the C library's locale and time zone follow the shell's own process variables (`syntax/shell_names.py`): `runtime/process_variables.py`, under its lock, at each write to the environment's store.
- The user namespace is `Session.namespace`. Where code runs that a subshell sources is `runtime.sourced.source_namespace`, which `XSH.ctx` gives too (a property, for `source-xonsh`); the running shell's is `Variables.namespace`. The job table is Xonsh's; a pending `exit` is `XSH.exit`, read by `take_exit`; a stage's or job's thread keeps its own (`xonsh_aliases.take_thread_exit`).
- The alias table is `xonsh_aliases.XoxoAliases`. A subshell reads and writes a copy (`Backend.forked_aliases`), the running table by a `ContextVar`. Xonsh's threads have an empty context: a builtin that one runs is given the table of the thread that looked it up, and `alias` or `unalias` as a stage or a job is a subshell.
- Inputs compiled by `compile_xoxo` are in `linecache` and the compiler's registry; history is the REPL's `FileHistory` (decision 5; atuin is the PO's choice, through Xonsh's events).
- Settings are `xoxo.config.config`, read once from the rc file before the first prompt.
- Completion caches: Xonsh's `CommandsCache`, the `Engine`'s `Analyzer`, `functools.cache` in providers, the REPL's `ScanCache`, jedi's one-entry answer cache and its parse cache in `$XDG_CACHE_HOME/xoxo/jedi` (shared by the REPL and `xoxo-lsp`; a truncated pickle left by a process that exited mid-write is cleared and the job retried, T21.0a).
- Which aliases run is a `ContextVar` in `runtime.aliases` set by `semantics._run_group` around a list or function alias's group.

**Errors**: one renderer for carets (above); a `CommandError` at top level is one line, in a block it adds the innermost xoxo frame; a traceback hides frames inside `xoxo/`; every error on the path of a keystroke (scanner, `status()`, highlighting, completion) is a value, never an exception. The bash-form hints (`compiler.bash_forms`) sit on error paths only.

## The Backend seam

`runtime.backend` is the only interface between xoxo and a process runtime. It is data only and path/fd based (Oils study): no Xonsh object reaches generated code or users. The protocol, in `runtime/backend.py`, says what a runtime must give: starting a pipeline of `Command`s (raising `RedirectError` when a target cannot be opened), a typed environment and the string a child sees, the directory stack and `chdir`, a pending `exit`, interactive set-up, command names for completion (thread-safe), job marks and counts, the job table as data (`jobs`, `resume`), `define_source` and `define_builtin` (for the builtins of `interpreter.builtins`), the alias view and its hooks, and `fire_event`.

`XonshBackend` is the implementation, with these rules:

- `__init__` loads Xonsh once (`XSH.load` with xoxo's alias table and an `Execer` that only Xonsh's own needs use, so Xonsh code is never parsed as xoxo), pins `XONSH_SUBPROC_CMD_RAISE_ERROR=False` and `XONSH_CAPTURE_ALWAYS=False` (they change what `hiddenobject` does) and `XONSH_INTERACTIVE=False` until `setup_interactive` (Xonsh prints a job dict for every background job otherwise). No `.xonshrc`, no xontribs. The 13 decorator aliases (`@thread`, `@json`, …) are removed. xoxo keeps `XSH.shell` as a stand-in (`runtime.xonsh_shell`) so Xonsh's coloured output works headless.
- `start` calls `xonsh.procs.specs.run_subproc(cmds, captured="hiddenobject", envs=…)` and nothing else of the pipeline API (E1, E2). A `Command` becomes `[*argv, *redirect_tuples]`; commands are joined by `"|"`, plus `"&"` for a background start; `envs` is parallel to `cmds` (the `"|"` and `"&"` entries get `None`); the redirect tuples are `("<", p)`, `(">", p)`, `(">>", p)`, `("2>", p)`, `("2>>", p)`, `("2>&1",)`, `("1>&2",)`. `XonshError` from opening a target becomes `RedirectError`. `exit` makes `run_subproc` raise `SystemExit` with `XSH.exit` set: `start` returns a finished proc and `take_exit` reports it. Xonsh cannot run a stdout redirect on a command before `|`, a stdin redirect after one, or one fd redirected twice: the parser refuses them first (decision 46).
- "Not found" is decided before `run_subproc`, with `xonsh.procs.executables.locate_executable` (the function Xonsh launches with, not the commands cache, so the two cannot disagree).
- Xonsh reaps the last process of a pipeline of two or more commands twice, so under load its status could read 0: `runtime.xonsh_jobtable.install_locked_waitpid` wraps `proc_untraced_waitpid` (T12.0a).
- The builtins are in two places (decision 115): those xoxo writes (`alias`, `unalias`, `command`, `help`, `jobs`, `fg`, `bg`, `set`, `shopt`, `source`, `source-xoxo`) are the package `interpreter.builtins`, which `interpreter.startup` alone imports; they reach the job table through `Backend.jobs` and `Backend.resume`, and `command -v` answers from `Backend.definitions`. Xonsh's that xoxo keeps or wraps (`cd`, `pushd`, `popd`, `dirs`, `disown`, `exit`, …) are in `runtime.xonsh_builtins`. Their pure rules are `runtime.jobs`, `runtime.command_builtin` and `runtime.ancestor_path`.
- `../../tests/backend/test_xonsh_compat.py` fails loudly when anything xoxo relies on in Xonsh changes: its version, the `run_subproc` signature, `CommandPipeline.end/proc/pipestatus/returncode`, `locate_executable`, `print_one_job`, `get_jobs`/`get_tasks`, `hup_all_jobs`, each redirect tuple form, `XSH.exit`, `DIRSTACK`, the private `_setup_controlling_terminal` and `ignore_sigtstp`, `commands_cache.all_commands`, and the uncaptured last command inheriting fd 1. The Xonsh pin (`xonsh==0.25.*`) moves only with a passing compat file.

A second backend (a pure-Python runtime on `os.posix_spawn`, with Oils' `core/process.py` as the reference) is a possibility, not a plan (PO, 2026-11-17): nothing is deferred to it. A feature Xonsh's runtime cannot carry is done on Xonsh or left out.

## Latency budgets

The budgets are rules; each has a test, which is where the numbers and the measurements live (`-m perf`, serial; thresholds at 3 times the budget in CI). A change that touches a budgeted path runs `-m perf` before its commit (`../../project/TASKS.md`, Conventions).

- **F1** `analyze` per keystroke: at most 1 ms p99 after a one-character edit, whatever the buffer size (resumed scan); cold on a 300-character statement; a full scan of 2 kB at most 3 ms p99. `../../tests/completion/test_analyze_perf.py`, `tests/syntax/test_scanner_perf.py`.
- **F2** in-process completion kinds (commands, paths up to 1k entries, env, Python static): p95 at most 30 ms warm. `../../tests/completion/test_perf.py`. The cost grows with the candidate count; a command name with an empty or one-letter prefix is the one that comes near (Risks, 6).
- **F3** external provider (carapace): p95 at most 100 ms warm; hard timeout 2 s with a marker. `../../tests/completion/test_perf.py`.
- **F4** jedi inference: p95 at most 150 ms warm per shape, the first Tab after the warm-up at most 300 ms, hard timeout `config.completion_timeout` with a marker. `../../tests/completion/test_jedi_perf.py`.
- **F5** start-up: nothing of completion imported before the first prompt; the first Tab at most 200 ms. `../../tests/completion/test_perf.py` and an import-time check.
- **F6** typing is never blocked: completion is off the UI thread and no key is lost while the warm-up runs. A REPL row with ptk pipe input and a slow fake provider.
- **F7** no wasted work: only the routed provider runs. `../../tests/completion/test_routes.py`.
- **F8** highlighting: a keystroke at the end of a 10 kB buffer at most 2 ms p99 (shared-cache scan plus the fragments of the visible lines); a 300-character statement from scratch at most 1 ms p99; a keystroke in one 10 kB statement at most 20 ms p99. The lexer reads only the statements around the visible window, so the cost is per statement, not per buffer. `../../tests/repl/test_lexer_perf.py`.
- **L1, L1b** semantic tokens in the server: a one-character edit at the end of a 10 kB document at most 20 ms p95 (L1); a new 10 kB document at most 40 ms p95 (L1b). `../../tests/lsp/test_lsp_perf.py`.
- **L1c** semantic tokens of a range in the server: lines 400–460 of a 50 kB document after a one-character edit at its end, at most 20 ms p95. `../../tests/lsp/test_lsp_perf.py`.
- **L2** completion in the server: in-process kinds with the cursor at the end of a 10 kB document, p95 at most 30 ms. `../../tests/lsp/test_lsp_perf.py`.
- **L3** hover in the server: in a 10 kB file, warm, p95 at most 150 ms. `../../tests/lsp/test_lsp_perf.py`.

The routing is by the shape of the text, never by time, so a set of candidates never depends on how fast a provider was.

## Tooling

- uv drives everything (Python, the venv, the tools); hatchling builds; the supported Pythons are decision 6, and mypy's `python_version` and ruff's `target-version` are the lowest, so a newer API is flagged unless guarded.
- Dependencies: `xonsh==0.25.*`, `prompt_toolkit`, `jedi`, `bracex`, `wcmatch`, `natsort`, `pygls`; dev groups in `../../pyproject.toml` (PEP 735). The commands, the checks before a commit and the CI steps are `TASKS.md` Conventions and `.github/workflows/test.yml`.
- The entry points are `xoxo` (`xoxo.__main__:run`, whose first line sets SIGINT's default action) and `xoxo-lsp`. Debug views: `xoxo --complete TEXT`, `xoxo --dump {tokens,ast,python}`.
- pre-commit runs ruff, ruff format and mypy through `uv run --frozen`, so the hook, CI and `uv run` agree.
- The documentation's generated files come from `language/differences_from_xonsh.toml` through `tools/gen_docs.py`; `tests/test_docs.py` fails when they differ from their source.

## Experiments

All run in a scratch directory (not kept) with `xonsh[ptk]==0.25.0` from PyPI on Python 3.14; decisions cite them by id. The local Xonsh checkout differs from PyPI 0.25.0 only in Windows-only code of `procs/specs.py`.

- **E1** `XSH.load(execer=Execer())` headless, then `run_subproc` with hand-built `cmds`: works (boot about 0.4 s). `captured="hiddenobject"` returns a `HiddenCommandPipeline`; `.pipestatus` gives every status; a word `">"` in argv stays an argument; `envs=[{…}]` sets per-command env; command not found prints Xonsh's message and `returncode == 1`. About 28 ms per `/bin/true`, not optimized.
- **E2** Redirect tuples with int fds break Xonsh's threadable predictor; with file paths everything works (`("2>>", tmp)` on every command collects stderr, `(">", tmp)` on the last captures stdout, `("<", tmp)` gives stdin, `("<", "/dev/fd/N")` streams). A callable is accepted as a stage; `"&"` starts a background job. Constraint: redirect targets are paths.
- **E4** The destination as an `os.dup2` swap of fd 1 around uncaptured pipelines, `print`, callable aliases and `os.system`: all output lands in the buffer. Constraint: flush `sys.stdout` before each pipeline start and at the swap boundaries.
- **E5** The P pipeline: rewrite U holes to names and `|>` to `| sentinel |`, `ast.parse`, transform, remap every node's `(lineno, col_offset)` (UTF-8 byte columns) through an offset map, register the source in `linecache`, `compile`, `exec`. A `NameError` shows the xoxo source line with the caret under the name; Python's own `SyntaxError` must be mapped the same way.
- **E6** Own `PromptSession(multiline=True)` with an Enter binding that asks a status function, and `complete_in_thread=True`: continuation works, the completer runs on a worker thread, Tab inserts a single candidate.
- **E7** Xonsh builtins through `run_subproc`: `cd` changes `os.getcwd()` and `$PWD`; `XSH.env` is not `os.environ` (children get its detyped values); `exit 3` sets `XSH.exit` and `run_subproc` raises `SystemExit(3)`; a snapshot and restore of cwd, env and `DIRSTACK` works.
- **E8** Real terminal (agent-tui) after `_setup_controlling_terminal()`, `ignore_sigtstp()` and `$XONSH_INTERACTIVE = True`: ^C kills the child and the REPL survives; ^Z stops, `jobs` lists, `fg` resumes; `less` works.
- **E9** Scanner speed in pure Python on 2 kB of mixed text: a char loop with a mode stack 0.16 ms median; regex per mode 0.39 ms. Both fit the budget at that level of detail; the real scanner is benchmarked (F1).
- **E10** Completion data from Xonsh: `commands_cache.all_commands` (5266 names, 17 ms cold, 1.9 ms warm); `carapace git export git ch` 40 ms, JSON with `values`, `messages`, `nospace`.

No key assumption failed. E3 was dropped.

## Risks

1. **fd-level destination and threads.** A user thread printing during `$(…)` writes into the capture. Acceptable for a single-threaded shell; documented.
2. **Xonsh internals.** `_setup_controlling_terminal` is private; `run_subproc`, the redirect tuple forms, `XSH.exit` and `DIRSTACK` are internal. Mitigation: the exact version range and `test_xonsh_compat.py`. Xonsh's own threads can race with its main thread (the double reaper, above).
3. **Per-command overhead.** About 28 ms per `/bin/true` on Xonsh (E1; the Oils study saw 17 to 36 ms). Loops over many commands in scripts feel slow. Accepted; the `Backend` seam is where a faster runtime goes.
4. **Error messages from Python's parser** mention rewritten text. Sentinel names are stripped, but some messages may still read oddly for xoxo-specific input.
5. **Redirections on xonsh.** `2>&1` and `1>&2` order differs from bash (decision 28); a few bash-valid forms are errors (decision 46). Both are rare spellings.
6. **Completion cost grows with the candidate count.** Streaming items to ptk is the remedy if the budget is exceeded.
7. **Xonsh state read from threads** (Processes and threads): the commands cache is serialized by xoxo, the detyped environment copy is read-only off the main thread.
8. **jedi.** Its latency varies by module (a first `pathlib` parse took 1.3 s) and it cannot be cancelled; the timeout marker and the warm-up bound what the user sees. Its safe mode still runs user code through live objects (the shadow's P2 rule, in `completion/shadow.py` and `providers/jedi.py`): no object of the session may reach it, and a change that hands jedi the namespace must pass the P2 trap tests first. It adds about 56 MB and shares the GIL and the collector with the prompt. jedi's import function is wrapped: an upgrade that renames it is caught by a compat row (`../../tests/completion/test_jedi_compat.py`), not by a user.
9. **Highlighting on every keystroke.** The first per-keystroke cost of the shell: F8 guards it; a scanner change that slows full scans shows there first. Its cost is per statement: one very long statement (a pasted literal) is scanned and read once per keystroke, about 15 ms at 10 kB.
10. **Rewritten indentation.** Python reads a one-line nested block as several lines indented with spaces the user never typed (`syntax/nesting.py`), so a block indented with tabs under a nested header is Python's `TabError`, and a future Python message that quotes the rewritten columns would read oddly. The collapse property (`../../tests/compiler/test_nested.py`) guards the equivalence with indented Python.
