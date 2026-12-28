# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's), `backlog/agent-proposed.md` and `backlog_xonsh` (changes to Xonsh). Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `../docs/language/reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

M73, T74, T75, M76, M77 and T78 to T83 are done and reviewed; their tasks: `git show 9693d33:project/TASKS.md` (M73), `git show 1a4bca9:project/TASKS.md` (T74, T75), `git show 5308616:project/TASKS.md` (T76.1 to T76.3), `git show d69bbb3:project/TASKS.md` (M76's design, T76.4, T76.5), `git show 8b416c8:project/TASKS.md` (M77), `git show 1ceec69:project/TASKS.md` (T78 to T83).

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
- **No compatibility with earlier versions of xoxo** (PO, 2026-12-28), as a general rule: xoxo is past its MVP but experimental (0.x.y). What changes or goes leaves nothing behind: no alias, fallback, deprecation, hint about the old form, test that it is gone, or "no longer" in the docs.
- **Clean code.** One concern per module, said in its docstring; respect the import rules in `tests/test_layers.py` (it states and enforces them). When a change does not fit the current structure, restructure instead of piling on. Type every public function.
- **Python versions.** 3.13 and 3.14 (decision 6). `-m perf` runs on 3.14 only. The last task of a milestone and its review also run the suite on 3.13, in the sandbox: `UV_PROJECT_ENVIRONMENT=.venv-py313 uv run --python 3.13 tools/test.py -n auto` (a venv under `/tmp` is hidden by the sandbox; a bare `pytest` fails at teardown when the PO's own xoxo session writes its history meanwhile).
- **Parallel tests.** Parametrize ids must not depend on the hash seed (no `repr` of a set: sort it), or xdist's workers collect different tests. A test that fails only under `-n` is fixed; if it cannot be, pin it with `@pytest.mark.xdist_group("name")` and write the reason next to it (the config would need `--dist loadgroup`).
- **Flaky tests.** A fix for a flaky row is checked by running that row (or its file) in a loop under load, for example `for i in $(seq 20); do uv run tools/test.py -n auto tests/…::row || break; done` with a full `tools/test.py -n auto` started beside it. Repeated full runs on a quiet machine are not an exit criterion: M19's sixteen found nothing, while M18's failure showed only under a load of 16–18 (PO, 2026-11-22). Otherwise one full run, plus the warnings summary check, is enough.
- **Tests first-class.** Table-driven, one row per behavior (`.xo` case files and tables: `tests/xocases.py`, `project/skills/xoxo-testing`). No test may touch the user's Xonsh or xoxo configuration: the autouse session fixture `isolated_home` sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a test starts, and a session check fails the run if the real home's xoxo directories changed.

## Next unit: T84 to T87

Jobs that are threads (T84, then T85), then names that read their old value (T86, then T87). Four loose tasks, each one session; the two pairs are independent. Each was tried in a prototype on 2026-12-28, whose results the examples show; not tried: T85, and in T84 `bg`'s message, the forgotten notice and the drain thread. Decisions 8, 215 and 216 have the options. The questions at the end of T84 and T86 block nothing.

## [x] T84 `fg` and `bg` on a job that is a thread

- **Concern**: `( … ) &` and `f &` have a number, but `fg` and `bg` refuse them. `fg` is how one waits for a job, interrupts it, or answers the password that one of its commands asks for.
- **What the user gets**:

  ```
  $$ ( sleep 3; echo fin ) &
  [1]
  $$ fg
  ( … )
  ^Z
  [1]+ ( … ) &
  $$ fg
  ( … )
  fin
  ```

  - `fg` prints the command, waits for the job and gives its status. The job becomes the current one. Its commands can read the terminal meanwhile (`/dev/tty`: `sudo`, `ssh`); its stdin stays what it was.
  - ^C interrupts it as a foreground stage: `SIGINT` for its commands, `KeyboardInterrupt` in its Python code; status 130. Python code that does not hear it (a `time.sleep(100)`, a blocking read) keeps `fg` waiting: a second ^C gives the prompt back, and the job goes on in the background.
  - ^Z gives the prompt back and the job goes on in the background, as `^Z` then `bg` would do: a thread cannot be stopped. Status 148, and the line of `bg`.
  - `bg` on a job that runs already, a thread or not: `bg: job 1 already in background` on stderr, status 0 (bash).
  - A job that ended under `fg` is not reported again before the next prompt (`[1]+  Done …`), a process either (bash). Today it is.
- **Do**:
  - `runtime/xonsh_jobtable.py`, `wait_for_threads(pipeline) -> int | None`: joins the `ProcProxyThread`s of `pipeline.procs` by turns of `_TURN`, on the main thread. None when all have ended; 130 or 148 when the user left.
    - First `KeyboardInterrupt`: `THREAD_PROCS.interrupt_threads(THREAD_PROCS.job(pipeline))`, then it goes on waiting. Not `interrupt`: the terminal has sent `SIGINT` to the commands, which are in xoxo's process group. The second one returns 130.
    - Only when `$XONSH_INTERACTIVE`: a `SIGTSTP` handler that raises a private exception (148), and `VSUSP` set to `^Z` on descriptor 0, since a `PopenThread` of xonsh's may have disabled it. Both are put back in a `finally`; no terminal (`termios.error`) is no error.
    - After ^C or ^Z it ends the line of the terminal's `^C` or `^Z` with a newline on stderr.
  - Same module, a wrapper of xonsh's `proc_untraced_waitpid`, installed once like the others there: the terminal's ^Z also stops the job's commands, and the thread that waits for one would take it as ended with status 148 and run the next. In the thread of a `&` job (`THREADED` set and `THREAD_PROCS.order() < 0`), a process stopped by `SIGTSTP` is sent `SIGCONT`, `proc.suspended` and `task["status"]` are put back, and the wait goes on (without `hang`: "no change" is returned). Everywhere else nothing changes.
  - `runtime/xonsh_builtins.py`, `resume_job`: a job with no `pids` never reaches xonsh's `resume_job`. In the foreground: it goes first in xonsh's task queue (the current job), `wait_for_threads`, then the drain thread of its output is joined, if it has one (`XonshProc._drain`: keep it on the pipeline too), and the status is the last of `pipestatus`.
  - `runtime/jobs.py`, `BackgroundJobs.forget(number)`: drops the announced job; if it has ended, `proc.wait()` first, as `reap` does.
  - `interpreter/builtins/jobs.py`: `_target` no longer refuses threads. `fg_builtin(backend, background, args)`: after the resume, if the number is no more in `backend.jobs()`, `background.forget(number)`; else, for a thread, it prints `[N]+ command &`. `bg_builtin`: the message above when the row's state is `Running`, with no resume. `define_backend_builtins` takes the session's `BackgroundJobs` (`tests/conftest.py` calls it too).
  - `JobRow.thread` stays; its docstring, that of `add_thread_job` and of `Backend.resume` say what is now true.
- **Tests**:
  - `tests/interpreter/test_jobs_builtins.py` (`FakeBackend`): `fg` on a thread row that ends, and on one still listed after 148; `bg` on a running row (its current row with a `Stopped` job stays); the job forgotten.
  - `tests/cases/groups.xo`, "it has no process: `fg` and `bg` do not act on it": becomes `( sleep 1; echo in ) &`, `jobs`, `bg %1`, `fg`, whose output comes before what follows; one with a status (`( exit 4 ) &` that sleeps first, `fg || echo $?`); one with `f | g &`, both function aliases that print.
  - `tests/e2e/test_pty.py`, beside `test_ctrl_c_on_fg_of_a_job_ends_its_thread_stage`, with its helpers. For each, wait for a marker process (`_until_running`), not for a delay, before the key:
    - ^Z in the second command of `( sleep A; sleep B; echo fin @($?.returncode) ) &`, then `jobs` says `Running`, then `fg` prints `fin 0`: this fails without the wrapper;
    - ^C: the marker is gone, status 130, no `Interrupt` line after;
    - `( __import__("time").sleep(30); echo fin ) &`: two ^C give the prompt and `jobs` still lists it;
    - a job that runs `sh -c 'read x < /dev/tty; echo got $x'` gets the line typed under `fg`.
  - `tests/backend/test_xonsh_compat.py`: the parameters of `proc_untraced_waitpid` and the keys of what it returns.
- **Docs**: `docs/language/reference.md`, Background, the last three items of the list: what `fg`, ^C and ^Z do; `kill` still has nothing to signal; a ^C under `fg`, as one during Python code at the prompt, also reaches the commands of the other jobs that are threads. "A job is not interrupted, unless `fg` …" in Subshells is now true of all. `docs/builtin_unix_commands.md`, `bg` and `fg`. `docs/technical/architecture.md`, Signals: `SIGTSTP` is xoxo's during that wait. `differences_from_xonsh.toml`, "builtins `jobs`, `fg`, `bg`", then `tools/gen_docs.py`.
- **Done**: the example above at a real prompt (xoxo-hands-on); the rows pass, the pty ones 20 times in a loop under load (Conventions, Flaky tests).
- **Files**: `runtime/{xonsh_jobtable,xonsh_builtins,xonsh_backend,jobs,backend}.py`, `interpreter/builtins/{__init__,jobs}.py`, tests, docs.
- **Question for the PO**: ^Z under `fg` of such a job. Built: the prompt comes back and the job goes on. Options: ^Z does nothing (only ^C leaves `fg`); its commands stay stopped until `fg` or `bg`, while its Python code runs on until it next waits for one (closest to bash, but `jobs` could not say truly whether the job is stopped).

## [x] T85 `disown`, xoxo's own

After T84.

- **Concern**: Xonsh's `disown` accepts a job that is a thread, but prints `Removed job 1 (running)` with no newline, and the shell still says `[1]+  Done …` later. Leaving xoxo then waits for the job, with no word about it.
- **What the user gets**, for every job:
  - `disown [JOB…]`, each job named as for `fg`; none is the current job. It prints nothing (bash). `jobs` no longer lists the job, its end is not reported, and a hang-up of the shell does not signal it.
  - A bad name: `disown: %9: no such job` or `disown: no current job`, status 1; the other jobs are still disowned. All names are read before the first job goes, as `+` and `-` change with each; a job named twice goes once.
  - Any option: `disown: -h: invalid option`, status 2.
  - A stopped job: `disown: warning: job 1 is stopped; kill -CONT -PGID continues it` on stderr, status 0. `$AUTO_CONTINUE` is no longer read.
  - A thread: `disown: warning: job 1 runs in the shell: leaving xoxo still waits for it` on stderr, status 0. It cannot outlive the process.
- **Do**:
  - `Backend.disown(number) -> int | None`: takes the job out of the table and gives its process group, None for a thread. In `xonsh_builtins.py`, next to `resume_job`, under `use_main_jobs()`; `XonshBackend`, `tests/fakes.py`.
  - `disown_builtin(backend, background, args)` in `interpreter/builtins/jobs.py`, with `resolve_job` for each name and `BackgroundJobs.forget`; registered with `define_builtin`.
  - Decision 115 and the docstrings of `interpreter/builtins/__init__.py` and `runtime/xonsh_builtins.py`: `disown` goes from Xonsh's to xoxo's. `architecture.md` lists them too ("The builtins are in two places").
- **Tests**: a table in `test_jobs_builtins.py` for the rules above; `tests/cases/groups.xo`: `( sleep 1 ) > /dev/null &`, `disown 2> err`, `cat err`, `jobs` prints nothing; `tests/e2e/test_repl.py`: a disowned `sleep 0.2 &` and a disowned `( sleep 0.2 ) &` give no `Done` line.
- **Docs**: `docs/builtin_unix_commands.md`, `disown`; the item "leaving xoxo waits for it to end" of the reference's Background list: `disown` does not change that; a new row in `differences_from_xonsh.toml`, then `tools/gen_docs.py`.
- **Done**: the rows pass; `help disown` shows the new section.
- **Files**: `interpreter/builtins/{__init__,jobs}.py`, `runtime/{backend,xonsh_backend,xonsh_builtins}.py`, `tests/fakes.py`, tests, docs, decision 115.

## Review fixes: T84, T85

R1 to R3 were tried together in a prototype by hand (2026-12-28), with the results given here; the suite was not run on it.

- [x] R1 `jobs` and `bg` see a job that was stopped by anything but ^Z, and `bg` only continues
  - What: after `sleep 44 &` then `kill -STOP`, or `cat &` (stopped by SIGTTIN), `jobs` says `Running`, and since T84 `bg` answers `already in background` and leaves it stopped. Then `bg` on any stopped job goes through xonsh's `resume_job`, which gives the job the terminal and ends its pipeline: hence a stray `Stopped` line (`[1]+  Stopped …` for a `&` job, whose end is then never reported), and a prompt that comes back only at the end of the job for `( sh -c 'sleep 3; echo fini' ) | cat`, ^Z, `bg`.
  - Where:
    - `runtime/xonsh_jobtable.py`, `job_state`: also `Stopped` when `os.waitid(os.P_PID, pid, os.WSTOPPED | os.WNOHANG | os.WNOWAIT)` gives something for one of the job's `pids` (`ChildProcessError`: no). `WNOWAIT` leaves the event to xonsh. `XonshBackend.stopped_jobs` counts with `job_state`.
    - `runtime/xonsh_builtins.py`, `resume_job`, in the background: no call to xonsh's `resume_job`. For each of the pipeline's `procs`, `suspended = False` and `signal = None`; `pipeline.suspended = False`; `job["bg"] = True`; `xonsh_jobs._continue(job)`; 0. The job also goes first in the task queue, as xonsh does today.
  - Proof: a backend row, `sleep` stopped with `SIGSTOP`: `jobs` says `Stopped`, `bg` prints `[1]+ sleep … &`, `jobs` says `Running`. `tests/e2e/test_pty.py`: `sleep N`, ^Z, `bg`: no `Stopped` after the `[1]+ sleep N &` line, and `jobs` says `Running`; the same with `sleep N &`, `SIGSTOP`, `bg`, then `Done` once it ends; the `… | cat` example gets its prompt before `fini`. Each fails today.
- [ ] R2 A thread job that caught a ^C still goes on after ^Z
  - What: with `f` a function alias `while True: try: $ sleep 7`, `except KeyboardInterrupt: $ echo caught`: `f &`, `fg`, ^C (`caught`), ^Z. The job dies with `sleep 7: exit status 148`. `ThreadProcs.interrupt_threads` takes the thread out of `_threads`, so `order()` no longer gives the job's negative order and `in_job_thread` is false.
  - Where: `runtime/xonsh_jobtable.py`, `ThreadProcs`: `interruptible` also sets the order in a `threading.local`, deleted in its `finally`; `order()` reads that one. `_threads` only says which threads `interrupt` may still take.
  - Proof: a pty row with this scenario: after ^Z, `[1]+ f &`, and `jobs` says `Running`. Fails today.
- [ ] R3 ^Z under `fg` sets a flag instead of raising
  - What: a second ^Z that arrives while the first is handled, or while `_ctrl_z` puts things back, raises `_Suspended` out of `wait_for_threads`.
  - Where: `runtime/xonsh_jobtable.py`: the handler of `_ctrl_z` records the key; what `_ctrl_z` gives returns whether it was pressed; `wait_for_threads` checks it at each turn (`_TURN` is 50 ms), then sends `SIGCONT` and leaves with `STOPPED`. `_Suspended` goes.
  - Proof: the existing ^Z rows pass (loop under load: Conventions, Flaky tests).

## [ ] T86 In a subshell, a name has its outside value until it is assigned

- **Concern**: `( P=$P:/x; cmd )`, common shell, raises `UnboundLocalError`: a name that the body assigns is new from the body's start (Python's rule for functions). But a subshell stands for a copy of the shell, not for a function.
- **What the user gets** (decision 215): each name that a subshell's body binds starts with the value that it has around the subshell, if it has one. Nothing done to it reaches outside, as today.

  ```xoxo
  ( P=$P:/x; printenv P )                  # the inherited P, then :/x
  n = 1
  ( n = n + 1; echo $n ); echo $n          # 2, 1: Python too, `+=` too
  ( echo $P; P=2; echo $P )                # the inherited P, then 2
  ( [[ -n $P ]] && P=$P:2; echo $P )       # assigned or not, P has a value
  ( Z=${Z:-d}:1; echo $Z )                 # d:1 when Z is set nowhere
  ( del P; echo ${P:-gone} )               # gone
  @ print([$(f=$f.bak; echo $f) for f in "ab"])     # ['a.bak', 'b.bak']
  ```

  - The same in `$(…)`, `<(…)`, a stage and a job. Not in `{ … }`, `${ … }`, `![…]` and `$[…]`, which run in the scope around, nor for a name that the body declares `global` or `nonlocal`.
  - "Around" is what `$NAME` reads there: a local of a function, comprehension or subshell around, a caller's export, a global, the environment. Not a builtin.
  - The value is the object itself: `xs.append(…)` is still seen outside. An exported one is the subshell's copy, as today.
  - Set nowhere, `$Z` stays an `UnboundLocalError`, with a new hint: ``hint: `Z` has no value yet, in this subshell or around it; `${Z:-default}` reads a name that may have none``.
  - `local -x X` with no value, in a subshell, exports the value that `X` starts with. In a function nothing changes.
- **How**: `Ops.inherit`, which starts each such body and has the cells of its locals, fills them. By name for a global or a variable; for a local around, which the body's own name hides, the thunk passes a table of lambdas, as only the thunk sees the names of a comprehension:

  ```python
  def __xoxo_b0__(__xoxo_outer__):
      __xoxo__.inherit(__xoxo_outer__, f=lambda: f)
      f = …
  … __xoxo__.capture(lambda: __xoxo_b0__({'f': lambda: f})) for f in 'ab'
  ```

  With no local around, the lowering stays as it is today (`inherit(P=lambda: P)`).
- **Do**:
  - `compiler/bodies.py`, `_resolve`, first: for each "subshell" function, the names it binds (not `global`, `nonlocal` nor `subshells.is_private`) that are no global seen from its thunk (`scopes.binder(scopes.scope_of(thunk), name).kind != "module"`), or that a comprehension or lambda binds around it or around a generated function that holds it. If there are some, the table is the last argument of the thunk's call and `abi.OUTER` the last parameter. Its lambdas are marked `xoxo_local_value`, so that `_Reads` leaves them.
    - Then `analyse` again, before the parameters are computed: a table inside another body reads names, which may have to be that body's parameters. `print([$( ( P=$P.bak; echo $P ); Q=1; echo $P$Q ) for P in "ab"])` gives `['a.bak\na1', 'b.bak\nb1']`, whether `P` is in the environment or not.
  - `compiler/subshells.py`, `inherit_locals`: passes the parameter on when the function has it.
  - `runtime/ops.py`, `inherit(outer=None, /, **names)`: the outside value is `self.own(name, outer[name])` for a name in the table whose lambda has a closure, else `self._session.variables[name]`; `NameError` and `KeyError` mean none. Read it, put it in the cell, then `variables.inherit` as today.
  - `${NAME:-d}` of a local of a subshell's body: `_Locals.visit_Tuple` (`compiler/variables.py`) gives `('var_default', 'P', __xoxo__.maybe(lambda: P), 'd')`; `Ops.maybe` calls it, None on a `NameError`, which `var_default` takes as unset. Only there: elsewhere a local with no value stays an error, as the name may have a value outside that it would hide.
  - `interpreter/errors.py`: the hint. `compiler/abi.py`: `OUTER`, `MAYBE`. The docstrings of `subshells.py`, `bodies.py` and `variables.py` (runtime), where they say that an inherited name has no value at first.
- **Tests**:
  - `tests/cases/groups.xo` or `variables.xo`, run rows: the examples above; a parameter and a local of a function around; two nested subshells that each extend the name; `for x in []` leaves `x`; a job; a stage; after `$P = "in"` in the same body; after a `source` that sets `P`; an exported list changed in place, then assigned, unchanged outside; `xs.append(2); xs = xs + [3]`; `x` declared `global` in the function around; a class body around (its variables are not seen). Lowering rows: the comprehension above, and one with no local around.
  - To change: `groups.xo`, `( x = x + 1 )`, whose status is now 0; `test_errors.py`, `test_an_unbound_local_of_a_subshell_has_a_hint` (names set nowhere). In the prototype nothing else of the suite failed for this task.
- **Checks**: seeds 1–6; `-m perf` (`tests/interpreter/test_variables_perf.py`).
- **Docs**: `docs/language/reference.md`: "What Python binds in a body", first item (its `UnboundLocalError` example goes); "A subshell's variables", the item on a name that the body assigns; Variables, "A local read before it is assigned": in a function; "`export` and `local -x`", `local -x X`. `differences_from_bash_and_zsh.md`: the item ``x=1; (x=$x+1)`` goes. `docs/language/tour.md`, the subshells section: one example.
- **Done**: the rows pass.
- **Files**: `compiler/{bodies,subshells,variables,abi}.py`, `runtime/ops.py`, `interpreter/errors.py`, tests, docs.
- **Question for the PO**: this drops Python's "read before assignment" error in subshells, for bare names too, which design §8.3 had kept. Option: only the value of `NAME=word` and `NAME = v` reads the outside value, and `( echo $P; P=2 )` stays an error.

## [ ] T87 `local -x X = v`: `v` can read the `X` around

After T86 (`Ops.maybe`, the read of the outside value).

- **Concern**: `local -x PATH="$PATH:/x"` raises `UnboundLocalError`: `PATH` is a local from the function's start.
- **What the user gets** (decision 216): in the value of `local -x X = v` and `local -x X=word`, `X` is the function's own `X` if it has a value, else what `$X` is outside the function: a caller's export, a global, the environment.

  ```xoxo
  def build():
      local -x PATH="$PATH:/opt/x/bin"      # or: local -x PATH = $PATH + ["/opt/x/bin"]
      $ make
  def f():
      for d in "12":
          local -x P="$P:$d"                # P:1, then P:1:2
      local -x Z="${Z:-none}"               # none when Z is set nowhere
  ```

  - `$(…)` in the value reads it too: `local -x P="$(echo $P | tr a-z A-Z)"`.
  - `local -x XPATH = $XPATH`, then `$XPATH.append(…)`: the caller's list does not change. A variable of the environment is copied; any other object is the same one, as in Python.
  - Unchanged: a read of `X` before the statement, `X=$X:1` without `local -x`, and `local -x X` with no value (commands have no `X` until it is assigned). When `X` is a local of a function around, the value still raises, as reading the global in its place would be wrong.
- **Do**:
  - `compiler/exports.py`, `visit_Assign`: before an assignment whose target is marked `xoxo_local`, add `__xoxo__.before('P', lambda: P)`, the lambda marked `xoxo_cell`. Not when the holder is a subshell's body (T86 does it), nor when `P` is a local around the holder (`binder(holder.parent, name).kind != "module"`).
  - `runtime/ops.py`, `before(name, local)`: when the cell is empty and `$NAME` has a value outside, puts it there: `variables.copied(…)` of it if `Variables.inherited(name)`.
  - A `${P:-d}` in that value is lowered as T86 does for a body's local: mark the tuple in `visit_Assign`, read the mark in `_Locals.visit_Tuple`.
  - `compiler/abi.py`: `BEFORE`.
- **Tests**:
  - `tests/cases/variables.xo`, run rows: `PATH` (its last entry) and an ordinary name, as a word and as Python; the loop; `${Z:-none}`; `$(…)` in the value, one with a `for` too; a function that extends `P` and calls another that does, then `printenv P` after both; the list; a name set nowhere (`UnboundLocalError`); a local of a function around (the same).
  - `tests/compiler/test_variables.py`, `test_export`: the rows `local -x x = 1` and `local -x x y=2` get the new line; a row in a subshell has none.
- **Docs**: `docs/language/reference.md`, "`export` and `local -x`": one item and the first example. `docs/language/tour.md`, where `local -x` is: the `PATH` example. `differences_from_bash_and_zsh.md`, "in a function, `$y` before `local y=…`": still true; add that the value of `local -x y=…` reads the outer one.
- **Done**: the PO's example works; the rows pass; the suite on 3.13 too (Conventions, Python versions), for the four tasks.
- **Files**: `compiler/{exports,variables,abi}.py`, `runtime/ops.py`, tests, docs.
