# xoxo build plan

The history of done tasks and milestone reviews is in git. Lessons learned are in `project/skills/`.

Reference: `ARCHITECTURE.md` (cited as "A§n"). Language: `SPEC.md` (cited as "S§n").

## State

- M1–M22 are done and reviewed (M22 for T22.0a–e, T21.10, T21.11: accepted with fixes T23.0a–c, 2026-11-23). Next: T23.0a–c in order, then stop for the PO: M23's scope after the fixes is the direction session's.
- The PO confirmed decisions 139 (no extended globs: T21.8 is not built) and 141 (the `[provisional]` tag) on 2026-11-23. Waiting on the PO, built with their interims meanwhile: 135 (a list alias in a pipeline is an error; list words literal; the session's namespace), 137 (a function alias alone on the main thread), 138 (the option names, `globfollow` on), 142 (a builtin's name inside a user's alias of that name runs the builtin), 143 (new: `on_chdir` not fired by the `$PWD` sync), 144 (new: `$?` after a Python statement that ran commands). T21.9 runs only on an answer. Older: decisions 85, 67 and `uv run python tools/gen_docs.py --pending`.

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
- **ARCHITECTURE.md is the reference.** If a task shows that it is wrong, ambiguous or incomplete, stop and report (what, where, options you see). Do not improvise a design.
- **Scope.** Do only what the task says. A construct the task does not cover is a diagnostic "not implemented yet", never a different reading (A§1 principle 5).
- **Clean code.** One concern per module as in A§5.3; respect the import rules of A§5.2 (`tests/test_layers.py` enforces them). When a change does not fit the current structure, restructure instead of piling on. Type every public function.
- **Python versions.** 3.13 and 3.14 (decision 6). `-m perf` runs on 3.14 only. The last task of a milestone and its review also run the suite on 3.13, in the sandbox: `UV_PROJECT_ENVIRONMENT=.venv-py313 uv run --python 3.13 tools/test.py -n auto` (a venv under `/tmp` is hidden by the sandbox; a bare `pytest` fails at teardown when the PO's own xoxo session writes its history meanwhile).
- **Parallel tests.** Parametrize ids must not depend on the hash seed (no `repr` of a set: sort it), or xdist's workers collect different tests. A test that fails only under `-n` is fixed; if it cannot be, pin it with `@pytest.mark.xdist_group("name")` and write the reason next to it (the config would need `--dist loadgroup`).
- **Flaky tests.** A fix for a flaky row is checked by running that row (or its file) in a loop under load, for example `for i in $(seq 20); do uv run tools/test.py -n auto tests/…::row || break; done` with a full `tools/test.py -n auto` started beside it. Repeated full runs on a quiet machine are not an exit criterion: M19's sixteen found nothing, while M18's failure showed only under a load of 16–18 (PO, 2026-11-22). Otherwise one full run, plus the warnings summary check, is enough.
- **Tests first-class.** Table-driven, one row per behavior (A§15). No test may touch the user's xonsh or xoxo configuration: the autouse session fixture `isolated_home` sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a test starts, and a session check fails the run if the real home's xoxo directories changed.


## Milestones

| | Milestone | Goal | Exit criteria |
|---|---|---|---|
| M21 | The M20 fixes; the PO's notes of 2026-11-22: `)` in `![`, bash globs, aliases | T21.0a–c (done). T21.1: `)` inside `![` is "unexpected `)`" at the `)`. T21.2: globbing through wcmatch, bash's classes in the scanner and the matcher, `globfollow`, `dotglob`, `nocaseglob`. T21.3–T21.6: string aliases as xoxo U (command, pipeline, list), `alias`/`unalias`, function aliases on the main thread when alone (S§13.1, A§10.8). T21.7: docs and the milestone's end. | The rows of each task pass; `source-xoxo` of a file of bash aliases defines them all (T21.5's e2e row); `xoxo -c 'echo [[:upper:]]*'` matches bash; the suite on 3.14 with no warnings summary, the 3.13 suite, seeds 1–6, `-m perf`; `tools/gen_docs.py --pending` lists the new rows. |
| M22 | The M21 review's fixes, then the PO's T21.10 and T21.11 (left in M21's list) | T22.0a: a user's alias named like a builtin, or calling its own name, runs it once and reaches the builtin. T22.0b: `which` of a text alias. T22.0c: function alias tracebacks without xonsh's frames. T22.0d: `aliases \| {…}` compiles its strings. T22.0e: a function alias with `&` keeps its output. T21.10: `$PWD` follows the real directory. T21.11: a Python statement resets `$?`. | The rows of each task pass; the suite on 3.14 with no warnings summary; the 3.13 suite in the last fix task. |
| M23 | The M22 review's fixes; scope after them: the direction session | T23.0a: the `$?` docs say what runs (`x = $(false)` raises), the interim in its own `[open]` section. T23.0b: `$PWD` is synced when xoxo reads it or starts a command, not only at the prompt. T23.0c: `test_brace_alternatives` failed once under load. | The rows of each task pass; the suite on 3.14 with no warnings summary; the 3.13 suite in the last fix task. |

## M21

- [x] T21.0a M20 review fixes: a truncated jedi parse cache is cleared and the job retried
- [x] T21.0b M20 review fixes: the compile error stays in the at-once list while it lies before the edit
- [x] T21.0c M20 review fixes: a compile check that raises is logged and counts as no error
- [x] T21.D Design: aliases, bash glob classes and wcmatch, `)` inside `![` (`notes/2026-11-22_aliases-globs-design.md`, decisions 135–140)
- [x] T21.1 `)` inside `![` is "unexpected `)`" at the `)`
- [x] T21.2 Globbing through wcmatch: bash's classes, `globfollow`, `dotglob`, `nocaseglob`
- [x] T21.3 String aliases as xoxo U: the table, compiling, command and pipeline aliases
- [x] T21.4 List aliases run as groups
- [x] T21.5 `alias` and `unalias`
- [x] T21.6 Function aliases on the main thread when alone
- [x] T21.7 M21's end: the docs, the PO's rows, the checks
- [ ] T21.8 Extended globs: not built (the PO confirmed decision 139, 2026-11-23: no extended globs)
- [ ] T21.9 A function stage's commands follow its streams (only if the PO picks decision 137 (c))
- [x] T21.10 `$PWD` follows the real directory
- [x] T21.11 A P statement that ends normally resets `$?`

### T21.1 `)` inside `![` is "unexpected `)`" at the `)`

- **Concern**: decision 140. `x = f(![a )])`: `scan_ops._close` hands the `)` to `f(` (`state.paren_closes_below()`), `![` ends without its `]`, and the error falls on the `]` ("unmatched `]`"). The same with a pipeline or a list inside (`f(![a | b )])`, `f(![a && b )])`, `f(![a; b )])`) and in a P paren (`(![a )])`). `{ L }`/`${ L }` already say "unexpected `)`" with a hint.
- **Files**: `src/xoxo/syntax/scan_ops.py` (`_close`), `src/xoxo/syntax/scan_state.py` (a helper if `_form_below` needs one, public name), `tests/syntax/test_parser.py` (the error table next to the `${ a ) }` rows), `project/ARCHITECTURE.md` §7.5 ("until T21.1" clause removed).
- **Start**: first of the M21 tasks after the design.
- **Done**:
  1. In `_close`, when the top frame is not `paren_closed`, the owning form is `frame.opener` if `frame.delimited`, else `state._form_below()` (made public as `owning_form(frame)` or similar). `Tok.RESULT_OPEN` → `state.error(pos, pos + 1, "unexpected `)`", "`![…]` ends at `]`")`; a brace opener → today's error and hint; otherwise today's two branches (`paren_closes_below` pops, else the plain error).
  2. Rows (message, span, hint): `x = f(![a )])`, `x = f(![a | b )])`, `x = f(![a && b )])`, `x = f(![a; b )])`, `x = (![a )])`, `x = ![a )]`, `x = [![a )]]`, `x = {1: ![a )]}`, `![a )]` at a statement start, and `x = f(![a\n)])`: each "unexpected `)`" at the `)` with the `![` hint. Kept: `x = f(![a] )` valid; `x = f($(a ))` valid; `echo $( { a ) }` and `x = f(${ a | b ) })` keep the brace hint; `x = f(![ls @(g( 1 ))])` valid (the `)` of `@(` and of `g(` belong to P frames).
  3. Ruff, mypy, the suite, seeds 1–6, `-m perf` (the scanner is budgeted).
- **Refs**: A§7.5, decision 134 (`closes_form`, `_form_below`), decision 140.
- **Pitfalls**: `_form_below` stops at a `PBracketFrame` and at `@(`: a `)` inside `![a @(f(x))]` is P's and never reaches `_close`. The error must not pop the frame (the `]` still ends `![`, so nothing cascades): check that `x = f(![a )])` reports one diagnostic.

### T21.2 Globbing through wcmatch: bash's classes, `globfollow`, `dotglob`, `nocaseglob`

- **Concern**: decision 138. `glob.glob` reads classes as `fnmatch`: `[^a]` matches `^` and `a`, `[[:alpha:]]` is `[[:alph]` and a `]` (the scanner then reports an unmatched `]`). wcmatch reads them as bash and equals the stdlib elsewhere (design note, appendix).
- **Files**: `pyproject.toml` and `uv.lock` (`wcmatch>=12,<13`; `bracex>=3.2.3,<4`), `src/xoxo/runtime/expand.py`, `src/xoxo/runtime/ops.py` (`ExpandEnv` implementation), `src/xoxo/runtime/session.py` (the options' defaults), `src/xoxo/config.py` (three fields), `src/xoxo/syntax/scan_u.py` (`_GLOB_CLASS`), `src/xoxo/syntax/nodes.py` (`GLOB`), `tests/runtime/test_expand.py`, `tests/syntax/test_scanner_words.py`, `tests/interpreter/test_shopt.py`, `tests/test_layers.py` (`wcmatch` allowed in `runtime.expand` only), one compat row in `tests/backend/test_xonsh_compat.py` or a new `tests/runtime/test_wcmatch_compat.py`, `docs/language.md` (words and quotes), `docs/config.md`, `docs/differences_from_bash.md`, `docs/differences_from_xonsh.toml` (the glob rows' `[later]`), `examples/rc.xo`, `project/ARCHITECTURE.md` §7.5, §10.2 ("T21.2" clauses become the rule), SPEC §5.1/§5.3 ("not built yet" removed).
- **Start**: after T21.1.
- **Done**:
  1. `expand._expand_one` matches with `wcmatch.glob.glob(pattern, flags=…)`, imported inside the function on first use (module global, as `syntax.braces` does with `bracex`); results sorted as today; `glob.escape` becomes `wcmatch.glob.escape`. Flags: `GLOBSTAR`, plus `FOLLOW`, `DOTGLOB`, `IGNORECASE` when the options say so. `ExpandEnv` gets `glob_options() -> GlobOptions(follow, dotglob, nocase)` (a frozen dataclass in `expand`), read live from `config` like `failglob`.
  2. `Config` fields: `globfollow: bool = True`, `dotglob: bool = False`, `nocaseglob: bool = False`, each with a docstring (S§5.3); `shopt` lists and sets them with no change to `interpreter.shopt` (check: `shopt -p` prints them).
  3. `_GLOB_CLASS` reads wcmatch's classes: `[`, an optional `!` or `^`, then either a POSIX member `[:NAME:]` (the 14 names of `wcmatch._wcparse.RE_POSIX`, written out in the scanner: `syntax` imports no wcmatch) or an optional `]`, then members (a POSIX member, or one character that is none of blank, quote, `\`, `;`, `|`, `&`, `<`, `>`, `$`, `` ` ``, `]`, `/`, and not `@(`), then `]`. `nodes.GLOB` and `expand._GLOB` accept the same `[^…]` and POSIX classes (one rule per layer, a test row asserts they agree on the table below).
  4. Rows, in a temp directory with `a b c ab A1 [x ]a a] .dot x*y sub/s.py sub/deep/d.py real/r.py link→real .hid/`: the stdlib's existing rows unchanged; `[^a]` → `b c`; `[!a]` → `b c`; `[[:alpha:]]` → `a b c`; `[[:upper:]]*` → `A1`; `[[:alpha:][:digit:]]*`; `[]a]`, `a[]]`, `[!]a]*`, `[[]x`, `x[*]y`; `**/*.py` with `globfollow` (includes `link/r.py`) and without (does not); `*` with `dotglob` (includes `.dot`, `.hid`, never `.`/`..`); `[[:upper:]]*` and `A*` with `nocaseglob`; a substituted value holding `*`, `[`, `\` matched literally (`@("x*y")*` and a file `q\w` from `@("q\\w")`); `[a/b]` is no class (no match: the failglob error, or as typed without failglob).
  5. Scanner rows: `echo [[:alpha:]]` and `echo [[:alpha:][:digit:]]*` have no error and one glob part; `echo [^]a]` one class; `echo [[:foo:]]` keeps today's reading (`[[:foo:]` then an unmatched `]`); `![ls [[:alpha:]]]` ends at the last `]`; `[a/b]` is a bracket pair (decision 134) with no class.
  6. A compat row: for each pattern of item 4's table, the class spans the scanner finds equal the `[…]` groups `wcmatch.glob.translate` turns into character sets (so the two cannot drift); and `wcmatch.__meta__.__version_info__` within the pinned range.
  7. Docs (each with its tag `[agent]` unless the section is the PO's): `docs/language.md` (classes as bash, the options), `docs/config.md` (the three fields), `docs/differences_from_bash.md` (`**` follows links by default; `globfollow`), the toml rows of the glob domain without their `[later]`, `examples/rc.xo` (the three options commented), then `uv run python tools/gen_docs.py`.
  8. Ruff, mypy, the suite, seeds 1–6, `-m perf` (scanner).
- **Refs**: S§5.1, S§5.3, A§7.5, A§10.2, decisions 116, 134, 138; wcmatch's `glob.py`, `_wcparse.py` (`_sequence`, `RE_POSIX`).
- **Pitfalls**: never enable `BRACE` or `GLOBTILDE` (xoxo's own run first, on the source parts) nor `NEGATE`/`EXTGLOB`/`SPLIT` (they would give `!`, `@`, `+`, `|` a meaning the scanner does not know). A `bare` part never holds `\`; if a test finds one, the bug is upstream, not in the escape. Import time (13–16 ms) must stay off the startup path: no import at module level, and the startup row of `-m perf` must not move.

### T21.3 String aliases as xoxo U: the table, compiling, command and pipeline aliases

- **Concern**: decision 135, S§13.1, A§10.8. A string alias is xonsh's `ExecAlias` (xonsh syntax) or a list split by xonsh's lexer; xoxo compiles it as U and resolves text aliases itself. This task: the table, the compile hook, the command and pipeline kinds, list aliases through xoxo, `command -v`; the list kind is refused with "not implemented yet" until T21.4.
- **Files**: new `src/xoxo/runtime/aliases.py`, `src/xoxo/runtime/xonsh_aliases.py`, `src/xoxo/compiler/alias.py`, `src/xoxo/interpreter/aliases.py`; `src/xoxo/compiler/__init__.py` (re-export `compile_alias`), `src/xoxo/runtime/backend.py` (`alias`, `set_alias_hooks`), `src/xoxo/runtime/xonsh_backend.py` (`XSH.load(aliases=…)`, `Unaliased` in `start`, the not-found check), `src/xoxo/runtime/xonsh_builtins.py` (it writes the table: no change expected; check), `src/xoxo/runtime/ops.py` (`run`, `start`, `feed` call `resolve`), `src/xoxo/runtime/command_builtin.py` (`kind_of` reads `TextAlias.text`), `src/xoxo/interpreter/startup.py` (hooks before the rc), `tests/fakes.py` (`FakeBackend.alias`), new `tests/runtime/test_aliases.py`, new `tests/compiler/test_alias.py`, rows in `tests/backend/test_xonsh_backend.py`, `tests/backend/test_xonsh_compat.py`, `tests/e2e/test_scripts.py`, `tests/test_layers.py` (`xonsh_aliases` in `RESTRICTED`), `docs/builtin_unix_commands.md` (`command`: the "alias text cannot hold `command NAME`" sentence goes), A§10.8 ("planned" removed for what is built).
- **Start**: after T21.2.
- **Done**:
  1. `compiler.compile_alias(src) -> AliasCode(kind, takes_args, code)`: the refusals of S§13.1 as `XoxoSyntaxError`s at their spans (rows: `x = 1`, `ls &`, `@@`, `""`, `"# c"`, `ls |> len`), the kind (rows: `ls -la` command; `A=1 ls > f` command; `ps aux | grep` pipeline; `a |& b` pipeline; `cd .. && ls`, `a; b`, `a\nb`, `(cd x)`, `! grep x`, `ls |> .upper() |$ cat` list), and a module defining `__xoxo_alias__(__xoxo_args__)` that returns `(cmds, joins)` for the first two kinds (the last command's argv ends with `__xoxo_args__`). For the list kind T21.3 compiles nothing and `compile_alias` raises "an alias of several commands: not implemented yet" (T21.4).
  2. `runtime.aliases`: `TextAlias`, `FunctionAlias` (T21.6 fills it), `resolve` for the command and pipeline kinds with the chain rule, `running`, the 100-expansion limit; tables over a fake lookup: `ll` → `ls -la` + user words; `ll` with `alias ls='ls --color'` → `ls --color -la x` and `ls` marked not to resolve; redirections and env order; `psg ssh | wc -l` splice with joins; `|&` inside; env on each spliced command; a loop `a → b → a` stops at the second `a` (bash) and a 101-long chain errors; a list alias given to `resolve` in T21.3 is the not-implemented error.
  3. `XoxoAliases` per A§10.8 (no thread wrapper yet: T21.6), `XonshBackend` passes it to `XSH.load` and implements `alias` and `set_alias_hooks`; `start` marks left-over text alias names `Unaliased`; the not-found check treats them as plain names (`alias foo='foo -x'` with no `foo` on `$PATH` is `xoxo: foo: command not found`, status 127).
  4. `Ops.run`, `start`, `feed`: `resolve` before the plan. `interpreter.aliases.AliasHooks.compile` runs the module in the session's namespace and keeps the function; `start_session` sets the hooks right after the backend is built.
  5. Rows (e2e, `xoxo -c`): `aliases["ll"] = "echo a b"` then `ll c` → `a b c`; `aliases["g"] = "echo x | tr x y"` then `g | tr y z` → `z` and `g q` → tr's extra-operand error (bash's reading); `aliases["e"] = "echo @(n)"` with `n = 3` at the top level → `3`; `aliases["bad"] = "ls )"` → `File "<alias bad>", line 1`, carets, "unexpected `)`", status 1; `aliases["h"] = "echo ${HOME:-x}"` works; `aliases["l"] = "command ls -d /"` → `/`; `aliases["x"] = ["echo", "$HOME"]` then `x` → `$HOME` (literal); `aliases["ls"] = "ls -d"` then `ls /` → `/` (no recursion); `ll &` and `!(ll).wait()` run the alias; `$(ll)`; `x |$ g2` with `g2 = "tr a b"`; `command -v ll` → `alias ll='echo a b'`; `aliases["ll"]` is a `TextAlias` whose `str()` is the text. A compat row per xonsh item listed in A§10.6's aliases row.
  6. Ruff, mypy, the suite.
- **Refs**: S§13.1, A§10.1, A§10.5, A§10.6, A§10.8, decisions 114, 135; xonsh's `aliases.py` (`Aliases.__setitem__`, `get`, `eval_alias`), `procs/specs.py` (`resolve_alias`), `commands_cache.py` (`aliases` kwarg), read only.
- **Pitfalls**: `XoxoAliases.__setitem__` runs for xonsh's defaults inside `XSH.load` (before the hooks): lists and callables only, and a `str` there is a `TypeError` (a compat row asserts the default table has none). Never call the compile hook from a completion or LSP thread: `EditorSources` has no table and must not get one. The user's words are already expanded: append them as one `list[str]` argv item, which `O.cmd` takes as is. The `Unaliased` marker must not reach a child process's environment or a message: it is a `str` subclass, so `subprocess` and f-strings see the text.

### T21.4 List aliases run as groups

- **Concern**: decision 135's list kind. `alias up='cd .. && ls'` runs `{ cd .. && ls ARGS }` in the current context when it is the whole pipeline; elsewhere it is an error (interim).
- **Files**: `src/xoxo/compiler/alias.py` (the list kind), `src/xoxo/runtime/aliases.py` (`Group`, the error), `src/xoxo/runtime/ops.py` (run a `Group` with `block`; `running` around it; env for its duration), `tests/compiler/test_alias.py`, `tests/runtime/test_aliases.py`, `tests/runtime/test_ops.py`, `tests/e2e/test_scripts.py`.
- **Start**: after T21.3.
- **Done**:
  1. The list kind compiles to a `__xoxo_alias__(__xoxo_args__)` that runs the lists in turn (as `O.block`'s thunks), with `__xoxo_args__` on the last command of the last list, and returns the last `Result`; `takes_args` False when that last element is a group.
  2. `resolve` gives a `Group` when `whole` and the pipeline is the one command; else `AliasError` (status 2, the message and hint of A§10.8, the alias's name and text in it). `Ops.run`/`feed` run a `Group` with `self.block(…, stdin=…, redirects=…, capture=…)`, apply `bang`, set `$?`; the user's `NAME=v` is set for the duration and restored (also after an exception); the alias's name is in `running` meanwhile.
  3. Rows: `aliases["up"] = "cd / && pwd"` then `up` → `/` and the shell's cwd is `/` afterwards (`pwd` again); `up > f` writes `/` to `f`; `$(up)`; `![-o up].out`; `up x` → `pwd x` (pwd's error); `aliases["t"] = "(echo a)"` then `t x` → the "takes no words" error; `up | cat`, `up &`, `!(up)` → the AliasError with its hint, status 2, nothing run; `X=1 t2` with `t2 = "printenv X; printenv X"` → `1` twice and `$X` unset afterwards; `aliases["ls"] = "ls -d / && echo ok"` then `ls` → `/`, `ok` (no recursion); `aliases["q"] = "exit 3"` in a script → exits with 3.
  4. Ruff, mypy, the suite.
- **Refs**: S§4.4 (`{ L }`), S§13.1, A§10.3 (`block`), A§10.8, decision 135.
- **Pitfalls**: in a script a failed command inside the group follows §9.5 as `{ L }` does when it is the last operand of a checked statement: the alias's `Group` is one; test `aliases["f"] = "false && true"` then `f; echo after` in a script (the script goes on: `false && …` is not the last operand). The env swap uses `Backend.env` and restores a name that was unset by deleting it.

### T21.5 `alias` and `unalias`

- **Concern**: decision 136. `alias ll='ls -la'` is "command not found" with a hint; the PO wants `source-xoxo aliases.sh` to work on a file of bash aliases.
- **Files**: `src/xoxo/interpreter/aliases.py` (`alias_builtin`, `unalias_builtin`), `src/xoxo/interpreter/startup.py` (`define_builtin`), `src/xoxo/runtime/notfound.py` (the `alias` hint goes), `src/xoxo/lsp/sources.py` (`SESSION_COMMANDS`: 35) and its pinning row, `docs/differences_from_xonsh.toml` (the "command not found" row: no `alias` hint), new `tests/interpreter/test_alias_builtin.py`, rows in `tests/e2e/test_scripts.py`, `docs/builtin_unix_commands.md` (`alias`, `unalias` as builtins; removed from "Bash builtins absent"), `docs/config.md` ("Environment, aliases and other files"), `examples/rc.xo`, `docs/differences_from_bash.md` (the `alias` item: no longer provisional).
- **Start**: after T21.4.
- **Done**:
  1. `alias` per S§13.1 and decision 136: definitions, listing (`alias`, `-p`), lookup, the name rule, the statuses; a bad text's error rendered as `XoxoSyntaxError.render()` on stderr. `unalias NAME…`; builtins refused; `-a` and unknown options status 2 with a usage line.
  2. Rows (table, through the runner): `ll=ls -la` defines; `ll=` (empty text) is the empty-text error, status 1; `a=x b=` defines `a`, reports `b`, status 1; `'bad name=x'` invalid name; `-- -=cd -` defines `-`; `alias` lists sorted, quoting a `'` as `'\''`; a list alias printed with `shlex.join`; a function alias as a comment line; `alias ll nope` prints `ll`, then `alias: nope: not found`, status 1; `unalias ll`; `unalias cd` refused; `unalias -a` status 2.
  3. e2e: a file `aliases.sh` with comments, blank lines, `alias ll='ls -la'`, `alias gs="git status -sb"`, `alias ..='cd ..'`, `alias psg='ps aux | grep'`, `alias up='cd .. && ls'`, `alias grep='grep --color=auto'`, `alias sudo='sudo '`, `alias x='echo '\''q'\'''`, `unalias nothere 2>/dev/null`: `source-xoxo aliases.sh` exits 0 except for the `unalias` line's status, and `command -v` of each name prints its definition; `..` then changes the directory.
  4. The output of `alias` sourced back (`alias > f; source-xoxo f`) defines the same aliases (a row).
  5. Ruff, mypy, the suite.
- **Refs**: S§13.1, A§10.8, decisions 117 (`define_builtin`), 136; bash's `alias`/`unalias` (`help alias`).
- **Pitfalls**: the builtin's runner runs on the main thread (`define_builtin`); it calls the same hook as `aliases[…] = …`, never a second compile path. `alias` with a word holding `=` in the name part (`a=b=c`) splits at the first `=` (bash).

### T21.6 Function aliases on the main thread when alone

- **Concern**: decision 137 (b). A function alias runs in xonsh's thread even alone: its commands write to the terminal and read `/dev/null`, a program it starts has no terminal, and an exception prints xonsh's `Exception in thread {…}` line.
- **Files**: `src/xoxo/runtime/aliases.py` (`FunctionAlias`, `Group` for it), `src/xoxo/runtime/xonsh_aliases.py` (`view` for a user `FuncAlias`; the thread wrapper and its report hook), `src/xoxo/runtime/ops.py`, `src/xoxo/interpreter/aliases.py` (`report`), `tests/runtime/test_aliases.py`, `tests/backend/test_xonsh_compat.py` (`run_alias_by_params`, `parse_proxy_return`, `FuncAlias.func`, what xonsh passes as `stdin` alone and redirected), `tests/e2e/test_scripts.py`, `tests/e2e/test_pty.py` (one tty row), `docs/language.md` or `docs/config.md` (function aliases), the toml row.
- **Start**: after T21.5.
- **Done**:
  1. `view` gives `FunctionAlias(name, call)` for a `FuncAlias` not in `Builtins.names`; `resolve` gives a `Group` for it when `whole` and alone; `Ops` runs it as T21.4's groups, its status the call's.
  2. The thread path (in a pipeline, `&`, `!(…)`): the stored `FuncAlias` catches an exception, writes the report hook's text (one `xoxo: …` line and the trimmed traceback; for a `CommandError`, its one line) to the stage's stderr, and returns 1 or the `CommandError`'s status.
  3. Rows: a function printing `threading.current_thread() is threading.main_thread()` → `True` alone, in `$(f)`, `f > file`, `x |$ f`; in `f | cat` → `False`; `def f(args): $ sh -c "readlink /proc/self/fd/1"` alone with `> file` → the file; `def mkcd(args): os.makedirs(args[0]); os.chdir(args[0])` → the shell's cwd changes; `stdin` is None alone and a file object with `< file` (as xonsh, compat row); return values `None`, `3`, `"out\n"`, `("o", "e")`, `("o", "e", 4)`; `raise ValueError("bad")` alone → xoxo's traceback, status 1 at the prompt, a script stops; in `f | cat` → one `xoxo: ValueError: bad` report and status 1, no `Exception in thread`; a function `ls` that runs `$ ls -d @(args)` does not recurse; `cd` replaced by a user function runs on the main thread.
  4. A pty row (`tests/e2e/test_pty.py`): a function alias that runs `$ sh -c 'test -t 0 && test -t 1 && echo tty'` prints `tty` at the prompt.
  5. Ruff, mypy, the suite.
- **Refs**: S§9.1, S§13.1, A§10.8, decision 137; xonsh's `aliases.py` (`FuncAlias`, `run_alias_by_params`), `procs/proxies.py` (`parse_proxy_return`), read only.
- **Pitfalls**: `Builtins.names` is what keeps `cd`, `jobs`, `source` and the others on xonsh's path: never run them through the new path (they read `spec`/`stack`). A function that takes `stack` gets None alone: test that it does not crash xoxo (a `TypeError` in the user's code is the user's).

### T21.7 M21's end: the docs, the PO's rows, the checks

- **Concern**: the milestone's exit criteria; what the tasks left in the docs.
- **Files**: `docs/differences_from_xonsh.toml` (every M21 row's `[later]` removed once built, `uv run python tools/gen_docs.py`), `docs/language.md`, `docs/config.md`, `docs/differences_from_bash.md`, `docs/builtin_unix_commands.md`, `examples/rc.xo`, `project/ARCHITECTURE.md` (the "planned" and "T21.n" clauses of §5, §7.5, §10.1, §10.2, §10.5, §10.6, §10.8, §14), SPEC (the "not built yet" notes of §5.1, §5.3, §13.1), `project/STATUS.md`.
- **Start**: after T21.6.
- **Done**:
  1. Every doc section changed in M21 carries its tag; `tools/gen_docs.py --pending` lists them.
  2. A hands-on session (`project/skills/xoxo-hands-on`): `source-xoxo` of the T21.5 file at the prompt, `ll`, `psg x | wc -l`, `up`, `up | cat` (the error), a function alias running `vim -u NONE` (`:q`), `echo [[:upper:]]*`, `shopt -s dotglob`; the session's transcript summarized in the task's commit body.
  3. The suite on 3.14 with no warnings summary, the 3.13 suite (Conventions), seeds 1–6, `-m perf`.
- **Refs**: AGENTS.md (docs rules), A§16.1.
- **Pitfalls**: `docs/differences_from_xonsh.g.md` and `.g.html` are generated: edit the toml only.

### T21.8 Extended globs (not built)

The PO confirmed decision 139 on 2026-11-23: no extended globs, no option. The plan for (b) is in git (the M21 review's TASKS.md).

### T21.9 A function stage's commands follow its streams (only if the PO picks decision 137 (c))

- **Concern**: decision 137 (c): in xonsh's thread, the commands a function alias runs inherit the shell's fds; they should read and write the stage's streams.
- **Files**: to be detailed after the answer: `runtime.xonsh_aliases` (the wrapper puts the stage's fds in a `ContextVar`), `runtime.ops` (`_Plan` adds `Redirect(0, "r", "/dev/fd/N")`, `Redirect(1, "a", …)`, `Redirect(2, "a", …)` for fds the command does not route), rows for `f | cat`, `echo hi | f`, `f | f`.
- **Start**: only on the PO's answer.
- **Done**: to be written with the answer.
- **Refs**: decision 137, A§10.3 (the destination is process-wide: a capture inside the thread swaps the process's fds).
- **Pitfalls**: `/dev/fd/N` of a socket cannot be opened (ENXIO): report it as a `RedirectError`.

### T21.10 `$PWD` follows the real directory

- **Concern**: PO, 2026-11-23 (`notes/2026-11-23_xoreutils-comparison.md`, "Where the current directory lives"). The kernel's cwd is the real state; `$PWD` is the shell's logical copy. Python's `os.chdir` changes the first only: after `os.chdir("/tmp/x")`, xonsh's `cd sub` joins `sub` to the old `$PWD` and fails (checked), the prompt's `{cwd}`, `dirs`, `pushd` and `on_chdir` see the old directory. bash checks `$PWD` against the real directory before using it.
- **Files**: `src/xoxo/runtime/xonsh_builtins.py` (`wrap_cd`), `src/xoxo/runtime/xonsh_backend.py` (`chdir`; a `sync_pwd()` on the `Backend` seam, `runtime/backend.py`), `src/xoxo/repl/loop.py` or `src/xoxo/interpreter/execute.py` (where it is called), `tests/runtime/`, `tests/e2e/test_scripts.py`, SPEC (where `$PWD` is described), A§10.5–10.6.
- **Start**: after T21.7 (or any time: it touches no file of T21.4–T21.6 but `xonsh_builtins.py`).
- **Done**:
  1. `sync_pwd()`: if `$PWD` is not an absolute path naming the same directory as `os.getcwd()` (`os.path.samefile`; an `OSError` counts as not the same), `$PWD` becomes `os.getcwd()`; else it is left as is (it keeps its symlinks). `$OLDPWD` is not touched, `on_chdir` is not fired (to decide: fire it with the old `$PWD`, since xontribs and starship-like tools load state on it; interim: not fired).
  2. It runs before `cd`, `pushd`, `popd` and `dirs` (in their wrappers) and before the prompt is drawn. Rows: `os.chdir(d)` then `cd sub` lands in `d/sub`; then `$PWD` is `d/sub`; a `cd` through a symlink keeps the symlink in `$PWD` (no regression); a removed cwd leaves `$PWD` as is (bash prints it). 2b. A function alias that calls `os.chdir` runs on the main thread since T21.6 (`def mkcd(args): os.makedirs(args[0]); os.chdir(args[0])`, `aliases["mkcd"] = mkcd`): after `mkcd d`, `cd sub` lands in `d/sub` and `$PWD` names `d` at the next prompt (a row).
  3. `XonshBackend.chdir` (the subshell restore) keeps the logical path: it sets `$PWD` to the saved `$PWD` when that names the directory it went back to, not `os.getcwd()`. Row: in a symlinked directory, `$PWD` is the same after `( cd / )` and after `$(cd /)`.
- **Refs**: S§4.4 (subshells restore the directory), A§10.3.
- **Pitfalls**: the check runs per prompt: one `stat` of each path, no `realpath` walk of a slow network mount on every key (it is not on the completion path; `interpreter/sources.py` already uses `os.getcwd()`).

### T21.11 A P statement that ends normally resets `$?`

- **Concern**: PO, 2026-11-23. `$?` (`session.last_result`) is only set by commands, so after `false` then `x = 1`, the prompt (starship's red cross through `on_postcommand`'s `rtn` and `after_command`) still shows a failure for a P statement that succeeded. `run_source` returns `session.last_result.returncode` (`interpreter/execute.py`). In bash, `false; x=1` gives `$?` 0: an assignment is a command.
- **Files**: `src/xoxo/compiler/` (the lowering of a top-level statement) or `src/xoxo/interpreter/execute.py`, `tests/interpreter/` (rows at the prompt and in a script), SPEC §5.1 / §6.1 (`$?`) and §9 (what the prompt shows), `docs/differences_from_xonsh.toml` if xonsh differs (check: xonsh keeps the last command's status after a Python statement, `$LAST_RETURN_CODE`), `docs/language.md`.
- **Start**: after T21.7.
- **Done**:
  1. A top-level statement whose root is P and that ends without an exception sets `$?` to `<returncode=0>` once it has ended, so `false` then `print($?)` prints the failure and only then resets it. A statement whose root is U (a list, `$ L`) sets `$?` as today. An exception keeps today's rule (`_status_after`).
  2. To decide with the PO (interim in parentheses): a P statement that runs commands inside and does not raise (`r = ![false]`; interim: 0, the statement succeeded; `x = $(false)` raises, so it keeps its status: corrected by the M22 review); a compound P statement (`if $ false: pass`, `for`, `def`: bash gives the status of the last command run in it, 0 for `if false; then :; fi`; interim: 0); scripts (interim: the same rule, so a script whose last statement is P exits 0, as bash's last command does).
  3. Rows: at the prompt, `false` then `x = 1` gives `rtn=0` to `on_postcommand` and `$?.returncode == 0`; `false` then `true && @ x` keeps the U rule; `xoxo -c 'false\nx = 1'` exits 0; `xoxo -c 'x = 1\nfalse'` exits 1.
- **Refs**: S§9.2 (`$?` at the prompt), S§9.3 (what is a P root), `_status_after` in `interpreter/execute.py` (the rule for exceptions).
- **Pitfalls**: the reset must be outside the statement (after it), not at its start, or `print($?)` would print 0. `$LAST_RETURN_CODE` follows `$?`. A list alias or a function alias run alone (`Ops._run_group`, T21.4/T21.6) is a U command: it sets `$?` itself, as today; `aliases["f"] = f` is a P statement and resets it.

## M22

Opened by the M21 review (2026-11-23). The fixes come first; what follows them is the direction session's. Each fix is one concern, one commit (`T22.0x: <title>`), with ruff, mypy and the suite; the last one also runs the 3.13 suite.

- [x] T22.0a A user's alias named like a builtin, or that calls its own name, runs once and reaches the builtin
- [x] T22.0b `which NAME` of a text alias prints its text
- [x] T22.0c A function alias's traceback leaves out xonsh's frames
- [x] T22.0d `aliases | {…}` compiles the strings it adds
- [x] T22.0e A function alias run with `&` keeps its output

### T22.0a A user's alias named like a builtin, or that calls its own name, runs once and reaches the builtin

- **Concern**: S§13.1 ("while an alias's body runs, its own name is no alias for the commands inside it"), A§10.8, decision 142 (interim). `resolve` leaves a name it does not expand (in `expanded` or in `RUNNING`) unmarked unless it names a text alias (`XonshBackend._unaliased`), so xonsh looks it up again. Reproduced by the review (temp home): `def myls(args): print("hi", args); $ ls -d @(args)`, `aliases["ls"] = myls`, then `ls /` prints `hi ['/']`, `hi ['-d', '/']`, `hi ['-d', '-d', '/']`, then `/` (three calls: the blocked `ls` reaches xonsh's table, whose guarded copy runs `myls` in xonsh's thread, where `RUNNING` is empty, and so on); `ls / | cat` and `!(ls /)` call it twice. `def mycd(args): $ cd @(args)`, `aliases["cd"] = mycd`, then `cd /tmp` calls `mycd` three times and fails with xonsh's `Exception: Recursive calls to "cd" alias.`; `$ command cd @(args)` inside fails the same way. `alias cd='cd /tmp && pwd'` then `cd` is `xoxo: cd: command not found` (bash prints `/tmp`). The T21.6 row `def ls(args): $ ls -d @(args)` (`tests/e2e/test_scripts.py`, `COMMANDS`) checks only the output, so it cannot see the extra calls.
- **Files**: `src/xoxo/runtime/aliases.py` (`_expand`), `src/xoxo/runtime/xonsh_aliases.py` (`get`, `_Guarded.__call__`), `src/xoxo/runtime/xonsh_backend.py` (`_unaliased` removed, `_not_found`), `src/xoxo/runtime/xonsh_builtins.py` (`through_command`), `tests/runtime/test_aliases.py`, `tests/backend/test_xonsh_backend.py`, `tests/e2e/test_scripts.py`, `project/ARCHITECTURE.md` §10.8 ("planned" removed from the clause this task builds).
- **Start**: first of M22.
- **Done**:
  1. `_expand`: a command whose first word names an alias (``lookup`` gives one) but is in `expanded` or `blocked` comes out with that word as `Unaliased(name)`, the rest unchanged. Since every text alias that `resolve` does not expand is then marked, `XonshBackend._unaliased` goes (one place for the rule).
  2. `_Guarded.__call__` (xonsh's thread) runs the function with its name added to `RUNNING` for the call (a `ContextVar` is per thread: the thread starts with it empty), reset afterwards, also after an exception.
  3. `XoxoAliases.get` for an `Unaliased` name: when `_system` holds a callable entry for it that is no longer the table's entry (the user replaced a builtin: `cd`, `source`, `which`, …), it answers what xonsh's `get` answers for that entry (`self.eval_alias(entry, seen_tokens={name}, decorators=…, acc_args=rest)`); otherwise `default`, as today. A system list alias that the user replaced (xonsh's `ls`) stays gone, as in bash. `_not_found` treats such an `Unaliased` name as found.
  4. `command NAME` with NAME in `Builtins.names` (`through_command`) gives NAME as `Unaliased`, so a user's alias of that name is passed over and item 3 runs the builtin.
  5. Rows: unit rows for `_expand` (a blocked name and an already expanded one come out `Unaliased`; a function alias left to the backend in a pipeline does not) and for `get` (a replaced builtin, a replaced system list alias, a name with no system entry); e2e (`xoxo -c`): `myls` above → `hi ['/']` then `/` (one call) alone, in `ls / | cat`, in `!(ls /).wait()` and with `&`; `mycd` printing a line then `$ cd @(args)`, then `cd /tmp; pwd` → the line once, then `/tmp`; the same with `$ command cd @(args)`; `alias cd='cd /tmp && pwd'` then `cd` → `/tmp`. The T21.6 row named above is replaced by the counting one.
  6. Ruff, mypy, the suite.
- **Refs**: S§13.1, A§10.8, decisions 135, 137, 142; xonsh's `aliases.py` (`Aliases.get`, `eval_alias`), `procs/specs.py` (`resolve_alias`, the "Recursive calls" check), read only.
- **Pitfalls**: `Unaliased` must still never reach a message or a child's environment (A§10.8): `Result.cmd` and the not-found line read the text. `Builtins.names` holds the builtins as installed; `mark_system` holds the objects: compare by identity, as `_users_function` does. Do not run a replaced builtin through `Group` (its runner reads `spec`/`stack`): it stays on xonsh's path.

### T22.0b `which NAME` of a text alias prints its text

- **Concern**: A§10.8 ("`which` (xonsh's) shows the table's value"). xonsh's `which` (`xoreutils/which.py`, `print_alias`) prints `" ".join(alias)` for an entry that is not callable; a `TextAlias` is neither callable nor iterable, so `which ll` after `alias ll='ls -la'` prints xonsh's `Exception in thread {…}` and `TypeError: can only join an iterable`, status 1 (reproduced by the review, at the prompt and with `xoxo -c`). The hint for `type` (`compiler/bash_forms.py`, `runtime/notfound.py`, `docs/builtin_unix_commands.md`) sends users there.
- **Files**: `src/xoxo/runtime/aliases.py` (`TextAlias`), `tests/runtime/test_aliases.py`, `tests/backend/test_xonsh_compat.py`, `tests/e2e/test_scripts.py`.
- **Start**: after T22.0a.
- **Done**:
  1. `TextAlias.__iter__` yields its text once, with a comment that says why (xonsh's `which` joins the items of an entry that is not callable). `XoxoAliases.get` already answers for a `TextAlias` before xonsh's `Iterable` test: check that nothing else of xonsh's iterates the table's entries (`commands_cache.default_predictor_alias` tests `Sequence`, which a `TextAlias` is not).
  2. Rows: e2e `alias ll='ls -la'` then `which ll` → `ls -la`, status 0; `alias psg='ps aux | grep'` then `which psg` → `ps aux | grep`; `which -s ll` (skip aliases) unchanged. A compat row pins `print_alias`'s reading (a non-callable entry is joined with `" "`).
  3. Ruff, mypy, the suite.
- **Refs**: A§10.8; xonsh's `xoreutils/which.py`, read only.
- **Pitfalls**: do not make `TextAlias` a `Sequence` or a `str` subclass: xonsh would then expand it as a list alias.

### T22.0c A function alias's traceback leaves out xonsh's frames

- **Concern**: T21.6's report (accepted deviation: no extra `xoxo: ValueError: bad` line, which is also how a script reports any other exception). The traceback still shows xonsh's plumbing: alone, `File "…/xonsh/aliases.py", line 963, in run_alias_by_params`; in `f | cat`, that frame and `FuncAlias.__call__` (line 186) with its `...<11 lines>...` call. xoxo's own frames are already left out (`interpreter/errors.py`, `_inside_xoxo`).
- **Files**: `src/xoxo/interpreter/errors.py`, `tests/interpreter/` (the report's rows), `tests/e2e/test_scripts.py`.
- **Start**: after T22.0b.
- **Done**:
  1. `report` also leaves out the frames of xonsh's `aliases.py` (the file of `xonsh.aliases`, found by its module, not by a path written out). Other xonsh frames stay (a user calling xonsh's API keeps them).
  2. Rows: `def f(args): raise ValueError("bad")`, `aliases["f"] = f`, then `f` in a script → the traceback holds the script's frames only (`<module>`, `f`) and `ValueError: bad`, status 1; `f 2>&1 | cat` → the `f` frame and `ValueError: bad`, no `xonsh/aliases.py`, no `Exception in thread`.
  3. Ruff, mypy, the suite.
- **Refs**: A§10.8, A§11; decision 137.

### T22.0d `aliases | {…}` compiles the strings it adds

- **Concern**: `XoxoAliases._common_or` copies the merge that xonsh's `Aliases(new_dict)` built, and xonsh's own `__setitem__` reads a new string with its lexer: `m = aliases | {"z": "echo z"}` gives `m["z"] == ["echo", "z"]`, a list alias with literal words, not a compiled text alias (reproduced by the review). `aliases |= {…}` and `aliases.update(…)` already go through xoxo's `__setitem__`.
- **Files**: `src/xoxo/runtime/xonsh_aliases.py` (`_common_or`), `tests/backend/test_xonsh_backend.py`.
- **Start**: after T22.0c.
- **Done**:
  1. `_common_or` builds the result as a `XoxoAliases` with the same hooks and `_system`, copies the entries of `self`, then sets each entry of `other` through `__setitem__`; the docs follow xonsh's rule (the comment in its `_common_or`).
  2. Rows: `(aliases | {"z": "echo z"})["z"]` is a `TextAlias` of kind `command`; `({"z": "ls )"} | aliases)` raises the alias's `XoxoSyntaxError`; a dict-form entry keeps its doc.
  3. Ruff, mypy, the suite.
- **Refs**: A§10.8; xonsh's `Aliases._common_or`, `__ior__`, read only.

### T22.0e A function alias run with `&` keeps its output

- **Concern**: older than M21 (the review checked 5adc60f too), in the path T21.6 left to xonsh. `def f(args, stdout): print("p", flush=True); print("s", file=stdout, flush=True); return "r\n"`, `aliases["f"] = f`, then `f &` and `sleep 1` prints nothing at all, with `-c`, in a script and under a pty; `f` alone and `f | cat` print `p`, `s`, `r`. bash prints a background function's output. A nested command's output survives (`$ ls -d /` inside `f` prints `/`): only what goes through the thread's streams is lost. A§10.6: `start` runs every pipeline with `captured="hiddenobject"`; a background pipeline is never ended by xonsh's `CommandPipeline.end()`, which is likely what copies a `ProcProxyThread`'s output to the terminal (to check first, then fix where the cause is).
- **Files**: `src/xoxo/runtime/xonsh_backend.py` (`start`, `XonshProc`), maybe `src/xoxo/runtime/xonsh_jobtable.py`, `tests/backend/test_xonsh_backend.py`, `tests/e2e/test_scripts.py`, `project/ARCHITECTURE.md` §10.6 (what was found).
- **Start**: after T22.0d.
- **Done**:
  1. The cause, in a sentence of A§10.6; the fix in the backend (no change to `Ops` or to what a foreground pipeline does).
  2. Rows (xoxo has no `wait` builtin: `sleep 1`, or poll for the file): `f &` then `sleep 1` in a script prints `p`, `s`, `r` (in an order the row does not pin across streams), status 0; `f > out &` then `sleep 1` writes `s` and `r` to `out`; `f | cat &` still prints them; `!(f).wait().out` unchanged.
  3. Ruff, mypy, the suite, the 3.13 suite (the last fix task).
- **Refs**: A§10.6, A§10.8, decision 137; xonsh's `procs/pipelines.py` (`CommandPipeline`, `end`, `_end`), `procs/proxies.py` (`ProcProxyThread`), read only.
- **Pitfalls**: a background job's output must not wait for `jobs` or for the next prompt to appear, and must not end up in a temp file that is removed with the job.

## M23

Opened by the M22 review (2026-11-23). The fixes come first; what follows them is the direction session's (the PO stops the run after the fixes). Each fix is one concern, one commit (`T23.0x: <title>`), with ruff, mypy and the suite; the last one also runs the 3.13 suite.

- [x] T23.0a The `$?` docs say what runs: `x = $(false)` raises; the interim in its own `[open]` section
- [x] T23.0b `$PWD` is synced when xoxo reads it or starts a command
- [x] T23.0c `test_brace_alternatives` failed once under load: measure, make a failure readable

### T23.0a The `$?` docs say what runs: `x = $(false)` raises; the interim in its own `[open]` section

- **Concern**: decision 144. T21.11's SPEC §6.1 paragraph and `docs/language.md` say `x = $(false)` gives `$?` 0. It does not: `$(…)` raises when its command fails (S§9.2, `docs/language.md` "A failing command"), so the statement ends with an exception and `$?` is 1 (checked by the review: `x = $(false)` then `echo $?` prints `1` at the prompt; with `-c` the script stops, status 1). The interim's real cases are a statement that ran commands that did not raise: `r = ![false]`, `if $ false: …`, a `try` that caught a failed `$(…)`. Also, the interim sits inline in `### The result [PO]` as a `` `[open]` `` word, which `tools/gen_docs.py --pending` cannot list. And the row `(["false", "$ true && @ x"], 1)` of `AFTER_P_STATEMENT` passes only because the fake's second status makes `true` fail: with `true` succeeding, `@ x` would be a `NameError`.
- **Files**: `project/SPEC.md` §6.1 (the paragraph T21.11 added), `docs/language.md` ("The result", a new section in "Failures"), `tests/interpreter/test_execute.py` (`AFTER_P_STATEMENT`), `tests/e2e/test_scripts.py` (`COMMANDS`).
- **Start**: first of M23.
- **Done**:
  1. SPEC §6.1: the interim sentence gives `r = ![false]`, `if $ false: pass` and a `try` that caught a failed `$(…)` as the cases that give 0, says that `x = $(false)` raises and so keeps the failure, and cites decision 144. The rest of the paragraph stays.
  2. `docs/language.md`: "The result [PO]" keeps the rule (a Python statement that ends normally resets `$?`: `false` then `x = 1`; a script whose last statement is Python exits 0) without the `[open]` sentence. A new section `` ### `$?` after a Python statement that ran commands [open] ``, right after `` ### `$?` after an error at the prompt [open] ``, gives the interim with its three examples, says `x = $(false)` keeps the failure, and names the option and decision 144. `uv run python tools/gen_docs.py --pending` lists it with `#144`.
  3. Rows: `AFTER_P_STATEMENT` gains a failing capture `x = $(false)` → 1 (an exception: `_status_after`) and `r = ![false]` → 0; the `$ true && @ x` row becomes one whose statements all run as written (`x = 1` first, and a fake where `true` succeeds, status 0; or `$ false && @ x` with status 1 and a comment that says `@ x` is not reached). e2e: `x = $(false)` alone as a script → status 1.
  4. Ruff, mypy, the suite.
- **Refs**: S§6.1, S§9.2, decisions 67, 144; T21.11.

### T23.0b `$PWD` is synced when xoxo reads it or starts a command

- **Concern**: decision 143. T21.10 syncs `$PWD` before the prompt and in the `cd`, `pushd`, `popd`, `dirs` wrappers only. In a script, and inside one input at the prompt, what follows a bare `os.chdir` reads a stale `$PWD`: `xoxo -c $'import os\nos.chdir("/tmp")\necho $PWD'` prints the start directory (checked by the review; `pwd` prints `/tmp`). A child gets the stale value too (`printenv PWD`; `sh` and `bash` check `$PWD` themselves, most programs do not). Also: no row fails if `Repl.run` stops calling `sync_pwd` (every e2e row goes through `cd`), and `FakeBackend.sync_pwd` is not the real rule (no `isabs`; a removed cwd makes `os.getcwd()` raise).
- **Files**: `src/xoxo/runtime/ops.py` (`_ExpansionEnv.env_str`, `Ops.env`, `Ops.run`, `Ops.start`, `Ops.feed`), `tests/fakes.py` (`FakeBackend.sync_pwd`), `tests/runtime/test_ops.py`, `tests/repl/test_hooks.py` (or the module with `Repl.run`'s rows), `tests/e2e/test_scripts.py`, `docs/builtin_unix_commands.md` (`cd`), `project/ARCHITECTURE.md` §10.6 (the `sync_pwd` row).
- **Start**: after T23.0a.
- **Done**:
  1. `Ops` calls `self._session.backend.sync_pwd()`: in `_ExpansionEnv.env_str` when the name is `PWD` (a word reads `$PWD`); in the `Ops.env` property (Python code reads or writes `$NAME`: the name is not known there, so for every name; one `getcwd` and two `stat`s, and execution speed is not a budget); and before a pipeline starts in `run`, `start` and `feed` (the child's environment). No other caller: completion and the LSP read no `Ops`.
  2. `FakeBackend.sync_pwd` follows `xonsh_builtins.sync_pwd`'s rule (`isabs`, `os.getcwd()`'s `OSError` keeps `$PWD`) and counts its calls in a public attribute.
  3. Rows: e2e scripts `import os` + `os.makedirs("d")` + `os.chdir("d")`, then each of `basename $PWD`, `@ print(os.path.basename($PWD))`, `printenv PWD | xargs basename` → `d`; `for n in ["a", "b"]: os.makedirs(n); os.chdir(n); $ basename $PWD` → `a`, `b`. A unit row in `tests/runtime/test_ops.py`: `Ops.word` of `$PWD` after `os.chdir` gives the new directory (FakeBackend). A REPL row: an input that runs `os.chdir(d)`, then the fake's count (or `$PWD`) shows `sync_pwd` ran before the next prompt; the row fails when the call in `Repl.run` is removed (check by removing it once).
  4. `docs/builtin_unix_commands.md` (`cd`): `$PWD` is set from the real directory when xoxo reads it, starts a command, draws the prompt, or runs `cd`, `pushd`, `popd`, `dirs`. A§10.6's `sync_pwd` row says the same.
  5. Ruff, mypy, the suite.
- **Refs**: A§10.5, A§10.6, decision 143; T21.10.
- **Pitfalls**: `$PWD = "/x"` in Python goes through `Ops.env` too: the sync runs first, then the assignment wins (a row). `sync_pwd` writes `XSH.env`: main thread only; never from a completion or LSP thread. `@.env["PWD"]` reads the backend directly and is not synced: leave it (say so in the A§10.6 row).

### T23.0c `test_brace_alternatives` failed once under load: measure, make a failure readable

- **Concern**: the T21.11 implementer saw `tests/e2e/test_complete.py::test_brace_alternatives` fail once in a full `-n auto` run; it passed alone and in the next full run, and its failure text was not kept. The review ran the file 25 times with `-n 8` beside the 3.13 suite and seeds 1–2: no failure. Path completion has no deadline (`config.completion_timeout` is jedi's and carapace's), so the cause is unknown; the row's assertions compare item lists only, so a failure would not show the markers or the context.
- **Files**: `tests/e2e/test_complete.py`.
- **Start**: after T23.0b (independent of it).
- **Done**:
  1. Each assertion of `test_brace_alternatives` (and of the file's other path rows) carries the whole document as its message (`assert …, document`), so a failure shows the markers, the context and the items.
  2. The measurement of Conventions "Flaky tests": the row in a loop of 50 under load (a full `tools/test.py -n auto` started beside it, restarted when it ends). If it fails, the cause and its fix go in this commit, with the failing document in the body; if not, the body gives the count and the load, and the task closes.
  3. Ruff, mypy, the suite, the 3.13 suite (the last fix task).
- **Refs**: Conventions "Flaky tests", `project/skills/xoxo-testing`.
