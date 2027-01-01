# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's), `backlog/agent-proposed.md` and `backlog_xonsh` (changes to Xonsh). Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `../docs/language/reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

M73, T74, T75, M76, M77, T78 to T87, M88, T89 and M90 are done and reviewed; their tasks: `git show 9693d33:project/TASKS.md` (M73), `git show 1a4bca9:project/TASKS.md` (T74, T75), `git show 5308616:project/TASKS.md` (T76.1 to T76.3), `git show d69bbb3:project/TASKS.md` (M76's design, T76.4, T76.5), `git show 8b416c8:project/TASKS.md` (M77), `git show 1ceec69:project/TASKS.md` (T78 to T83), `git show e462675:project/TASKS.md` (T84, T85), `git show 76042d6:project/TASKS.md` (T86, T87), `git show 2bf58e0:project/TASKS.md` (M88), `git show e7ef2c1:project/TASKS.md` (T89), `git show 90172bc:project/TASKS.md` (M90).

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


## [x] T92 A ^Z under `fg` of a thread job is not lost

The need: CI on 3.14 failed `tests/e2e/test_pty.py::test_ctrl_z_under_fg_of_a_thread_job_leaves_it_running[sh]`: `fg` did not hear ^Z and waited for the job's end (PO, 2027-01-01). A user's ^Z can be lost the same way: a bug, not only a flaky row.

Cause: the terminal's SIGTSTP stops the job's command and is also sent to xoxo. The job's thread sees the stopped command and sends `killpg(SIGCONT)` (`_install_job_waitpid`, `runtime/xonsh_jobtable.py`). If xoxo's handler (`_ctrl_z`) has not run by then, Linux discards the pending SIGTSTP, handler or not (checked 2027-01-01).

**Do:** a thread that sees a job's command stopped by SIGTSTP tells the active `_ctrl_z()` block, before it sends SIGCONT, and the block takes it as a ^Z, as if its handler had run. Only an active block: a stop seen outside `fg` means nothing to a later one. Accepted: a `kill -TSTP` of a job's command by another program also makes a waiting `fg` leave. In `backlog/agent-proposed.md`, "^C and ^Z under `fg` of a thread job": the ^Z half goes; add, as not verified, that the same SIGCONT may drop a ^Z meant for a foreground command or a capture while a thread job runs.

**Done:**
- A row that does not rely on load: under `fg`, SIGTSTP (`os.kill`) to the job's command only, instead of the terminal's ^Z (what a discarded SIGTSTP leaves); then as the existing row (status 148, `Running`, `fg`, `fin 0`). The command is a plain program, not `sh -c`: xoxo would wait for the `sh` only. Without the fix it fails (reproduced 2027-01-01).
- The `test_ctrl_z_under_fg_…` rows and `…_caught_a_ctrl_c_…` looped under load (Conventions, "Flaky tests"); `test_ctrl_z_of_other_code_does_not_stop_a_thread_job` passes.


## [ ] T91 `$(…)` and `<(L)` run in a thread

**SKIP** in the run "M88, T89, M90, T91" (manager's note, 2027-01-01: stop before T91). Any later run takes this task as usual.

The need: consistency. They are subshells run on the main thread as a shortcut; run them as a subshell stage is run (PO, 2027-01-01). After M90.

Scope: `$(…)` and `<(L)`. `${ … }` and `{ … }` stay on the main thread. `( L )` alone stays too, for now: `backlog/nahoj.md`.

Design:
- The body runs in a thread of xoxo's own, which the caller waits for, with what a stage has: `subshell.Fork`, a descriptor map of its own (`THREADED`, decision 176), its own directory. The process's fds are not swapped: `os.system`, `subprocess.run` and `os.write(1, …)` inside are not captured. That is accepted: the reference says that `${ … }` captures them, and is where to put what Python allows on the main thread only (`signal.signal`, a `sqlite3` connection).
- Unlike a stage: an exception propagates to the caller with its traceback (`CommandError`, `SystemExit` as today's `exit`), and `$?` after it is what it is today.
- Where a thread cannot have its own directory (`subshell.own_cwd`: not Linux, or `unshare` refused), the body stays on the main thread as today: `$(cd d && pwd)` must keep working.
- A user's function alias marked `@unthreadable`, run inside, is an error that says to use `${ … }`. xoxo's and Xonsh's builtins run as in a stage: `$(source env.sh && echo $X)` must keep working.
- The terminal: commands stay in xoxo's process group, which keeps the terminal, so `x = $(fzf)` works. ^C ends the body as it ends a stage, and the caller gets `KeyboardInterrupt` once it has ended; a blocking Python call (`time.sleep`, a socket read) ends first, as in a stage, and a second ^C gives the prompt back and abandons the thread. ^Z is ignored, as in bash's `$(…)` (probed 2027-01-01 in a thread).

**Do:** the design above. Rewrite what the reference says of subshells and captures, decision 3 or 176 as needed, and `architecture.md` (Processes and threads, the destination invariant). Find out whether a pipeline inside such a thread gives up on its first stages after 3 s (`backlog/agent-proposed.md`, "Known, not planned"): it must not.
**Done:** existing tests pass, each changed expectation justified in the report; rows for the design's points (`cd`, `exit`, `$?`, exceptions, nested captures, a capture in a stage and in a job, `@unthreadable`, `source`, what `$(…)` and `${ … }` capture of `os.system`, a 5 s first stage of `$(a | b)`); agent-tui, temp home: `x = $(seq 5 | fzf)`, ^C and ^Z during `$(sleep 30)`; perf budgets; if a capture costs over 2 ms more than before, report it.

**Blocked, not improvised,** if the terminal, ^C or a traceback cannot be kept as said.
