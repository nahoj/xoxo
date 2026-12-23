# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's), `backlog/agent-proposed.md` and `backlog_xonsh` (changes to Xonsh). Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `../docs/language/reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

M70 is built, reviewed and fixed; it is left to check and close. Nothing waits for the PO.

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

## M70 Misc. bugs and polish

Independent tasks, in any order, one short session each. The causes and the changes marked "tried" were checked on 746c98d in a throwaway copy. T70.5–T70.10 come from the polish candidates of `backlog/agent-proposed.md`; the ones left there need a design or a PO decision, or concern invalid text only.

For all: a user-visible change is written in the doc named by the task, in the same commit. T70.3 and T70.4 touch completion, a budgeted path: run `-m perf`. The last task done also runs the suite on 3.13 (Conventions).

### [x] T70.1 CI: a test needs `XDG_DATA_DIRS` in the environment

- **Concern**: on the Ubuntu runner, `tests/cases/variables.xo:220` (`XDG_DATA_DIRS = ["/a", "/b"]`, then `printenv XDG_DATA_DIRS`) prints nothing. The test is wrong, not xoxo: a global is the environment variable only when that variable is set (`docs/language/reference.md`, Variables; "a default that Xonsh registers is not set"). A desktop session sets `XDG_DATA_DIRS`, the runner does not. Reproduced with `env -u XDG_DATA_DIRS uv run tools/test.py -n auto tests/e2e/test_scripts.py`: this row fails, the 804 others pass.
- **Do**:
  - `tests/e2e/conftest.py`, fixture `xoxo`: `env["XDG_DATA_DIRS"] = "/usr/local/share:/usr/share"`, next to `EDITOR` and with the same comment.
  - `variables.xo`: the first line of the file, which says that `EDITOR` is inherited, says it of `XDG_DATA_DIRS` too.
  - Do not change the row, nor what a global exports.
- **Done**: the whole suite passes with `env -u XDG_DATA_DIRS uv run tools/test.py -n auto`, and without the `env -u`.
- **Files**: `tests/e2e/conftest.py`, `tests/cases/variables.xo`.

### [x] T70.2 Tests: an exception in a key binding fails the test

- **Concern**: a test types into `Repl` through a pipe. When a key binding raises, prompt_toolkit's `Application._handle_exception` prints the error and opens a "Press ENTER to continue" prompt on the same pipe, which fails and is handled the same way, without end: about 60 MB/s per worker, 64 GB filled once (2026-12-14).
- **Choice**: replace that handler in the tests by one that ends the prompt with the exception (tried). Set aside:
  - `set_exception_handler=False`: asyncio logs the error and the prompt goes on waiting for keys, so the test hangs;
  - a memory limit per worker: it needs a number that fits every test, and kills the worker instead of naming the test.
- **Do**:
  - `tests/conftest.py`: a session-scoped autouse fixture that patches `prompt_toolkit.application.Application._handle_exception(self, loop, context)`. The replacement takes `context.get("exception")`, or a `RuntimeError` of `context.get("message")`, and calls `self.exit(exception=…)` when `self.future` is not None and not done. Import prompt_toolkit inside the fixture. Its docstring says why it exists.
  - `run_repl` in `tests/repl/test_completion.py`: `typist.join()` in a `finally`, still inside the `with create_pipe_input()`, or the thread would write to a closed descriptor when `run()` raises.
  - Nothing changes in `src/`: at a real terminal the user can press Enter.
- **Tests**: `tests/repl/test_completion.py`: with `xoxo.repl.keys.handle_enter` monkeypatched to raise `ValueError("boom")`, `run_repl` of `a` and Enter raises that `ValueError`. To see it fail without the fixture, limit the memory first: `(ulimit -v 6000000; timeout 20 uv run pytest -n0 …)`.
- **Done**: that test passes, and so does the full suite. If another test now fails with an exception that was hidden until now, report it: do not silence it.
- **Files**: `tests/conftest.py`, `tests/repl/test_completion.py`.

### [x] T70.3 Completion of `=NAME`

- **Concern**: `=NAME` is the path of a program (decision 200), but `ls -l =py⇥` looks for files called `=py…` and offers nothing.
- **Examples**: `ls -l =pyth⇥` → `=python3 `; `=gi⇥` (command name), `cat < =gi⇥`, `A==gi⇥` → `=git `. Unchanged: `ls '=py⇥` and `ls \=py⇥` (quoted: text), `[[ a == =py⇥` (not expanded there), `ls --x=py⇥` (a value after `=`).
- **Choices**:
  - at least one character of the name is typed. `=` alone is text for xoxo, so `ls =⇥` stays as it is; zsh lists every program there.
  - programs only, as the expansion skips aliases and builtins: `cd` is not offered; `ls` is, although an alias has that name too.
  - not inside a g-string, where a finished word is written differently and nobody types it.
- **Do**:
  - `completion/contexts.py`: `Program(prefix, span)`, a program name after `=`; `span` is the name only, as for `User`. Add it to `Located`.
  - `completion/analyze.py`, `_Reader.context`: for the roles `"arg"` (the command name included), `"target"` and `"assign"` (its value: `current.tokens[1:]`), when `self.view.glob` is false and the word is one `W_TEXT` token whose text matches `=[A-Za-z_][A-Za-z0-9_.+-]*` whole. A small method that returns the context or None, called before the three branches; `export` names are not concerned.
  - The programs: `commands()` says `"alias"` for a name that is both, so a new `programs()` in the `Sources` protocol, the names of the executables of `$PATH`:
    - `runtime/backend.py` and `xonsh_backend.py`: `program_names()`, from `XSH.commands_cache.all_commands` under `_COMMANDS_LOCK`. An entry is `(path, flag)`, and `flag is True` is an alias with no program: leave it out;
    - `interpreter/sources.py`; `lsp/sources.py` (`PathIndex.names`); `FakeBackend` and `FakeSources` in `tests/fakes.py`, with an argument for names that are both.
  - `completion/providers/commands.py`: `provide_programs`, those that match the prefix (`rank.matches`) and that the pattern above accepts after the `=` (not `[` nor `2to3`), kind `"command"`.
  - `routes.py`: the route. `quoting.insertion`: the name and a space, at `span.start`.
- **Tests**: rows in `tests/completion/contexts.py` (`U_TABLE`) for each example, the unchanged ones included; `test_routes.py` (the table of kinds, `expected_provider`); `test_engine.py` (insertion, a name that is both, one that is only an alias, `2to3`); `tests/interpreter/test_sources.py` for the real backend.
- **Docs**: `docs/interactive.md`, "What Tab completes" (the sentence and one example) and "What each position offers".
- **Done**: `uv run xoxo --complete 'ls -l =pyth'` lists `python3 `; the suite and `-m perf` pass.

### [x] T70.4 Completion of the glob qualifiers, with descriptions

- **Concern**: after `ls *(⇥` there is only the marker "`(` inside a word", because the scanner sees an unfinished form.
- **Examples** (the menu shows each letter with its description):
  - `ls *(⇥`, `echo **/*.log(⇥`, `ls f(⇥`, `ls "a b"*(⇥`, `x = g"*(⇥`, `cat < *(⇥`: all the letters;
  - `ls *(.⇥`: all but `.`; `ls *(^⇥`: the five tests and `-`;
  - `ls *(x⇥`, `ls (⇥`, `[[ a == f*(⇥`, `export A=*(⇥`: as today, no qualifiers there.
- **The letters**, in this order: `.` regular files; `/` directories; `@` symbolic links; `*` executable files; `F` non-empty directories; `^` negate the tests after it; `-` test what a link points to, for the tests after it; `D` include dotfiles; `N` nothing instead of an error when there is no match; `n` numeric order: `f2` before `f10`.
- **Choices**: a letter already typed is not offered again, but `^` and `-` are, since a second one undoes the first. Right after `^` or `-`, only the tests and the other of the two: nothing else is affected by them. The `)` is not offered: `config.autopair` has typed it, or the user does.
- **Do**:
  - `completion/contexts.py`: `GlobQualifiers(prefix, span, typed)`: `prefix` `""` and an empty `span` at the cursor, as `CaptureFlags`; `typed` is what follows the `(`. Add it to `Located`.
  - `completion/analyze.py`: in `_Reader.context`, where `current.error` is not None: the first error token of the word is a `(`, it is not the word's first token, the role is `"arg"` or `"target"`, the frame is no `[[ … ]]`, and the text from it to the cursor matches `\([NnD./@*F^-]*`. Else the error's message, as today.
  - `_context` returns before the reader when the last token is an error that ends at the cursor (`ls *(`). Let a `(` through when the top frame is a `U_LIST` or a `U_GLOB`: the reader gives the same message for the cases that are no qualifiers.
  - `completion/providers/qualifiers.py`: the table of letters and descriptions, and `provide`, on the model of `providers/flags.py` (kind `"flag"`, `nospace`, `ordered=True`).
  - **Trap**: `rank` drops names that start with `.` or `_` when the prefix is empty, and sorts them last. `.` is a qualifier here: a candidate of kind `"flag"` is never hidden, in both places.
  - `routes.py`; `quoting.insertion` as for `CaptureFlags`.
  - The scanner does not change: completion alone reads the unfinished form.
- **Tests**: `U_TABLE` rows for the examples, also with the cursor before an autopaired `)` (`P8_PAIRS`: `ls *(¦)`); `test_routes.py`; `test_engine.py` for the offered letters, their order and the descriptions; `test_rank.py` for the trap; and one that the provider's letters are those of `syntax.scan_u._QUAL_LETTERS`.
- **Docs**: `docs/interactive.md` ("What each position offers", and an example); one sentence in `docs/language/tour.md`, "Glob qualifiers".
- **Done**: in the REPL (xoxo-hands-on), `ls *(` Tab shows the menu with the descriptions; the suite and `-m perf` pass.

### [x] T70.5 Completion after `$x/` when `x` is a Python name

- **Concern**: after `x = "/usr"`, `ls $x/li` runs with `/usr/li`, but `ls $x/li⇥` says "`$x` is not set": completion reads the environment only.
- **Do**: `interpreter/sources.py`, `SessionSources.env_str`: `self._session.variables.text(name)` instead of `backend.env_str(name)`, with the same `except ExpansionError`. That is what word expansion reads (`runtime/ops.py`, `_ExpansionEnv.env_str`). Tried: `ls $x/li⇥`, `"$x/li⇥` and a `Path` work.
  - A global whose value has no text (a list, a function) keeps the marker.
  - The language server has no session: unchanged. So are p-strings (Xonsh's expansion, decision 152) and the locals of a function, which no prompt sees.
- **Tests**: `tests/interpreter/test_sources.py`: a string and a `Path` global, a list, a global named like an inherited variable (one value), an unset name.
- **Docs**: none; if the protocol's docstring (`completion/sources.py`) no longer fits, correct it.
- **Done**: those rows pass, and in the REPL `x = "/usr"` then `ls $x/li` Tab offers `lib/`.
- **Files**: `src/xoxo/interpreter/sources.py`, its test.

### [x] T70.6 `help NAME | cmd`

- **Concern**: `help cd | head -2` is an error ("Callable alias 'help' is explicitly marked as unthreadable…"), while `help cd > f` and `$(help cd)` work.
- **Do** (tried):
  - `help` is not `unthreadable` any more: `define_source` marks only the names that must stay on the main thread. Give it a keyword (`threadable: bool = False`) in the three places that declare it (`runtime/backend.py`, `xonsh_backend.py`, `xonsh_builtins.py`) and in `FakeBackend`; `interpreter/builtins/__init__.py` passes True for `help`. `source`, `source-xoxo` and `fg` do not change.
  - `help` joins `_SUBSHELL_BUILTINS` (`runtime/xonsh_aliases.py`). Without it, the `man` that `help ls` starts writes to the terminal and not into the pipe. The comment there says "the builtins that write the table": correct it (also those that start commands).
  - Alone, `help` still runs on the main thread (decision 145), so `man` and the pager keep the terminal.
- **Tests**: `tests/cases/help.xo`:
  - `help cd | head -1`: the first line only;
  - `help nosuch |& cat` prints the error;
  - a function alias or a program of the test (a script in the current directory put on `$PATH`) whose `--help` reaches `| cat`. Not `ls`: its man page is not on every machine;
  - `( help cd | head -1 )`.
- **Docs**: `docs/builtin_unix_commands.md`, `help`: one example, `help ls | grep sort`.
- **Done**: the rows pass; by hand in the REPL, `help ls` alone still opens `man`, and `help ls | head -3` shows three lines and gives the prompt back.

### [x] T70.7 `exit(3)` and `quit()` in Python

- **Concern**: `@ exit(3)`, `exit(3)` and an `exit(3)` in a `def` are a `NameError`, where Python and the language server have the name. Xonsh deletes `builtins.exit` and `builtins.quit` when it starts.
- **Do** (tried): in `XonshBackend.__init__`, once Xonsh is loaded and before `self._builtins` is computed, set `builtins.exit` and `builtins.quit` to a function of xoxo, `(code: object = None)`, that raises `SystemExit(code)`. In `builtins` and not in the session's copy, so that completion, highlighting and imported modules see it too. Not Python's own object, which also closes `sys.stdin`, the shell's: say so in the docstring.
  - `exit()` gives 0, as in Python; the command `exit` still gives the last status. `exit 3` does not change.
  - Xonsh puts Python's back when it is unloaded: nothing to do.
- **Tests**: rows in `tests/cases/commands.xo`: `@ exit(3)` → 3; `exit(4)` → 4; `def f(): exit(6)`, then `f()` → 6; `false || @ quit()` → 0; `( exit(5) )` → 5. One in `tests/completion/` or `tests/interpreter/test_sources.py`: `exit` is not in `runtime_builtins()`. `tests/lsp/test_sources.py` compares the session's builtins with a constant: it must still pass unchanged.
- **Docs**: `docs/builtin_unix_commands.md`, `exit`: one line, `exit(3)` is Python's.
- **Done**: the rows pass, and in the REPL `exit(3)` ends the shell with status 3.

### [x] T70.8 A hint for `$ @ x`

- **Concern**: `$ @ x` and `echo a | @ print(1)` run a command named `@`: "`@`: command not found", with no hint. (`make && @ f()` is Python already.)
- **Choice**: a hint. The other option, that `@ ` switches to Python there, would give `$ ` and `|` a second meaning: a language change, not built.
- **Do**: `runtime/notfound.py`, `_HINTS["@"]`: "`@ ` starts Python at the start of a statement or after `&&` and `||`; in a pipeline, `{ @ f() }`".
  - `echo a | @ print(1)` stops earlier, in the scanner ("`1` is not a glob qualifier"): that report stays.
- **Tests**: a row in `tests/runtime/test_notfound.py`; check by hand that what the hint says runs (`echo a | { @ print(1) }`).
- **Done**: `$ @ x` prints the hint.
- **Files**: `src/xoxo/runtime/notfound.py`, its test.

### [x] T70.9 The hint of bash's `case` in `( … )` and `$(…)`

- **Concern**: `( case $x in a) echo b;; esac )` says only "unexpected `)`", while the same in `{ … }`, or alone, has the hint about `match`. `compiler/bash_forms.py`, `_bodies`, takes the `)` of the pattern for the end of the body.
- **Do** (tried): in `_bodies`, a `)` whose innermost open bracket is a body where, since one of its statement starts, the text matches `_CASE_HEAD` with no word `esac` before this `)`, ends a pattern: it closes nothing. This runs on an error path only, so nothing that compiles changes.
  - Over several lines the report stays as it is: `_bodies` reads one line.
- **Tests**: `tests/compiler/test_bash_forms.py`, `BODY_ROWS`: `( case $x in a) echo b;; esac )`, `x = $(case $x in a) echo b;; esac)`, two patterns and a `> f` after the `)`, `( ls; case $x in a) echo $(date);; esac; ls )`. Rows that keep their report: `(ls))` and `( echo case x in a) )`.
- **Done**: the rows pass.
- **Files**: `src/xoxo/compiler/bash_forms.py`, its test.

### [x] T70.10 Backspace goes back one level in the indentation

- **Concern**: in a block at the prompt, leaving a level takes four Backspaces, and one alone gives "unindent does not match".
- **Behaviour**: when only spaces precede the cursor on its line, and the line is not the first, Backspace deletes back to the nearest smaller indentation among the lines above. Else one character, as today.
  - Levels, not steps of four, so that a block indented by two, or one under a same-line header, works. Going up from the cursor's line, over non-blank lines, an indentation counts when it is smaller than all those met before and than the cursor's column. With none, the level is the margin of the input (`split_margin`: the leading blank that keeps it out of the history), or 0.
  - Examples (`|` is the cursor, `·` a space): `if x:⏎····|` → column 0; `if x:⏎····if y:⏎········z⏎········|` → 4, then 0; `def f():⏎··a⏎··|` → 0; `if x:⏎····y⏎······|` → 4; `x = [⏎····|` → 0; `·if x:⏎·····|` → 1.
  - One character as today: a tab among the blanks, the inside of a string (`_pair_state(before).in_text`), a selection, a search.
- **Do**: `repl/keys.py`: `indent_to_delete(buffer) -> int`, 0 when it does not apply, and a `"backspace"` binding filtered on it, with `insert_mode & ~is_searching & ~has_selection`, whatever `config.autopair` says. Add it **before** the two Backspace bindings of the pairs: prompt_toolkit runs the last one that matches, and folding `(⏎    |⏎)` must win.
- **Tests**: `tests/repl/test_keys.py`: a table of the examples and the cases that stay at one character; one test through `run_repl`, or the bindings' order, that the pair opened on three lines still folds.
- **Docs**: `docs/keys.md`, the Backspace row; `docs/interactive.md`, "Enter and several lines": one sentence. If Xonsh differs (it deletes one character), a row in `docs/language/differences_from_xonsh.toml`, then `uv run python tools/gen_docs.py`.
- **Done**: in the REPL, `for i in range(2):` Enter, `print(i)` Enter, Backspace, `print("x")` Enter: the last line is at column 0.

### Review fixes

- [x] R1 `exit("message")` prints its message
  - **What**: `exit("bye")`, which T70.7 makes possible, ends with status 1 and prints nothing; so does `sys.exit("bye")`. Python prints the message on stderr. `exit("")` gives 0; Python prints an empty line and gives 1.
  - **Where**: `runtime/convert.py`, `exit_status`: 0 for None, the number for an `int`, else 1. Next to it, a function that prints `str(code)` to `sys.stderr` when the code is neither None nor an `int`, and returns `exit_status`; the module's docstring says "pure functions", so correct it or choose a better module.
    - Called once where a `SystemExit` ends something: `cli.py` (rc.xo), `interpreter/execute.py` (`guarded`), `repl/loop.py` (`run`), `runtime/semantics.py` (the subshell, inside `destination`), `runtime/pipeline.py` (`_exiting`), and `runtime/xonsh_backend.py` and `runtime/xonsh_aliases.py`, which copy the conversion today.
    - Not in `Repl._execute`, which reads the status for the history and raises again: the message would come twice.
  - **Tests**: `tests/runtime/test_convert.py`: `""` gives 1. Rows for the message on stderr, printed once, and status 1: `exit("bye")`, `@ import sys; sys.exit("bye")`, `( exit("bye") )`, a function alias that calls it, alone and in `g |& cat`, `{ @ exit("bye") } |& cat`; `( exit("bye") ) 2> f` writes to `f`. One for the REPL (`run_repl` or `tests/repl/`): once.
  - **Docs**: `docs/builtin_unix_commands.md`, `exit`: add to the sentence on `exit(3)` that `exit("message")` prints it on stderr and gives 1.
  - **Done**: the rows pass, and the suite on 3.14 and 3.13. `-m perf` is not needed.
