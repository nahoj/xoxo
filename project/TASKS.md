# xoxo build plan

The history of done tasks and milestone reviews is in git: `git show eb8d8bb:TASKS.md`
(the last commit before this cut). Lessons learned are in `project/skills/` (one note per kind of work).

Reference: `ARCHITECTURE.md` (cited as "A§n"). Language: `SPEC.md` (cited as "S§n").

## State

- M1–M17 are done and reviewed (the MVP is complete since M7). M17 was reviewed on
  2026-11-22 and accepted; its fixes are T18.0a–b.
- Next: T18.0a–b, then stop (the PO's goal for this run). M18's scope beyond the fixes
  is the direction session's.
- Waiting on the PO, so not taken: decisions 85, 67, 68 and `uv run python tools/gen_docs.py
  --pending`.
- Loop: implementer sessions, one commit per task, then a review.

## Conventions for implementers

- **Commands** (from the repo root; `uv run tools/test.py` takes the same arguments as
  `uv run pytest` and runs it in the sandbox: prefer it, AGENTS.md):
  - `uv sync`: create or refresh `.venv`
  - `uv run pytest -n auto`: tests in parallel with `pytest-xdist` (excludes `perf`; about
    80 s instead of 137 s on 8 cores); `uv run pytest`: the same serially, for debugging
    a failure that may depend on the order or the load
  - `uv run pytest -m perf`: latency budgets, always serial (`-n` with `-m perf` is
    refused by `tests/conftest.py`: other workers' load would make the budgets noise)
  - seeds 1–6: `uv run pytest -n auto --hypothesis-seed=N tests/syntax tests/completion
    tests/compiler` (the seed reaches every worker)
  - `uv run ruff check --fix && uv run ruff format`: lint and format
  - `uv run mypy src`: type check (strict)
  - all four must pass before a commit. `-m perf` must pass before a commit that
    touches a budgeted path (scanner, completion, lexer, jedi provider) and in the last
    task of a milestone (M8 review: it is not run for every task).
- **One commit per task.** Message: `T<id>: <title>`, a blank line, optionally a short
  body, then `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`. Tick the task's
  checkbox in this file in the same commit.
- **ARCHITECTURE.md is the reference.** If a task shows that it is wrong, ambiguous or
  incomplete, stop and report (what, where, options you see). Do not improvise a design.
- **Scope.** Do only what the task says. A construct the task does not cover is a
  diagnostic "not implemented yet", never a different reading (A§1 principle 5).
- **Clean code.** One concern per module as in A§5.3; respect the import rules of A§5.2
  (`tests/test_layers.py` enforces them). When a change does not fit the current
  structure, restructure instead of piling on. Type every public function.
- **Python versions.** 3.13 and 3.14 (decision 6). `-m perf` runs on 3.14 only. The
  last task of a milestone and its review also run the suite on 3.13, in the sandbox:
  `UV_PROJECT_ENVIRONMENT=.venv-py313 uv run --python 3.13 tools/test.py -n auto`
  (a venv under `/tmp` is hidden by the sandbox; a bare `pytest` fails at teardown when
  the PO's own xoxo session writes its history meanwhile).
- **Parallel tests.** Parametrize ids must not depend on the hash seed (no `repr` of a
  set: sort it), or xdist's workers collect different tests. A test that fails only
  under `-n` is fixed; if it cannot be, pin it with `@pytest.mark.xdist_group("name")`
  and write the reason next to it (the config would need `--dist loadgroup`).
- **Tests first-class.** Table-driven, one row per behaviour (A§15). No test may touch
  the user's xonsh or xoxo configuration: the autouse session fixture `isolated_home`
  sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a
  test starts, and a session check fails the run if the real home's xoxo directories
  changed.


## Milestones

| | Milestone | Goal | Exit criteria |
|---|---|---|---|
| M15 (met, reviewed 2026-11-21) | Bash habits, braces | T15.0a–e (the M14 review's fixes); brace expansion and globs (T15.1–T15.7); brace completion (T15.8–T15.9, A§13.10). | The T15.0 rows pass; `for f in *` ⏎ `do` ⏎ `echo $f` ⏎ `done` and `if [ -f x ]` ⏎ `then` … in `xoxo -c` get the bash-form message and hint; `echo $(( 1 + 2 ))` gets the arithmetic message and hint (a scanner error since T15.4); a ResourceWarning shows in the warnings summary (pyproject) and none is left; in a directory with `src/common/`, `src/compiler/` and `src/main.py`, `xoxo --complete 'ls src/{co'` offers `common/` and `compiler/` and `ls src/{common,ma` gives `ls src/{common,main.py` (no space), `ls {a,b}/x` gives the closed-group marker, and Tab does the same in the REPL; row 52 is no longer a "later" row; `-m perf` passes (F1, F2 with their brace rows); ten runs of `pytest -n auto` in a row with no failure and no warnings summary; the suite on 3.13. |
| M16 (met but one, reviewed 2026-11-22) | `@.`, after the M15 fixes | T16.0a–c (the M15 review's fixes: a dotted literal group in completion, one `_value_start`, a lone `for`/`while` header at the prompt); T16.1 (`@.`, decision 119). | The T16.0 rows pass; `xoxo --complete 'ls {..}/s'` is a plain word (prefix `{..}/s`, no marker, as the runtime reads it); `for f in *` alone in `xoxo -c` gets the `for` message and hint; T16.1's Done list; `-m perf` passes; ten runs of `pytest -n auto` in a row with no failure and no warnings summary; the suite on 3.13. |
| M17 (met, reviewed 2026-11-22) | The M16 fixes, decisions 105 and 97 | T17.0a–g (the M16 review's fixes: `match @.…`, the `@.imp` proxy, `@.env`'s `KeyError`, the slots' meta, three flaky rows); T17.1 (decision 105 widened: Python words in a nested `$ ` command); T17.2 (decision 97: Alt+Enter runs, Shift+Enter is a newline). | The T17.0 rows pass; `match @.env.get('X'):` ⏎ `case None: …` runs in a script; `@.imp.sys.x = 1` sets `sys.x`; `xoxo -c 'print(@.env["NOPE_X"])'` shows no xonsh frame; `x = @.⇥` shows `property` for the three; the probe of T17.0f passes three runs; `-m perf` passes; ten runs of `pytest -n auto` in a row with no failure and no warnings summary; the suite on 3.13. |
| M18 | The M17 fixes, then the direction session's | T18.0a (an environment read from a thread uses xonsh's cached copy), T18.0b (the modifyOtherKeys rows run a command, a real pipe). | The T18.0 rows pass; `env_str` from a thread with the copy built calls no detyper; `-m perf` passes; ten runs of `pytest -n auto` in a row with no failure and no warnings summary; the suite on 3.13. |

## Open, waiting on a PO decision

None. T12.3b is dropped: the PO chose decision 103 (b) on 2026-11-22.

### T12.3b (dropped) (only if the PO answers decision 103 (a)): blocks shallower than their header's column

- **Concern**: decision 103 (a): the block after a line that ends with a header colon
  may be indented by any amount past the line (M9's rule), so `with open(p) as fh: for
  line in fh:` ⏎ `    n += 1` runs again.
- **Files**: `src/xoxo/syntax/nesting.py`, `src/xoxo/syntax/nodes.py` (a prefix piece),
  `src/xoxo/compiler/prewrite.py`, `src/xoxo/syntax/status.py`, the tests of T12.3 and
  T12.4, SPEC §2 and §10, A§8.1, §9.2, §12, decision 103.
- **Start**: T12.3 (and T12.4 if done).
- **Done**: E3 removed; every line of such a block (from its first line to the first
  line narrower than it) gets a prefix of (column + 1) tabs, plus the prefixes of the
  shallow blocks around it, so Python's widths and its consistency check both see it
  past its header (A§9.2 "Until T12.3"); `continuation_indent` back to the line's
  indentation plus four; the rows of E3 become runs; the collapse property and the
  golden rows pass; SPEC's `with … for line in fh:` example back to four spaces, with a
  sentence that a loop's `else` by column needs its block past the loop's column.


## M15 — Next (the direction session's)

- [x] T15.0a M14 review fixes: bash forms over two lines, and a multi-line `case`
- [x] T15.0b M14 review fixes: `$(( 1 + 2 ))` with blanks gets the arithmetic hint (dropped: T15.4, decision 111, makes `$((` a scanner error)
- [x] T15.0c M14 review fixes: `for ((…))` and `select`
- [x] T15.0d M14 review fixes: one pty driver in `tests/e2e/test_pty.py`
- [x] T15.0e M14 review fixes: ResourceWarnings show, and the six are gone
- [x] T15.1 Brace expansion (decision 109)
- [x] T15.2 A "did you mean" hint for a brace-expanded glob with no match
- [x] T15.3 A brace-expanded glob with no match is literal when another matches
- [x] T15.4 What the comparison with OSH decided (decisions 110–114)
- [x] T15.5 The builtins in one place (decision 115)
- [x] T15.6 `failglob` (decision 116)
- [x] T15.7 `shopt` (decision 117)
- [x] T15.8 Brace completion: the alternative at the cursor
- [x] T15.9 Brace completion: paths and insertion, end to end

Reviewed 2026-11-21 (Opus): accepted. Ten runs of the suite in a row clean (5635 passed,
1 skipped, 3 xfailed, no warnings summary); `-m perf` 42/42; the 3.13 suite and seeds 1–6
pass; every exit criterion met (the REPL's marker is the toolbar: scenario 11, the PO's).
Deviations accepted (A§13.1, §13.10, §11): `CmdArg.home` instead of a flag on `Word`;
insertion from the alternative's start; `_condition` needs a single bracket; `*)` is a
`case` pattern; TMPDIR under `tmp_path/tmp` in the pty rows. The review switched the
`--complete` brace row from a fake command to `ls` (the criteria's words), added a
`$x{a,b}` bullet to `docs/differences_from_bash.md`, and let `tools/test.py` run a uv
interpreter reached through a link, so the 3.13 suite runs in the sandbox (Conventions;
the ERRORs that T15.9 saw were the real-home guard and the PO's open xoxo, A§20).

The direction session after the M14 review planned M15; T15.0b is done (dropped), so its notes are gone.
T15.0a and T15.0c touch
`compiler/bash_forms.py` (do them in this order, one session); T15.0b and T15.0c touch
`runtime/notfound.py` (T15.0c after T15.0b); T15.0d and T15.0e are tests only and
independent. No task touches `syntax/` or a budgeted path: no seeds, `-m perf` in the
last task of the session only. A§11 "Bash forms" holds the rules; its "Left by M14"
paragraph lists these gaps, and each task turns its sentence into "built".

### T15.0a M14 review fixes: bash forms over two lines, and a multi-line `case`

- **Concern**: `compiler.bash_forms.explain` reads only the line that holds the error,
  so bash's other layout keeps Python's message: `for f in *` ⏎ `do` ⏎ `echo $f` ⏎
  `done` ("invalid syntax", at the end of line 1), `if [ -f x ]` ⏎ `then` ⏎ `echo y` ⏎
  `fi` ("invalid syntax. Perhaps you forgot a comma?"), `while read l` ⏎ `do` …
  ("expected ':'"); and `case $x in` ⏎ `  fast) ls;;` ⏎ `esac` keeps the scanner's
  "unmatched `)`" on line 2. At the prompt, `if [ -f x ]` ⏎ alone gets the "comma"
  message too.
- **Files**: `src/xoxo/compiler/bash_forms.py`, `tests/compiler/test_bash_forms.py`,
  `ARCHITECTURE.md` (§11 "Bash forms": the "Left by M14" sentence on two lines and
  `case` becomes built; the table's `for`/`while`/`if`/`case` rows name the layout).
- **Start**: M14 review.
- **Done**:
  1. Next line. When the error's line is a `for NAME in …`, `while …`, `if …` or `elif
     …` header with no top-level header colon (`_header_colon`) and no `; do`/`; then`,
     and the next non-blank line of `error.src` (stripped) is `do`/`then`, or starts
     with `do `/`then ` or `do;`/`then;`: the same message as the one-line row. Hint as
     the one-line row: `for` takes its first command from the rest of the `do` line, or
     `…` when that rest is empty; `while`/`if`/`elif` take the condition of the header
     line (`_condition`). The error's span is kept. Only the one next non-blank line is
     read; a `for`/`while` with `do` farther down is left alone.
  2. `if`/`elif`/`while` alone: a header line whose condition is `[ … ]` or `[[ … ]]`
     (the shape `_condition` already reads: the bracket, a blank, …, a blank, the
     bracket; nothing after it but blanks) with no top-level colon: the `if`/`while`
     row's message and hint, with no `then`/`do` needed (the prompt's case). `if [a,
     b]:`, `if [x]` and `while [ x ] :` stay Python's (a colon, or no blanks inside).
  3. `case` above. When the error's line, stripped, starts with a pattern
     (`_case`'s pattern regex: an optional `(`, a word, `)`), and a line above it in
     `error.src` starts (stripped) with `case WORD in` with no line between them that is
     `esac` (stripped): the `case` row's message, at the error's span, with that line's
     word and this line's pattern as the hint's label. At most 50 lines up.
  4. Rows in `test_bash_forms.py`, two inputs each (a script's top level, and inside a
     block or after another statement): `for f in *` ⏎ `do` ⏎ `  echo $f` ⏎ `done`
     (hint `for f in …: $ …`), `for f in *` ⏎ `do echo $f; done` (hint `for f in …: $
     echo @(f)`), `while read l` ⏎ `do`, `if [ -f x ]` ⏎ `then`, `if grep -q a f` ⏎
     `then`, `if [ -f x ]` alone, `while [[ -n $x ]]` alone, the multi-line `case`.
     Near misses (keep their report): `for f in fs` ⏎ `x = 1` (Python's "expected
     ':'"), `if [a, b]` alone (Python's), `if x` ⏎ `thence()` (Python's: `thence` is
     not `then`), a `print(1))` line under a `case … esac` that is closed above it (the scanner's
     message). The existing rows unchanged.
  5. Every new row once by hand in `xoxo -c` (temp home). Ruff, mypy, the suite.
- **Refs**: A§11 "Bash forms"; T14.1; the M14 review.
- **Pitfalls**: read only `error.src`, never the scanner or Python's message. Do not
  touch `syntax/`. A valid line never reaches `explain`; a wrong hint is worse than
  none, so a look-ahead or look-back that finds anything else returns `error`.

### T15.0c M14 review fixes: `for ((…))` and `select`

- **Concern**: `for (( i=0; i<3; i++ )); do echo $i; done` gets Python's "invalid
  syntax. Maybe you meant '==' or ':=' instead of '='?"; `select x in a b; do …; done`
  gets `select: command not found` with no hint. The M14 plan named `select`; A§11's
  table has neither.
- **Files**: `src/xoxo/compiler/bash_forms.py`, `src/xoxo/runtime/notfound.py`, their
  two test files, `ARCHITECTURE.md` (§11's table: two rows).
- **Start**: after T15.0a and T15.0b.
- **Done**:
  1. `bash_forms`: a statement starting `for ((` (blanks allowed) whose line has a
     top-level `; do` after the closing `))`, or whose next non-blank line is `do`
     (T15.0a's rule): the `for` row's message, hint `for NAME in range(…): …` with the
     name from `(( NAME=` (else `i`).
  2. `notfound._HINTS["select"]`: "no `select`: print the choices, then `input()`".
  3. Rows (two inputs for the `for ((`; one not-found row), and near misses: `for (x)
     in y: pass` (Python's), a command named `select` bound in the namespace (the
     bare-name rule wins, as for `export`).
  4. Ruff, mypy, the suite; by hand in `xoxo -c` once.
- **Refs**: A§11 "Bash forms".
- **Pitfalls**: as T15.0a.

### T15.0d M14 review fixes: one pty driver in `tests/e2e/test_pty.py`

- **Concern**: T14.3's `_typed` re-implements `_drive`'s loop (wait for a prompt, quiet
  for 0.5 s, answer the cursor request, send the next step) with a quiet-after-^D end,
  and the pty rows build the same temp home (`state`, `temp`, `STATE_VARS`, `HOME`,
  `TMPDIR`, `TERM`) three times.
- **Files**: `tests/e2e/test_pty.py`.
- **Start**: M14 review; independent.
- **Done**:
  1. One `_pty_env(tmp_path) -> tuple[Path, dict[str, str]]` (the home and the env)
     used by every row that builds that env.
  2. `_drive(fd, steps, *, drain_after: float = 0.0) -> str` returns everything shown,
     ANSI removed; with `drain_after` it then reads until the terminal has been quiet
     that long (the `_typed` end). `_typed` becomes `_pty_env`, spawn, `_drive(…,
     drain_after=1.0)` and the cleanup; the atuin row keeps its own wait for `atuin`.
  3. The pty rows pass ten times in a row (a shell loop of `uv run pytest -n 4
     tests/e2e/test_pty.py`), and the suite.
  4. Ruff, mypy.
- **Refs**: the M14 review; Conventions ("When a change does not fit the current
  structure, restructure").
- **Pitfalls**: no change to what a row asserts; no new sleep.

### T15.0e M14 review fixes: ResourceWarnings show, and the six are gone

- **Concern**: Python hides `ResourceWarning` by default, so "no warnings summary"
  says nothing about leaks. Under `-W default::ResourceWarning` the suite shows six:
  `tests/e2e/test_scripts.py` `test_ctrl_c_kills_the_script_with_sigint_and_leaves_no_temp_dir[stdin]`
  (`in.xo` opened and never closed), `test_a_script_killed_by_a_signal_leaves_no_temp_dir[TERM-15]`
  and `[HUP-1]` (`shell.stderr`, a `PIPE`, read and never closed), `tests/backend/test_xonsh_compat.py`
  `test_proc_untraced_waitpid_signature_and_lock` (`subprocess.Popen(["true"])` never
  waited), and two rows of `test_xonsh_refuses_what_the_parser_refuses` (xonsh opens
  `/dev/null` and then refuses the command: xonsh's leak).
- **Files**: `pyproject.toml` (`filterwarnings`), the two test files.
- **Start**: M14 review; independent.
- **Done**:
  1. `filterwarnings` gains `"default::ResourceWarning"`, so a leak shows in the
     warnings summary that every ten-run criterion already forbids. (Not `error`: a
     leak found by the garbage collector is reported away from its test.)
  2. Close the file and `shell.stderr` in the two `test_scripts.py` rows (`with`, or
     in the `finally`), and wait for the `Popen` in the compat row. The two xonsh
     rows: `@pytest.mark.filterwarnings("ignore::ResourceWarning")` with a comment
     naming xonsh's refusal path (it is xonsh's file, not xoxo's; the row is there to
     see xonsh refuse).
  3. The suite: no warnings summary. A ResourceWarning that then shows from `src/`
     (`PYTHONTRACEMALLOC=20` names the opener): stop and report.
  4. Ruff, mypy.
- **Refs**: the M14 review.
- **Pitfalls**: do not filter `ResourceWarning` globally beyond the two xonsh rows.

### T15.2 A "did you mean" hint for a brace-expanded glob with no match

- **Concern**: `ls *.{py,md}` with `.py` files and no `.md` file is an error (SPEC
  §5.3, kept by the PO, 2026-11-20); it should say which alternatives matched.
- **Files**: `runtime/types.py` (`ExpansionError.hint`), `runtime/expand.py`,
  `shell/errors.py`, tests (`test_expand.py`, `test_errors.py`, `e2e/test_scripts.py`),
  SPEC §5.3, ARCHITECTURE §17 row 109, `docs/language.md`.
- **Start**: T15.1.
- **Done**:
  1. `ExpansionError(message, hint=None)`; `str(error)` stays the message. `report()`
     prints `hint: …` under the `xoxo: …` line (the format of the syntax errors).
  2. In a word with braces, a "no match" error gets the hint ``did you mean `W W`?``:
     the other words that hold a glob and match, as typed, in order. Globbing the
     others happens on the error path only. No match, no brace, or a matching word
     with a part that has no typed form (`$X`, `$(…)`, a `'` in quoted text): no
     hint. Quoted text is shown in single quotes unless plain.
  3. Rows in the three test files; docs; the follow-up removed.
- **Refs**: T15.1; A§17 decision 109 (d).
- **Pitfalls**: the success path is untouched; no decision number in code or tests.

### T15.3 A brace-expanded glob with no match is literal when another matches

- **Concern**: the PO changed their mind (2026-11-20): `ls *.{md,py}` with `a.py`
  and no `.md` file runs `ls '*.md' a.py`, as bash and xonsh do; so does `*.{zz,yy}`
  with no match at all (later rule change, same day). Supersedes the hint of T15.2.
- **Files**: `runtime/expand.py`, `runtime/types.py`, `shell/errors.py`, tests,
  SPEC §5.3, ARCHITECTURE §17 row 109, `docs/language.md`,
  `docs/differences_from_bash.md`.
- **Start**: T15.2.
- **Done**:
  1. In a word with braces, a glob alternative with no match is passed as typed, even
     when none matches. Words with no braces: unchanged (no match is an error).
  2. The T15.2 hint is gone (`_did_you_mean`, `_typed`, `ExpansionError.hint` and its
     line in `report()`; nothing else used them) with its tests.
  3. Unit and e2e rows: partial match, all unmatched, nested and multiple braces,
     order of the alternatives; docs.
- **Refs**: T15.2; A§17 decision 109 (d).
- **Pitfalls**: the words without braces stay on the strict path; no decision number
  in code or tests.

### T15.4 What the comparison with OSH decided

- **Concern**: `notes`; the PO took its candidates
  1, 2, 3, 5, 6 and 8 (2026-11-20) and refused 4 and 7.
- **Done** (decisions 110–114): an unknown `~user` is an error; `$((` is a scanner error
  (T15.0b dropped); a source that is not UTF-8 is one line and status 2; the NameError of
  an extended glob has a hint; `command` (`-v`, `-V`, and a name with no alias in the
  way), with `Proc.not_found_name`; `tests/e2e/test_osh_rows.py` pins the rows of the
  study; the `xoxo` e2e fixture moved to `tests/e2e/conftest.py`.
- **Not done**: the empty-string command name still shows xonsh's line (candidate 4,
  refused); `pipefail`'s default stays open (candidate 7, refused).

### T15.5 The builtins in one place

- **Concern**: xoxo's own commands (`cd` wrapped, `jobs`, `fg`, `bg`, `source`, `command`)
  were in `xonsh_backend.py` (about 290 of its 542 lines), `runtime/jobs.py` and
  `shell/execute.py`, and the backend started processes and defined commands.
- **Done** (decision 115, no behaviour change): `runtime/xonsh_builtins.py` (`Builtins`:
  installs them, lists them in its docstring), `runtime/xonsh_jobtable.py` (the job table
  helpers, shared with the backend), `runtime/command_builtin.py` (the rules of `command`,
  stdlib only, with its own unit tests); `xonsh_backend.py` is 253 lines. `tests/test_layers.py`
  closes the seam on the two new xonsh importers (`RESTRICTED` takes several owners).
- **Not done**: `source`'s runner stays `shell.execute.source_file` (it needs the
  session: injected through `define_source`); no registry for xonsh's own aliases.

### T15.6 `failglob`: a glob with no match is an error, or passed as typed

- **Concern**: the PO (2026-11-20, default settled 2026-11-21): an option between the
  error and bash's default, the error by default; in a word with braces a glob with no
  match is dropped and the word fails only when none matches.
- **Done** (decision 116): `config.failglob` (default `True`), read live through
  `Session.options`; `expand_word` collects each alternative's matches and decides
  once per word. Unit rows for both modes, e2e rows (`test_scripts.py`,
  `test_osh_rows.py`) switch the option off in the script; SPEC §5.3, `docs/`,
  `examples/rc.xo`.
- **Not done**: `nullglob` and `pipefail` stay later; no `shopt`/`set -o` builtin
  (`shopt`: T15.7).

### T15.7 `shopt`: the boolean settings as a command

- **Concern**: the PO (2026-11-21): bash's `shopt` as a shortcut for `config` at the
  prompt; `highlight` live, `atuin` refused after `rc.xo`.
- **Done** (decision 117): `shell.shopt.Shopt` (`-s`, `-u`, `-q`, `-p`, bash's words and
  statuses) over the `bool` fields of `Config`, defined by `start_session` through the
  new `Backend.define_builtin` (`Builtins.define_builtin`: `command shopt` runs it);
  `XoxoLexer` reads `config.highlight` at each render and in `invalidation_hash`, and
  the REPL always installs it. Unit rows (`tests/shell/test_shopt.py`, the lexer), a
  backend row, e2e rows in `test_scripts.py`; SPEC §13, `docs/`, `examples/rc.xo`.
- **Not done**: no `set -o` (decision 117); `atuin` is not live; `nullglob`, `pipefail`
  stay later and will be `shopt` names. Not checked in a real terminal.

### T15.8 Brace completion: the alternative at the cursor

- **Concern**: the author asked for brace completion in M15. Tab in a brace word gives
  nothing today (`ls src/{co⇥`, `cp src/{main.py,ut⇥`): the word goes to the paths
  as `src/{co`. A§13.10 holds the rules; this task is the analysis side.
- **Files**: a new `src/xoxo/completion/braces.py` (A§5.3: stdlib and `syntax.tokens`
  only; it does not import `bracex`), `completion/contexts.py` (`CmdArg.brace_head`),
  `completion/analyze.py` (`_argument`), `completion/routes.py` (`arg_route`),
  `tests/completion/contexts.py` (rows), `tests/completion/test_routes.py`, a new
  `tests/completion/test_braces.py`.
- **Start**: T15.7 (M15's open tasks are done); before T15.9.
- **Done**:
  1. `braces.alternative(text, tokens, cursor)` reads the `W_TEXT` tokens of the word
     at the cursor by A§13.10 "The alternative at the cursor" and returns `None` (no
     open `{`, and no closed brace group left in the path), `Closed` (a closed brace
     group left in the path: one with a `,` or `..` at its own level), or
     `Alternative(kept_parts, alt_start)`: which pieces of the word's text the path
     keeps and the buffer offset where the current alternative starts. Only words
     whose `W_TEXT` holds a `{` are read (a `"{" in` test first).
  2. `Analyzer._argument`: for an `Alternative`, a `CmdArg` whose `prefix` is the path
     (decoded, or source text when the kept text has a substitution, as `_typed` does
     for a word), `span` is `Span(alt_start, cursor)`, `brace_head` the length of the
     kept text before the current alternative, `value_start` and `value_tilde` computed
     on the path (`--include={src,te` → 10) and `word.tilde` set when the path starts
     with an unquoted `~`; `argv[-1]` stays the word as typed. For `Closed`:
     ``Nothing("paths: not completed after a closed `{…}`")``. `CmdName`, `Redir`,
     `EnvAssignVal`, `User` unchanged.
  3. `arg_route`: `cd`/`pushd` first as today, then a brace alternative → `PATHS`,
     before the carapace test.
  4. Rows (`tests/completion/contexts.py`, in the main table, row number "52"): row 52
     leaves `LATER` with its expected context; `ls src/{co`, `cp src/{main.py,ut`,
     `ls {co`, `ls {`, `a{x,b{c,d`, `--include={src,te`, `ls {~/D`, `ls $HOME/{Do`
     (source text), `ls {a,b}/fo` and `ls x{1..3}y{a,` (the marker), `ls {a{1,2},b`
     (the left-behind group does not count), `find . -exec rm {} ` and `ls {x}/` (plain
     words, as today), `ls 'src/{co'`, `ls src/\{co`, `ls "{a,b` (no brace), `cat >{a`
     and `X={a ls` (unchanged), `echo $(ls src/{co` (the inner command), and one with
     the text after the cursor (`ls src/{co⇥}`: P8, the same context). Route rows: a
     brace alternative of a command carapace knows goes to paths, of `cd` to
     directories. `test_braces.py`: the reader's own table, and a hypothesis property
     that the kept path of a word without `{` is `None`.
  5. Ruff, mypy, the suite, seeds 1–6 on `tests/completion` (analysis is a budgeted
     path); `-m perf` (F1).
- **Refs**: A§13.1, §13.3, §13.10; decision 109; the completion study row 52.
- **Pitfalls**: no change to `syntax/` (the scanner already gives `{` as `W_TEXT`): the
  rules live in `completion.braces` alone. Offsets: `prefix` offsets for a decoded
  path are offsets in the decoded text, for source text offsets in the source (as
  `_value_start` does). Highlighting stays as it is.

### T15.9 Brace completion: paths and insertion, end to end

- **Concern**: the provider and the insertion side of A§13.10, and the user-visible
  rows: Tab in a brace alternative lists the paths it names and writes the
  alternative only.
- **Files**: `completion/providers/paths.py` (`_typed`, `_tilde_is_real`),
  `completion/quoting.py` (`_word`), tests (`test_paths.py`, `test_quoting.py`,
  `test_engine.py`, `test_perf.py` / `test_analyze_perf.py`, `tests/e2e/test_complete.py`,
  `tests/e2e/test_repl.py`), `docs/interactive.md` ("What Tab completes", tag stays
  `[agent]`), the module docstring of `syntax/braces.py` ("brace completion is left for
  later" → completion reads the alternative, A§13.10), A§13.10 if a detail moves,
  `project/STATUS.md`.
- **Start**: T15.8.
- **Done**:
  1. Paths: a `CmdArg` with `brace_head` set lists the directory its whole `prefix`
     names (after `value_start`), by the rules of today (raw source, `$NAME`, `~`,
     smart case, hidden entries).
  2. Insertion (`quoting._word`): with `brace_head` set, the text written starts at
     `span.start` and covers `prefix[max(brace_head, value_start):]` up to its last
     `/`, then the name; the head is never rewritten. A file gets no space and no
     closer (as `nospace`); a directory ends with `/`; a quote the user opened stays
     open, one the insertion opened is closed. A name with a `,` is single-quoted
     (`'a,b.txt'`); `{` and `}` backslash-escaped. `test_quoting.py`'s round trip gains
     the brace context: a name inserted into `x{a,` and closed with `}` expands, through
     the compiler and `runtime.expand`, to `xa` and `x` + the name.
  3. Engine rows over a temp dir with `src/common/`, `src/compiler/`, `src/main.py`,
     `a,b.txt`: `ls src/{co` → `common/`, `compiler/` at the alternative's span;
     `ls src/{common,ma` → `main.py` with no space; `ls {src/co` → `src/common/`, …;
     `cd src/{co` → directories only; `ls {a,` → `'a,b.txt'`; `ls {a,b}/x` → the
     marker and no item; `git add src/{co` with the fake carapace listing `git` → paths.
  4. End to end: `xoxo --complete` rows in `tests/e2e/test_complete.py` (the exit
     criteria's words), and one REPL row in `tests/e2e/test_repl.py`: `ls
     src/{main.py,comm`, Tab, `}`, Enter runs `ls src/{main.py,common/}` and prints
     `src/main.py` and the entry of `src/common/`.
  5. Perf: an F1 row for a 300-character statement whose last word is a brace word,
     and an F2 row for `ls d/{f` in a 1k-entry directory; both inside the budgets.
  6. Docs (`docs/interactive.md`: brace alternatives complete; a closed group does
     not, with the marker); run `uv run python tools/gen_docs.py` if a `docs/` source
     it reads changed (`docs/differences_from_xonsh.toml` is not touched: xonsh has
     no brace completion to differ from).
  7. Milestone end: ruff, mypy, the suite, seeds 1–6, `-m perf`, the 3.13 suite
     (Conventions), ten runs of `pytest -n auto` in a row with no failure and no
     warnings summary; by hand with agent-tui (temp HOME and `XDG_*` inside the
     command, `echo $HOME` first): `ls src/{co⇥` in the repo shows the menu; close the
     session. `project/STATUS.md`: M15 ready for its review.
- **Refs**: A§13.6, §13.10; T15.8.
- **Pitfalls**: words without an open `{` must insert exactly as before (the existing
  rows of `test_quoting.py` and `test_engine.py` unchanged); no `bracex` import on the
  completion path; no new marker text beyond A§13.10's.

## M16

- [x] T16.0a M15 review fixes: a `..` makes a closed group a brace expansion only in a sequence
- [x] T16.0b M15 review fixes: one `_value_start` for a word and for a brace alternative
- [x] T16.0c M15 review fixes: a lone `for`/`while` header at the end of the source
- [x] T16.1 `@.`: xoxo's session object, in xonsh's spelling (decision 119)

Reviewed 2026-11-22 (Opus): accepted. Every exit criterion is met but one: of ten suite
runs in a row in the sandbox (5798 passed, 1 skipped, 3 xfailed), run 9 failed one
older row, `test_repl.py::test_source_of_a_xonsh_script_with_no_extension` (T17.0f:
reproduced 4 times in 120 under load; not M16's code). No warnings summary in the ten;
seed 3 showed Hypothesis's own `register_random` warning again (now filtered in
`pyproject.toml`, A§20); seed 1 failed once in `test_jedi_compat.py` under double load
(T17.0g). After the review's fix: the suite 5800 passed, seeds 1–6, `-m perf` 42/42, the
3.13 suite (5791 passed, 10 skipped) pass. Checked by hand: `xoxo -c`, scripts, the
REPL through agent-tui (`@.env['FOO'] = 'bar'` ⏎ `echo $FOO`, `@.env['PA⇥`,
`@.lastcmd`), `--complete` for `ls {..}/s` (a plain word; with a `{..}/` directory it
completes) and for `@.` chains. The review fixed `@.⇥` at a statement start (no items:
`starts._session_name` took the end of the text only when it was the end of the line,
the reverse of what completion needs; a context row). Deviations accepted (A§10.7):
`completion` imports `runtime.at_session`; `swap` by keywords; `@.` in f-string fields.
Planned: T17.0a–g.

T16.0a and T16.0b touch `completion/` (analysis is a budgeted path: seeds 1–6 on
`tests/completion` and `-m perf` after each); T16.0c touches `compiler/bash_forms.py`
only. The three are independent; one session can take them in order. T16.1 starts after.

### T16.0a M15 review fixes: a `..` makes a closed group a brace expansion only in a sequence

- **Concern**: `completion.braces.alternative` marks a level `separated` at any `..`
  inside it, so a closed `{..}`, `{src/..}` or `{a..}` counts as a brace expansion:
  `ls {..}/s⇥` gives the marker "paths: not completed after a closed `{…}`", while
  `echo {..}/s {src/..}/x {a..}/y` prints the three words as typed (S§5.3: only
  `{X..Y}` and `{X..Y..S}` of integers or single letters are sequences).
- **Files**: `src/xoxo/completion/braces.py`, `tests/completion/test_braces.py`,
  `tests/completion/contexts.py` (one row 52), `project/ARCHITECTURE.md` §13.10 (drop
  the "Until T16.0a" sentence).
- **Start**: M15 review; independent.
- **Done**:
  1. A level is a brace expansion when a `,` appears at its own level (as today), or,
     at its `}`, when its text from just after the `{` to the `}` (one `W_TEXT` token:
     a sequence holds nothing else) matches the sequence shape:
     `-?\d+\.\.-?\d+(\.\.-?\d+)?` or `[A-Za-z]\.\.[A-Za-z](\.\.-?\d+)?`, whole. The
     `previous` character and the `..` test in the loop go.
  2. Rows in `test_braces.py`: `{..}/s`, `{src/..}/x`, `{a..}/y`, `{1..}/z`, `{..3}/z`,
     `{a..bc}/z` → `None` (plain text); `{1..3}/x`, `{01..10}/x`, `{a..e..2}/x`,
     `{-2..2}/x` → `Closed`; open levels unchanged (`{../sr` → `../sr`). A hypothesis
     property over `st.text(alphabet="ab12.-")` of 0–6 characters: for `"{" + t + "}/x"`
     the reader says `Closed` exactly when `bracex.expand` (imported by the test, not by
     `completion`) gives more than one word. A context row 52: `ls {..}/s` is a
     `CmdArg` with prefix `{..}/s` and `brace_head` None.
  3. Ruff, mypy, the suite, seeds 1–6 on `tests/completion`, `-m perf` (F1).
- **Refs**: A§13.10 "A closed group"; S§5.3.
- **Pitfalls**: if the property finds a shape where `bracex` differs from the regex
  (case mixing, a step of 0), follow `bracex` in the regex and say so in the commit;
  do not import `bracex` in `completion/` (A§5.3).

### T16.0b M15 review fixes: one `_value_start` for a word and for a brace alternative

- **Concern**: `Analyzer._brace_value_start` (T15.8) re-implements `_value_start` over
  the pieces of a brace path: the same `=` search after the first character, the same
  source-text or decoded offset, the same `~` test after the `=`. Two copies of one
  rule drift.
- **Files**: `src/xoxo/completion/analyze.py`, tests unchanged (they are the check).
- **Start**: M15 review; independent of T16.0a.
- **Done**:
  1. One `_value_start(self, tokens: list[Token], raw: bool) -> tuple[int, bool]` over
     the tokens of the path (the word's tokens; for a brace alternative the pieces'
     tokens in order, as `_brace_argument` already builds them): the first unquoted
     `=` in a `W_TEXT` token, not at the path's first character (the first token's
     start); its offset is the length of the text before it, source text when `raw`
     (the tokens' spans) else decoded (`decode` of the tokens before, plus the part of
     its own token). The no-`=` case returns `(0, False)`.
  2. `_brace_argument` calls it, then sets `tilde` for the no-`=` case from the first
     piece as today (a `W_TEXT` piece starting with `~`); `_brace_value_start` is gone.
  3. No row changes: `tests/completion/contexts.py`, `test_engine.py`, `test_quoting.py`
     pass as they are. Ruff, mypy, the suite, seeds 1–6 on `tests/completion`, `-m perf`.
- **Refs**: A§13.1 (`value_start`, `CmdArg.home`), §13.10.
- **Pitfalls**: brace pieces are not contiguous in the buffer (the `{` and the left
  alternatives are cut out): never compute an offset as `eq - start_of_word`; sum the
  pieces' lengths.

### T16.0c M15 review fixes: a lone `for`/`while` header at the end of the source

- **Concern**: at the prompt a bash user types `for f in *` ⏎ or `while read l` ⏎ and
  gets Python's "invalid syntax" with no hint; T15.0a covered `do` on the next line and
  `if`/`while [ … ]` alone, not these. `xoxo -c 'for f in *'`, `'for f in *.txt'`,
  `'for f in a b c'`, `'while read l'` all say "invalid syntax".
- **Files**: `src/xoxo/compiler/bash_forms.py` (`_for`, the `while` reader),
  `tests/compiler/test_bash_forms.py`, `project/ARCHITECTURE.md` §11 ("Bash forms": one
  sentence after "Built by T15.0c").
- **Start**: M15 review; independent.
- **Done**:
  1. A `for NAME in REST` or `while REST` header with no top-level header colon and no
     `; do`, that is the last non-blank line of `error.src`, gets the one-line row's
     message and hint (body `…`; `while` takes `_condition(REST)`) when REST is bash's
     shape and not Python's: `ast.parse(REST.strip(), mode="eval")` fails, and REST
     is two or more blank-separated words (`a b c`, `read l`) or holds an unquoted
     `*` or `?` (`*`, `*.txt`, `src/*`). `while not x`, `while x[0]`, `for f in fs`
     parse: Python's report stays.
  2. Rows (the lone line, and the same line after another statement): `for f in *`,
     `for f in *.txt`, `for f in a b c`, `while read l`. Near misses that keep Python's
     "expected ':'": `for f in fs`, `for f in $(ls)`, `for f in range(3)`,
     `while true`, `while x[0]`, `while not done`, `for f in fs` ⏎ `x = 1` (not
     the last line).
  3. Ruff, mypy, the suite; by hand in `xoxo -c` once (temp home).
- **Refs**: A§11 "Bash forms"; T15.0a.
- **Pitfalls**: as T15.0a: read only `error.src`, never Python's message; a wrong hint
  is worse than none, so a Python-looking REST (one name, a call, a subscript, a
  `$(…)`) stays Python's report.

### T16.1 `@.`: xoxo's session object, in xonsh's spelling

- **Concern**: decision 119 (the PO, 2026-11-21). The PO's xonsh rc uses `@.env[…] = …`,
  `@.imp.pathlib.Path(…)` and `@@.imp.m.f(…)` as a decorator; xoxo reads none of them.
  Keep the spelling, put xoxo's own object behind it, never xonsh's `XSH`.
- **Files**: a new runtime module for the object (A§5.3: one concern; it depends on
  `Backend` only, no xonsh import), `shell/startup.py` (bind it in the namespace next to
  `__xoxo__`), `compiler/abi.py` (its name), `syntax/starts.py` (statement start),
  `syntax/scan_p.py` / `scan_pforms.py` (operand start), `compiler/prewrite.py` and
  `posmap.py` (the rewrite to a name), `syntax/highlight.py`, `completion/analyze_p.py`
  and the jedi provider; tests; SPEC §2 (statement table, decorator rule) and §6;
  `docs/language.md`, `docs/python_builtins.md`, the three rows of decision 119 in
  `docs/differences_from_xonsh.toml` (`status = "mvp"`, then `tools/gen_docs.py`);
  A§5.3 module table, A§17 row 119 if a detail moves.
- **Start**: T16.0a–c.
- **Done**:
  1. **The object.** Three attributes, nothing else:
     - `env`: a view of `Backend.env` (`[]`, `get`, `in`, `del`); `swap(**kw)` is a
       context manager that sets the values and restores the previous ones (or removes
       the names that were unset) on exit, also on an exception; `help(name)` prints
       `Backend.env_doc(name)`. Not xonsh's `Env` (no `detype`, no `register`).
     - `imp`: inline import, `@.imp.json.dumps(x)`, `@.imp.os.path.join(…)`
       (`importlib.import_module`, then attributes; a submodule is imported when the
       attribute is missing).
     - `lastcmd`: the last `Result`, the same object as `$?` in P.
     - any other attribute: `AttributeError` naming the three; for xonsh's own names
       (`ctx`, `shell`, `execer`, `history`, `aliases`, `builtins`, `commands_cache`,
       `subproc_captured_*`…) the message says xoxo does not expose xonsh's session.
  2. **Syntax.** `@.` followed by a name, where a Python operand starts (after `=`,
     `(`, `,`, an operator, `return`, inside `@(…)`, `$ … && @ …`…), is the object. After
     an operand `@` stays matmul (`a @.5` is `a @ 0.5`, as in Python). A statement
     starting with `@.` is P (a new row of the S§2 table, before `WORD = …`). A
     decorator may be `@@.name…`. In U words `@` stays literal except in `@(`
     (`echo @.env` prints `@.env`); in `"…"` nothing changes.
  3. **Tools.** Highlighting colours `@.` as a Python name; completion after `@.` offers
     `env`, `imp`, `lastcmd`; after `@.env.` the view's methods; after `@.env['` and
     `@.env.get('` the variable names (as after `$`); after `@.imp.` module names. Within
     the completion budget (`-m perf`).
  4. **Rows.** Statement start (`@.env['X'] = 'c-t'` at the top level of a U file and in a
     block), operand start (`x = @.env.get('HOME')`, `f(@.lastcmd)`, `@(@.env['X'])`),
     matmul kept (`a @.5`, `a@.5`), decorator (`@@.imp.functools.cache` then `def`),
     U literal (`echo @.env`, `user@.host`), `swap` restoring set and unset names and on
     an exception, `imp` of a submodule, `lastcmd is $?`, the refused attributes'
     message; e2e: a script with the PO's three forms; golden rows; completion and
     highlight rows.
- **Refs**: A§17 decision 119; `project/notes/2026-11-17_xonsh-alignment.md` §5; xonsh 0.25
  `xonsh/built_ins.py` (`XSH`, `InlineImporter`) for the behaviour to match, not to import.
- **Pitfalls**: `@@` alone on the first line of a file is `FILE_DEFAULT_P` (S§2 `OPEN-F`,
  `starts._file_default`): `@@.` is a decorator, `@@` alone stays the file default. A
  decorator line still ends after its expression (S§2: more text after it is an error).
  `@.` must not reach Python's parser as text: rewrite it to the bound name and keep the
  position map exact for errors and jedi. No xonsh object behind any attribute;
  `__xonsh__` in builtins is not touched (still undocumented). No decision number in
  code or tests.

## M17

- [x] T17.0a M16 review fixes: `@.` after `match` and `case`
- [x] T17.0b M16 review fixes: `@.imp`'s module passes for the module
- [x] T17.0c M16 review fixes: `@.env[name]` of an unset name is xoxo's `KeyError`
- [x] T17.0d M16 review fixes: `@.env` and `@.imp` are properties, as `@.lastcmd`
- [x] T17.0e M16 review fixes: the atuin row does not depend on when `history end` runs
- [x] T17.0f M16 review fixes: `source` of a xonsh file in the REPL rows sometimes sets nothing
- [x] T17.0g M16 review fixes: the jedi compat row does not depend on the completion deadline
- [x] T17.0h github actions failure (done by T17.0e; the review checked it)
- [x] T17.1 Python words in a nested `$ ` command (decision 105 widened by the PO)
- [x] T17.2 Alt+Enter runs the input, Shift+Enter inserts a newline (decision 97)

M17's scope beyond these fixes is the direction session's. T17.0a touches the scanner
(`syntax/`: seeds 1–6 and `-m perf`); T17.0b–d touch `runtime/at_session.py` (in this
order, one session; T17.0d also `completion/`, a budgeted path: `-m perf`); T17.0e and
T17.0g are tests only; T17.0f is a trace first (its fix may be in `shell/` or in a
fixture). T17.0a, T17.0b–d, T17.0e, T17.0f and T17.0g are independent of each other.
T17.1 touches the scanner (seeds 1–6, `-m perf`); independent of the T17.0 tasks.
T17.2 touches `shell/keys.py` and the REPL rows; independent of the others.

### T17.0a M16 review fixes: `@.` after `match` and `case`

- **Concern**: `scan_pforms._operand_starts` takes a keyword as an operand start, but
  `match` and `case` are soft keywords (`keyword.iskeyword` is False), so
  `match @.env.get('EDITOR'):` ⏎ `    case None: …` is read as `match @ .env…` and
  fails with "invalid syntax" at the `@`.
- **Files**: `src/xoxo/syntax/scan_pforms.py` (`_operand_starts`),
  `tests/syntax/test_session.py`, `tests/e2e/test_scripts.py` (one row),
  `project/ARCHITECTURE.md` §7.4 (the `@.` bullet: "a keyword other than `True`,
  `False`, `None`, or `match`/`case`").
- **Start**: M16 review; independent.
- **Done**:
  1. After `match` or `case` (the word itself, `frame.after_text`), an operand starts,
     as after a hard keyword. Not `keyword.issoftkeyword`: it includes `_` and `type`,
     and `_ @.5` is a matmul.
  2. Rows in `test_session.py` OBJECT: `match @.env.get('X'):` and `case @.env.X:` (a
     value pattern, as Python allows a dotted name) give `SESSION[@]`; MATMUL gains
     `@ _ @.5`. One e2e row: a script with `match @.env.get('NOPE_X'):` ⏎
     `    case None:` ⏎ `        print('unset')` prints `unset`.
  3. Ruff, mypy, the suite, seeds 1–6 on `tests/syntax tests/completion tests/compiler`,
     `-m perf`.
- **Refs**: A§7.4; S§6.5; decision 119 ("where a Python operand starts").
- **Pitfalls**: `match` is also a name (`match = 1`; `match @ m` is a matmul with a
  space): only `@.` followed by a letter or `_` is tested, as today, so `match @.5`
  and `match @ x` stay Python's.

### T17.0b M16 review fixes: `@.imp`'s module passes for the module

- **Concern**: `@.imp.M` is a `_Module` proxy with `__slots__` and `__getattr__` only,
  while S§6.5 says it is the module: `@.imp.sys.foo = 1` raises "'_Module' object has
  no attribute 'foo'", `inspect.getsource(@.imp.json)` raises "got _Module",
  `isinstance(@.imp.os, types.ModuleType)` is False, `importlib.reload(@.imp.json)`
  says "module json not in sys.modules". The row for submodules
  (`at.imp.xml.etree.ElementTree`) cannot fail: the test process has usually imported
  it already.
- **Files**: `src/xoxo/runtime/at_session.py` (`_Module`),
  `tests/runtime/test_at_session.py`, `project/SPEC.md` §6.5 (the `imp` bullet only:
  this text is T16.1's, not a PO decision), `docs/language.md` (the `@.imp` bullet),
  `project/ARCHITECTURE.md` §10.7 (the proxy sentence).
- **Start**: M16 review; before T17.0c (same module).
- **Done**:
  1. `_Module` forwards `__setattr__` and `__delattr__` to the module, and its
     `__class__` is the module's class (a property), so `isinstance(…, ModuleType)`
     and `inspect.ismodule` hold. `importlib.reload` needs the module itself: the proxy
     has no way to be `sys.modules[name]`; S§6.5 and `docs/language.md` say so in one
     sentence ("`@.imp.m` stands for the module: attributes read and set go to it;
     `importlib.reload` takes `sys.modules['m']`").
  2. Rows: `@.imp.M.x = 1` sets `M.x`; `del @.imp.M.x` removes it;
     `isinstance(at.imp.os, ModuleType)`; `inspect.getsource(at.imp.json)` is a
     non-empty string; the submodule row imports a package written by the test under
     `tmp_path` (`monkeypatch.syspath_prepend`, a package `pkg_t17` with a submodule
     `sub` that `pkg_t17/__init__.py` does not import), so it fails without the
     submodule import; remove the package from `sys.modules` afterwards
     (`monkeypatch.delitem(sys.modules, …, raising=False)`).
  3. Ruff, mypy, the suite.
- **Refs**: A§10.7; S§6.5; xonsh 0.25 `xonsh/built_ins.py` `InlineImporter` (returns
  `__import__(name)`, the real top-level module; it imports no submodule).
- **Pitfalls**: dunder lookups other than `__class__` stay as today (forwarded by
  `__getattr__`); do not return the real module from `__getattr__` of `InlineImporter`:
  `@.imp.xml.etree.ElementTree` would then need `import xml.etree` first.

### T17.0c M16 review fixes: `@.env[name]` of an unset name is xoxo's `KeyError`

- **Concern**: `print(@.env["NOPE"])` ends with a frame of
  `site-packages/xonsh/environ.py` and `KeyError: 'Unknown environment variable:
  $NOPE'`: xonsh's message through xoxo's object (decision 119: no xonsh object behind
  `@.`). `os.environ["NOPE"]` gives `KeyError: 'NOPE'`.
- **Files**: `src/xoxo/runtime/at_session.py` (`EnvView.__getitem__`,
  `__delitem__`), `tests/runtime/test_at_session.py`, `tests/e2e/test_scripts.py`
  (one row).
- **Start**: T17.0b.
- **Done**:
  1. `EnvView.__getitem__` and `__delitem__` raise `KeyError(name)` from `None` when
     the backend raises `KeyError`; `get`, `in` and `swap` behave as today (they rely on
     `KeyError`).
  2. Rows: with a `FakeBackend` whose env raises its own `KeyError` subclass with a
     message, `at.env["NOPE"]` raises `KeyError` whose `args == ("NOPE",)` and whose
     `__suppress_context__` is True; `del at.env["NOPE"]` the same. e2e: `xoxo -c
     'print(@.env["NOPE_X"])'` exits 1, its stderr ends with `KeyError: 'NOPE_X'` and
     does not contain `xonsh`.
  3. Ruff, mypy, the suite.
- **Refs**: A§10.7; decision 119.

### T17.0d M16 review fixes: `@.env` and `@.imp` are properties, as `@.lastcmd`

- **Concern**: `env` and `imp` are slots with class-level annotations (for jedi), so
  `x = @.⇥` shows `env` and `imp` with the meta `member_descriptor` and `lastcmd` with
  `property` (REPL, M16 review). A user reads `member_descriptor` as noise.
- **Files**: `src/xoxo/runtime/at_session.py` (`AtSession`: slots `_env`, `_imp`, two
  read-only properties annotated `-> EnvView` and `-> InlineImporter`; the class-level
  annotations go), `tests/completion/test_python_provider.py` (the `@.` row checks
  the meta), `project/ARCHITECTURE.md` §10.7 if it names the annotations.
- **Start**: T17.0c.
- **Done**:
  1. `dir(@.)`, the messages and `@.x = 1` (read-only) are unchanged; the three
     attributes are properties.
  2. Rows: completion of `x = @.` gives the three items with meta `property`; the jedi
     rows of T16.1 (`tests/completion/test_jedi.py`, `test_shadow.py`) pass unchanged
     (jedi infers a property's return annotation).
  3. Ruff, mypy, the suite, `-m perf`.
- **Refs**: A§13.5, §13.9.

### T17.0e M16 review fixes: the atuin row does not depend on when `history end` runs

- **Concern**: `tests/shell/test_atuin.py::test_each_input_is_started_and_ended_with_its_status`
  failed once in T16.1's seed runs and passed on every re-run. `AtuinHooks.after`
  starts `history end` with `Popen` and does not wait (A§12.2: atuin must not slow the
  prompt), while `before` of the next input runs `history start` at once; the fake
  `atuin` is a Python process (about 30 ms to start), so under load `history start --
  false` can be written before `history end … -- ID1`, and the row compares the four
  lines in order.
- **Files**: `tests/shell/test_atuin.py` only.
- **Start**: M16 review; independent.
- **Done**:
  1. The row checks the two `history start` lines in order (their ids are given in
     order: `before` waits for `start`), and each `history end` line by its id
     (`ID1` has `--exit 0`, `ID2` `--exit 1`), in any order relative to the other
     input's start.
  2. Proof that the row now holds under the race: a variant that makes the fake's
     `history end` sleep 0.2 s (an env variable read by `FAKE`, set only by that
     variant) passes; with the old assertion it would fail.
  3. Ruff, mypy, `tools/test.py -n auto tests/shell` five times in a row.
- **Refs**: A§12.2.

### T17.0f M16 review fixes: `source` of a xonsh file in the REPL rows sometimes sets nothing

- **Concern**: `tests/e2e/test_repl.py::test_source_of_a_xonsh_script_with_no_extension`
  failed in run 9 of the review's ten (`assert '' == 'xx\n'`). A probe that repeated the
  row 40 times (a parametrized copy whose assertion message is `capfd`'s `err`) under
  `tools/test.py -n auto` failed 1, 1 and 2 times in three runs; each time the only
  stderr was the `echo`'s `xoxo: $XOXO_FROM_XONSH is not set`: `source` printed
  nothing. Not seen outside the tests: `xoxo FILE` with `source fy` ⏎ `echo
  $XOXO_FROM_XONSH` passed 30 of 30 under load, and with a 50 ms sleep in the sourced
  file 15 of 15 (so `Proc.wait()` does not return before the alias ends). Facts found:
  xonsh's `Env._set_item` writes to the global layer unless the name is overridden in
  the thread's local layer (`ChainDB.__setitem__`, `environ.py`); the row's
  `xonsh_session` is shared by every test of a worker, and the previous iterations had
  already set the variable, so a failure means it was removed or never visible.
- **Files**: to find; first `tests/e2e/test_repl.py` (the `session`/`repl` fixtures),
  `tests/conftest.py` (`xonsh_session`), `src/xoxo/shell/execute.py` (`source_file`),
  `src/xoxo/runtime/xonsh_backend.py`; `project/ARCHITECTURE.md` §20 (the cause).
- **Start**: M16 review; independent.
- **Done**:
  1. The cause, in the commit message and one bullet of A§20 "From the M16 review":
     which code removes the variable or runs the file elsewhere (another test's thread,
     an env swap that restores on exit, the REPL's prompt thread, xonsh's alias
     thread…). Print what you need from the probe (`$?` after `source`, whether the
     file ran: let it append to a file under `tmp_path`).
  2. If a user can hit it (the REPL or a script, not only the shared session of the
     tests): a fix in `src/` and a row that fails before it, in `tests/e2e/test_repl.py`.
     Else the fixture or the row is fixed and says why in a comment.
  3. The probe passes three runs of `tools/test.py -n auto` on its file (40 rows each),
     then is deleted (not committed). Ruff, mypy, the suite.
- **Refs**: A§10.6 (`source`), decision 118, A§20.
- **Pitfalls**: a sleep or a retry in the row is not a fix: "excuse the rest by
  evidence, not by a longer delay" (project/skills/xoxo-testing, M10); a thread a test
  starts and does not wait for is state shared with the next test (M12).

### T17.0g M16 review fixes: the jedi compat row does not depend on the completion deadline

- **Concern**: `tests/completion/test_jedi_compat.py::test_the_in_process_path_reaches_the_wrapper`
  failed once in the review, in seed 1 run with a probe beside it (two `-n auto`
  runs at once): `assert 'syslog' in ['builtins']`. jedi was called (a fresh state:
  `builtins` was loaded) but stopped before it inferred `import syslog`, which fits the
  completion deadline (`config.completion_timeout`, the provider's own budget) cutting
  it under load, or a previous row's late jedi call still running on the provider's one
  worker thread (`providers.jedi.drain`; xoxo-testing: "the answer is late, not
  cancelled", M12); it passed in the other five seeds and in the ten suite runs.
- **Files**: `tests/completion/test_jedi_compat.py` only (unless the cause is not the
  deadline: then say so and stop, the conventions' rule).
- **Start**: M16 review; independent.
- **Done**:
  1. Show the cause: with the deadline made tiny for the row (`monkeypatch` of
     `config.completion_timeout`, which the provider reads), the row fails with the
     same `['builtins']`; or a late call from the row before it is on the worker
     (then the row calls `drain` first).
  2. The row sets that deadline high (say 30 s) for itself, and asserts that the
     result carries no timeout marker, so a slow machine fails it with a clear message
     instead of the misleading "jedi no longer calls load_module".
  3. Ruff, mypy; `tools/test.py -n auto tests/completion` five times while another
     `tools/test.py -n auto` runs beside it, without a failure.
- **Refs**: A§13.9, decision 88; T9.0a.

### T17.0h github actions failure

Check and fix https://github.com/nahoj/xoxo/actions/runs/44970989373.

Done by T17.0e (the M17 review checked it, 2026-11-22): the run is of 9ff7de7; its 3.14
job failed one row, `tests/shell/test_atuin.py::test_each_input_is_started_and_ended_with_its_status`
(the four-line order assertion that T17.0e replaced), 5802 passed; the 3.13 job passed.
The commits since are local: CI confirms it at the PO's next push.

### T17.1 Python words in a nested `$ ` command (decision 105 widened by the PO)

- **Concern**: a `$ ` command that follows Python code on its line takes the rest of
  the line, so a Python word there is an argument by mistake: `if $ echo and True:
  print(42)` prints `and True` then `42`. Today only the clause words after a header
  colon are refused (T12.2, `scan_u._clause_word`), as whole words.
- **Files**: `src/xoxo/syntax/scan_u.py` (`_clause_word`, `_CLAUSE_WORDS`), the
  keyword list of S§2 (one constant, shared with statement start if there is one),
  `tests/syntax/` (the rows of T12.2 and new ones), `tests/e2e/test_scripts.py` (one
  row), A§7.3 ("Clause words in a nested command"), A§11 if it lists the message.
- **Start**: independent of the T17.0 tasks.
- **Done**:
  1. In a `$ ` open form that follows Python code on its line (after a header colon,
     in a compound header such as `if $ …:`, as an operand: `return $ …`, `not $ …`),
     an unquoted word whose literal start is one of the words that could continue
     the Python (`and`, `or`, `not`, `in`, `is`, `if`, `else`, `elif`, `except`, `except*`, `finally`, `as`; with or without a trailing `:`) is an error:
     "`and` cannot be used unquoted in a `$ ` command that follows Python code on its
     line", hint "quote it, or write the command as `![…]`"; for `else`, `elif`,
     `except`, `except*`, `finally` the hint also offers the clause on the next line.
  2. The literal start counts: `and`, `and:`, `and$(echo roid)`, `and"x"` are refused;
     `android`, `-and`, `"and"`, `'and'`, `x-and` pass. Not a `\b` search (it would
     refuse `find -and`, `-not`, `-or`).
  3. Unchanged: a command at statement start in U (`echo and`), after `;`
     (`x = 1; $ echo and`), and inside `$(…)`, `![…]`, `!(…)`, `@(…)` and groups.
  4. Rows for each case of 1–3; the T12.2 rows keep passing with the new message;
     ruff, mypy, the suite, seeds 1–6 on `tests/syntax tests/completion tests/compiler`,
     `-m perf`.
- **Refs**: decision 105; S§2 (keyword list), S§7 (the rule); `docs/language.md`
  "Python words in a command".
- **Pitfalls**: other keywords stay words (`if a: $ type ls`, S§2's way to run `type`;
  `$ echo pass`): one constant for the list, not `keyword.kwlist`. A word in a header ends at
  the header's `:` (`frame.in_header`), which the check must not take for `and:`.

### T17.2 Alt+Enter runs the input, Shift+Enter inserts a newline (decision 97)

- **Concern**: the PO chose xonsh's keys (2026-11-22): Enter keeps its rule (A§12
  "Continuation", unchanged); Alt+Enter always runs the input, whatever
  `syntax.status` says and wherever the cursor is; Shift+Enter always inserts a
  newline, the job Alt+Enter had. Build it as xonsh does (read from `../xonsh`,
  2026-09): prompt_toolkit 3.0.53 reads xterm's Shift+Enter (`\x1b[27;2;13~`) as Enter
  and does not know the kitty form (`\x1b[13;2u`), and most terminals send a plain CR
  for Shift+Enter unless asked for modifyOtherKeys.
- **xonsh's way** (copy it, with a comment naming the source):
  - Alt+Enter: xonsh binds nothing on (`escape`, `c-m`); prompt_toolkit's emacs
    binding (`emacs.py`, `accept-line`) runs the input. xoxo binds it today to a
    newline: bind it to `validate_and_handle()` instead (xonsh's `execute_block_now`,
    on `escape`, `c-j`, does the same; bind that too).
  - Shift+Enter: `ptk_shell/key_bindings.py` (~l. 235–260) maps both sequences in
    `ansi_escape_sequences.ANSI_SEQUENCES` to a spare one-character key, `"\x80"` (with
    a `REVERSE_ANSI_SEQUENCES` entry), bound with `filter=insert_mode` to
    `buffer.newline(copy_margin=True)`.
  - tmux with `extended-keys on` then also reports Shift+Space and Shift+Backspace
    (`\x1b[27;2;32~`, `\x1b[27;2;127~` and the `;2u` forms): xonsh maps them to slots
    `"\x81"`, `"\x82"` that re-feed a plain space and backspace, else they are typed as
    text.
  - `ptk_shell/__init__.py` (~l. 470–522): before each prompt it writes `\x1b[>4;1m`
    (modifyOtherKeys level 1), in a `try`/`finally` around the prompt call that writes
    `\x1b[>4;0m` after it, so commands run without it. Skipped where the output has no
    VT support (old Windows conhost). No kitty protocol flags are requested.
- **Files**: `src/xoxo/shell/keys.py` (`make_bindings`, its docstring; the sequence
  table, once at import or in `make_bindings`), `src/xoxo/shell/repl.py` (around
  `self.prompt.prompt(`, ~l. 180: the modifyOtherKeys write and its reset),
  `tests/shell/test_keys.py` (`test_enter_and_alt_enter_are_bound`),
  `tests/e2e/test_repl.py` (the two Alt+Enter rows, `\x1b\r`: they become Shift+Enter
  rows, plus Alt+Enter rows), `tests/e2e/README.md` (the scenarios that type
  Alt+Enter, lines ~148–166), A§12 "Continuation", A§3's `shell.keys` row,
  `docs/keys.md` and `docs/interactive.md` (done: they state the rule and link to
  xonsh's keyboard shortcuts page for the terminal support; change them only if
  xoxo ends up differing from xonsh).
- **Start**: independent of T17.0 and T17.1.
- **Done**:
  1. Alt+Enter accepts the buffer as is: `if a:` Alt+Enter shows Python's error for
     the empty block; `echo a` Shift+Enter `echo b` with the cursor moved to the first
     line, Alt+Enter, runs both.
  2. Shift+Enter, from `\x1b[27;2;13~` and from `\x1b[13;2u`, inserts a newline that
     keeps the line's indentation. Ctrl+Enter's `\x1b[27;5;13~` stays Enter.
     Shift+Space and Shift+Backspace in both forms are a space and a backspace.
  3. The prompt writes `\x1b[>4;1m` before reading and `\x1b[>4;0m` after (also on ^C,
     ^D and an exception), never while a command runs; nothing when stdout is not a
     terminal (`xoxo -c`, scripts, the pipe rows).
  4. Rows: unit rows on the bindings and on the sequence table; REPL rows (pipe input)
     for Alt+Enter on an incomplete and on a complete input, for `@ if False:
     print(1)` Shift+Enter `  else: print(2)` ⏎ (prints `2`) and `echo a` Shift+Enter
     `echo b` ⏎; one row that the reset follows the set around one prompt; the e2e
     README scenarios rewritten; by hand in one real terminal (agent-tui or the PO's);
     ruff, mypy, the suite.
- **Refs**: decision 97; A§12 "Continuation"; xonsh `shells/ptk_shell/key_bindings.py`
  (`carriage_return`, `execute_block_now`, the Shift+Enter slot) and
  `shells/ptk_shell/__init__.py` (modifyOtherKeys); xonsh `docs/keyboard_shortcuts.rst`.
- **Pitfalls**: no xonsh function to call (checked 2026-11-22, the PO asked): the
  Shift+Enter slot is inline in `load_xonsh_bindings()`, which also installs xonsh's
  Enter, Tab, autopair and ^D bindings and reads `XSH.env`, and the modifyOtherKeys
  write is inline in `PromptToolkitShell.singleline()`; xoxo imports nothing from
  `xonsh.shells`. Copy the ~20 lines; if xonsh grows a function for them, use it.
  Ctrl+J is Enter in prompt_toolkit (`basic.py`, for WSL): not a
  fallback newline. Some users map Shift+Enter to send `\x1b\r` (for other tools):
  with them it now runs the input. `ANSI_SEQUENCES` is prompt_toolkit's global table:
  a test that imports `keys.py` changes it for the whole process, which is fine (xonsh
  does the same) but must not be undone by a fixture half-way.

## M18

- [ ] T18.0a M17 review fixes: an environment read from another thread uses xonsh's copy when it has one
- [ ] T18.0b M17 review fixes: the modifyOtherKeys rows run a command and use a real pipe

The PO's goal for this run (2026-11-22: "do →T17.2, review, fixes, stop") ends after
these two: M18's scope beyond them is the direction session's, after the PO. T18.0a
touches `runtime/xonsh_backend.py` (read by completion, a budgeted path: `-m perf`);
T18.0b is tests only. They are independent.

### T18.0a M17 review fixes: an environment read from another thread uses xonsh's copy when it has one

- **Concern**: since T17.0f, `XonshBackend.env_str` and `env_strings` in any thread but
  the main one detype the whole environment on every call, without xonsh's cached copy.
  The review measured, with the 133 variables of its environment: `env_str("PWD")`
  from a thread 14.3 ms per call, from the main thread 1.1 µs (the cache), an uncached
  `detype()` 14.3 ms (`Env._find_var_pattern` for each variable). The REPL completes in
  a thread (`complete_in_thread=True`, `shell/repl.py`), so `ls ~/⇥` and `cd $HOME/⇥`
  (`completion/providers/paths.py`: `_home`, `_variable`) pay it on every Tab, against
  F2's 30 ms (A§13.8); so does carapace's `child_env`, and a `$X` read by xoxo code that
  runs in a thread (a function in a pipeline). `-m perf` cannot see it: its rows run in
  the main thread.
- **Files**: `src/xoxo/runtime/xonsh_backend.py` (`_detyped`),
  `tests/backend/test_xonsh_backend.py`, `project/ARCHITECTURE.md` §20 (the T17.0f
  bullet of "From the M16 review": one sentence on the cache).
- **Start**: M17 review; independent.
- **Done**:
  1. In a thread that is not the main one, `_detyped()` returns xonsh's cached copy
     when there is one and the thread has no overlay of its own (`env._detyped is not
     None and not env._overlay_stack`: the test `Env.detype` itself makes, xonsh 0.25
     `environ.py`); else it detypes under the empty overlay, as today. Since T17.0f only
     the main thread stores that copy, and every write drops it, so a copy that is there
     is not the stale one of T17.0f. A comment names the two xonsh attributes.
  2. Rows in `test_xonsh_backend.py`: with the copy built (`env_strings()` in the main
     thread), `env_str("PATH")` from a thread calls `get_detyper` zero times (count the
     calls of the thread, `monkeypatch` of `type(env).get_detyper` as the T17.0f row
     does) and gives the main thread's value; after `env["XOXO_T18"] = "x"` in the main
     thread, the thread's next `env_str("XOXO_T18")` is `"x"`. The T17.0f row
     (`test_a_variable_set_while_another_thread_reads_the_environment_is_seen`) passes
     unchanged, and still fails with `_detyped` reduced to `return XSH.env.detype()`
     (check once, do not commit that).
  3. The commit message gives `env_str` from a thread before and after (the review's
     way: `timeit` of 200 calls in a `threading.Thread`, run as `uv run env HOME=…
     XDG_…=… python t.py`, never `env HOME=… uv run`: uv then rewrites `uv.lock`). The
     review's sketch of the fix gave 0.5 µs per call from a thread.
  4. Ruff, mypy, the suite, `-m perf`.
- **Refs**: A§20 (T17.0f's cause), A§13.8 (F2), A§10.5.
- **Pitfalls**: xonsh itself may call `detype()` from a thread (a process started in a
  callable alias's thread) and store the copy there: that race is xonsh's and reaches
  the main thread too; do not try to close it here. Do not cache a copy in xoxo: a write
  through `XSH.env` would not drop it.

### T18.0b M17 review fixes: the modifyOtherKeys rows run a command and use a real pipe

- **Concern**: T17.2's Done 3 says the REPL writes `\x1b[>4;1m` before each prompt and
  `\x1b[>4;0m` after it, "never while a command runs", and nothing when the output is
  not a terminal. `tests/e2e/test_repl.py::test_modify_other_keys_is_on_only_while_the_prompt_reads`
  runs no command (its inputs are ^D and ^C ^D), so it only checks that the writes
  pair up; `test_modify_other_keys_is_not_asked_when_output_is_not_a_terminal` makes
  `fileno` raise, which is not the case of `xoxo | cat` (a pipe, where `os.isatty` is
  False).
- **Files**: `tests/e2e/test_repl.py` only.
- **Start**: M17 review; independent.
- **Done**:
  1. A row that sends `echo a{ENTER}{CTRL_D}` to a `Repl` over `TerminalOutput` on a
     pty, and records `log[-1]` from a wrapper of `repl_module.run_source` (as the `ran`
     fixture does) at the moment the input runs: it is `\x1b[>4;0m`; the whole log is
     `[ON, OFF, ON, OFF]` (filter the log to these two strings first if the output
     writes others).
  2. The not-a-terminal row gives `TerminalOutput` the write end of an `os.pipe()`
     (closed after) instead of a `fileno` that raises; `\x1b[>4;1m` is not in the log.
  3. Ruff, mypy, `tools/test.py -n auto tests/e2e/test_repl.py` three times.
- **Refs**: T17.2; A§12 "Continuation".
