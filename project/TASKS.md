# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's), `backlog/agent-proposed.md` and `backlog_xonsh` (changes to Xonsh). Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `../docs/language/reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State



## Conventions for implementers

- **Commands** (from the repo root; `uv run tools/test.py` takes the same arguments as `uv run pytest` and runs it in the sandbox: prefer it, AGENTS.md):
  - `uv sync`: create or refresh `.venv`
  - `uv run pytest -n auto`: tests in parallel with `pytest-xdist` (excludes `perf`; about 80 s instead of 137 s on 8 cores); `uv run pytest`: the same serially, for debugging a failure that may depend on the order or the load
  - `uv run pytest -m perf`: latency budgets, always serial (`-n` with `-m perf` is refused by `tests/conftest.py`: other workers' load would make the budgets noise)
  - seeds 1–6: `uv run pytest -n auto --hypothesis-seed=N tests/syntax tests/completion tests/compiler` (the seed reaches every worker)
  - `uv run ruff check --fix && uv run ruff format`: lint and format
  - `uv run mypy src`: type check (strict)
  - all four must pass before a commit. `-m perf` must pass before a commit that touches a budgeted path (scanner, completion, lexer, jedi provider) and in the last task of a milestone (M8 review: it is not run for every task).
- **Milestones.** A feature that takes several tasks is a milestone: a section `## M71: <title>` (what the tasks share: the goal, the design), then its tasks `### [ ] T71.1 <title>`, `T71.2`, etc. It only groups them. A task on its own is `## [ ] T70 <title>`. Milestones and lone tasks share one sequence of numbers, never reused.
- **One commit per task.** Message: `T<id>: <title>`, a blank line, optionally a short body, then `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`. Tick the task's checkbox in this file in the same commit.
- **When the plan is wrong.** If a task shows that the code, ARCHITECTURE.md, a decision or the task itself is wrong, ambiguous or incomplete, stop and report (what, where, options you see). Do not improvise a design. AGENTS.md says where each kind of fact lives.
- **Scope.** Do only what the task says. A construct the task does not cover is a diagnostic "not implemented yet", never a different reading (ARCHITECTURE.md, Principles, 5).
- **Clean code.** One concern per module, said in its docstring; respect the import rules in `tests/test_layers.py` (it states and enforces them). When a change does not fit the current structure, restructure instead of piling on. Type every public function.
- **Python versions.** 3.13 and 3.14 (decision 6). `-m perf` runs on 3.14 only. The last task of a milestone and its review also run the suite on 3.13, in the sandbox: `UV_PROJECT_ENVIRONMENT=.venv-py313 uv run --python 3.13 tools/test.py -n auto` (a venv under `/tmp` is hidden by the sandbox; a bare `pytest` fails at teardown when the PO's own xoxo session writes its history meanwhile).
- **Parallel tests.** Parametrize ids must not depend on the hash seed (no `repr` of a set: sort it), or xdist's workers collect different tests. A test that fails only under `-n` is fixed; if it cannot be, pin it with `@pytest.mark.xdist_group("name")` and write the reason next to it (the config would need `--dist loadgroup`).
- **Flaky tests.** A fix for a flaky row is checked by running that row (or its file) in a loop under load, for example `for i in $(seq 20); do uv run tools/test.py -n auto tests/…::row || break; done` with a full `tools/test.py -n auto` started beside it. Repeated full runs on a quiet machine are not an exit criterion: M19's sixteen found nothing, while M18's failure showed only under a load of 16–18 (PO, 2026-11-22). Otherwise one full run, plus the warnings summary check, is enough.
- **Tests first-class.** Table-driven, one row per behavior (`.xo` case files and tables: `tests/xocases.py`, `project/skills/xoxo-testing`). No test may touch the user's Xonsh or xoxo configuration: the autouse session fixture `isolated_home` sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a test starts, and a session check fails the run if the real home's xoxo directories changed.

## M73: Polish of jobs, pipelines and subshells; fixes for Xonsh

From the "Polish candidates" (T73.1–T73.9), then every "To do" of `backlog_xonsh/xonsh.md` (T73.10–T73.16), then two more small Xonsh bugs (T73.17, T73.18). Each task is one session. Do them in order: T73.1–T73.3 and T73.6 touch the same files (`runtime/xonsh_backend.py`, `runtime/xonsh_jobtable.py`).

**Prototypes.** `project/notes/2026-12/m73-prototypes/xoxo.patch` applies to `b8129bc` and holds T73.1–T73.7 mixed together, as tried by the planner. Take from it the hunks of your task, by hand. It is a proof, not finished code: docstrings are missing, `mypy` reports 3 errors and `ruff` 6, and private names may be better placed. With all of it the suite (3.14) had 10 failures: the 8 rows of `tests/e2e/test_trace.py` that T73.7 changes, `test_pty.py::test_the_default_rc_runs_cleanly` (a missing directory in the default `rc.xo`, not the prototype; fixed before T73.1) and `test_repl.py::test_lone_name_shows_its_value`, probably due to the copy's long path outside the sandbox (not checked: it must pass here). 3.13 and `-m perf` were not run on it. `xonsh.patch`, next to it, applies to Xonsh's `upstream/main` (`45021962`) and holds T73.11, T73.12 and T73.15 (not run on Xonsh's tests).

**Tests with time.** A row that waits uses the helpers of `project/skills/xoxo-testing`, with a bound well under the delay it proves absent, and is run in a loop under load ("Flaky tests" above).

**Tasks on Xonsh** (T73.10–T73.18):

- Read `../xonsh/AI_POLICY.md` first. `../xonsh` is what the PO's live shell runs from: do not switch its branch, edit its files, merge or commit in it.
- `git -C ../xonsh worktree add ../xonsh-<topic> -b <branch> upstream/main`: a new worktree and branch per task, both named in the task. A venv of its own there (`uv venv`, then `uv pip install -e '.[dev]'`, checking that it targets the worktree's `.venv`).
- Conventional commit messages, ruff and mypy as its pre-commit does, tests in the `test_<module>_llm.py` that mirrors the module.
- Run Xonsh's whole suite on the branch and compare the failures with `upstream/main`'s: 11 tests are known to fail there on this machine.
- Under xoxo: `PYTHONPATH=<worktree> uv run --no-sync python -m xoxo …` with a temporary HOME; print `xonsh.__file__` first to see that it is the worktree's. Never the PO's installed tool.
- No push, no pull request, no issue. xoxo's own workaround stays until a Xonsh release has the fix.
- The xoxo commit of the task: in `backlog_xonsh/xonsh.md`, the item moves from "To do" to "To submit", shortened to the bug, the branch, the worktree, what was measured or compared, what to remove from xoxo once released, and the next step (the PR); and the tick here.

### [x] T73.1 The shell closes its end of a pipe at once

- **Concern**: `runtime/xonsh_backend.py`. For `a | b` Xonsh keeps the shell's copy of the pipe's write end until it sees `a` ended, which it polls every 100 ms. So `sleep 0.005 | cat` takes 117 ms, and `sleep 1 | cat &` stays `Running` in `xoxo -c`, as nothing polls: `cat` never gets end of file.
- **Do**: wrap `SubprocSpec.run`, as `_install_kernel_shebang` wraps its function (`_install_closed_pipes` in the prototype): after a stage that is a real program (`not spec.is_proxy`) and not the last, `close_writer()` on each of `spec.pipe_channels`. The child has its copy. A thread stage writes to the descriptor itself: Xonsh closes that one at its end, unchanged.
- **Measured**: `sleep 0.005 | cat` 117 → 22 ms, `echo hi | cat | cat` 127 → 29 ms, `yes | head -1` unchanged.
- **Tests**: e2e, `sleep 0.2 | cat &`, `sleep 1`, `jobs` prints nothing in `xoxo -c`; the pipelines `a | f | b` with `f` a function alias, first, middle and last, keep their whole output; the seam in `tests/backend/test_xonsh_compat.py` (`SubprocSpec.run`, `pipe_channels`, `PipeChannel.close_writer` called twice). Also a regression row for a bug that T72.5 fixed (a script that ends while a thread job writes aborted with 134): `xoxo -c '( seq 300000 ) 2>/dev/null &'` read by a slow reader gives its 300000 lines and status 0.
- **Docs**: `docs/technical/performance.md`: re-run `uv run python tools/bench_vs_shells.py A5 A6 B2 B12`, update those rows, and rewrite the bullet about the 100 ms.
- **Done**: the rows pass, and the bench shows no 100 ms step.
- **Files**: `runtime/xonsh_backend.py`, tests, `performance.md`.

### [x] T73.2 ^Z stops a command after a `$(…)` of Xonsh

- **Concern**: `runtime/xonsh_jobtable.py`. Once a Xonsh `$(…)` has run (atuin's `on_precommand` handler, sourced by the rc file with `source-xonsh`), ^Z does nothing for the rest of the command, the PO's daily case. `PopenThread` disables the terminal's suspend key, `CommandPipeline` saves the terminal's state after that, and `_return_terminal` puts the disabled state back after `PopenThread` had restored the key.
- **Do**: `install_suspend_key()`, called by `setup_interactive` after `install_terminal_fd()`: wrap `CommandPipeline._return_terminal` so that, after the original, a pipeline whose `proc` is a `PopenThread` calls its `_restore_suspend_keybind()`. Idempotent, as its neighbours. The docstring names T73.11's branch, whose release removes it.
- **Tests**: a pty row whose rc sources a `.xsh` with an `on_precommand` handler that does `$FOO = $(echo hi)`: `sleep 9`, ^Z gives `Stopped`, and `jobs` lists it. It must fail without the fix. The seam in `test_xonsh_compat.py`.
- **Done**: the row passes; scenario 9 of `tests/e2e/README.md` done by hand with that rc (`xoxo-hands-on`).
- **Files**: `runtime/xonsh_jobtable.py`, `runtime/xonsh_backend.py`, tests.

### [x] T73.3 A pipeline ends when all its stages have

- **Concern**: `runtime/xonsh_jobtable.py` (`THREAD_PROCS`). Xonsh waits 3 s for the stages before the last, then abandons them: `spin | true` (`spin` a Python loop in a function alias) gives the prompt back with the thread still running, out of ^C's reach; ^C on `fg` of a job with a thread stage leaves it running too; ^Z on `sleep 30 | cat` takes 3 s.
- **Design**: as bash, a foreground pipeline ends when every stage has.
  - One class-level wrapper of `CommandPipeline._close_prev_procs` (in `install_thread_procs`) replaces the per-pipeline `watch`: a pipeline of threads only has no job, so the `add_job` hook never saw it. It acts on the main thread, while a foreground pipeline runs.
  - In it: when the last process is stopped, return at once (^Z: `fg` ends the pipeline). When it died of SIGINT, interrupt the stage threads. Then wait for the stages from the one before the last to the first, closing the reader of each one's pipe first (a program that still writes gets SIGPIPE, as in bash), and keep `follow`ing ^C while waiting. A stage that is stopped ends the wait. Then the original.
  - `since: int | None` becomes `reached: Callable[[int], bool] | None`, which says whether ^C reaches a thread by its order: `from_now()` for a foreground pipeline, `job(pipeline)` for `fg` (that job's stage threads only). A background thread's order is `-order`, unique, instead of 0.
- **Do**: the hunks of `xonsh_jobtable.py`, `xonsh_aliases.py`, `xonsh_backend._start` and `xonsh_builtins.resume_job`. Remove what the wrapper makes dead. `docs/technical/architecture.md`, where it describes this wait and ^C.
- **Tried**: `spin | true` (7 s loop) 3.3 → 7.3 s and ^C ends it; `sleep 5 | true` 5.3 s; `yes | head -1` 0.3 s; `sleep 20 | cat`: ^Z `Stopped` at once, `fg`, ^Z, `fg`, ^C → 130; `spin | sleep 50 &`, `fg`, ^C → prompt at once, thread ended.
- **Tests**: those five as rows, with short loops; `tests/runtime/test_subshell.py::test_a_threads_pipeline_leaves_the_main_threads_interrupt_alone` uses `reached` and `from_now()`. The ^C rows of `tests/e2e/test_pty.py` stay green in a loop under load.
- **Not covered** (one line in the backlog, "Known, not planned"): `sleep 20 | true` and ^Z gives the prompt after 3 s and leaves the stopped `sleep`; a pipeline run inside a stage's own thread keeps Xonsh's 3 s.
- **Docs**: `reference.md` (where a pipeline's ending or ^C on a job is described; "`fg` and `bg` do not act on it" stays true of a job that is one thread).
- **Files**: the four above, tests, docs.

### [x] T73.4 `exit` and `source…` as a stage or a job act in a subshell

- **Concern**: `runtime/semantics.py`. `source-xoxo FILE &` does nothing, silently (`source`, `source-xonsh`, `source-bash`, etc. too); `source f | cat` is Xonsh's "unthreadable" error; `exit 3 | cat` and `exit 3 &` end the shell.
- **Design**: such a builtin that is a stage of a pipeline of several, or a job, is `( CMD )` (decision 203 already says what a subshell stage does). So nothing leaks and `exit` ends only the stage. A name that the user has redefined is theirs, unchanged.
- **Do**: `_as_stage` of the prototype: in `_run` once aliases are expanded and there is more than one stage; in `start`, always, before `threaded` is computed. The names are a constant next to it: `exit` and its aliases (`quit`, `EOF`), and every `source` builtin. Remove from `start` the "nothing to wait for" branch for `exit &` if it is dead. `fg &` is not part of this.
- **Tests** (`.xo` cases): `echo a | exit 3 || echo after $?` → `after 3`; `exit 3 & echo after`; `!(exit 3).wait().returncode` is 3; `source-xoxo f &` runs, is announced as a job, and its variables and aliases do not leak; `source f | cat` has its output; an alias whose text is `source f`, as a stage; a function alias named `source` is the user's.
- **Docs**: `reference.md` (Subshells, Background), one sentence; `builtin_unix_commands.md` (`exit`, `source`) if it says otherwise; `differences_from_xonsh.toml` if a row covers it.
- **Files**: `runtime/semantics.py`, cases, docs.

### [x] T73.5 `source FILE.sh` in a subshell stays in it

- **Concern**: `interpreter/builtins/source.py`. `( source ~/b.sh ); echo $BV`, where `b.sh` exports `BV=1`, prints 1; the reference (A subshell's variables) says nothing is left. `source_file` runs `source-bash` through `session.backend.start`, past the wrapper that keeps a subshell's writes. `source-bash b.sh` itself is right, and `.xsh` files too.
- **Do**: when `session.backend.alias(argv[0])` is a `FunctionAlias`, call it (`alias.call([*argv[1:], *paths], False)`), as the prototype does.
- **Tests** (cases): the example with `.sh`; an alias defined in the file, not left either; the same file sourced outside a subshell still sets both; a failing file keeps its status and error.
- **Done**: the cases pass. **Files**: `interpreter/builtins/source.py`, cases.

### [x] T73.6 A job has its own `$?` and directory stack

- **Concern**: `runtime/subshell.py` (`Fork`), `runtime/session.py`. With `( sleep 1; false ) &`, `true`, then `echo $?` after the job ends prints 1. `pushd /usr` typed while a job runs is lost when it ends: `Fork._run` puts the old stack back.
- **Design**: both become the job's (or stage's) own, a copy taken at its start, in a `ContextVar` as its working directory is; the shell's is never swapped for long.
  - `$?`: `OWN_RESULT`, a one-item list, set in `Fork._run`. `Session.last_result` reads and writes it when there is one, `$LAST_RETURN_CODE` in the job's layer then. The prototype keeps the shell's result on `Variables` so that `Fork` can reach it: find a better way (`Fork` given it by its caller, for example).
  - directory stack: `OWN_DIRSTACK`. Xonsh's builtins use the module's global `xonsh.dirstack.DIRSTACK`, and rebind it: `own_dirstack()`, under a lock, puts the job's list there while `cd`, `pushd`, `popd` or `dirs` runs, and takes it back. `Backend.dirstack` gives the caller's. The lock is held by the shell's calls too. Import the module, not the name, everywhere.
- **Tests**: pty or `-c` rows for the two examples; `(exit 4) || ( echo $? ) | cat` → 4; `( exit 3 ) | true; echo $?` → 0; `( pushd /; pushd /usr; dirs ) | cat` then `dirs`, unchanged outside; `$AUTO_PUSHD` with `( cd /usr; dirs ) | cat`; a subshell run in the main thread restores the stack as today.
- **Docs**: `architecture.md`, where what a thread owns is listed; `reference.md`, Background, only if it says otherwise.
- **Files**: `runtime/subshell.py`, `session.py`, `variables.py`, `xonsh_backend.py`, `xonsh_builtins.py`, tests.

### [ ] T73.7 The trace of `set -x` goes to standard error

- **Concern**: `interpreter/line_trace.py`, `XonshBackend.trace`. After `set -x`, `y = $(…)` holds the trace of its lines. bash writes it to standard error.
- **Do**: `line_trace.py` prints to `sys.stderr`, looked up at each line, flushed. For files, which Xonsh traces: in `XonshBackend.trace`, `TracerType.trace.__kwdefaults__["print_color"]` becomes a function that calls `print_color(line, file=sys.stderr)` (`type(tracer)` is a `LazyObject`: use `TracerType`).
- **Tests**: the 8 rows of `tests/e2e/test_trace.py` expect standard error; new rows, for `-c` and for a file, with a `$(…)` of several lines whose value has no trace; the seam in `test_xonsh_compat.py`.
- **Docs**: `builtin_unix_commands.md`, `trace` ("on standard error") ; a row of `differences_from_xonsh.toml` (then `tools/gen_docs.py`): Xonsh's goes to standard output.
- **Files**: the two above, tests, docs.

### [ ] T73.8 An expression too long to compile: an error, not a traceback

- **Concern**: `compiler/__init__.py`, `_nesting_reported`. `print(1+1+…)` with 500 terms prints a `RecursionError` traceback of xoxo's own code.
- **Do**: when `_deepest_opener` finds nothing, raise an `XoxoSyntaxError` "expression too long to compile", hint "split it into several statements", at the first token of the logical line that has the most tokens (from `scan`, which does not recurse). For `compile_xoxo`, `compile_alias` and `analyse` alike.
- **Set aside**: raising Python's recursion limit during the compilation. It works (20000 terms on 3.14, as CPython), but `analyse` would then give a tree that its readers (highlighting, completion) recurse over, and a runaway recursion of another thread would go further meanwhile.
- **Tests**: `tests/compiler/test_nesting_limit.py`: `test_a_deep_expression_does_not_blame_its_brackets` expects the new error, for the three kinds, and that the span is on the long line of a text of three lines.
- **Done**: `xoxo -c` of such a text prints one error of a few lines, status 1. **Files**: `compiler/__init__.py`, the test.

### [ ] T73.9 `export` after `&&` and `||`

- **Concern**: `syntax/parser.py`, `compiler/lower_u.py`, `compiler/exports.py`. `[[ -n $x ]] || export X=1`, as bash scripts write it, runs a command `export`, which is not found.
- **Design**: as an operand after `&&` or `||`, `export` followed by `NAME` and `NAME=word` items assigns and exports as the statement does, and is a success, like `NAME=word` alone (T66).
  - Only the bash form. `f && export X = v` is an error whose hint is `export X=v`. No `local -x`. No redirection, `|`, `&` or `!` with it: "not implemented yet". An `export` that starts the statement still takes nothing after it, and `$ export` stays the command.
  - Parser: no new token is needed, the scanner already gives `export`, `X=1`, `Y` as words. Where `_assigns` is chosen, when the first word is a plain unquoted `export` and the token before the command is a list operator: an `Exports` node, each item split at the first `=` of the word's leading text. A word that is neither form is an error at that word.
  - Lowering: `O.assigned(…)` with one value per item, as `_assigned`. The statement's rules (`_Exports.visit_Expr`, `_export`, `in_environment`) decide what each item is: a marked call that `compiler/exports.py` rewrites, where an item is `(X := v)` then `O.export('X', lambda: X)` for a local, `O.export_name('X')` for a global named without a value, and a write of the environment (`$X = v`) otherwise. An expression cannot hold an assignment to `O.env[…]`: use its `__setitem__`.
  - `compiler/prewrite.py` and `syntax/sexpr.py` handle `Assigns`: look at each such place for `Exports` as an operand.
- **Tests**: token and parse rows as for `Assigns`; lowering rows; cases: at the top level, in a function (a new local, `X` of a function around), in a subshell (nothing left outside), several items, `A && export X=1 && echo $X`, a skipped operand that assigns nothing, `$?` after it, and each error. `tests/runtime/test_notfound.py` and `tests/syntax/test_statement_start.py:760`, if they change.
- **Docs**: `reference.md`, `export` and `local -x`: the bullet "Each is a whole statement". The hint of `runtime/notfound.py`, still right for `$ export` and `|`.
- **When it does not fit**: if the export of a local cannot be an expression in one of these places, stop and report. Do not add a second way to lower lists.
- **Files**: the four above, `runtime/ops.py` if an operation is missing, tests, docs.

### [ ] T73.10 Xonsh: `test_tracer.py` leaves the environment alone

- **Branch** `test/tracer-env-leak`, worktree `../xonsh-tracer-env-leak`. **Item**: "test: `test_tracer.py` leaks…".
- **Do**: in `test_trace_in_script`, `env = os.environ.copy()`, as the next test does; the same in any other place of the file that writes to `os.environ` itself.
- **Done**: after the file's tests, `XONSH_SHOW_TRACEBACK` is not in `os.environ` (checked by hand); the file passes.

### [ ] T73.11 Xonsh: the suspend key works again after `$(…)`

- **Branch** `fix/suspend-key-after-capture`, worktree `../xonsh-suspend-key`. **Item**: "bug: ^Z does nothing after a `$(…)`".
- **Do**: in `CommandPipeline.__init__` (`procs/pipelines.py`), call `_save_term_state()` before `spec.run(…)`, for the first stage that is a real program, not after (`xonsh.patch`).
- **Tests**: `tests/procs/test_pipelines_llm.py`: in a pty, `x = $(echo hi)` then the terminal's `VSUSP` is what it was. It fails on `upstream/main`.
- **Done**: by hand in plain Xonsh (`--no-rc`, pty): `x = $(echo hi)`, `sleep 30`, ^Z → stopped. To remove from xoxo once released: `install_suspend_key` (T73.2).

### [ ] T73.12 Xonsh: a pipeline does not wait 100 ms

- **Branch** `perf/close-pipe-at-start`, worktree `../xonsh-close-pipe`. **Item**: "perf: Pipelines wait up to 100 ms".
- **Do**: in `SubprocSpec.run` (`procs/specs.py`), after `_run_binary`, close the write end of the stage's pipe channels when it is not the last (`xonsh.patch`). `PrevProcCloser` stays, for the other stages.
- **Tests**: `tests/procs/test_specs_llm.py` (new if absent): after the start of `a | b`, the shell's write end is closed; an alias in a thread as first, middle and last stage keeps its whole output; a bound on the time of `sleep 0.005 | cat`, wide enough for a slow CI, or none if it cannot be both.
- **Done**: the times before and after in plain Xonsh, in the backlog item. To remove from xoxo once released: `_install_closed_pipes` (T73.1).

### [ ] T73.13 Xonsh: `$PATH = "$PATH:/x"` keeps the path

- **Branch** `fix/path-self-reference`, worktree `../xonsh-path-self-reference`. **Item**: "bug: `$PATH = "$PATH:…"` recurses forever".
- **Do**: the item's fix, in `Env._set_item` (`environ.py`), after `_without_self_reference` of xoxo's `runtime/xonsh_env.py`: when the variable holds an `EnvPath`, an entry of the new value that is only `$NAME` or `${NAME}` is replaced by the entries held, as stored. A string is split at `os.pathsep`. Other references stay.
- **Tests**: `tests/test_environ_llm.py`, parametrized: string and list forms, both spellings, the reference first, last and alone, `"$PATH/x"` and `$OTHER` unchanged, stored entries (`~/bin`) not expanded, in a `swap`.
- **Done**: in plain Xonsh `$PATH = "$PATH:/x"` then `echo hi` works; the xoxo removal note is the item's.

### [ ] T73.14 Xonsh: the variable-pattern lookup does not scan the environment

- **Branch** `perf/env-var-patterns`, worktree `../xonsh-env-var-patterns`. **Item**: "perf: `Env`'s variable-pattern lookup…".
- **Do**: the item's option (a): `Env` knows the names of its pattern variables, kept up to date wherever `_vars` (`register`, `deregister`) and `_d` change, and `_find_var_pattern` and `_find_var_pattern_name` look only at those. `_d` changes in several places, the thread-local layer included (`swap`, `set_local_overrides`): put the bookkeeping in `InternalEnvironDict`, not at the callers. A name may stay in the set after its value is no longer a pattern: the lookup checks the value. The order of the answers does not change (user values first, then the defaults not overridden; insertion order).
- **Tests**: `tests/test_environ_llm.py`: a pattern set by the user, one registered and deregistered, one disabled with `None`, one replaced by a plain value, one set in a `swap` (gone after, unseen by another thread). Existing pattern tests stay as they are.
- **Done**: times before and after of `Env()` with 100 variables, one write, one `detype()` (planner, plain Xonsh, before: 10 ms, 190 µs, 6 ms).

### [ ] T73.15 Xonsh: `Env.detype()` does not share a thread's own values

- **Branch** `fix/detype-per-thread`, worktree `../xonsh-detype-per-thread`. **Item**: "bug: `Env._detyped` ignores per-thread values". Reproduced on `upstream/main`, both leaks: during `env.swap(A="swapped")` in one thread, `detype()["A"]` in another is `swapped`; a thread given swapped values by `set_swapped_values` gets the global one.
- **Do**: the cache holds only what all threads share: `detype()` reads and fills it only when the calling thread has no overlay and no local values (`xonsh.patch`).
- **Set aside**: the item's cache per layer. It is faster for a thread with local values, but it needs both of the item's traps handled; once T73.14 is in, a full `detype()` costs about 1 ms (to measure). Note it in the item for the PO.
- **Tests**: `tests/test_environ_llm.py`: the two leaks, with threads synchronised by events, and a swap that ends; the cache is still used without local values (same object twice).
- **Done**: the time of `$A=1 true` in a loop before and after. The branch `fix/swap-process-wide-effects` (PR 6706) changes code nearby in `environ.py`: check with `git merge-tree` that they merge, and say so in the item.

### [ ] T73.16 Xonsh: `disown` takes `%N`, `%+`, `%-`, `%%`

- **Branch** `feat/job-specs`, worktree `../xonsh-job-specs`. **Item**: "feat: disown args".
- **Do**: in `procs/jobs.py`. The item says "as bg/fg", but `resume_job` takes only `N`, `+` and `-`: one function reads a job argument for the three commands: `N`, `%N`; `+`, `%+`, `%%` the last job used; `-`, `%-` the one before; else an error. `disown_fn` takes strings, the completer stays. All arguments of `disown` are read before any job is removed, as `+` and `-` change with each removal. The error messages of `fg` and `bg` do not change.
- **Tests**: `tests/procs/test_jobs_llm.py`, parametrized over the forms and the three commands; an unknown job; `-` with one job; `disown %1 %+` naming the same job twice.
- **Docs**: `docs/aliases.rst` (`disown`, `fg`, `bg`) and the docstrings.
- **Done**: also in the item: xoxo's `docs/builtin_unix_commands.md` (`disown`) changes once released.

### [ ] T73.17 Xonsh: an alias's `env` reaches the threads it starts

- **Branch** `fix/overlay-in-threads`, worktree `../xonsh-overlay-in-threads`. **Item**: "bug: Overlay values not copied to new threads" (section "Runtime, xoxo not affected"; the planner reproduced it on `upstream/main`).
- **Do**: the item's fix: `get_swapped_values` gives the overlay stack too (a copy of the stack, the same dicts), and `set_swapped_values` installs it. Look at the callers in `procs/proxies.py` and `procs/posix.py`, and at any test that reads the returned dict; keep a plain dict accepted by `set_swapped_values`.
- **Tests**: the item's example in `tests/procs/test_proxies_llm.py`; the nested thread's own overlay does not reach back.
- **Done**: `inner: 1` in plain Xonsh; the suite of xoxo with the worktree's Xonsh has no new failure (it wraps `Env` in `runtime/xonsh_env.py`).

### [ ] T73.18 Xonsh: `source-sh` imports aliases

- **Branch** `fix/source-sh-aliases`, worktree `../xonsh-source-sh-aliases`. **Item**: "bug: `source-sh` loses aliases".
- **Do**: in `parse_aliases` (`foreign_shells.py`): dash's `alias` prints `zz='ls'`, without the `alias ` that bash prints, and such lines are dropped. Accept both when `shell` is of the `sh` family. dash writes a quote inside a value as `'"'"'`, not bash's `'\''`: read it right, or show that `shlex` already does.
- **Tests**: `tests/test_foreign_shells_llm.py`: both formats, a value with a quote, with `=` and with several words.
- **Done**: with a file `alias zz='ls'`, `source-sh FILE` then `zz` runs in plain Xonsh.

### [ ] T73.19 Closing checks

- **Do**: the suite on 3.13 and 3.14, `-m perf`, seeds 1–6 (conventions above); `uv run python tools/gen_docs.py` leaves no change; `git -C ../xonsh status` and its branch are as before the milestone. Delete `project/notes/2026-12/m73-prototypes/`. Rewrite `project/STATUS.md`.
- **Done**: all green, or each failure explained in STATUS.md.

<!--
## Wish list

To design and do only if it betters the project, ux+code. wishes can be split into multiple tasks.
-->
