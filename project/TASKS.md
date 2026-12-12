# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's) and `backlog/agent-proposed.md`. Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

T38–T48 closed (`git show 6af2377:project/TASKS.md`); left: T42 (the PO's) and T49 (R3's flake, its fix reverted).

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



## Left from the wish list of 2026-12-12 (T38–T48)

T42 waits for the PO. T49 comes from the unit's review.

### [ ] (PO: skip for now, to discuss) T42 `.` and other easy bash compatibility

- **Concern**: the PO wants `.` as `source` and other cheap bash/zsh/POSIX wins. Chosen for being common in pasted snippets and having one obvious meaning: `.`, `:`, `pwd` (bash's logical default), `export`, `unset`, `disown %N`, `cd -L`, `shopt -s nullglob` (planned in the docs). Not taken: `wait` (`j.wait()` exists; jobs from `&` would need job specs), `type` (decision 87), `setopt` (zsh's option names differ from `shopt`'s).
- **Do** (after T41; each item small):
  - `.`: `define_source(".", …)`, the same function as `source`. `help .` shows its section.
  - `:`: `define_builtin(":", …)`: status 0, arguments ignored (expanded, as bash).
  - `pwd`: a builtin. `pwd` and `pwd -L` print `$PWD` after `backend.sync_pwd()`; `pwd -P` prints `os.path.realpath(os.getcwd())`; other options status 2 (`pwd: -x: invalid option`).
  - `export NAME=VALUE…` sets each in `backend.env` (Xonsh converts `PATH`-like values); `export NAME` is nothing when `$NAME` is set and `export: NAME: not set` (status 1) when not; `export` alone and `-p` print `export NAME='value'` lines for the environment as a child sees it, sorted, quoted with `shlex.quote`; `-n`, `-f` and other options status 2 with the hint `del $NAME` for `-n`. A name that is not `[A-Za-z_][A-Za-z0-9_]*`: `export: NAME: not a valid identifier`, status 1.
  - `unset NAME…` deletes each from `backend.env`, an absent one silently (bash); `-v` is accepted; `-f` status 2, hint "a function is a Python name: `del name`".
  - These five in `interpreter/builtins/` (a module `compat.py` for `:`, `pwd`, `export`, `unset`; `.` next to `source`).
  - `disown %N`, `%+`, `%-`, `%%`: in `runtime/xonsh_builtins.py`, a wrapper of Xonsh's `disown` that turns a job spec into its number with `runtime.jobs.resolve_job`, as `bg` does; a plain number still works.
  - `cd -L DIR`: `wrap_cd` drops a leading `-L` (bash's default; Xonsh refuses it). `-P` stays Xonsh's.
  - `nullglob`: `config.nullglob: bool = False`; on, every glob of a word is as with the qualifier `(N)` (a miss gives no word), whatever `failglob` says (as `(N)` today; zsh's `null_glob` wins over `nomatch` too). In `runtime/expand.py` where `qualifiers.nullglob` is read, through `ExpandEnv` (a method `nullglob()` beside `failglob()`).
  - `lsp/sources.py`, `_COMMON_COMMANDS`: the new names (its test says which).
- **Docs**: `docs/builtin_unix_commands.md`: sections `.`, `:`, `export`, `pwd`, `unset` (help shows a builtin's section: decision 185); `disown` and `cd` updated; `pwd` leaves "Non-builtins"; `.`, `:`, `export`, `unset` leave "Bash builtins absent". `differences_from_bash_and_zsh.md`: the rows on `export X=1, unset X` and `nullglob`; `config.md` and `rc.xo`: `nullglob`. `differences_from_xonsh.toml`: rows for the new builtins where Xonsh differs (Xonsh has none of `.`, `:`, `export`, `unset`; its `pwd` is the program); `tools/gen_docs.py`.
- **Tests**: `tests/cases/commands.xo` (or a new `tests/cases/builtins.xo`): `. f.xo` runs it; `:` → status 0; `cd /tmp; pwd` → `/tmp`; in a symlinked dir `pwd` → the link, `pwd -P` → the target; `export A=1 B=2; echo $A$B` → `12`; `export PATH="$PATH:/x"; @ $PATH[-1]` → `/x` (a list again); `export NOPE` → status 1; `export -p` holds `export A='1'`; `export 1x=2` → status 1; `unset A; echo ${A:-gone}` → `gone`; `unset NOPE` → status 0; `cd -L /tmp; pwd` → `/tmp`; `shopt -s nullglob; echo a *.nomatch b` → `a b`. `disown %1`: in `tests/e2e/test_pty.py` beside the `bg` rows. `help .`, `help export` rows in `tests/cases/help.xo`.
- **Done**: the rows pass.

### [ ] T49 Flaky: a function-alias stage's `print` reaches the terminal (`aliases.xo:239`, `g | g2 | cat`)

- **Concern**: under load, about 1 run in 25 of `tools/test.py -n 8 tests/e2e/test_scripts.py -k aliases.xo` beside a full run gives `g got hi` on the script's stdout: the first stage's `print` goes to the process's stdout instead of the pipe to `g2`. From T36.8. R3 of the T38–T48 review named a cause (`ProcProxyThread.run` enters `xonsh.tools.redirect_stdout(STDOUT_DISPATCHER)` in each thread; the second stage saves the dispatcher itself, so when the first ends `sys.stdout` is the process's again while the second prints) and wrapped `redirect_stdout`/`redirect_stderr` so that the first thread in saves and the last out restores (`install_shared_redirects`, commit 7a81291).
- **Why reverted**: that wrapper made the script hang about half the time, on a quiet machine too (`xoxo g.xo` with the row's text, 18 hangs in 30 under `timeout 10`; 0 in 30 without it): `cat` waits on its stdin, whose write end (g2's stdout pipe) xoxo still holds, nothing printed. The closing check reverted it (src and its compat row).
- **Do**: find why the shared save/restore keeps g2's pipe open or blocks its thread (a stage thread is still alive in the hang; `gdb`/`py-spy dump` on the pid, the pipe fds in `/proc/PID/fd`), then a fix that neither misroutes nor hangs. `src/xoxo/runtime/xonsh_aliases.py`.
- **Done**: the cause named in the commit body; the row passes 40 loops beside a full `tools/test.py -n auto` (Conventions, Flaky tests), and the script above 50 runs on a quiet machine without a hang.


## Wish list part 2

To design and do only if it betters the project, ux+code. wishes can be split into multiple tasks.


in docs (including dif from xonsh.toml), in markdown tables, when long text / multiple ideas in a cell, add <br> so it displays better rendered without breaking the mkd. in a table with many long cells, consider rewriting the tbl as formatted <table>, in a way readable by a human.
you can use very shrt formatting such as <b> in table contents if github doesn't render mkd inside html.



a tutorial mode, or maybe just bits of help in the repl, like "<tbd> for keys" etc ? basically make it user-friendlier. has to work with and without a custom prompt like starship.

