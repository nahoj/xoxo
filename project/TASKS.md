# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done: git keeps it. Wishes not yet planned: `backlog/nahoj.md` (the PO's) and `backlog/agent-proposed.md`. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: `ARCHITECTURE.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

T34 done and reviewed (failures, `pipefail`, `set -e`, `!(…)` capture, options that change nothing, `which --help`): its review fixes are left. T35 done (mise, `$PATH = "$PATH"`, no "feature ownership" in the docs). The last closed unit, T33 (ancestor paths in `cd`, zsh in the bash page, `help`): `git show 33decfe:project/TASKS.md`.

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
- **Tests first-class.** Table-driven, one row per behavior (`.xo` case files and tables: `tests/xocases.py`, `project/skills/xoxo-testing`). No test may touch the user's xonsh or xoxo configuration: the autouse session fixture `isolated_home` sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a test starts, and a session check fails the run if the real home's xoxo directories changed.

## Failures, `pipefail`, `set -e`, `!(…)` capture (T34)

The PO's wishes of 2026-12-03 and 2026-12-07; decisions 188–194 are the design. T34.1, T34.2 and T34.3 touch the same lowering: in that order. T34.9 touches the same code as T34.3: after it. T34.5's `set -euo pipefail` row needs T34.4, and T34.7's `!(… |-oe)` row T34.6.

Examples:

    false && true                    # $? = 1, nothing raised (as today)
    true && false                    # raises
    ![false]                         # raises; r = ![false], if ![false]: and f(![false]) do not
    j = !(false); j.wait()           # raises
    if ![false] and ![true]: pass    # nothing raised
    x = $(echo a; false; echo b)     # raises at false
    false; echo hi                   # at the prompt: nothing printed, $? = 1, echo skipped
    set -o pipefail; false | true    # $? = 1
    set -euo pipefail                # accepted; set +e: an error
    j = !(ls); j.wait().out          # captured without a flag
    $(ls |-o)                        # accepted
    which --help                     # prints the help; the shell goes on

### [x] T34.1 A dropped failure raises (decision 188)

- **Concern**: `compiler/lower_u.py` (`ulist`) checks the last operand of a U statement, which is already bash's chain rule; `lower.py` (`visit_Expr`) checks a P statement that ends in U (`_ends_in_u`), and nothing else.
- **Do**:
  - `Result.check_returncode()` (`CompletedProcess`'s name) raises `CommandError` when it failed; `semantics.check` calls it on a `Result`, by type, not by method name: a dropped `subprocess.run(…)` must not raise. `! p` needs no mark: it is exempt only where written (`ulist`'s `_bang`), as in bash, where `f() { ! true; }; f` stops.
  - `visit_Expr`, when the value is not displayed: every P expression statement goes through it; a `BoolOp` passes it to its last operand. U statements keep `ulist`'s check.
  - The check runs for every expression statement of P code (`l.append(x)` in a loop): measure it, and inline the type test if the call shows.
- **Docs**: `docs/language_reference.md` ("Failure of a command": the rule, tested and used positions, examples); `docs/glossary.md` ("Failure", and an entry "Dropped" for the term); `docs/language_tour.md` ("A failing command"); `docs/differences_from_bash.md` (`set -e` row); `docs/differences_from_xonsh.toml`: the row "`![…]`, `!(…)`" (its xonsh column is wrong: xonsh's `![…]` raises alone and in an assignment, `xonsh/parsers/base.py`, `_SubprocChainRaiseWrapper`), the failing-command rows, "tuning"; then `uv run python tools/gen_docs.py`.
- **Tests**: a table, statement in a script → raises or not: `![false]`, `r = ![false]`, `if ![false]: pass`, `print(![false])`, `if ![false] and ![true]: pass`, `![true] and ![false]` (raises), `![false] and ![true]`, `j = !(false)` then `j.wait()` (raises) or `r = j.wait()`, `def f(): return ![false]` then `f()` (raises) or `r = f()`, a function whose value is that of `! true` called as a statement (raises), `$[false]` (raises), `x = $[false]`, `! false`, `true && ! true`, `x = $ false`, `![false], ![true]` (a tuple: used).

### [x] T34.2 Lists inside a form stop at a failure (decision 188)

- **Concern**: `$(echo a; false; echo b)` gives `'a\nb'`: only the last list of a form is checked (bash without `inherit_errexit`). Moved from `backlog/agent-proposed.md`.
- **Do**: in `$(…)`, `${ … }`, `![…]`, `$[…]` and groups, check every list but the last as a U statement is.
- **Docs**: `docs/language_reference.md` (the forms that take several lists).
- **Tests**: `$(echo a; false; echo b)`, `${ false; true }`, `![false; true]`, `{ false; true }`, `( false; true )` raise; `$(false || true; echo b)` does not.

### [x] T34.3 The prompt raises too (decision 189)

- **Do**:
  - At the interactive top level, check as elsewhere (T34.1), displayed values too: display first, then check.
  - `interpreter/errors.py`, `report`: a `CommandError` whose innermost frame is module-level, at the interactive top level, prints nothing. `$?` is already its `Result` (`execute._status_after`).
- **Docs**: `docs/language_reference.md` ("Failure of a command"; "Display": top-level statements only, a failed `Result` shown, then raised), `docs/language_tour.md`, `docs/differences_from_xonsh.toml` (row "A failing command at the prompt": now xonsh's behaviour); regenerate.
- **Tests**: at the prompt: `false; echo hi` (nothing printed, `$?` = 1), `true && false; echo hi`, `![false]; $ echo hi` and `![false |-e]; $ echo hi` (shown, then `echo` skipped), `$ echo hi; ![false]` (`hi`, shown, `$?` = 1), `![true]` (shown), `![false], ![true]` (shown, not raised), `if True: ![false]` (not shown, as nothing nested: raised), a block and a function (message kept).

### [x] T34.4 `pipefail` (decision 190)

- **Do**: `pipefail: bool = False` in `config.Config` (docstring), `runtime/session.Options` and `DefaultOptions`; where the runtime makes a `Result` from a pipeline's statuses, the `returncode` is the last nonzero status when it is on. `src/xoxo/data/rc.xo`: one commented line.
- **Docs**: `docs/differences_from_bash.md`, the "planned" rows for `pipefail` (bash and zsh's `pipe_fail`): `nullglob` stays planned. `docs/language_reference.md` ("Truth").
- **Tests**: `false | true`, `true | false`, `exit 3 | false | true` with the option off and on (`returncode`, `pipestatus`, truth, a raise in a script); `set -o pipefail` and `shopt -s pipefail` both set it.

### [x] T34.5 `set -e`, `set -u` (decision 191)

- **Do**: `interpreter/set_builtin.py`: `-e`, `-u` (also inside `-eux`) do nothing; `+e`, `+u` are errors with decision 191's messages, status 2. `-o errexit`, `-o nounset` do nothing; `+o errexit`, `+o nounset` are the same errors (before `shopt` sees the name). `_REASONS` goes.
- **Docs**: `docs/differences_from_bash.md` (`set -e` row), `docs/builtin_unix_commands.md` (`set`: its "a script already stops" goes).
- **Tests**: `set -e`, `set -u`, `set -eu`, `set -euo pipefail` (status 0; `pipefail` on), `set -ex` (traces), `set +e`, `set +u`, `set +o errexit`, `set -o errexit`, `set -k` (unknown letter: as now).

### [x] T34.6 `!(…)` captures stdout and stderr (decision 192)

- **Do**: the default capture of `!(…)` in the parser's flags and wherever the runtime reads it.
- **Docs**: `docs/language_reference.md` ("Capture flags": the defaults; `!(fzf)` leaves "interactive programs keep the terminal"), `docs/language_tour.md`, `docs/differences_from_xonsh.toml` (rows "`!(cmd).out`…" and "run, capture stdout and stderr into an object"); regenerate.
- **Tests**: `j = !(sh -c 'echo a; echo b >&2')`, then `.wait()`'s `.out` and `.err`; `|-E`, `|-O`, `|-OE` (reading what is not captured: the error and its hint).

### [x] T34.7 An option that changes nothing is accepted (decision 193)

- **Do**:
  - `syntax/parser.py` (capture flags): a flag that changes nothing is accepted; an unknown letter and `$(… |-O)` stay errors.
  - Look through xoxo's own builtins for a bash option whose effect is already xoxo's. xonsh's (`cd -L`) are proposed upstream (`backlog/agent-proposed.md`).
- **Docs**: `docs/language_reference.md` ("Capture flags"), `docs/builtin_unix_commands.md`.
- **Tests**: `$(echo a |-o)`, `![true |-O]`, `!(true |-oe)` accepted; `$(true |-O)`, `$(true |-x)` errors.

### [x] T34.8 `which --help` leaves the shell

- **Concern**: xonsh's `which` (`xonsh/xoreutils/which.py`) parses with a plain `argparse`: `--help` or a bad option raises `SystemExit`, and xoxo exits with its status (`which --help; echo after` prints no `after`; `which --help | head -1` is fine). The `except SystemExit` in `runtime/xonsh_backend.py` (`start`) is meant for `exit`: find where this one goes through.
- **Do**: a `SystemExit` from a callable alias ends that command with its status; only `exit` ends the shell. Check xonsh's other argparse aliases.
- **Tests**: `which --help; echo after` (both, status 0), `which --bogus; echo after` (status 2, `after` printed), `exit 3` still exits with 3.

### [x] T34.9 The prompt displays expression statements in blocks (decision 194)

- **Do**: `compiler/lower.py`: what `_top_level` holds becomes every statement of the input outside `def`, `async def` and `class` bodies (the blocks of `if`, `for`, `while`, `with`, `try` and `match` included); `check_effect` stays off for them at the prompt.
- **Docs**: `docs/language_reference.md` ("Display", "Statements without effect").
- **Tests**: at the prompt: `if True: 2 ** 0.5` (shown), `for i in range(2): i` (0, 1), `if True: 1` (shown; in a script an error), `def f(): return 3` then `f()` (shown once, by the call), `class C: 4` (an error, as in a script), `for c in "ab": ![true]` (two `Result`s).

### Review fixes

- [ ] R1 A NameError on a command name at the prompt gets the `$ ` hint
  - **What**: since T34.9, `if True: make`, `for f in l: ls -la`, `for f in l: wc -l @(f)` at the prompt print a bare `NameError: name 'make' is not defined` traceback; before, the compile error said `hint: prefix with `$ ` to run it as a command` (`bash_forms.COMMAND_HINT`). `interpreter/errors.py` (`report`) already adds a hint after a `NameError` (`extglob_hint`): add `COMMAND_HINT` there when the session is interactive and `exc.name` is a command (a builtin, an alias or on `$PATH`: reuse the lookup `notfound` or the highlighter uses; respect `tests/test_layers.py`). No hint for a name that is not a command.
  - **Docs**: `docs/language_reference.md` ("Statements without effect"): one clause that at the prompt such a line fails with this hint.
  - **Done when**: rows in `tests/e2e/test_repl.py` (REPL harness): `if True: make` and `for f in ["a"]: ls -la` give the traceback then the hint line; `if True: nosuchname_x` gives no hint.

## mise, `$PATH = "$PATH"`, no "feature ownership" in the docs (T35)

The PO's wishes of 2026-12-07. Independent tasks.

### [x] T35.1 mise for xoxo

- **Do**: read what `mise activate xonsh`, `mise deactivate xonsh`, `mise shell … xonsh` and `mise sh … xonsh` print (mise 2026.12.3 is installed) and translate it to xoxo, in `src/xoxo/data/` for now (a file per form or one module, as the code calls for). Say in `rc.xo` how to load it.
- **Tests**: what loads and runs without mise's network or the real home (a fake `mise` on the `$PATH` printing a fixed script).

### [x] T35.2 `$PATH = "$PATH"` ends the shell

- **Concern**: at the prompt, `$PATH = "$PATH"` crashes or exits the shell; in a script it runs (`print("after")` follows). Find why (the interactive path, the prompt or completion reading `$PATH`, …).
- **Do**: the assignment works at the prompt as in a script.
- **Tests**: the prompt row (agent-tui or the REPL harness), `$PATH = "$PATH"` then a command found on the `$PATH`.

### [x] T35.3 No "feature ownership" in the docs

- **Concern**: the docs say a feature "is Python's" or "Python owns it" (`docs/builtin_unix_commands.md`, `docs/language_reference.md`, `docs/differences_from_bash.md` "Python owns it": "whatever Python already does is written the Python way"), as if each thing had only one way to be done. There is no such rule (PO, 2026-12-07): any rule of the kind is revoked.
- **Do**: reword to say what to write instead ("`os.umask(0o22)` sets it"), not who owns it. Rename "Python owns it". Search the decisions for a choice argued from that rule: a new entry revokes it (it states the PO's word); the forms it refused stay refused unless a task says otherwise.
- **Docs**: the files above, `docs/differences_from_xonsh.toml` (`is Python's` in two rows); regenerate.
