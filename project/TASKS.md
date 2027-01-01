# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's), `backlog/agent-proposed.md` and `backlog_xonsh` (changes to Xonsh). Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `../docs/language/reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

M73, T74, T75, M76, M77 and T78 to T87 are done and reviewed; their tasks: `git show 9693d33:project/TASKS.md` (M73), `git show 1a4bca9:project/TASKS.md` (T74, T75), `git show 5308616:project/TASKS.md` (T76.1 to T76.3), `git show d69bbb3:project/TASKS.md` (M76's design, T76.4, T76.5), `git show 8b416c8:project/TASKS.md` (M77), `git show 1ceec69:project/TASKS.md` (T78 to T83), `git show e462675:project/TASKS.md` (T84, T85), `git show 76042d6:project/TASKS.md` (T86, T87).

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


## M88: Output converters on `Result` and `Job`

The need: `@json curl …` and Xonsh's other output-format decorators (a user asks), as methods. Decorator aliases stay unsupported (decision 58). PO's wish, 2027-01-01.

- `Result`: `.json()`, `.jsonl()`, `.lines()`, `.path()`, `.paths()`, `.yaml()`, `.toml()`, `.xml()`, each read from captured stdout. `![curl -s url |-o].json()`. Chosen over `.out.json()`: `.out` stays a plain `str`, and `.parse()` and `.lines()` are already methods.
- A converter on a failed `Result` raises `CommandError`, like `$(…)` and `|>`. Stdout not captured: `NotCapturedError`, as `.out`.
- On `Result` values are concrete (`.lines()` and `.paths()` are lists). On `Job`, `.lines()`, `.jsonl()` and `.paths()` are iterators over the output as it comes; `.json()`, `.path()`, `.yaml()`, `.toml()`, `.xml()` and custom ones are `.wait().x()`.
- Values: as Xonsh's decorators (`xonsh/aliases.py`), except: `.jsonl()` skips blank lines; lines are split as `Job.lines()` does, and `.path()` and `.paths()` do not strip them; `.paths()` of no output is `[]` (`.path()`: `None`).
- `.yaml()` imports PyYAML on first use; without it, an `ImportError` that says to install it in xoxo's environment (as `.parse()` and jc). No new dependency. No `.lxml()`.
- Users add converters: `from xoxo import converter`, then `@converter` on `def name(text: str)`: `r.name()` and `j.name()` exist. Redefining a custom name replaces it (rc reloaded); a name that `Result` or `Job` already has is a `ValueError`.

### [ ] T88.1 Converters on `Result` and `Job`, and custom ones

**Do:** the design above. Built-in ones are real methods with docstrings (`tools/gen_api.py` documents them); custom ones are found by `__getattr__`. Keep `Job`'s hint for `Result` attributes. `converter` is a public name of `xoxo`, lazy like the others. `.yaml()` needs a rule in `tests/test_layers.py` (first use only).
**Done:** tables with a row per converter on both types, failure, not captured, a custom one, each refused name, a `break` out of `j.jsonl()` ending the job; `docs/python_api.g.md` regenerated.
**Files:** `runtime/types.py` (or a module of its own), `xoxo/__init__.py`, tests.

### [ ] T88.2 Docs and hints

**Do:**
- The reference (Conversions) and the tour show the methods; adding `lxml` with `@converter` in `rc.xo` is the example of a custom one, also commented in `data/rc.xo`.
- The hints of `@json cmd` etc. (`syntax/starts.py`, `_ALIAS_HINTS`) name the method: `![cmd |-o].json()`. `@thread`, `@unthread` keep theirs. `coming_from_xonsh.md`, the reference (Decorators) and the "decorator aliases" row of `differences_from_xonsh.toml` too (then `tools/gen_docs.py`).
- Decision 58 is rewritten: their output formats are methods. Options set aside: `$(@json cmd)` built in (`$(…)` is a `str`); custom decorator aliases (Xonsh's hooks take its internal objects, which the Backend seam keeps out; `$(…)` would change type with the alias table; a custom one is `cmd |> f` or `@converter`).

**Done:** hint rows; `tools/gen_docs.py` leaves no diff.

## [ ] T89 `map(f)` and `filter(f)` give a function

The need: `xs |> map(str.strip) |> filter(None) |> list`. PO's wish, 2027-01-01.

**Do:**
- In xoxo code only (the session namespace's `__builtins__`, `runtime/variables.py`, `Builtins`, and sourced files'), `map(f)` is `xs => map(f, xs)` and `filter(f)` (`None` too) is `xs => filter(f, xs)`. Keywords go through (`map(f, strict=True)`, 3.14).
- `map` and `filter` stay types, so no `maptype`: a metaclass makes `map(f, xs)` give Python's own object, `isinstance(x, map)` true for it, and `class M(map)` behave as a subclass of Python's. Imported Python modules see Python's.
- Completion, hover and the compiled names still work on both.

**Done:** a table (each form above, through `|>`, in a sourced file and in a function; `map()` and `filter()` errors as Python's); a completion row; the reference (value pipes) and `docs/python_builtins.md` say it. One session.

## M90: Captures through pipes

The need: behave as other shells, and backpressure on streamed jobs, instead of temp files that grow (PO, 2027-01-01). Replaces decision 2 for captures.

Scope: what a command writes and xoxo captures: `$(…)`, `${ … }`, `![… |-o/-e]`, `!(…)`. Unchanged: stdin values (`|$`, `<|`, `<<<`) and `<(L)` (decision 197: `L`'s status comes first).

Design:
- Xonsh still gets redirect targets as paths: `/dev/fd/N` of the pipe, as a stage's thread already does (decision 176). Appending (`2>` over every command) must work on it.
- xoxo closes its write end when the capture's body ends (a job that is a thread: when the thread ends, as it opens the path later); the capture ends at end of file. So `$(…)` waits for a background process that keeps stdout, as in bash. ^C during that wait works. No other copy of a write end may survive: test each way below.
- `$(…)`, `${ … }`, `![…]`: a reader drains into memory while the body runs (the body writes more than a pipe holds, from Python and from programs).
- `!(…)`: nothing reads until `.wait()`, `.lines()` or `.chunks()`: the job blocks on a full pipe, as a bash coproc. Backpressure is the point; do not drain it early. PO's choice over draining until a reader comes.
  - `.wait()` drains both pipes at once.
  - `.lines()`/`.chunks()` read stdout and drain stderr meanwhile, else a job that writes much to stderr deadlocks.
  - After them, `.wait()` gives the status and `.err`; `.out` is an error (it was streamed). Nothing is kept, so a long stream takes constant memory.
- A pipe that stays full 5 s with no reader: one warning per job on stderr, in scripts too, not garbling the line being typed: `warning: job 'server' is blocked: its output is not being read (call .wait() or .lines())`. Full is "a writer would block", which small writes reach below the pipe's capacity: test with 3000-byte writes. Linux only; elsewhere no warning.
- A discarded `Job` (`!(server)` as a statement) keeps its pipes open: garbage collection must not kill or unblock it.
- Leaving xoxo with an unread job does not hang: the read ends are closed (a program then gets `SIGPIPE`, a thread job `BrokenPipeError`).

Decisions 2 and 204 are rewritten: options set aside: temp files (disk grows while streaming, polling); drain until a reader asks (never blocks, but is not what other shells do); a timeout that kills the job. `architecture.md`, "Streams are wired with files, not pipes", too.

### [ ] T90.1 `$(…)`, `${ … }` and `![…]` capture through pipes

**Do:** the design above for the captures that wait. Also a capture inside a stage's or job's thread, nested captures, a thread job started inside a capture (it keeps the pipe: the capture waits, as bash).
**Done:** rows for each, with more output than a pipe holds (1 MiB), stdout and stderr together and apart, ^C (e2e pty), no leftover fd after many captures; the reference says what now waits; `uv run pytest -m perf` passes.

### [ ] T90.2 `!(…)` jobs through pipes

**Do:** the design above for jobs; `streams.follow` goes.
**Done:** rows for: `.wait()` on a job that filled both pipes; `.lines()` on one that writes 1 MiB to stderr; a slow reader holding the producer back; `while not j.done` on a small job; `break` out of `.lines()`; a discarded job; leaving a script with an unread job (a program and a function alias).

### [ ] T90.3 The warning for a blocked job

**Do:** the design above; one thread for all jobs, only while some are unread.
**Done:** rows with the delay made short (a program, small writes, stderr alone; none when read or when not full; once); a pty row at the prompt; the reference (Background) says that an unread job blocks, and what to do (`|-OE` for a job whose output should just show).

## [ ] T91 `$(…)` and `<(L)` run in a thread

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
