# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `../../ws-xoxo/backlog/nahoj.md` (the PO's), `../../ws-xoxo/backlog/agent-proposed.md` and `../../ws-xoxo/xonsh_backlog/` (changes to Xonsh). Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `../docs/language/reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

T50–T55 closed (`git show e088d1f:project/TASKS.md`: their texts and the review's fixes R1–R4).

## Conventions for implementers

- **Commands** (from the repo root; `uv run tools/test.py` takes the same arguments as `uv run pytest` and runs it in the sandbox: prefer it, AGENTS.md):
  - `uv sync`: create or refresh `.venv`
  - `uv run pytest -n auto`: tests in parallel with `pytest-xdist` (excludes `perf`; about 80 s instead of 137 s on 8 cores); `uv run pytest`: the same serially, for debugging a failure that may depend on the order or the load
  - `uv run pytest -m perf`: latency budgets, always serial (`-n` with `-m perf` is refused by `tests/conftest.py`: other workers' load would make the budgets noise)
  - seeds 1–6: `uv run pytest -n auto --hypothesis-seed=N tests/syntax tests/completion tests/compiler` (the seed reaches every worker)
  - `uv run ruff check --fix && uv run ruff format`: lint and format
  - `uv run mypy src`: type check (strict)
  - all four must pass before a commit. `-m perf` must pass before a commit that touches a budgeted path (scanner, completion, lexer, jedi provider) and in the last task of a milestone (M8 review: it is not run for every task).
- **One commit per task.** Message: `T<id>: <title>`, a blank line, optionally a short body, then `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`. Tick the task's checkbox in this file in the same commit.
- **When the plan is wrong.** If a task shows that the code, ARCHITECTURE.md, a decision or the task itself is wrong, ambiguous or incomplete, stop and report (what, where, options you see). Do not improvise a design. AGENTS.md says where each kind of fact lives.
- **Scope.** Do only what the task says. A construct the task does not cover is a diagnostic "not implemented yet", never a different reading (ARCHITECTURE.md, Principles, 5).
- **Clean code.** One concern per module, said in its docstring; respect the import rules in `tests/test_layers.py` (it states and enforces them). When a change does not fit the current structure, restructure instead of piling on. Type every public function.
- **Python versions.** 3.13 and 3.14 (decision 6). `-m perf` runs on 3.14 only. The last task of a milestone and its review also run the suite on 3.13, in the sandbox: `UV_PROJECT_ENVIRONMENT=.venv-py313 uv run --python 3.13 tools/test.py -n auto` (a venv under `/tmp` is hidden by the sandbox; a bare `pytest` fails at teardown when the PO's own xoxo session writes its history meanwhile).
- **Parallel tests.** Parametrize ids must not depend on the hash seed (no `repr` of a set: sort it), or xdist's workers collect different tests. A test that fails only under `-n` is fixed; if it cannot be, pin it with `@pytest.mark.xdist_group("name")` and write the reason next to it (the config would need `--dist loadgroup`).
- **Flaky tests.** A fix for a flaky row is checked by running that row (or its file) in a loop under load, for example `for i in $(seq 20); do uv run tools/test.py -n auto tests/…::row || break; done` with a full `tools/test.py -n auto` started beside it. Repeated full runs on a quiet machine are not an exit criterion: M19's sixteen found nothing, while M18's failure showed only under a load of 16–18 (PO, 2026-11-22). Otherwise one full run, plus the warnings summary check, is enough.
- **Tests first-class.** Table-driven, one row per behavior (`.xo` case files and tables: `tests/xocases.py`, `project/skills/xoxo-testing`). No test may touch the user's Xonsh or xoxo configuration: the autouse session fixture `isolated_home` sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a test starts, and a session check fails the run if the real home's xoxo directories changed.

## Variables, exports and subshells (T50–T63)

Builds the PO's design, [notes/2026-12-21](notes/2026-12-21_variables-exports-subshells-design.md) ("§N" below is a section of it). Read it before any of these tasks: a task says how and where, the design says what. Where a task departs from it, the task says "Departs".

**Order and prerequisites.** §8 lists defaults that the PO confirms or changes *before the tasks that depend on them* (the design's header). Those tasks say **Waits for §8.N**: do not start one until STATUS.md or this file records the answer.

- Wait for the PO: T56 → §8.2, §8.3; T57 → T56 (§8.1); T58 → T56; T59 → T58 (§8.4, §8.5); T60 → T57, T58 (§8.6, §8.7); T61 → T60 (§8.6); T62 → T56, T57, T59; T63 → all.
- §8.8 (`source` unchanged) is no work: a file run by `source` runs in the session's namespace, as today.

**Facts that hold for all of them** (checked on 2026-12-21, Python 3.13 and 3.14, `xonsh==0.25.0`):

- xoxo code has one namespace, `Session.namespace` (prompt, script, `source`, aliases). There is no `.xo` import, so §3's "another module's global" cannot occur yet: write no code for it. A Python library keeps its own globals (its `HOME = …` is private) because xoxo never compiles it.
- The design's examples are expressions: at a statement start, `HOME` and `$x` alone are commands. Rows use `@ print(HOME)`, `echo $x`.
- After `;` a statement keeps the mode of the one before it (`LANG = "C"; locale` is a Python error at the top level). Inside a group it does not (T53).
- Each task updates the paragraph of `docs/language/reference.md` that it changes; the other pages are T63's.

### [ ] T56 `$x` and `x` are looked up the same way

**Waits for §8.2** (builtins before the environment, skipped by `$x`) **and §8.3** (`$y` before `y = …` raises `UnboundLocalError`).

- **Concern**: §2. Today `x = 1; echo $x` is "`$x` is not set" and `print(HOME)` a `NameError`. The guard for exported locals is T58's.
- **Do**:
  - `compiler/variables.py` (the pass of T52). `lower_module` marks the nodes that stand for a `$NAME` (an attribute `xoxo_env` on the `Subscript`, and on the `("env", …)` tuple of a word); the pass changes those whose name is local or free, and leaves the rest as they are, so the golden cases do not change:
    - in P, `$x` is the name `x`, for a read and for `del`. Its assignment is T58's: until then `$x = v` with a local `x` keeps today's meaning;
    - in a word, `("env", "x")` becomes `("var", "x", x)`: the value, evaluated in place, so an unassigned local is Python's own error; `env_default` the same.
  - Runtime, for a name that is not local: `Session.variables` as a mapping: `STACK`, then the namespace, then `backend.env` (which gives Xonsh's defaults). `Ops.env`, `EnvView` (`@.env`) and `_ExpansionEnv.env_str` read through it. Builtins are never in it: an unset `$dir` is "not set".
  - A word takes `text_of` (T52). A value without a text is `ExpansionError`: `$x: a list has no text form here`, hint `@(x)`.
  - Bare names: `namespace["__builtins__"]` becomes a dict subclass, a copy of `vars(builtins)` without `_`, whose `__missing__` looks in the live `vars(builtins)`, then in the environment (what is *set*, not Xonsh's registered defaults), else raises `KeyError` (Python then raises its `NameError`). Functions keep it, so it works in lambdas, comprehensions and class bodies. A builtin *replaced* after start-up (`builtins.open = …`) is not seen by xoxo code; one *added* is. Say so in the class's docstring.
  - `runtime/notfound.py`, `completion` and `dir()` do not change: the environment is not in the namespace.
- **If the PO answers otherwise**: §8.2 (environment first), `__missing__` is not enough, since it is called only for what the dict lacks: each environment name that is also a builtin has to replace it in the dict, at start-up and at each write. §8.3, the `"var"` part takes a thunk and falls back to `Session.variables` on `UnboundLocalError`.
- **Tests**: `variables.xo`: `x = 1` then `echo $x`; `def f(n): $ echo $n`; a closure; `@ print(HOME)`, `@ print([HOME for _ in "a"])`, in a function, a lambda and a class body; `echo $dir` and `@ print($dir)` are errors; `@ print(nope)` a `NameError` with its caret; `x = [1]` then `echo $x` the error with its hint, `echo @(x)` works; `$PATH.append("/x")` still typed; `def f():` with `$ echo $y` before `y = 1` raises `UnboundLocalError`; `${x:-d}` with a local, a global, nothing.
- **Perf**: in `-m perf`, a loop that reads one global and one builtin, against the same loop under plain Python. Measured on 2026-12-21: 1.3× with the mapping alone (1.45× on 3.13). The budget is written in T58, with the guard.
- **Done**: the rows pass. One session.

### [ ] T57 Shell and process variables

**Waits for §8.1** (the two lists; only process variables are written back to `os.environ`).

- **Concern**: §5. `PATH = "/bin"` must change command lookup at once, and `LANG = "C"` the process.
- **Do**:
  - The lists in one module that both the compiler and the runtime may import (`syntax/shell_names.py`, as `keywords.py`): `SHELL = {PATH, PWD, OLDPWD, CDPATH, HOME}`, `PROCESS = {LANG, TZ}` and every `LC_…` name; `is_shell_name(name)`.
  - `compiler/variables.py`: such a name whose scope is `"global"`, or that is bound at the own level of a `"subshell"` body (T54) without `nonlocal`, is read, assigned, augmented and deleted as `__xoxo__.env['NAME']`; so a target inside a tuple works too. In a function where it is local it is a plain local.
  - Compile errors at the binding, "`PATH` cannot be bound by `for`", hint `PATH = …`: `for`, `import`, `def`, `class`, `with`, `except`, `:=`, `match`, when the name is not local to a function.
  - A `SyntaxWarning` (`warnings.warn_explicit`, as `lower._warn_again` does) for a local that a function *assigns* (not a parameter): "`LC_ALL` is a plain local here: commands do not see it", hint `local -x LC_ALL = …`. No warning when the function exports it (T58).
  - Runtime: these names never go to the namespace: `Variables` skips it for them. In the main shell (no layer holds the name) a write goes to the global layer, and for a process variable then, under one lock: `os.environ` is set or deleted, and `time.tzset()` for `TZ`, `locale.setlocale(LC_ALL, "")` for the others. `locale.Error` prints `xoxo: warning: LC_ALL: cannot change locale (xx)` and the value stays, as bash. Under a layer (an exported local, a subshell) only the layer changes. Xonsh's converter for `LC_*` calls `setlocale` itself: a value for a layer must not go through it.
- **Tests**: `variables.xo`: `PATH = "/nowhere"` then `ls` → 127, and `PATH = ["/bin", "/usr/bin"]` works; `PATH += ["/x"]`; `TZ = "Asia/Tokyo"` then `time.tzname`, `os.environ["TZ"]` and `date +%Z` agree; `LANG` in a function with `global LANG`; `HOME = "/x"` then `echo ~`; the error of each binding form; the warning, once, with its line; a parameter named `HOME` gives none. Restore the locale and `TZ` in the test process.
- **Done**: the rows pass. One session.

### [ ] T58 Exported locals and `$X = v` in a function

Waits through T56.

- **Concern**: §3 in a function, and level 2 of §2. The meaning, reached by `$X = v`; the keywords are T59.
- **Do**:
  - `compiler/variables.py`, in a function where `X` is local or free:
    - `$X = v` is `X = v` then `__xoxo__.export('X', lambda: X)`. `Ops.export` puts the lambda's closure cell in the innermost layer of this call. The layer holds the *cell*, so the function's later `X = w` reaches children, and a callee's `$X = w` reaches the function, with nothing to keep in step. An empty cell (`del X`) counts as absent.
    - a function that has such a statement runs its body in `with __xoxo__.exports():` (a new `Layer`, pushed and popped), after its docstring. The nested function of a `"block"` body (T54) uses the layer of the function around it.
    - in a generator or an `async` function, exporting a local is a compile error: "a generator cannot export a local: the value would leak at each `yield`", hint `@.env.swap(X=…)`.
  - `$X = v` where `X` is not local stays `__xoxo__.env['X'] = v`: `variables.write` assigns the caller's cell, else T52's rule applies.
  - `EnvView.swap` pushes a `Layer` for the block instead of writing and restoring.
  - The guard on bare reads: each `Load` of a name whose scope is `"global"` (builtins included, xoxo's own and dunder names not) is `(x if not __xoxo_n__ else __xoxo__.read('x'))`, in functions and in module code (a sourced file can run under a call). `__xoxo_n__` is a global of the namespace: how many layers with a cell are active in the process, changed under a lock by `pushed`. `Ops.read` looks in `STACK`, the namespace, the builtins, the environment, else raises Python's `NameError` with its `name`. Not a walrus in the expression: it is illegal in some comprehensions.
  - `--dump python` shows the tree before this pass, as it is what people read. Say so in `cli`'s help.
- **Tests**: `variables.xo`, §7's list: `f` calls `g`: `g` does not see `f`'s plain local, sees its exported one, and so does `g`'s child, until `f` returns, also by an exception; `$X =` in a callee changes the caller's local; a global that a callee reads is hidden by a caller's export; recursion; `$MODE = "fast"` in a function outlives it; `with @.env.swap(X=1): g()`; `NAME=v cmd` inside; the generator error; another thread sees nothing.
- **Perf**: a `-m perf` budget on T56's loop: at most 2.5× plain Python with no export active, 10× with one. Measured on 2026-12-21, guard and mapping together: 1.1–1.7× (1.2–2.2× on 3.13), then 2.5–5× with one active.
- **Done**: the rows and the budget pass. One session.

### [ ] T59 `export` and `local -x`

**Waits for §8.4** (`export NAME=word` accepted, `NAME=value` alone still an error) **and §8.5** (no `local` without `-x`).

- **Concern**: §3's statements. Today both are "command not found" with a hint.
- **Rule**: at a statement start, `export` or `local -x` followed by a blank and a name:
  - `export X = v`, `local -x X = v` (a blank before the `=`): Python after the `=`. `export X = v` is `$X = v`.
  - `export X=word`, `local -x X=word`: a U word, expanded without globbing as in `NAME=word cmd`; the value is a string.
  - `export X`, `local -x X`: no value. Several names or `X=word` may follow each other: `export A B=1`.
  - `export X` exports what `X` names: a local (as T58), a session global (flagged), at the top level also a name only in the environment (nothing to do); nothing of that name is `NameError`. `local -x X` declares it: a later `X = …` in the function is exported from then on. At the top level `local -x` is a compile error, hint `export`.
  - Errors with a hint: `local X = 1` ("an assignment already makes a local", `X = 1`), `export -n X` (`del $X`), other options and `export` alone ("not implemented yet").
  - `export = 1` and `export(x)` stay an assignment and a call: a soft keyword. `$ export` is the command.
- **Do**:
  - `syntax/starts.py`: the statement is P in its `X = v` form, else U. `tokens.py`: `Tok.EXPORT` (value `export` or `local`), one token for `local -x`. `keywords.py` and reference.md's **Keywords.** paragraph (a test compares them): list the two apart, as soft.
  - Nodes: with `= v`, a hole over `export X` in a Store position: an `EnvRef` with a field `how: Literal["env", "export", "local"]`, so the rest of the statement is Python's. Without, a hole `Exports(how, items)`, each item a name and a `Word | None`, lowered to statements.
  - `compiler/variables.py`: `local -x X` makes `X` a local of the function (T50's scopes must see it as a binding) and exports its cell at once, empty until assigned.
  - `highlight.py` and `lsp/tokens.py`: keyword, then variable. Completion: `export ⇥` offers session globals and environment names, `export X = ⇥` Python, `export X=⇥` a word; `export` and `local -x` at a statement start. Both shadows: `export X = v` is `X = v`, so jedi types it.
  - `runtime/notfound.py`: the hints of `export` and `local` say the new forms; `declare`, `typeset` and `unset` keep theirs.
- **Tests**: `test_statement_start.py`, `test_scanner_modes.py`, `test_highlight.py`, `test_contexts.py`, `test_shadow.py`: a row per form. `variables.xo`: §1's `export x` and `sorted_c`; each error; `export A=1 B=$(echo 2)`; `export PATH="$PATH:/x"` then `@ print($PATH[-1])` → `/x`; `f(x): export x`. Properties with seeds 1–6; `-m perf`.
- **Done**: the rows pass. One session.

### [ ] T60 Subshells on the calling thread: a layer instead of a snapshot

**Waits for §8.6** (standalone `( … )` and `$(…)` stay on the calling thread) **and §8.7** (`export X` in a subshell puts the value in the subshell and does not flag the outer global).

- **Concern**: §6. `subshell()` copies every variable and compares them all on the way out (most of the 8 ms that `$(…)` adds to `${ … }`).
- **Do**:
  - `runtime/subshell.py`: `with variables.pushed(variables.snapshot())`, to which the shell and process variables are added by value, instead of `env` and `_restore_env`. The cwd, the umask and `DIRSTACK` are restored as today, the cwd without a write to `$PWD` (the outer value was never touched).
  - **Departs** from §2's order: a subshell's own variables are read with the function exports (level 2), before the globals, for children too. With them at level 5, `x = 1; ( $x = 2; echo $x )` would print 1. So `$X = v` in a subshell always writes its layer, and T52's rule (assign the global, flag it) is the main shell's only.
  - `compiler/variables.py`, for the same reason: in a `"subshell"` body that has `$X = v` or `export X`, where `X` is not the body's own local, every read of `X` in the body and the functions defined in it is `__xoxo__.own('X', lambda: X)`: the layers, then the name. Else a closure would hide the subshell's value: `def f(): y = 1; ( $y = 2; echo $y )` must print 2.
  - `export X` in a body: `X` local to the body, its cell; else its current value, copied into the layer.
  - `exit`, `$?`, `$LAST_RETURN_CODE` and redirections do not change.
- **Docs**: architecture.md: "The subshell is fork-less" rewritten, and `XSH.env` in State owners.
- **Tests**: `groups.xo`: §1's last example (`locale` prints C, then nothing outlives it); the two cases above, with a child too; `export x; ( $x = 2 ); echo $x`; `( $NEW = "v" ); echo $NEW` an error; `( del $EDITOR; printenv EDITOR )` → status 1, set after; `( $PATH.append("/x") )` leaves `$PATH` alone; `( source-bash f.sh )` leaves no variable; `( LC_ALL = "C" )` does not change `locale.setlocale(LC_ALL)`; nested subshells; an exception inside. `tests/runtime/test_subshell.py` rewritten for layers. A `-m perf` row: `$(true)` costs at most 2 ms more than `${ true }`.
- **Done**: the rows pass; `_restore_env` is gone. One session.

### [ ] T61 Stages and `&` in their own shell

**Waits for §8.6** (only stages and `&` get a thread).

- **Concern**: §6. The cwd is the process's, so `(cd /usr; sleep 0.4; pwd) | { sleep 0.3; pwd; cat; }` prints `/usr` twice (decision 203). Variables too are shared by the stages.
- **Do**:
  - Where a stage or a function alias goes to Xonsh's thread (`_stage_function`, `XoxoAliases._Guarded`), take `contextvars.copy_context()` on the calling thread when the pipeline is built and run the body in it with `ctx.run`; inside, push `variables.snapshot()` as T60 does. A function alias as a stage or with `&` becomes a subshell too: its `cd` and its `$X = v` no longer reach the shell. `THREADED` and `RUNNING` are set inside `ctx.run`, as now.
  - First thing in the thread, on Linux: `os.unshare(os.CLONE_FS)`; the cwd and the umask are then the thread's, and nothing restores them. If it fails (`OSError`: a sandbox), treat it as another system.
  - Elsewhere: `cd`, `pushd` and `popd` in such a thread are an error, status 1: "cd: a pipeline stage cannot change directory on this system", hint `( cd DIR; … )` alone or `git -C DIR`. Move the backlog item "`cd` in a subshell thread outside Linux" (`../../ws-xoxo/backlog/agent-proposed.md`) to a comment there. `Backend.chdir` and `wrap_cd` ask one function, `own_cwd()`, which a test can patch.
  - `( L ) &`, `{ L } &` and `f &`: `parser._background` accepts one group; it runs as a stage does, `[N]` without a PID. Decision 8's reason was the shared cwd. `a && b &` and `!( ( L ) )` stay errors, with the hint `( a && b ) &`. `kill`, `fg` and ^Z on such a job: what `f &` does today; say it in reference.md.
  - `DIRSTACK` stays Xonsh's one list, saved and restored around a stage as today.
- **Docs**: reference.md, Subshells and Aliases; architecture.md, Processes and threads; decisions 8 and 203 rewritten.
- **Tests**: `groups.xo`: the example above prints the shell's directory, then `/usr`; two stages that `cd` at once; `( umask 077; … ) | cat` leaves the umask; a stage started in `sorted_c` sees `LC_ALL=C`; `$X = v` in a stage changes neither the caller's cell nor the other stage; a `ContextVar` set by the caller is read in the stage; `(sleep 0.1; echo a) &` then `echo b; sleep 0.5` prints `b`, `a`; `own_cwd` patched to False gives the error.
- **Done**: the rows pass, those with two threads 20 times under load. One session.

### [ ] T62 Tools: names that come from the environment, or from nowhere

Waits through T56, T57 and T59.

- **Concern**: §2 and §7, step 6: a forgotten name silently reads the environment. Tools mark it.
- **Do**:
  - `Scopes.unresolved()` (T50): the `Load` names whose scope is `"global"`, that no module-level code binds, and that are not builtins, shell or process names, nor what xoxo and Xonsh add (`aliases`, …: `lsp/sources.py` knows them). Empty when the file has `from … import *`, `source…`, `exec` or `globals()`: it may bind anything.
  - Server: such a name has the class `p.name.environment`: token type `property`, as `$NAME`. When it holds a lowercase letter, a warning diagnostic too: "`foo` is not defined here: it would be read from the environment". It comes with `analyse(warnings=True)`, never from a run.
  - REPL: a text being typed rarely parses, so `repl/lexer.py` marks names as `mark_unknown` marks commands: a `p.name` that is not in the namespace, the builtins or the names the buffer binds. "Binds" is read from the tokens and errs toward bound: a name before `=`, `:=` or `,`, or after `for`, `as`, `import`, `def`, `class`, `global`, or in the parameters of a `def` or `lambda`. Style in `config.style`: that of `$NAME`, when the variable is set; the plain name's plus an underline when it is not.
- **Tests**: `test_scopes.py`: a row per exclusion. `tests/lsp/`: the token type, the warning for `foo`, none for `FOO`. `tests/repl/test_lexer.py`: the two styles, no mark inside a `def` for its parameters. `-m perf` (F8, L1).
- **Done**: the rows pass. `rc.xo` and `tests/cases/*.xo` give no false warning, or the list of those left is in the report. One session.

### [ ] T63 Docs, the design's examples as tests, close

- **Do**:
  - `tests/cases/design_variables.xo`: every example of §1 as a script, and as typed at the prompt in `tests/e2e/test_repl.py`; each point of §7's "What tests must show" is a row somewhere: list in the report which row proves which.
  - `differences_from_bash_and_zsh.md`: `x=3`, `export X=1`, `local`, `declare`; new rows for a local read before its assignment, `x=1; (x=$x+1)`, an inherited name assigned in a subshell (`( EDITOR = "vim"; git commit )`: `$EDITOR = …` there), a plain local that commands do not see.
  - `differences_from_xonsh.toml`: Environment variables (`$x` reads Python names, bare names reach the environment, a global of an exported name is that variable, a value with no text is an error), then `tools/gen_docs.py`. `tour.md`: Variables, and "Groups and subshells". `config.md`: what `os.environ`, `subprocess` without `env=` and `expanduser` see (§4, last paragraph). `glossary.md`: Subshell, Exported local, Shell variable, Process variable. `rc.xo`: its examples in the new style where that is simpler.
  - reference.md: read the **Variables** section as a whole; Restrictions keeps `NAME=value`, with the hint `export NAME=value`.
  - architecture.md: threads, State owners and the rules of `XSH.env`, against the code as built.
- **Done**: the full suite on 3.14 and 3.13, `-m perf`, `tests/test_docs.py`; decisions 207 and 208 say what was built. One session.


## Wish list

To design and do only if it betters the project, ux+code. wishes can be split into multiple tasks.




