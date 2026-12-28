# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's), `backlog/agent-proposed.md` and `backlog_xonsh` (changes to Xonsh). Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `../docs/language/reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

M73, T74, T75, M76 and M77 are done and reviewed; their tasks: `git show 9693d33:project/TASKS.md` (M73), `git show 1a4bca9:project/TASKS.md` (T74, T75), `git show 5308616:project/TASKS.md` (T76.1 to T76.3), `git show d69bbb3:project/TASKS.md` (M76's design, T76.4, T76.5), `git show 8b416c8:project/TASKS.md` (M77).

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

## Next unit: T78 to T83

Six loose tasks, each one session, in any order. Each was tried in a prototype on 2026-12-28, with the results that the **Tried** lines give. Decisions 213 and 214 have the options.

## [ ] T78 A value with no text form is refused when it is assigned

- **Concern**: `TZ = ZoneInfo("Europe/Paris")`, common Python, is accepted, then the prompt, the right prompt and every command fail until `del $TZ`. The error must come at the assignment, and leave the variable as it was.
- **What the user gets**:

  ```
  @@ TZ = ZoneInfo("Europe/Paris")
  xoxo: $TZ: a ZoneInfo has no text form; an environment variable needs one
  hint: `str(…)`, or another name for the value
  ```

  - The same for every write of xoxo's to the environment: `$X = v` (also `for $X in …`, `+=`, in a function, in a subshell), `@.env["X"] = v` and `.update`, `@.env.swap(X=v)`, `export X`, `local -x X = v`, and the shell and process names without `$`.
  - Accepted as today: `None`, a string, number, truth value or path, and any value of a name that Xonsh types (`$PATH`, `*DIRS`, `$PROMPT = f`, etc.), whose own errors stay (`$PATH = 3`).
  - Not covered (decision 213), so the check when a command starts stays, with its message: a global that becomes a variable by its name alone (`EDITOR = [1]`, `def EDITOR()`), a later `x = [1]` of an exported `x`, and what Xonsh code writes.
- **Do**:
  - `runtime/xonsh_env.py`: `check_text(env, name, value)` raises `_no_text(…)` with the message above when `value` is neither None nor `_PLAIN` and `_var_of(env, name)` is None. No conversion: it runs at each write.
  - `Backend.check_env(name, value)` (and `variables.Store`, `XonshBackend`, `tests/fakes.py`) is that check. `XonshBackend.env_typed` calls it first, which covers `swap` and `Ops.export`; `Variables.lists` catches its exception already.
  - `runtime/variables.py`: `Variables.__setitem__` checks before it writes. `Variables.export` checks the value in each branch that exports one (a local around, the body's local if it has a value, a sourced file's name, the global), before it flags or copies.
  - `_read` in `xonsh_env.py`: its special hint `@($dir)` served values that can no longer be assigned. Remove it, and the `hint` parameter of `text_of`.
- **Known and accepted**: in a function, `$x = [2]` of a local assigns `x`, then raises. If `x` was exported before and the error is caught, the check at command start speaks.
- **Tests**:
  - `tests/cases/variables.xo`: a row per form of the list above, printing the error; one that catches the error of `$TZ = …` after `$TZ = "UTC"` and shows that `printenv TZ` still gives `UTC`; one for the accepted values.
  - The rows there that start from `$FOO = [1, 2]`, `$FOO = ["/"]` or `$dir = [1]`: those about a hint in a word or a value that a command cannot receive use a global of an inherited name instead (`EDITOR = [1, 2]`, as the rows above them); drop those that then repeat another row, and the `$dir` one.
  - `tests/backend/test_xonsh_env.py`: a value written by `XSH.env[…] = [1]` is still reported by `check_texts`.
  - `tests/e2e/test_pty.py` or `test_repl.py`: with a `config.prompt` function that runs a command, `TZ = ZoneInfo(…)` at the prompt prints the error once; then `echo hi` prints `hi` and no `xoxo: prompt:` line shows.
- **Tried**: the REPL case above, and each form of the list but `export x` in a subshell (`( export x; … )`), where the check is still to add. The whole suite failed only in the rows to change here, five tests of `FakeBackend` (it lacks `check_env`) and the generated API page (T80).
- **Docs**: `docs/language/reference.md`, Variables, "A command receives each variable as text": the last item (an error when it is assigned to the environment; when a command starts, for a global that is a variable by its name). `differences_from_xonsh.toml`, "a value with no text form", then `tools/gen_docs.py`. `docs/technical/architecture.md` if it lists the methods of `Backend`.
- **Done**: the PO's example gives the text above, and the next prompt and `echo hi` work; the rows pass.
- **Files**: `runtime/{xonsh_env,xonsh_backend,backend,variables}.py`, `tests/fakes.py`, tests, docs.

## [ ] T79 `__file__` in a file that xoxo runs

- **Concern**: `d = __file__ |> os.path.dirname` in `xoxo s.xo` is a `NameError`. Python and Xonsh scripts have it.
- **What the user gets**: `__file__` is the absolute path of the file that runs, links not resolved (Python's), in a script, a file run by `source` or `source-xoxo`, and `rc.xo`. After a sourced file, it is again what it was: the script's, or not defined at the prompt. With `-c`, at the prompt and for a script on standard input it is not defined. `__name__` stays `"__main__"`.
- **Do** (decision 214): `run_source` (`interpreter/execute.py`) gets `path: str | None = None`, passed by `run_file`, `_run_xoxo_files` (`builtins/source.py`) and `_run_rc` (`startup.py`).
  - With a path, it sets `namespace["__file__"] = os.path.abspath(path)` around the `exec`, computed before it runs (the file may `cd`), and puts back what was there in a `finally`.
  - `namespace` is what `source_namespace` gives. In a subshell it is a `Sourced`, whose `in`, `get` and `[]` answer for the session too: ask and remove its own item with `dict.__contains__` and `dict.pop`. The file may have done `del __file__`.
  - A plain `try`/`finally`, not a `@contextmanager`: its frames of `contextlib.py` show in the user's tracebacks.
- **Tests** (`tests/interpreter/test_execute.py`, `test_startup.py`, `test_sources.py` for the subshell; one e2e in `tests/e2e/test_scripts.py`):
  - a script run by a relative path and through a link, after a `cd` in it; `echo @(__file__)` and `$__file__`;
  - a script that sources a file that sources another: each one's own path, and the first's again after; also when the sourced file fails, and when it does `del __file__`;
  - `( source lib.xo; echo @(__file__) )` in a script: the script's; the same after `source-xonsh f.xsh`;
  - `rc.xo` sees its path, and the prompt then has no `__file__`; `-c` and standard input: `NameError`.
- **Docs**: `docs/language/tour.md`, where `sys.argv` is (`xoxo script.xo args…`), one sentence; `docs/builtin_unix_commands.md`, `source-xoxo`: `__file__` is the file while it runs, so a function that needs it later reads it into a name first (`HERE = __file__ |> os.path.dirname`).
- **Tried**: all of these.
- **Done**: the note's line works in a script; the rows pass.
- **Files**: `interpreter/{execute,startup}.py`, `interpreter/builtins/source.py`, tests, docs.

## [ ] T80 `check_returncode(ok=…)`: accept some exit codes

- **Concern**: for `grep` or `diff`, 1 is an answer and 2 an error. Today: capture the `Result` and compare `.returncode` by hand; `|| true` hides the 2 as well.
- **What the user writes**:

  ```xoxo
  r = ![grep -c TODO notes.txt |-o]
  r.check_returncode(ok=(0, 1))     # raises CommandError on 2, as `$ grep …` would
  print(r.out if r else "none")

  @ (r := ![diff a b]).check_returncode(ok=(0, 1))     # on one line
  ```
- **Do**: `Result.check_returncode(self, ok: Container[int] = (0,)) -> None` in `runtime/types.py`: raises when `returncode not in ok`. `ok` is the whole list of what is accepted (Plumbum's `retcode`), so `range(2)` works and `(1,)` refuses 0.
  - It returns None, as Python's. Not the `Result`: in `![grep …].check_returncode(ok=(0, 1))` as a statement, a returned failed `Result` would be dropped, so it would raise on 1 (decision 188). Say this in a comment.
- **Tests**: `tests/cases/failures.xo`: 0, 1 and 2 against `(0, 1)` with `sh -c 'exit N'`, `range(2)`, `(1,)` with 0, no argument as before, the statement on a `![…]` that gives 1, and a script that ends with status 2.
- **Docs**: the docstring, with the first example, then `uv run python tools/gen_api.py`; `docs/language/reference.md`, "Failure of a command": one bullet and one line of its example; `docs/language/tour.md`, "A failing command": one sentence.
- **Done**: the rows pass, and `tests/test_docs.py`.
- **Files**: `runtime/types.py`, cases, docs.

## [ ] T81 `yield` in parentheses with a value pipe

- **Concern**: `a = (yield x |> f)` is "invalid syntax"; `a = yield x |> f` works. The parenthesis becomes `__xoxo_paren__(`, whose argument cannot be a bare `yield`.
- **Do**: `_guard_indices` (`syntax/parser.py`) leaves out a `(` whose next token is the word `yield` (`yield from` too). It needs no guard: the `Yield` node already keeps the group apart from a chain around it. Say so in its docstring.
- **Tests**: `tests/cases/chains.xo`, lowering rows: `(yield x |> f)`, `(yield from x |> f)`, `(yield x |> f) |> g`, one in a list, one with a newline after `yield`; a name that starts with it, `(yield_ |> f) |> g`, keeps its guard. One run row that iterates the generator.
- **Checks**: seeds 1–6 (Conventions).
- **Files**: `syntax/parser.py`, cases.

## [ ] T82 Completion after a value pipe whose left side is an operation

- **Concern**: `@ a + b |> .⇥` offers the attributes of `b`, though the value is `a + b`.
- **Do**: in `_Reader._pipe_value` (`completion/analyze_p.py`), when the chain of names before the pipe follows a binary operator, return `_INFERENCE`: the shadow has the whole operand. Binary: the token before the chain is one of `+ - * / // % ** @ << >> & | ^`, and the one before that ends a primary (`_Walk._ends_primary` in `completion/shadow.py`, so the function goes there, next to `_Walk`). A sign or a star (`-x |> .`, `f(*xs |> .`, `{**d |> .`) is no binary operator and stays as it is: the shadow cannot type them.
  - When `_name_chain` gives something else than an `Attr`, keep today's answer.
- **Tests**: `tests/completion/test_jedi.py`, `ROWS`: `@ a + b |> .bit` with `a` an int and `b` an int; `@ a + p.name |> .up` with `a` a str and `p` a `Path` (nothing today); `f(*xs |> .app`, `f(1, *xs |> .app`, `{**d |> .ke`, `@ -x |> .bit`, `@ a == x |> .bit`. And that `a + b |> .` with `b` a str and `a` an int does not offer `split`.
- **Checks**: `-m perf` (a budgeted path).
- **Files**: `completion/{analyze_p,shadow}.py`, tests.

## [ ] T83 Autopairing of `[[`

- **Concern**: typing `[[ -n $x ]]` at the prompt leaves a `]` at the end, so the input is an error. The first `[` inserts its `]`, the second does not, and no typed `]` moves over it.
- **What the user gets** (`¦` is the cursor): `[¦]`, then `[` gives `[[¦]]`. Each `]` of a `]]` typed after a blank moves over one. Backspace in `[[¦]]` gives `[¦]`, then nothing.
- **Do**:
  - `syntax/status.py`, `_bracket_closer`: `"]]"` for a frame whose opener is `Tok.TEST_OPEN`. `open_brackets` does not change.
  - `repl/keys.py`, `handle_opener`: before the general rule, when the closer before the key is `]` and with the `[` it becomes `]]`, insert `[`, and a `]` after the cursor if one is there already.
  - `handle_closer`, with `autopair`: when the closer is `]]` and `]` is typed, move over the next `]` in two cases: a blank is before the cursor and `]]` after it (the first); a blank and `]` are before it and `]` after it (the second). Otherwise insert: `[[ $a == [ab¦ ]]`.
  - `closers_to_delete`: for `]]`, 1 when the text without its last `[` has the closer `]` (the pair just opened), else 0 (`[[ $a == [¦]]`).
- **Tests**: `tests/syntax/test_status.py`, `PAIR_STATES`: `[[ -n x`, `[[ $(ls`, `echo [[a`. `tests/repl/test_keys.py`: rows of the three tables for the above, and a new table that types a whole text key by key and expects that text with the cursor at its end: `[[ -n $x ]]`, `[[ $a == [ab] ]]`, `[[ ( -f x ) ]]`, `[[ $a =~ ^[0-9]+$ ]]`, `[[ $(ls) ]]`, `ls && [[ -f x ]]`, `if $ [[ -f x ]]: pass`, `[ -n x ]`, `x = [[1, 2], [3]]`, `echo [[a]]`.
- **Tried**: that table, all as expected. `[[]]` typed without blanks is not a test and keeps stray closers.
- **Docs**: `docs/keys.md` says nothing that changes.
- **Done**: the tables pass, and `[[ -n $HOME ]] && echo yes` typed in the REPL (`xoxo-hands-on`) prints `yes`.
- **Files**: `syntax/status.py`, `repl/keys.py`, tests.

## To plan

- Background functions and subshells: f & and ( … ) & are jobs without a pid, and fg and bg refuse them.
  - fg, bg and disown, as xoxo builtins, should have some way to work on threaded subshells if doable

- `local -x PATH="$PATH:/x"` and `( P=$P:/x; cmd )` raise, with a hint: the name is new from the start of the function or subshell (design §8.3). `export PATH=…` and `$P = …` work.
  - find a sensible design in which it works
