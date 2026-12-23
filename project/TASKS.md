# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's), `backlog/agent-proposed.md` and `backlog_xonsh` (changes to Xonsh). Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `../docs/language/reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

M71, then M72. Both are designed and can be built now; no task waits for the PO.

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

<!--
## Wish list

To design and do only if it betters the project, ux+code. wishes can be split into multiple tasks.
-->

## M71 Prompt marks: the mode of the line and of the cursor

The PO's request, as written:

> j'aimerais que le caractère $ du prompt change selon le mode (du début) de la ligne : @ pour P. Un '$ ' ou '@ ' initial, ou auto-changement U→P, change le mode de la ligne
>
> et si possible un 2e caractère qui corresponde au mode *au curseur*. J'aimerais avoir les 2 côte à côte
>
> ```console
> repl$$ _
> repl$@ @ _
> repl$@ import _
> repl@@ if True:
>            _
> repl@$ if True:
>            $ _
> repl$@ echo a \
>            @(_
> ```
>
> mais au niveau perf, il faudrait qu'un prompt starship soit généré une fois, puis que seul le caractere de mode change à chaque frappe (et encore, il faudra confirmer que c'est bien fluide). Est-ce qu'une lambda définie par l'utilisateur `config.prompt = lambda: my_template.format(line_mode=line_mode, cursor_mode=cursor_mode)` (avec 2 variables rendues disponibles) serait assez réactive, sans flicker ? auquel cas on pourrait exposer un setting pour rafraichir le prompt à chaque frappe, et le debounce de starship ou autre prompt "lent" peut se faire dans la conf utilisateur. ou alors le prompt configuré par l'utilisateur contient des variables/placeholder comme dans xonsh et xoxo remplace de façon plus efficace en interne. Un avantage de l'interne serait que si la lambda de l'utilisateur raise, ça ne lui fait pas une stack à chaque frappe, seul Entrée relance son code à lui.
>
> related: `$ @ x` gets a hint; `@ ` does not switch to Python there (T70.8) → un début de statement pourrait être `([$@]\s+)*` et c'est le dernier qui compte. mais nice to have, pas d'ajout de complexité pour ça.

### Design

`config.prompt` and `config.right_prompt` may hold two **marks**, `{line_mode}` and `{cursor_mode}`. The user's function still runs once per prompt; xoxo replaces the marks by `$` or `@` at each keystroke. The default prompt becomes `xoxo{line_mode}{cursor_mode} `, so an empty line shows `xoxo$$ `. Why marks and not a function called at each keystroke: decision 211.

```xoxo
config.prompt = "{line_mode}{cursor_mode} "
config.prompt = lambda: $(starship prompt --status=@($?.returncode)) + "{line_mode}{cursor_mode} "
```

**What each mark says**

- `{line_mode}`: the default mode of the cursor's line, that is, how a statement that does not say is read there. A continued line (`\`, an open bracket) is part of the line that it continues.
- `{cursor_mode}`: the mode of the text at the cursor, as read from what is before it (a prefix scan, as completion does).

| Before the cursor | Shown |
|---|---|
| nothing, `ls `, `impor`, `import` | `$$` |
| `@ `, `import `, `x = `, `print(` | `$@` |
| `if True:⏎` and four spaces | `@@` |
| the same, then `$ ` | `@$` |
| `echo a \⏎    @(` | `$@` |
| `x = $(` | `$$` |

The mark turns to `@` when the text can no longer be a command: after the space of `import `, not before.

**Question for the PO** (one function to change, T71.1): what does the first mark show after a mode switch? The request says that an initial `@ ` or an automatic U→P changes the mode of the line; its six examples show the first mark unchanged (`$@ @ _`, `$@ import _`).

- A, built: the line's default, as in the six examples. The two marks say different things: what the line expects, and what is being typed.
- B: the mode of the statement, as in the sentence. `@ _` and `import _` show `@@`, and `$ _` in a block `$$`. The marks then differ only inside a form (`echo @(`).

**Checked in a throwaway copy** (120 columns, a colored prompt, prompt_toolkit 3.0.53)

- No flicker: prompt_toolkit writes only the cells that changed, one character for a mark.
- It asks for the prompt 7 to 85 times per render. So the marks are computed once per (text, cursor), and the ANSI text is parsed once per prompt.
- The marks then cost at most 0.2 ms p99 per keystroke, in a 10 kB buffer too. A user's function that does the same work at each call adds 1 ms per keystroke to a short line and 12 ms in 10 kB. Starship takes about 6 ms per call: too slow at any of these rates.

**Left out**: `$ @ x` read as Python (`([$@]\s+)*`, the last one counts). The request wants no complexity for it, and it changes the tokens, the parser and the hint of T70.8. After `$ @ ` the marks show `$$`, which is what xoxo reads.

### [ ] T71.1 The scan says the mode of the line and of its end

- **Concern**: a scan knows both modes and does not give them: `ScanResult.next_default` is the default after a `;`, not at the line's start.
- **Do**:
  - `syntax/scan_state.py`: `ScanState.line_mode`, the default mode at the start of the logical line, initialised to `default`. `scan_module._new_line` and the indented case of `_line_start` set it with `line_default`. `;` and `&` do not change it.
  - `LineState` (`syntax/tokens.py`) gets the field too: `open_body` saves it, `close_body` restores it. `open_body` does not change it: `echo $(` is still on its line.
  - `ScanResult` gets `line_mode` and `end_mode` (`mode_of(self.top)`), filled by `ScanState.result`.
  - New `syntax/marks.py`: `modes_at(text: str, cursor: int, cache: ScanCache) -> tuple[Mode, Mode]`, the line's then the cursor's, from `cache.scan(before, stop=len(before))`. This is the function that the PO's answer would change.
  - A leading blank only keeps the input out of the history: when the text before the cursor starts with a blank, scan `split_margin(before + "x")[1][:-1]`. The `x` keeps the indentation of a last line that is still empty.
- **Tests**: a table in `tests/syntax/test_marks.py`, with `¦` for the cursor: every row above, and `ls; ¦` `$$`, `import os; ¦` `$@`, `@@⏎¦` `@@`, `$(⏎    ¦` `$$`, `$(⏎  if a:⏎     ¦` `@@`, `x = $(ls)¦` `$@`, `echo "a @(b¦` `$@`, `¦@ x` `$$`, ` ls¦` `$$`, ` if a:⏎     ¦` `@@`. One more test: a resumed scan (one cache, a text typed character by character) gives what a fresh cache gives.
- **Done**: the tests pass, and `-m perf` (the scanner is a budgeted path).
- **Files**: `src/xoxo/syntax/{scan_state,scan_module,tokens,marks}.py`, `tests/syntax/test_marks.py`.

### [ ] T71.2 The marks in the prompt

After T71.1.

- **Do**:
  - `config.py`: `DEFAULT_PROMPT = "xoxo{line_mode}{cursor_mode} "`; the docstring of `prompt` names the marks.
  - `repl/prompt.py`: a class `MarkedPrompt`, a callable that prompt_toolkit calls for the fragments.
    - Built from the text and a function that gives the two modes. It replaces each mark by a noncharacter (U+FDD0, U+FDD1) and parses the ANSI text once. `ANSI` gives one fragment per character, so a mark keeps the style around it, and a call only swaps those characters.
    - `_text` returns it when the text holds a mark, else `ANSI(text)` as today. The fallbacks go the same way, so a function that raises gives the default prompt with its marks.
    - Only the exact texts `{line_mode}` and `{cursor_mode}` are replaced, with `str.replace`, never `str.format`: a prompt may hold other braces.
  - `repl/loop.py`: `Repl` computes the modes of `self.prompt.default_buffer.document` with `modes_at`, and keeps the last result by (text, cursor). It uses a `ScanCache` of its own: the lexer scans the whole text and the marks a prefix, and on a shared cache each would undo the other's when the cursor is not at the end.
  - No key binding and no `invalidate`: prompt_toolkit redraws after each key.
- **Tests**:
  - `tests/repl/test_prompt.py`: the default prompt; marks in a string, in a function's text and in the right prompt; the style kept around a mark; other braces untouched; the user's function called once while the modes change; a function that raises.
  - `tests/repl/test_repl.py`: through a pipe input, the prompt after typing `@ x` shows `$@`.
  - `tests/repl/test_lexer_perf.py`: a keystroke at the end of 10 kB, with the lexer and the marks, within F8's threshold. Add the marks to F8's line in `architecture.md`.
  - `tests/e2e/test_pty.py` looks for `xoxo$` in several places: `_at_prompt` must look for `xoxo$$`, the others should too. `tests/e2e/README.md`: scenarios 1 and 28 (the continuation line now has seven blanks), and a new one that types the table above.
- **Docs**:
  - `docs/interactive.md`, The prompt text: the marks, the table, the Starship line of the design. In an f-string they are written `{{line_mode}}`. Written in `starship.toml` they work too, unless `STARSHIP_SHELL` is `xonsh` (Starship then doubles the braces) or another shell (it adds that shell's escapes).
  - `docs/config.md`: the default of `prompt`.
  - `src/xoxo/data/rc.xo`: the marks in the comment of the prompt section, and a commented Starship line that adds them. The active line stays as it is.
  - `docs/language/differences_from_xonsh.toml`: the rows `Prompt` and `prompt`, then `uv run python tools/gen_docs.py`.
  - `docs/language/reference.md`, "Switching the top-level default": it says that a line `$$` restores U, that `@@` may come later in a file, and that the prompt shows the default. None of it is built: `$$` is an error, and `@@` is only for the first statement line of a file (the glossary and the tour say so). Write what is built.
- **Done**: the tests and the four checks pass, `-m perf` too, and the suite on 3.13. By hand in agent-tui with a temp home: the PO's six examples, then `config.prompt` set to the Starship line above.
- **Files**: `src/xoxo/config.py`, `src/xoxo/repl/{prompt,loop}.py`, `src/xoxo/data/rc.xo`, the tests and docs above.

## M72 Ten bugs and polishes from the backlog

The PO's request: "Do 10 bugs/polishes from agent-proposed.md".

T72.1–T72.9 are the ten items (T72.5 takes two); T72.10 is a bug found while planning them. One short session each, in any order except T72.5 after T72.4 and T72.10. The changes were tried on de39ef4 in a throwaway copy, except where a task says otherwise (T72.9: only the failure). A user-visible change is written in the doc that the task names, in the same commit. The last task done also runs the suite on 3.13.

Chosen because the fix is clear and local. Left in the backlog: what needs a design (`export` after `||`, a stage that does not end) or contradicts a decision (`~` and `$x` in p-strings: decision 152).

### [ ] T72.1 `$?` after a subshell that Python ends

- **Concern**: `( @ import sys; sys.exit(5) ) || echo $?` prints 0; `( exit 5 ) || echo $?` prints 5. `semantics._in_context` makes a `Result` from the `SystemExit` and does not set `$?`.
- **Do**: there, set `session.last_result` to that `Result` before returning it.
- **Tests**: a table of `.xo` cases next to those of `( exit 5 )`: `( @ exit(5) ) || echo $?` → 5; `sys.exit("msg")` → `msg` on stderr, then 1; `( false; @ exit(0) ) && echo $?` → 0; the same in `${ … }`.
- **Done**: these rows and the suite pass.
- **Files**: `src/xoxo/runtime/semantics.py`, `tests/cases/`.

### [ ] T72.2 Highlighting: the names that a buffer binds, read by part

- **Concern**: `test_f8_a_keystroke_with_names_that_nothing_defines` fails in about 1 run of 5 (p99 of 6.1–6.5 ms against 6). The budget is right: `bound_names` reads the tokens of the whole buffer at each keystroke, 60 % of the time.
- **Do**: `syntax/bound_names.py`: a class `BoundNames` whose `names(text, result)` keeps the names of each part of the text between two checkpoints.
  - The key of a part is the checkpoint's `stmt_default` and the part's text; `Checkpoint.tokens` gives its tokens. No statement crosses a checkpoint.
  - Keep only the parts of the last text. `bound_names` stays, as the function of one part and for the tests.
  - `XoxoLexer` holds one.
- **Tried**: median 3.0 → 1.1 ms, p99 6.0 → 2.5 ms.
- **Tests**: on the programs of `tests/programs.py`, edited at several places with one `BoundNames` and one `ScanCache`, `names` equals `bound_names` of a fresh scan. The threshold does not change.
- **Done**: the row passes 20 times in a row, its file run alone; `-m perf` passes.
- **Files**: `src/xoxo/syntax/bound_names.py`, `src/xoxo/repl/lexer.py`, `tests/syntax/`.

### [ ] T72.3 Completion of `$NAME` in a p-string

- **Concern**: `p"$HOME/⇥` says "No such file or directory: $HOME/", although `p"$HOME/x"` expands.
- **Do**: `completion/providers/paths.py`, `_typed`: for a `PyStrPath` with `path`, replace `$NAME` and `${NAME}` in the directory part by `sources.env_str`. An unset name stays as typed, as Xonsh's `expand_path` leaves it (decision 152). `${NAME:-x}` is no form of p-strings: leave it. The name typed after the last `/` is not expanded.
- **Tests**: rows in `tests/completion/test_paths.py`: `p"$HOME/su¦`, `p"${HOME}/¦`, `pf"$HOME/su¦`; unchanged: `"$HOME/su¦` (a plain string) and `p"$NOPE/¦` (the marker).
- **Done**: these rows and `-m perf` pass.
- **Files**: `src/xoxo/completion/providers/paths.py`, `tests/completion/test_paths.py`.

### [ ] T72.4 `jobs` shows redirections as typed

- **Concern**: `sleep 9 < f &` is listed as `sleep 9 '<' f &`. Xonsh's job holds one flat list of words, where a redirection can no longer be told from an argument.
- **Do**: give the backend the text.
  - `runtime/pipeline.py`: a function next to `_display` that also writes each command's own redirections (`> 'a b'`, `2>&1`, `<<< word`), from the commands before `Plan` adds the files of captures and stdin. `_display` stays: it is in messages and in `Result.cmd`.
  - `Backend.start` takes that text, from `semantics._run` (a job stopped by ^Z) and `semantics.start`. `XonshBackend` stores it in the entry of Xonsh's job table, and `add_thread_job` gets the same text. `job_command` returns it, and keeps its present code for jobs that Xonsh's own code starts.
  - The `Done` notice (`session.background.add`) uses it too.
- **Tried**: the storage in the job table, with the redirections taken in the backend. That is too late: `!(p |-o)` then shows its temp files, and with T72.5 every thread job shows `/dev/fd/N` (it broke two rows of `groups.xo`).
- **Tests**: `tests/backend/test_xonsh_backend.py`: `sleep 5 > "a b" 2>&1 < /dev/null &`, `sleep 5 "<" &` (stays quoted), `sleep 5 | cat > f &`, `( sleep 5 ) > f &`, `!(sleep 5 |-o)` (no temp file shown). The row `( sleep 2 ) > /dev/null &` of `tests/cases/groups.xo` now lists its `> /dev/null`. By hand: ^Z on `sleep 30 < /dev/null`, then `jobs`, `fg`.
- **Files**: `src/xoxo/runtime/{pipeline,semantics,backend,xonsh_backend,xonsh_jobtable}.py`, `tests/fakes.py`, tests.

### [ ] T72.5 A job that is a thread keeps the streams it started with

After T72.4, or `jobs` shows the redirections that this task adds; and after T72.10, whose bug it would spread to every such job. Two backlog items.

- **Concern**: a job that is a subshell, a group or a function alias uses the descriptors of the shell as they are when each of its commands starts.
  - `( sleep .3; echo a ) &` then `x = $(sleep 1)` puts `a` in `x`: a wrong value, without an error.
  - In `( cat ) &`, `cat` and the prompt share the keys.
- **Do**: `semantics.start`, when a command is a stage or a function alias (`FunctionAlias`) and `THREADED` is not set:
  - copy descriptors 1 and 2 (`os.dup`), and open `/dev/null` as 0;
  - give them to `Plan`, which passes them to `_inherit` as it does `Threaded.fds`: they become `/dev/fd/N` redirections, never over one that the user wrote;
  - close them once `backend.start` has returned, also when it raises: Xonsh has opened its own by then.
- **Choice**: stdin is `/dev/null`, as for a background command of a bash script. bash's prompt stops such a job instead (`SIGTTIN`), which a thread cannot be.
- **Tried**: both examples, a function alias that prints and runs commands, and `< file` on the subshell.
- **Tests**: rows for these in `tests/e2e/`. Wait on a file or on the job, not on a delay alone. One row counts the shell's `/dev/fd` before and after ten jobs.
- **Docs**: `docs/language/reference.md`, Background: two items of the list change ("it writes where the shell writes at the time", "a command of it that reads the terminal"). A program started by such a job still has a terminal as its stdout.
- **Files**: `src/xoxo/runtime/{semantics,pipeline}.py`, tests, the doc.

### [ ] T72.6 `cd`, `pushd` and `popd` as a stage stay in it

- **Concern**: `cd /tmp | cat` changes the shell's directory; in bash every stage is a subshell.
- **Do**: add the three names to `_SUBSHELL_BUILTINS` (`runtime/xonsh_aliases.py`). They run on the main thread, where `Fork._run` already uses `subshell`.
- **Not here**: `source-bash f | cat` still sets the shell's variables (adding the name is not enough: tried), and `exit 3 | cat` still ends the shell. Both stay in the backlog.
- **Tests**: `.xo` cases: `cd /tmp | cat` then `pwd`; `pushd /tmp | cat` then `pwd` and `dirs`; `cd /tmp | pwd` prints the old directory; `cd /tmp` alone, and in `{ cd /tmp; }`, still moves the shell.
- **Docs**: if `docs/language/differences_from_bash_and_zsh.md` lists the difference, remove these three from it.
- **Files**: `src/xoxo/runtime/xonsh_aliases.py`, `tests/cases/`.

### [ ] T72.7 Too many nested brackets: an error, not a traceback

- **Concern**: about 150 nested `( ` or `$(` give a `RecursionError` traceback of the parser. 250 `[` give Python's "too many nested parentheses", in one line.
- **Do**: `compiler/__init__.py`: `compile_xoxo`, `compile_alias` and `_analyse` (the language server) turn a `RecursionError` into an `XoxoSyntaxError` with Python's words, "too many nested parentheses", at the deepest opener. One helper finds it by counting openers and closers in the tokens of `scan`, which does not recurse. Catch only around the parse, lowering and compilation, never around the run.
- **Tests**: `tests/compiler/`: 1000 nested `( `, `$(` and `[`, each a one-line error with status 1; an alias with such a text; `analyse` returns the error. Do not test the exact limit: it depends on the depth of the caller's stack.
- **Files**: `src/xoxo/compiler/__init__.py`, tests.

### [ ] T72.8 `set -x` and `trace on` at the prompt and in `xoxo -c`

- **Concern**: Xonsh's tracer follows files by absolute path. At the prompt each input is its own `<xoxo-N>`, so `set -x` traces nothing after its own input. In `xoxo -c` it prints `<string>:2:` without the line's text.
- **Do**:
  - New `interpreter/line_trace.py`: a tracer of xoxo's own for sources that are not files, on `sys.monitoring` (3.12+). A tool id of its own, the global `LINE` event, and a callback that prints `NAME:LINE:text` as Xonsh does, once when the same line comes twice in a row. It returns `DISABLE` for all other code, so the rest of Python costs one event per line. `restart_events()` when it is turned on.
  - The name does not say enough: code that `dataclasses` makes is named `<string>` too, and tracing it breaks on its line numbers. `compiler/__init__.py` keeps the code object of each input next to its source, and `is_compiled(code)` says whether `code` is that object or one in its `co_consts`, at any depth. Files and aliases (`<alias …>`) are not traced here.
  - `builtins/options.py`, `trace_calling_code`: a source whose name starts with `<` turns this tracer on or off; a file stays with Xonsh's.
  - `trace on` and `trace off` without a file go through the same function: a new builtin `trace` handles these two and passes everything else to Xonsh's.
- **Choice**: at the prompt it stays on for later inputs until `set +x`, as in bash. Functions defined by earlier inputs are traced too.
- **Tried**: the tracer and `set -x`, at the prompt and with `-c`; not the `trace` builtin.
- **Tests**: `tests/e2e/test_trace.py`: `-c`, two inputs at the prompt, a loop, a function defined before, a `@dataclass` in `-c`, a subshell stage, `set +x`, a script file unchanged, `trace on` alone.
- **Docs**: `docs/builtin_unix_commands.md`, `set` and `trace`.
- **Files**: `src/xoxo/interpreter/line_trace.py`, `src/xoxo/interpreter/builtins/`, `src/xoxo/compiler/__init__.py`, tests, the doc.

### [ ] T72.9 Rule 1's test: the exception of an unterminated string

- **Concern**: `tests/syntax/test_rule1.py` may fail under a rare hypothesis seed on `pf"{g"a b" }(⏎` with default P. The whole text is one ERROR, "unterminated string literal" (P); a prefix can still be closed, so it reads the g-string (U). The text is invalid and both readings are right: a test to correct, not the scanner.
- **Do**: `check_prefixes` skips the characters that an "unterminated string literal" ERROR of the whole scan covers. The module docstring lists it with the declared exceptions.
- **Tests**: the text joins `REGRESSIONS`; it fails there without the change (checked).
- **Done**: `tests/syntax` passes with seeds 1–6.
- **Files**: `tests/syntax/test_rule1.py`.

### [ ] T72.10 A failed command of a stage or a job reads as a success, under load

Before T72.5. Not from the backlog: found while trying T72.5.

- **Concern**: `( false; echo no $? ) 2>/dev/null | cat` sometimes prints `no 0`: 30 runs of 400, 24 at once. The same for a job whose streams are redirected (13 of 400).
- **Cause**: the race that `install_locked_waitpid` (`runtime/xonsh_jobtable.py`) describes, on a path that it misses. A command whose output Xonsh reads in a thread is a `PopenThread`, a wrapper around the `Popen`:
  - the lock is on the `Popen` (`proc.proc._waitpid_lock`), so the wrapper finds none and does not lock;
  - `xonsh.procs.posix` imported `proc_untraced_waitpid` by name, so it still calls Xonsh's own.
- **Do**: in `install_locked_waitpid`, take the lock of `proc.proc` when `proc` has none, and also replace the name in `xonsh.procs.posix`. Complete the comment above it.
- **Tried**: 0 wrong of 1200 runs, 24 at once; `tests/backend` and `tests/e2e/test_scripts.py` pass.
- **Tests**: `tests/backend/`: `proc_untraced_waitpid` is the wrapped one in both modules, and it takes the lock of a `PopenThread`'s process (a fake with a recording lock). The race itself is checked by hand with a loop under load, not by a row.
- **Files**: `src/xoxo/runtime/xonsh_jobtable.py`, `tests/backend/`.
