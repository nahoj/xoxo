# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's) and `backlog/agent-proposed.md`. Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

T38–T48 built and reviewed (T42 skipped by the PO); its Review fixes R1–R3 are done and checked; R4 (T48's flake, round 2) is next.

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



## The PO's wish list of 2026-12-12 (T38–T48)

In the order of priority. T41 comes before T42 (the new builtins land in the package); T45 before T46 and T47 (a `Result` keeps bytes and argv). Decisions 200–204 and the rewritten 115, 135 and 150 already state the design: until a task is done, the code and its docs differ from them. Python statements inside groups and `$(…)`, a pager for large values and completion after `=` went to `backlog/agent-proposed.md`.

### [x] T38 `=NAME`: the path of a program (zsh's `=` expansion)

- **Concern**: zsh users write `=python3 -V`, `ls -l =git`, `vim =myscript`. Today `=ls` is literal text. Decision 200 says what to build.
- **Do** (one session):
  - `runtime/expand.py`: in `_expand_one`, after braces and before tilde (`_tilde`), a word whose parts are exactly one `("bare", text)` with `text` matching `=[A-Za-z_][A-Za-z0-9_.+-]*` becomes `("lit", path)`, `path` the first executable file named `text[1:]` in the directories of `$PATH` as a child sees it (`env.env_str("PATH")`, split on `os.pathsep`; a file that `os.access(f, os.X_OK)` and not a directory). None: `ExpansionError("`=NAME`: no program NAME on $PATH (quote the `=` to keep it)")`. A word that starts with a bare `=` followed by such a name and goes on with other parts (`=ls"x"`, `=ls$X`, `=ls*`) is the same error with "an `=NAME` word is the whole word". Any other `=…` (`=`, `==`, `=-x`, `=1`, `=/bin/ls`) is unchanged. `expand_operand` (`[[ … ]]`) does not do it. A module function `_equals(parts, env)`, its docstring citing decision 200.
  - `=(` at the start of a U word: a scanner error at the two characters, "`=(…)` is zsh's temp-file substitution", hint "write `<(…)`: it is a temp file already". In `syntax/scan_u.py`, where a word starts (as `<(` is found for `process_substitution`). Not in P (`x =(1)` in a block is Python).
- **Docs**: language reference, Words, Expansion: a step for `=NAME` before tilde, with the examples `=python3 -V`, `ls -l =git` and `[ a == b ]` (literal). `differences_from_bash_and_zsh.md`: a row under "The same as bash and zsh" for zsh's `=cmd` (aliases and builtins skipped, as zsh; no program is an error); zsh's `=(cmd)` moves from "Not built yet" to "One way to do it" (`<(cmd)` is a temp file). `differences_from_xonsh.toml`: a row (Xonsh: literal); `uv run python tools/gen_docs.py`.
- **Tests**: `tests/runtime/test_expand.py`, a table with a fake `$PATH` of a temp dir holding an executable `prog`, a non-executable `data` and a directory `dir`: `=prog` → its path; `=nosuch`, `=data`, `=dir` → the error; `=`, `==`, `=-x`, `=1`, `=/x` → unchanged; `=prog"x"` → the "whole word" error; `x=prog` → unchanged (not at the start); quoted `'=prog'` → unchanged. `tests/cases/commands.xo` run rows: `echo =sh` prints the path `command -v sh` prints; `=sh -c 'echo hi'` → `hi`; `[ a == a ] && echo eq` → `eq`; `echo =nosuch` → the error's status (as `echo $NOPE`), nothing on stdout. A scanner row for `cat =(ls)` in `tests/syntax/test_scanner*.py` (the file holding `<(` rows).
- **Done**: the rows pass; by hand, `ls -l =git` lists git's file.

### [x] T39 Values at the prompt: pretty layout and tables

- **Concern**: the prompt shows Python's one-line `repr`: a nested dict or a `jc` result is a wall of text. Decision 201 says what to build (the PO asked for JSON-like pretty printing, adapted to the terminal's width, tables for `list[list]`). Scripts are not touched: they display nothing, and `print` is Python's.
- **Design** (examples at 40 columns, colors off):

      @ {"name": "xoxo", "deps": ["xonsh", "prompt_toolkit", "jedi"]}
      {
          'name': 'xoxo',
          'deps': ['xonsh', 'prompt_toolkit', 'jedi']
      }
      @ {"a": 1}                       # fits: one line, as `repr`
      {'a': 1}
      @ [{"n": "a", "size": 3}, {"n": "bb", "size": 10}]
       n    size
      ─────────────
       a       3
       bb     10

  - Layout: `rich.pretty.Pretty(value)` printed by a `rich.console.Console(file=sys.stdout, width=shutil.get_terminal_size().columns)`: Python syntax, a container one item per line only when it does not fit. No truncation (as Python's REPL).
  - Tables: a `list` or `tuple` of at least two items that are all `Mapping`s with `str` keys and scalar values gives a `rich.table.Table` with a header (the keys, in first-seen order over the rows; a missing key is an empty cell); one whose items are all `list`s or `tuple`s of the same length (at least 2) of scalars gives a table without header. Scalar: not a `Mapping`, `list`, `tuple`, `set` or `frozenset`. A cell is the `str` itself for a `str`, else its `repr`. `box=rich.box.SIMPLE_HEAD`. Anything else: the layout above.
  - Colors: rich's own highlighting when `sys.stdout.isatty()`; `NO_COLOR` is honoured by rich.
  - Off switch: `config.pretty: bool = True` (a `shopt` name, as every `bool` field); `False` is Python's `sys.__displayhook__`.
- **Do**:
  - `pyproject.toml`: `rich>=13` in `dependencies`. `tests/test_layers.py`: rich only in `xoxo.repl.display`, imported on first use (the rule's text and the table, as for bracex).
  - `src/xoxo/repl/display.py`: `displayhook(value: object) -> None`, the hook: `None` shows nothing; else it sets `builtins._ = None`, renders (`config.pretty` off: `sys.__displayhook__(value)` and return), then sets `builtins._ = value` (Python's protocol). Rich is imported inside the function on the first value. A rendering that raises (a broken `__repr__`, `__rich_repr__`) falls back to `print(repr(value))`; one whose `repr` raises lets that exception propagate, as Python's hook does.
  - `repl/loop.py`: installs `sys.displayhook = display.displayhook` when the loop starts and puts back the old one when it ends (`xoxo -c` and scripts never install it). `runtime.semantics.display` is unchanged: it calls `sys.displayhook`.
  - `config.py`: the field, with its comment; `src/xoxo/data/rc.xo`: a commented line.
- **Docs**: language reference, Display: one sentence (the value is laid out to the terminal's width, tables for lists of rows; `config.pretty`), the rules themselves go in `interactive.md`, a new `### Values` under Display, with the examples above. Language tour, Values are shown at the prompt: one example of a table. `config.md`: the row. `differences_from_xonsh.toml`: a row "display of values" (Xonsh: IPython's `pretty` with `$PRETTY_PRINT_RESULTS`, colors by `$COLOR_RESULTS`; xoxo: rich's layout, tables, `config.pretty`); `tools/gen_docs.py`.
- **Tests**: `tests/repl/test_display.py`, a table value → text rendered at width 40 with colors off (a `Console` with `color_system=None`, through a parameter of an inner function `render(value, width, color) -> str` that `displayhook` calls): the two dicts and the table above; a list of tuples → table without header; rows of unequal lengths, a list holding a dict and an int, a one-row list → the layout, no table; a `Result` → `<returncode=0>`; `_` bound after, not for `None`; `config.pretty = False` → `repr`; an object whose `__rich_repr__` raises → its `repr`. `tests/e2e/test_repl.py`: one row through the pty, `@ [{"a": 1}, {"a": 2}]` shows the header `a`. Measure the first display's time (rich's import) and put the number in the commit body; above 100 ms, import rich in the warm-up thread (`repl.completer.LazyCompleter.start`), ARCHITECTURE.md, Processes and threads.
- **Done**: the rows pass; by hand in the REPL (xoxo-hands-on), `@ $(ls)` still shows a `str`'s `repr` and `@ [[1, "a"], [2, "b"]]` is a table.

### [x] T40 A Python value to stdin: JSON for dicts and structured elements

- **Concern**: `@ {"a": 1} |$ cat` prints `a` (a dict iterates its keys) and `@ [{"a": 1}] |$ jq .a` gets `{'a': 1}`, which no tool reads. The PO wants the plain form in scripts and pipes to be standard, without `|> json.dumps`. Decision 202 says what to build. A language change: the section is marked provisional.
- **Do** (one session): `runtime/convert.to_stdin_bytes`: a `Mapping` is `json.dumps(value, ensure_ascii=False, default=str)` and a newline; in another iterable an element that is a `Mapping`, `list` or `tuple` is its JSON (same call) and a newline; the other rows are unchanged (`str`, `bytes`, other elements `str()`, other values `str()`). Its docstring cites decision 202. `to_args` is unchanged: `@(d)` in a word is still its keys.
- **Docs**: language reference, Conversions, Python value to stdin: the two rows and an example `@ rows |$ jq .name`; the paragraph "The newline rule…" stays. Language tour, Value pipes, if it shows `|$` with a list.
- **Tests**: `tests/runtime/test_convert.py` rows: `{"a": 1}` → `b'{"a": 1}\n'`; `{"é": Path("/x")}` → `'{"é": "/x"}\n'` encoded; `[{"a": 1}, {"a": 2}]` → two lines; `[(1, "a")]` → `b'[1, "a"]\n'`; `[[1, 2], "x", 3, None]` → `[1, 2]`, `x`, `3`, `None`; `{}` → `b'{}\n'`. `tests/cases/chains.xo` run rows: `@ {"a": 1} |$ cat` → `{"a": 1}`; `cat <| [{"a": 1}]` → `{"a": 1}`.
- **Done**: the rows pass.

### [x] T41 xoxo's builtins in one package

- **Concern**: the PO wants the builtins grouped in `src/xoxo/interpreter/builtins/` unless it makes the project worse. Moving Xonsh's own builtins there would copy Xonsh code or widen the seam for nothing; moving xoxo's own (`jobs`, `fg`, `bg`, `command`) costs two data-only `Backend` methods and gives `command` and `help` one lookup. Decision 115 (rewritten) says the rule: what xoxo writes is the package; Xonsh's builtins, kept or wrapped, stay in `runtime.xonsh_builtins`. Behaviour does not change.
- **Do**:
  - `runtime/backend.py`, `Backend`: `jobs() -> list[JobRow]` and `resume(number: int, foreground: bool) -> int`. `JobRow` is a frozen dataclass in `runtime/jobs.py`: `number`, `mark`, `state` (bash's word), `command` (with ` &` for a running background job, as `_jobs_alias` writes it today). `resume` is what `_resume` does after `resolve_job`, the command line printed by the caller; it returns the job's status (130 after ^C, 148 if stopped again: today's numbers).
  - `runtime/xonsh_builtins.py`: implements the two over Xonsh's job table (`XonshBackend` delegates); `_jobs_alias`, `_fg_alias`, `_bg_alias`, `_command` and their registration go. It keeps: the removed aliases, `source-xonsh`, `cd` (`wrap_cd`), `pushd`/`popd`/`dirs` (`synced`), `names`, `definitions`, `through_command`, `define_source`, `define_builtin`. Its docstring says what it holds now (Xonsh's builtins, kept or wrapped) and points to `interpreter.builtins` for the rest.
  - `interpreter/builtins/jobs.py`: `jobs`, `fg`, `bg` over `backend.jobs()`, `runtime.jobs.resolve_job`, `backend.resume`. `fg` is registered with `define_source` (it takes the terminal and runs on the main thread: today's `fg` is unthreadable); `jobs` and `bg` with `define_builtin`.
  - `interpreter/builtins/command.py`: `command -v`/`-V` answered from `backend.definitions(name)[0]` (alias, builtin, function, file) in `runtime.command_builtin`'s words; `command NAME ARGS…` is still rewritten by the backend (`through_command`), so the builtin only answers `-v`, `-V`, errors and `command` alone. Keep `runtime.command_builtin`'s rules and its tests; remove `kind_of` if nothing uses it any more.
  - `interpreter/builtins/__init__.py`: registers them; docstring updated.
  - `tests/test_layers.py` unchanged unless an import moves across a rule (it should not).
- **Docs**: ARCHITECTURE.md, The Backend seam: the protocol's list (`jobs`, `resume`) and the bullet on builtins, by decision 115. `docs/builtin_unix_commands.md`, its first lines: "The code is `src/xoxo/interpreter/builtins/` (xoxo's) and `src/xoxo/runtime/xonsh_builtins.py` (Xonsh's, kept or wrapped)".
- **Tests**: the existing rows of `jobs`, `fg`, `bg`, `command` pass unchanged (`tests/runtime/test_jobs.py`, `test_command_builtin.py`, `tests/e2e/test_pty.py`); a `FakeBackend` (`tests/fakes.py`) gets `jobs` and `resume`; new unit rows for `interpreter/builtins/jobs.py` over the fake (no job, `%9`, two jobs with marks).
- **Done**: the suite passes with no behaviour row changed; `rg '_jobs_alias|_fg_alias|_bg_alias' src` finds nothing.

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

### [x] T43 A compound statement after `;`

- **Concern**: `print(1); if x: print(2)` and `cd src; for f in g"*.py": print(f)` are errors ("a compound statement cannot follow `;`"), as in Python. xoxo already nests headers on a line (One-line blocks); after `;` the same reading is regular. The PO asked for it.
- **Rule**: a compound statement after `;` is a statement of the block that holds the statement before the `;`: it means what it means moved to a line of its own at that block's indentation. Its column, for a clause on a later line and for the indentation of its block, is its keyword's (as a header written after `@ `). The statements after its last colon are in its innermost block, as today. So:

      x(); if a: y()            # x(), then if a: y()
      x(); if a: y() else: z()  # same-line clause, as today
      x(); if a: y()
           else: z()            # lines up with `if`
      x(); if a: y()
      else: z()                 # error E1: no header at column 0
      if a: x(); for b in c: d()   # the loop is in the block of `if a`, after x()
      x(); for f in fs:
               print(f)         # the block is past the column of `for`

- **Do**:
  - `syntax/scan_p.py`: drop the error branch `follows[0] is Tok.SEMI` (keep the clause and `case` errors). Check that the module frame gives a keyword after `;` its P statement start in a U line (`echo a; for …`): the "How a statement starts" rows already say so.
  - `syntax/nesting.py`: a compound after `;` is a nest point: a new line at the indentation of the statement before the `;` (the line's own, or a nest's), its entry's column the keyword's. The module docstring's prose and table say it (E1–E4 unchanged).
  - Readers of statement starts (xoxo-syntax-compiler: "a row in every reader"): the REPL's continuation (`syntax/status.py`: a line ending in the header colon after `;` asks for more), highlighting, the completion shadow (`completion/shadow._starts_clause`), the LSP file shadow (`compiler/file_shadow.py`).
- **Docs**: language reference, One-line blocks: the sentence "A compound statement cannot follow `;` …, as in Python." becomes the rule above, with the examples. Language tour, One-line blocks: one example. `differences_from_xonsh.toml`, the row on one-line blocks if it mentions `;`; `tools/gen_docs.py`.
- **Tests**: `tests/syntax/test_statement_start.py`: the six error rows (`x(); if a: y()` …) become accepted rows. `tests/syntax/test_nesting.py` and `tests/compiler/test_nested.py`: the examples above (plan and lowering), `x(); match v:` with its `case` block indented past `match`, `x(); @decorator` still an error. `tests/cases/modes.xo` run rows: `print(1); if True: print(2)` → `1`, `2`; `echo a; for i in range(2): print(i)` → `a`, `0`, `1`; `x = 0; while x < 2: x += 1; print(x)` → `1`, `2`. `tests/syntax/test_status.py`: `x(); if a:` is incomplete. A highlighting row and a completion row (`x(); for p in ps: p.na⇥`). Seeds 1–6.
- **Done**: the rows pass.

### [x] T44 Groups as stages of a pipeline

- **Concern**: `(echo a; echo b) | cat`, `make 2>&1 | { head; tail; }`, `{ echo header; cat f; } | less` are errors ("a group cannot be part of a pipeline"); so is an alias of several commands as a stage. Decision 203 says what to build: a group stage runs as a function-alias stage does (decisions 137, 176), in Xonsh's thread with the stage's streams, as a subshell. `! ( L )` and `! { L }`, "not implemented yet" today, come with it.
- **Do**:
  - Parser (`syntax/parser.py`, where "a group cannot be part of a pipeline" is raised): a group is an element of a pipeline joined by `|` or `|&`. Decision 8 is unchanged: a group in `p &` and `!(p)` stays an error. `! group`: the group's `Result`, inverted.
  - Lowering (`compiler/lower_u.py`): a group element is given to the runtime as for a group that is a whole pipeline, as one element of the pipeline (read how `_group`/`_run_group` in `runtime/semantics.py` receive it).
  - Runtime: `runtime/pipeline.Plan` turns a group element into a callable stage for the backend, as a function alias stage (`runtime/xonsh_aliases._Guarded`, `Threaded`, `pipeline._inherit`): its body runs in `subshell(backend)` (`{ L }` too, as bash runs every stage in a subshell), with the stage's descriptors through `Threaded`, its failure rules as a group's (language reference, Failure of a command). Its status is the status of its last list, in `pipestatus` at its place.
  - A list alias as a stage (`runtime/aliases.resolve`, the error of decision 135) is that group stage.
- **Docs**: language reference: Restrictions loses "A group is a whole pipeline…"; Subshells: "A group in a pipeline runs as a subshell, in a thread of the shell: a `cd` inside is seen by the commands started while it runs and undone when it ends." The grammar's `element` line and Operators `! p`. Aliases: a list alias as a stage. `differences_from_bash_and_zsh.md`: out of "Not built yet". `differences_from_xonsh.toml`, the rows on string aliases and subshell groups; `tools/gen_docs.py`.
- **Tests**: `tests/cases/chains.xo`, a section "groups as stages": `(echo a; echo b) | cat` → `a`, `b`; `{ echo a; echo b; } | tr a-z A-Z` → `A`, `B`; `echo x | (cat; echo y) | cat` → `x`, `y`; `(false) | cat; echo $?` → `0`, and with `shopt -s pipefail` → `1`; `x = $( (echo a) | cat )` → `'a'`; `(cd /tmp) | cat; pwd` and `{ cd /tmp; } | cat; pwd` print the directory of before; `! (false)` → status 0; `(echo a; echo b) |& cat 2>&1`; an alias `two='echo a; echo b'` in `two | cat`. Errors kept: `(a) &`, `!( (a) )`.
- **Done**: the rows pass; by hand, `{ echo header; ls; } | less` pages both.

### [x] T45 `Result.raw_out` and `.raw_err`: the captured bytes

- **Concern**: a `Result` gives only decoded text; binary output (`![gzip -c f |-o]`) needs the bytes. Decision 204: `raw_out` and `raw_err`, Xonsh's names.
- **Do** (one session):
  - `runtime/types.Result` stores the captured bytes (`_stdout`, `_stderr`: `bytes | None`); `out` and `err` decode them on each read with `convert.decode` (UTF-8, surrogate escapes, not stripped); `raw_out` and `raw_err` return them, with the same `NotCapturedError` messages. The constructor takes `out`/`err` as `str` (encoded with UTF-8 and surrogate escapes, for the tests and callers that have text) or `bytes`. `_key`, `__repr__`, `inverted` and `CommandError` (which passes text) follow.
  - `runtime/streams.TempFiles`: a `data(path) -> bytes` beside `text`; the plan that builds a `Result` (`runtime/pipeline.py`) reads bytes.
  - `$(…)` and `${ … }` stay `str`.
- **Docs**: language reference, Captured output to a Python value: "`.raw_out` and `.raw_err` are the bytes"; Capture flags' example list. Language tour, The result. `differences_from_xonsh.toml`, row "stdout / stderr": `.raw_out`, `.raw_err` (Xonsh has them too); `tools/gen_docs.py`.
- **Tests**: `tests/runtime/test_types.py`: rows for bytes and str construction, decoding, `NotCapturedError`. `tests/cases/capturing.xo`: `print(![printf '\xff' |-o].raw_out)` → `b'\xff'`; `print(repr(![printf '\xff' |-o].out))` → `'\udcff'`; `![true].raw_out` → the error with `-o`; `print(!(printf a).wait().raw_out)` → `b'a'`.
- **Done**: the rows pass.

### [x] T46 `Job.lines()` and `Job.chunks()`: a job's output while it runs

- **Concern**: a job's output is available only after `.wait()`; `for line in !(tail -f log).lines(): …` cannot be written. Decision 204: read the job's capture file (decision 2) while the job runs; no pipe. After T45.
- **Do**:
  - `runtime/types.Job`: `lines() -> Iterator[str]` and `chunks() -> Iterator[bytes]`, given by `semantics.start` (a callable the `Job` holds, as `finish`). The generator opens the stdout capture file of the plan, reads what is there (`os.read` of up to 64 KiB), and when nothing is new checks `proc.done`: not done, `time.sleep(0.01)` and read again; done, read to the end and stop. `chunks()` yields each read's bytes; `lines()` decodes (`convert.decode`) and yields each line without its `\n` (a last line without one at the end). At the end it calls `self.wait()`, which builds the `Result` and removes the files as today, and raises `CommandError` when the `Result` failed (as `$(…)`: its value is the output).
  - Closed early (`break`, an exception, ^C; the generator's `finally`): the job's processes get `SIGTERM` (`os.kill` on `proc.pids`, `ProcessLookupError` ignored), then `self.wait()`, and nothing is raised for that status.
  - One reader: a second call of `lines()`/`chunks()`, or one after `.wait()`, is a `RuntimeError` ("the job's output was read already: use `.wait().out`"). stdout not captured (`!(p |-O)`) is `NotCapturedError` with the hint "drop `-O`".
- **Docs**: language reference, Background: the two methods, with `for line in !(tail -f log).lines(): if "ready" in line: break` (the loop's `break` ends `tail`). Language tour, Capturing: one example. `differences_from_xonsh.toml`: a row "streaming a command's output" (Xonsh: iterating a `CommandPipeline`, `itercheck`); `tools/gen_docs.py`.
- **Tests**: `tests/cases/capturing.xo`: `for l in !(printf 'a\nb').lines(): print(l)` → `a`, `b`; `print(b"".join(!(printf ab).chunks()))` → `b'ab'`; lines arrive before the end: a job `sh -c 'echo a; sleep 2; echo b'` whose first line is read in under 1 s (`time.monotonic()`); `break` after the first line of `sh -c 'echo a; sleep 30'` returns at once and the job is done; `!(false).lines()` exhausted → `CommandError`; a second `lines()` → `RuntimeError`; `!(echo a |-O).lines()` → the error.
- **Done**: the rows pass; no `sleep` process is left after the `break` row.

### [x] T47 `Result.parse()`: structured values through jc

- **Concern**: the PO wants structured values from command output with [jc](https://kellyjonbrazil.github.io/jc/) (`res.outval`?). Decision 204: a method `Result.parse(parser=None)`, jc optional. After T45.
- **Do**:
  - `runtime/types.Result`: a field `argv: tuple[str, ...] = ()`, the argv of the pipeline's last command after aliases are resolved, set where the `Result` is built (`runtime/pipeline.py`). `parse(parser: str | None = None) -> object` reads `self.out` (so an uncaptured stdout is `NotCapturedError`) and calls `xoxo.runtime.jc_parse.parse(text, argv, parser)`, imported inside the method.
  - `src/xoxo/runtime/jc_parse.py` (jc only here, imported on first use; `tests/test_layers.py` rule and table): `parse(text, argv, parser)`: with `parser`, `jc.parse(parser, text, quiet=True)`; without, the parser jc's magic syntax picks for `argv` (read `jc/cli.py`'s magic rule and follow it: the argv's first word, `os.path.basename`, then one or two more words against each parser's `info.magic_commands`), and `LookupError(f"no jc parser for `{shown}`: name one: `.parse(\"…\")`")` when none. jc missing: `ModuleNotFoundError("`.parse()` needs jc: install the package `jc` in xoxo's environment")`.
  - `pyproject.toml`: an optional extra `jc = ["jc>=1.25"]`, and `jc` in the dev group for the tests.
- **Docs**: language reference, Captured output to a Python value: `.parse()`, examples `![ls -l |-o].parse()` and `![cat /etc/hosts |-o].parse("hosts")`. Language tour, The result. `config.md`, Libraries at the prompt: installing jc. `differences_from_xonsh.toml`: a row (Xonsh: none built in); `tools/gen_docs.py`.
- **Tests**: `tests/runtime/test_jc_parse.py`: magic on `("env",)`, on a path `("/usr/bin/env",)`, on a two-word magic command jc knows (`git log` or one from `magic_commands`), an explicit parser, no parser → `LookupError`, a fake missing jc (`monkeypatch.setitem(sys.modules, "jc", None)`) → the message. `tests/cases/capturing.xo`: `print(![env -i A=1 env |-o].parse())` → what jc's `env` parser gives for `A=1` (check and write it); an alias `e='env -i A=1 env'` → the same (resolved argv).
- **Done**: the rows pass.

### [x] T48 Flaky: `tests/e2e/test_lsp.py::test_prepare_rename_and_rename`

- **Concern**: it hangs past the 240 s guard in its second session (`rename_session`), under load only: twice in three full runs (3.13 and 3.14), once in five and six runs of `tests/e2e/test_lsp.py -n 8` beside 8 busy CPUs, before T37 too (T37 review, 2026-12-10). Suspects: the waits with no timeout in the session helpers (`start_io`, `shutdown_async`, `stop`) or the server's jedi job.
- **Do**: first make the hang say where it is: every wait of the helpers gets `asyncio.wait_for` (as the session at line ~476 does for `shutdown_async`), and on a timeout the test fails with the server's stderr and the step that timed out, then kills the server. Reproduce with the file in a loop under load (Conventions, Flaky tests), read which step times out, fix the cause in the server or the test (xoxo-testing, Flaky rows). If the cause is outside xoxo (pygls), report it and keep the timeouts with a comment naming it.
- **Done**: the row passes 20 loops of `tests/e2e/test_lsp.py -n 8` beside a full `tools/test.py -n auto`; the commit body names the cause.

### Review fixes (T38–T48)

- [x] R1 A group stage's lists are checked as a group's
  - What: `lower_u._stage` checks every list but the last whatever the statement does, so a stage of a tested or used pipeline still raises: `r = ![(echo a; false; echo b) | cat]` prints the `false: exit status 1` error and skips `b`, while `r = ![(echo a; false; echo b)]` runs `b` silently. The language reference (Failure of a command) says a group's lists "are checked as the statement that holds the group is", and Subshells says a stage's list fails it "as in a group". Pass the pipeline's `checked` down to `_stage` (from `_pipeline`/`feed` through `_pipeline_args` and `_cmd`), as `_subshell` takes it: checked, the lists but the last get `O.check`; not checked, none do. The last list only sets the status, as now. In the reference's Subshells paragraph, say it in those words ("its lists but the last are checked as a group's").
  - Where: `src/xoxo/compiler/lower_u.py`, `docs/language_reference.md` (Subshells).
  - Done: `tests/cases/chains.xo` rows: `r = ![(echo a; false; echo b) | cat]` prints `a`, `b` and no error; `(false; echo in) | cat && echo t` prints `in`, `t` (the operand is tested, as the reference's `(false; echo in) || echo x`); the existing `(a; b) | c` golden is unchanged, and a golden for `r = ![(a; b) | c]` shows no `O.check` in the stage.
- [x] R2 ^C ends the commands a thread stage started
  - What: `(sleep 20; echo no) | cat` at the prompt, then ^C: the prompt comes back but `sleep 20` runs on, and when it ends the stage's `echo` fails over the next prompt (`xoxo: /dev/fd/8: unable to open file`). The same with a function alias stage (`def f(): $ sleep 20; $ echo no`, `aliases["f"] = f`, `f | cat`), so it predates T44, which makes it common. Cause, seen in `ps`: the commands started in a stage's thread are in xoxo's own process group (Xonsh's `CommandPipeline.__init__` gives them `os.getpgid(0)` off the main thread, to keep the terminal with `less`: xonsh issue 4277), while the terminal's foreground group is the pipeline's (`cat`'s), so ^C never reaches them; Xonsh's `_signal_pipeline` docstring assumes xoxo's group is the foreground one. Build: the backend records the processes started while `aliases.THREADED` is set, per foreground pipeline, and when that pipeline's wait is interrupted (^C: find where `XonshBackend`/`xonsh_jobtable` see it) sends them `SIGINT`; the stage's next checked statement then fails and the stage ends. Keep the process group as it is (issue 4277). If this needs a change of design (another process group, a Xonsh patch), stop and report.
  - Where: `src/xoxo/runtime/xonsh_backend.py` (and `xonsh_jobtable.py` or `xonsh_aliases.py` as the wait needs).
  - Done: a `tests/e2e/test_pty.py` row: `(sleep 30; echo no) | cat`, ^C, then the prompt returns within 2 s, no `sleep 30` is left (`pgrep -f 'sleep 30'` on the test's own marker, e.g. `sleep 30.5`) and `no` never prints; the same row with a function alias stage. Checked in a loop under load (Conventions, Flaky tests) since it is a pty row.
- [x] R3 Flaky: a stage's `print` reaches the terminal (`aliases.xo:239`, `g | g2 | cat`)
  - What: under load, 1 run in 25 of `tools/test.py -n 8 tests/e2e/test_scripts.py -k aliases.xo` beside a full run gave `g got hi` on the script's stdout: the first stage's `print`, after its `$(echo hi)`, went to the process's stdout instead of the pipe to `g2`. Two function-alias stages each run a capture in their thread (decision 176: `Threaded.point` and its undo, Xonsh's per-thread `sys.stdout` dispatch). Suspect: a capture's undo in one thread restores a shared or stale target while the other thread points its own (read `xonsh_aliases` where `point` is built and Xonsh's `redirect_stdout` dispatcher). From T36.8, not this unit; kept here because the unit's suite must pass.
  - Where: `src/xoxo/runtime/xonsh_aliases.py` (and `streams.py` if the capture's undo is there).
  - Done: the cause named in the commit body; the row passes 40 loops of that command beside a full `tools/test.py -n auto` (Conventions, Flaky tests).
- [ ] R4 T48's flake is not fixed: the LSP server does not exit after `exit` under load
  - What: in the round-1 check, `tests/e2e/test_lsp.py -n 8` beside a full run failed `test_prepare_rename_and_rename` 2 in 12 loops on 3.13, and 2 in 8 on 3.14 after a first fix. (a) 3.13: `rename_session` got the server's error "jedi gave no answer" (jedi past `config.completion_timeout`, 2 s) and took it as the answer, where the other jedi rows return None and ask again; fixed in the round-2 commit (it returns None on that message). (b) Then 3.14: `stop()` timed out (T48's 10 s bound in `LanguageClient.stop`, `tests/e2e/test_lsp.py`): after `shutdown` and `exit` the server process had not ended. That is T48's original hang (240 s in `rename_session`), which T48's bounds now turn into a TimeoutError. Suspects: pygls's `lsp_exit` calls `sys.exit` on the loop, which joins pygls's non-daemon `ThreadPoolExecutor` workers, where every `@server.thread()` handler runs (rename, prepare-rename, the compile checks of `CheckScheduler`?); one of them blocked or slow under load holds the exit. Find which (the server's stderr and a `faulthandler.dump_traceback_later` in the server under the test, or `py-spy dump` on the stuck pid), fix it in the server (a server must exit promptly on `exit`), keep the test's bounds.
  - Where: `src/xoxo/lsp/server.py` (and `lsp/python.py` if a handler waits unbounded), `tests/e2e/test_lsp.py`.
  - Done: the cause named in the commit body; `tests/e2e/test_lsp.py -n 8` passes 20 loops beside a full `tools/test.py -n auto`, on 3.13 and 3.14 (T48's criterion).


## Wish list part 2

To design and do only if it betters the project, ux+code. wishes can be split into multiple tasks.


in docs (including dif from xonsh.toml), in markdown tables, when long text / multiple ideas in a cell, add <br> so it displays better rendered without breaking the mkd. in a table with many long cells, consider rewriting the tbl as formatted <table>, in a way readable by a human.
you can use very shrt formatting such as <b> in table contents if github doesn't render mkd inside html.



a tutorial mode, or maybe just bits of help in the repl, like "<tbd> for keys" etc ? basically make it user-friendlier. has to work with and without a custom prompt like starship.

