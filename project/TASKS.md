# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done: git keeps it. Wishes not yet planned: `backlog/nahoj.md` (the PO's) and `backlog/agent-proposed.md`. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: `ARCHITECTURE.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

- [x] T29.1 `set -o`, `set -x` (decision 160)
- [x] T29.2 The right prompt (decision 161)
- [x] T29.3 Bash-form hints: a brace list, `[[ … ]]`
- [x] T29.4 A form glued to a keyword
- [x] T29.5 One line for a failed xonsh alias
- [x] T29.6 The REPL's lost ^C at start
- [x] T29.7 Highlighting a command that does not exist (decision 162)
- [x] T29.8 `$[…]`: syntax, runtime, tests (decision 163)
- [x] T29.9 `$[…]`: docs (decision 163)
- [ ] T29 review fixes: R1 (in "Small features and polish", Review fixes)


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


## Small features and polish (2026-11-29)

The PO's five "To do" lines of 2026-11-29: `set` (T29.1), the right prompt (T29.2), the backlog's polish candidates (T29.3–T29.6), unknown commands in red (T29.7), `$[…]` (T29.8–T29.9). The tasks are independent, in any order, but T29.9 after T29.8. Two polish candidates were already done (`@if a:` has its hint since T11.4, the 8-space indent was fixed in T11.1) and `$x{a,b}` stays as built (zsh's order, `docs/differences_from_bash.md`): no task.

### Review fixes

One short session, one commit (`T29 R1: start_session runs no rc`).

- [ ] R1 **`start_session` loses its `rc` parameter.** Since T29.6 no caller in `src` passes `rc=True` (`cli.py` twice, `interpreter/complete.py`, all `rc=False`): the rc branch of `start_session` (`interpreter/startup.py`) is dead outside the tests. Remove the parameter and the `if rc: _run_rc(session)` branch (keep `interactive`); the docstring says the REPL runs the rc through `run_rc`. Update the callers: `cli.py`, `interpreter/complete.py`, `tests/lsp/test_sources.py` (the `-c` string), `tests/test_cli.py` (the fake `start_session` and its expected tuple), and `tests/interpreter/test_startup.py`: its `start()` helper calls `start_session(interactive=…)` then `run_rc(session)` when `rc` is true; `test_rc_is_read_only_by_an_interactive_shell_without_no_rc` loses its `(False, True)` row (a non-interactive session never reads the rc: say so in one row that calls `start_session(interactive=False)` with an rc file present). Done: `rg -n "rc=" src tests` finds no `start_session` argument; ruff, mypy, the suite.

### T29.1 `set -o`, `set -x`

One short session, one commit.

- **Concern**: `set` is not a command (`xoxo: set: command not found`, hint "a script already stops at a failed command"). Decision 160.
- **Do**:
  - `src/xoxo/interpreter/set_builtin.py` (new; docstring: bash's `set` over `shopt` and xonsh's tracer): a callable `Set(shopt, trace)` like `Shopt`, returning `(out, err, status)`. Arguments left to right; each is `-` or `+` then letters:
    - `o`: takes the next argument as a name: `-o NAME` is `shopt -s NAME`, `+o NAME` `shopt -u NAME` (the same errors and statuses, `shopt:` replaced by `set:`). With no argument left: `-o` prints what `shopt` prints; `+o` prints `set -o NAME` or `set +o NAME` per option, in `option_names()` order.
    - `x`: `-x` calls `trace(True)`, `+x` `trace(False)`.
    - letters combine (`-xo dotglob`). Any other letter: status 2, `set: -L: invalid option` then `set: usage: set [-+x] [-+o [optname]]`; for `e` the first line ends with `: a script already stops at a failed command`, for `u` with `: an unset \`$NAME\` is already an error`. No argument at all: the usage line, status 2.
  - Tracing: `trace(on)` in `set_builtin.py` finds the calling code: walk `sys._getframe()` outward to the first frame whose `f_code.co_filename` has `compiler.source_of(name)` not None and does not start with `<alias `; then `backend.trace(name, on)`. None found: `set: -x: no xoxo code to trace`, status 1. New `Backend.trace(filename: str, on: bool) -> None` (`runtime/backend.py`, docstring: `trace on FILE` / `trace off FILE`), in `XonshBackend` by xonsh's tracer (`from xonsh.tracer import tracer` inside the method; `tracer.start(filename)` / `tracer.stop(filename)`), in `tests/fakes.py` a recorder.
  - `interpreter/startup.py`: `backend.define_builtin("set", Set(shopt, …))`. `runtime/notfound.py`: drop the `set` hint. `lsp/sources.py`: `"set"` in `_COMMON_COMMANDS`.
  - Docs: `docs/builtin_unix_commands.md`: a `### set` section after `### quit` (the forms above, three examples), the `trace` section says `set -x` is the same, `set` leaves "Bash builtins absent", the `shopt` section's last sentence goes. `docs/differences_from_bash.md`: the `shopt` row adds `set -o/+o NAME`, `set -x`; the `set -e` item (line "`set` does not exist") and the `nullglob, pipefail` row lose "no `set -o`". `docs/differences_from_xonsh.toml`, row "xoxo builtin `shopt`": "`set -o NAME` is `shopt -s NAME`, `set -x` is `trace on`" instead of "no `set -o`", decision 160 added; then `uv run python tools/gen_docs.py`.
  - Tests: `tests/interpreter/test_set.py` (table, over a fresh `Config` and a recording trace, like `test_shopt.py`): `-o dotglob`, `+o dotglob`, `-o` alone, `+o` alone, `-o nosuch` (status 1), `-o` then `+o` in one call, `-xo dotglob`, `-x`, `+x`, `-e`, `-u`, `-k`, no argument. One case in `tests/cases/` (the file whose concern fits, e.g. `commands.xo`): `set -o dotglob` then `shopt -q dotglob` succeeds. `tests/runtime/test_notfound.py`: drop the `set` row if there is one.
  - By hand (xoxo-hands-on, temp HOME): a file with `set -x`, two statements, `set +x`, one more: the two are traced with their text, the last is not.
- **Done**: the rows pass; `xoxo -c 'set -e'` prints the reason, status 2; ruff, mypy, the suite.
- **Files**: `src/xoxo/interpreter/{set_builtin,startup}.py`, `src/xoxo/runtime/{backend,xonsh_backend,notfound}.py`, `src/xoxo/lsp/sources.py`, `tests/fakes.py`, the tests and docs above.

### T29.2 The right prompt

One session, one commit.

- **Concern**: no right prompt (decision 161). The PO's `~/.config/starship.toml` has a `right_format` (language versions, `$mise`, `$direnv`, …); `starship prompt --right` prints it (about 80 ms). Do not edit the PO's files: their rc gets the line from `examples/rc.xo`.
- **Do**:
  - `src/xoxo/config.py`: `right_prompt: str | Callable[[], str] = ""` after `prompt`, with a docstring.
  - `src/xoxo/repl/prompt.py`: `prompt_text` takes the source, the fallback and the name used in its error line (`xoxo: prompt: …`, `xoxo: right prompt: …`); a `right_prompt_text(session, state)` with fallback `""`. Same `$?` save, `KeyboardInterrupt` and report-once rules; one `PromptState` per prompt kind.
  - `src/xoxo/repl/loop.py`: compute the right prompt after the left one, once per prompt, and pass `rprompt=` to `self.prompt.prompt(…)`; when `config.right_prompt` is `""`, pass nothing, so that a user's `config.prompt_toolkit["rprompt"]` still works.
  - `examples/rc.xo`: under the Starship line, `config.right_prompt = lambda: $(starship prompt --right --status=@($?.returncode))`, with a comment (default `""`). `docs/config.md`: a `right_prompt` row after `prompt`. `docs/interactive.md`, The prompt text: one sentence and the Starship line. `docs/differences_from_xonsh.toml`, the prompt row ("`$PROMPT` with `{fields}`, `$RIGHT_PROMPT`…"): add `config.right_prompt`, decision 161; `gen_docs.py`. `tests/e2e/README.md` step 17: the right prompt with the same line.
  - Tests: `tests/repl/test_prompt.py`: the right prompt as a string, a callable, `$?` kept, a failing callable reported once as `right prompt` and shown as nothing. `tests/repl/test_repl.py` (its fixture drives a `Repl`): with `config.right_prompt = "R"` the session's `rprompt` during the prompt is `R`; with `""` and `config.prompt_toolkit = {"rprompt": "U"}` it is `U`.
  - By hand (agent-tui, temp HOME, an rc with both Starship lines, run in this repository): the right prompt shows on the right of the first line and disappears when the input reaches it. With the PO's `starship.toml` (read only, through `STARSHIP_CONFIG=/home/jg/.config/starship.toml` in the command): it renders without stray escapes.
- **Done**: the rows pass; ruff, mypy, the suite.
- **Files**: `src/xoxo/config.py`, `src/xoxo/repl/{prompt,loop}.py`, `examples/rc.xo`, `docs/{config,interactive}.md`, `docs/differences_from_xonsh.toml` and its generated files, `tests/e2e/README.md`, the tests above.

### T29.3 Bash-form hints: a brace list, `[[ … ]]`

One short session, one commit.

- **Concern** (`compiler/bash_forms.py`): `for i in {1..3}` alone (no `do`, no colon) keeps Python's "Perhaps you forgot a comma?": `_bash_rest` takes two words or a glob, not one brace word. `_condition` turns `[[ X ]]` into `test X` word for word, which is wrong when `X` uses what `test` reads otherwise: `[[ $a < b ]]` gives `test $a < b` (a redirection), `[[ -f a && -f b ]]` gives `test -f a && -f b`, `[[ $a == b* ]]` a pattern. `[ … ]` is the `[` program, so its word-for-word `test` stays right.
- **Do**:
  - `_bash_rest`: also true for one word with an unquoted brace expansion at top level (`{` … `..` or `,` … `}`), after the `ast.parse` check (so `{1, 2}` stays Python).
  - The hint of every `for` shape: a list that is exactly `{A..B}` with integers `A <= B` becomes `range(A, B + 1)` computed (`for i in {1..3}; do echo $i; done` → `for i in range(1, 4): $ echo @(i)`); any other list stays `…`.
  - `_condition`: `[[ X ]]` gives `test X` only when no word of `X` is `&&`, `||`, `<`, `>`, `=~`, `(` or `)`, and no word after `=`, `==` or `!=` holds an unquoted `*`, `?` or `[`; otherwise it gives `…` and the hint has no `$ ` (`if …: …`). Recognition is unchanged (a `[[ … ]]` condition still makes the bash shape).
  - Tests, `tests/compiler/test_bash_forms.py` ROWS: `for i in {1..3}` → FOR, `for i in range(1, 4): $ …`; `for i in {a,b}` → FOR, `for i in …: $ …`; `for i in {1..3}; do echo $i; done` → `for i in range(1, 4): $ echo @(i)`; `for i in {3..1}; do …` → `…`; `if [[ $a < b ]]; then …` → `if …: …`; `if [[ -f a && -f b ]]; then …` → `if …: …`; `if [[ $a == b* ]]; then …` → `if …: …`; `if [[ $a == "b*" ]]; then …` → `if $ test $a == "b*": …`; the existing `[[ -f x ]]` and `[[ -n $x ]]` rows unchanged. A near-miss row: `for i in {1, 2}:` compiles.
- **Done**: the rows pass; ruff, mypy, the suite.
- **Files**: `src/xoxo/compiler/bash_forms.py`, `tests/compiler/test_bash_forms.py`.

### T29.4 A form glued to a keyword

One short session, one commit.

- **Concern**: `print($(echo a)if 1 else 2)` and `print(g"*.md"or [])` are "invalid syntax. Perhaps you forgot a comma?": `compiler/prewrite.py` emits the placeholder `__xh0__` with nothing after it, so it joins the keyword (`__xh0__if`). Found in the M26 review.
- **Do**: in `rewrite`, after a `Hole`, when the next piece is a `Text` whose first character is a letter, a digit or `_`, emit one blank, recorded in the `PosMap` as zero-width at the hole's end (as `PathClose` is). Check that no error span or golden row moves (`tests/compiler/test_lowering.py`, `test_positions.py`).
- **Tests**: `tests/compiler/test_prewrite.py`: the two lines above give `__xh0__ if` and `__xh0__ or`. A case in `tests/cases/capturing.xo`: `print($(echo a)if 1 else 2)` prints `a`; one in `globs.xo`: `print(g"*.nomatch"or ["none"])` prints `['none']`.
- **Done**: the rows pass; ruff, mypy, the suite.
- **Files**: `src/xoxo/compiler/prewrite.py`, the tests above.

### T29.5 One line for a failed xonsh alias

One short session, one commit.

- **Concern**: `source-xonsh /nonexistent` prints xonsh's two lines (`Exception in {'cls': 'ProcProxy', 'name': None, 'func': …, 'alias': 'source-xonsh', 'pid': …}` then `RuntimeError: must source …`) before xoxo's own report. They come from `xt.print_exception(source_msg="Exception in " + get_proc_proxy_name(self))` in `xonsh/procs/proxies.py` (also "Exception in thread …").
- **Do**: in `runtime/xonsh_aliases.py`, an `install_alias_errors()` called from `XonshBackend.__init__` beside `install_silent_job_print()`: replace `xonsh.procs.proxies.get_proc_proxy_name` by one that returns the alias name (`cls.env.get("__ALIAS_NAME")`, else `cls.name`, else the old repr), and wrap `xonsh.tools.print_exception` (the module attribute that `proxies` reads at each call): when `source_msg` starts with `Exception in ` (or `Exception in thread `) and `$XONSH_DEBUG` is off, print one line to stderr, `xoxo: NAME: Type: message` (as `repl.prompt` reports a prompt's failure); otherwise call the original. Docstring: why. Check the installed xonsh (`.venv`) has these names; `tests/backend/` has the compat rows for patched xonsh internals: add one that fails if they disappear.
- **Tests**: `tests/backend/test_xonsh_backend.py`: `source-xonsh /nonexistent` writes exactly `xoxo: source-xonsh: RuntimeError: must source at least one file, '/nonexistent' does not exist.` and a newline to stderr, status 1; with `$XONSH_DEBUG = 1` xonsh's own text comes back.
- **Done**: the rows pass; `xoxo -c 'source-xonsh /nonexistent'` shows the line then xoxo's report; ruff, mypy, the suite.
- **Files**: `src/xoxo/runtime/{xonsh_aliases,xonsh_backend}.py`, `tests/backend/test_xonsh_backend.py`.

### T29.6 The REPL's lost ^C at start

One short session, one commit.

- **Concern**: ARCHITECTURE.md, Threads ("Signals") says SIGINT is at its default action until the session exists; the REPL does not do so: `cli._repl` calls `_catch_sigint()` before `start_session`, so a ^C while xonsh loads can be dropped by CPython (a `KeyboardInterrupt` in an import lock's weakref callback) and the REPL starts as if nothing happened. Scripts were fixed in T14.0a.
- **Do**: `_repl` calls `start_session(interactive=True, rc=False)`, then `_catch_sigint()`, then a new public `startup.run_rc(session)` (today's `_run_rc`, with `start_session`'s handling around it: a `KeyboardInterrupt` closes the session and re-raises; `exit N` in the rc still gives `SystemExit`); the comments of `_repl` and of `cli.main` say so. A ^C before the rc is then a silent death by SIGINT, as for a script. First check `signal.getsignal(SIGINT)` after start-up today and after the change: it must be the same (Python's `default_int_handler`; if xonsh's load installs one of its own, stop and report).
- **Tests**: `tests/test_cli.py` (or `tests/interpreter/test_startup.py`): with `start_session`, `run_rc` and `Repl` replaced by fakes, `_repl` calls them in that order, SIGINT is `SIG_DFL` inside the fake `start_session` and `default_int_handler` inside the fake `run_rc`. The existing rc rows (`exit N` in the rc, an error in it) still pass.
- **Done**: the rows pass; ruff, mypy, the suite.
- **Files**: `src/xoxo/cli.py`, `src/xoxo/interpreter/startup.py`, the test file.

### T29.7 Highlighting a command that does not exist

One session, one commit. Decision 162.

- **Concern**: the lexer colours `gti status` like `git status`; `docs/interactive.md`, Highlighting, says "not whether a command exists".
- **Do**:
  - `src/xoxo/repl/lexer.py`: `XoxoLexer(cache, known=lambda: None)`, where `known()` returns the current snapshot (a `frozenset[str]`) or None. After `spans(…)` in `get_line`, a pass over the spans: adjacent `u.command` spans that touch (one word) are left alone if there are several; a single one whose text holds none of `/ \ ' " $ @ ~ * ? [ ] { } =` and is not in the snapshot becomes `u.command.unknown`. `invalidation_hash` adds `id` of the snapshot, so that a new snapshot recolours the line. `DEFAULT_STYLE`: `"u.command.unknown": "bold ansired"`. Keep the module free of `completion` imports (F5).
  - `src/xoxo/repl/completer.py`: `LazyCompleter(factory, on_warm=None)` calls `on_warm()` at the end of `_warm_up` (in the warm-up thread; an exception in it is swallowed like a failed warm-up step).
  - `src/xoxo/repl/loop.py`: the `Repl` holds the snapshot (None at first); `on_warm` sets it to `frozenset(session.backend.command_names())` and calls `self.prompt.app.invalidate()`; before each later prompt (in the method that calls `self.prompt.prompt`), when the snapshot is not None, it is taken again in the main thread (about 2 ms; `command_names` holds its lock).
  - Docs: `docs/interactive.md`, Highlighting: the sentence becomes "a command name that is not an alias, a builtin or a program on `$PATH` is red once the shell has its list of commands (a second or so after start); names with `/`, quotes, `$` or globs are not checked"; an example line. `docs/config.md` and `examples/rc.xo`: `u.command.unknown` in the class lists ("`config.style = {"u.command.unknown": ""}` turns it off").
  - Tests: `tests/repl/test_lexer.py`, with a fixed snapshot `{"git", "ls"}`: `gti status` → `u.command.unknown`; `git status` → `u.command`; `ls | gti` → the second; `x = $(gti)` → marked; `./gti`, `'gti'`, `$X/gti`, `gt*`, `e{a,b}`, `FOO=1 git` (git known) → not marked; with `known` returning None nothing is marked; a new snapshot changes `invalidation_hash`. `tests/repl/test_completer.py` (or `test_completion.py`): `on_warm` runs after the warm-up. `-m perf` (F8 covers the lexer; the snapshot is a set lookup).
  - By hand (agent-tui, temp HOME): `gti` is red a moment after start, `git` green.
- **Done**: the rows pass; `-m perf`; ruff, mypy, the suite.
- **Files**: `src/xoxo/repl/{lexer,completer,loop}.py`, `docs/{interactive,config}.md`, `examples/rc.xo`, `tests/repl/{test_lexer,test_completion}.py`.

### T29.8 `$[…]`: syntax, runtime, tests

One long session, one commit (`T29.8: The uncaptured form $[…]`). Decision 163: read it first, and 134 for `![…]`'s lists and matched brackets, which `$[…]` follows.

- **Concern**: `$[…]` is an error today (`scan_u.py`: "`$[…]` is xonsh's form" at a word start; in P, "`$` must be followed by a name…"). `$[…]` is `![…]` with another destination: the work mirrors `Tok.RESULT_OPEN` (`rg RESULT_OPEN src`: `syntax/{tokens,scan_pforms,scan_ops,scan_state,status,highlight,parser}.py`, `completion/{analyze_p,shadow}.py`).
- **Do**:
  - Tokens and scanner: `Tok.UNCAPTURED_OPEN` (`$[`, P only, closed by `]`), in `DELIMITED_OPENERS` and in `_NOT_PAREN_CLOSED` beside `RESULT_OPEN`, not in `FLAG_OPENERS`. `scan_pforms.dollar`: `$[` opens it as `![` does (`_open_list`; in an f-string field "not implemented yet"). Wherever `]` closes `![` (`scan_state.closes_form`, `form_below`, `scan_ops` line ~162 and ~258), it closes `$[` too; the glob-class hint `![{ … }]` names the form's own opener (`$[{ … }]`).
  - Statement start (`syntax/starts.py`, rule 6): a statement that starts with `$[` is P, as `![`. In U (`scan_u.py`): a word that starts with `$[` stays an error, message "`$[…]` is not a word" (as "`![…]` and `!(…)` are not words"), hint "a Result is not an argument; run it as a statement, or `$(…)` for the output"; inside `"…"` it stays literal text (unchanged).
  - Parser: `ResultForm` gains a field `uncaptured: bool` (or a sibling node, implementer's choice, said in `nodes.py`); `_delimited` with a context `"uncaptured"` that has the rules of `"result"` (lists, ends in U, no `&`). A `CAPTURE_FLAGS` before its `]` gets T28's "capture flags only end `$(…)`, `![…]` or `!(…)`" error. `_CLOSERS_OF["$["] = "]"`.
  - Status (`status.py`): `UNCAPTURED_OPEN` waits for `]`. Highlighting: the opener and closer are `form`. Completion: inside `$[` as inside `![` (a U list); `analyze_p` and `shadow` type it as `Result`.
  - Lowering (`compiler/lower_u.py`) and ABI: `O.uncaptured(*thunks)` (`abi.UNCAPTURED = "uncaptured"`; `tests/compiler/test_abi.py` checks `Ops` has it).
  - Runtime: `Session.own_streams: tuple[int, int] | None = None`, set by `interpreter.startup.start_session` to `(os.dup(1), os.dup(2))` (not inheritable; skipped when a dup fails) and closed by `Session.close`. `semantics.uncaptured(session, thunks)`: the lists in turn and the `Result` of the last, never raising, inside `streams.destination([Redirect(1, "dup", out), Redirect(2, "dup", err)])` when `own_streams` is set (else as `result` without capture). `Ops.uncaptured` calls it. Docstrings say the rule (decision 163). ARCHITECTURE.md, Invariants, the destination paragraph: one clause, "`$[…]` swaps 1 and 2 back to the session's own".
  - Tests:
    - scanner (`test_scanner_modes.py`): `x = $[ls]` → `… UNCAPTURED_OPEN[$[] W_TEXT[ls] CLOSE[]]`; `$[a; b]`; `$[[ -f x ]]` (a `[` command inside); `x = $[echo []a]]` → the glob error with hint `$[{ … }]`; `echo "$[ls]"` → a string.
    - statement start (`test_statement_start.py`): `$[ls]` → P.
    - parser (`test_parser.py`): the trees of `x = $[ls]`, `$[a && b]`, `$[a; b]`; errors with spans: `echo $[ls]` and `ls && $[ls]` (the new message), `$[ls |-o]`, `$[sleep 1 &]`, `$[ls |> len]` (ends in P); replace the row that expected "`$[…]` is xonsh's form".
    - status (`test_status.py`): `x = $[ls` → I, `x = $[ls]` → C.
    - lowering (`test_lowering.py`, golden): `x = $[ls]` → `x = __xoxo__.uncaptured(lambda: …)`.
    - runtime (`tests/runtime/test_ops.py` or `test_destination.py`, with `own_streams` set to a temp file's descriptors): inside a capture, `$[…]` output goes to the file and not to the capture; its `Result` is returned and a failure does not raise; stdin is unchanged.
    - a case in `tests/cases/capturing.xo`: a function alias that runs `$[echo seen]` and `echo kept`, called as `x = $(f)`: `seen` on the case's stdout, `x == "kept"`.
    - highlighting: `$[ls]` → `form[$[] u.command[ls] form[]]`.
  - By hand (temp HOME): `x = $(sh -c 'echo a')` beside a function alias using `$[echo b]`; `xoxo -c '$[echo hi]' > out` writes `hi` to `out`.
- **Done**: the rows pass; `rg "xonsh's form" src tests` finds no `$[` row; ruff, mypy, the suite, `-m perf` (scanner and completion change).
- **Files**: `src/xoxo/syntax/{tokens,scan_pforms,scan_u,scan_ops,scan_state,starts,status,highlight,parser,nodes}.py`, `src/xoxo/completion/{analyze_p,shadow}.py`, `src/xoxo/compiler/{lower_u,abi}.py`, `src/xoxo/runtime/{semantics,ops,session}.py`, `src/xoxo/interpreter/startup.py`, `project/ARCHITECTURE.md`, the tests above.

### T29.9 `$[…]`: docs

One short session, one commit. After T29.8.

- **Concern**: the docs say `$[…]` is an error (`rg '\$\[' docs examples`).
- **Do**:
  - `docs/language_reference.md`: Forms, a `$[L]` item after `![L]` ("the shell's own stdout and stderr, whatever captures or redirections surround it; the `Result` of `L`, after it ends"), and a paragraph after the `![L]` one with decision 163's example and "standard input is unchanged; no capture flags"; the bracket rule (line ~379: "and in `$[…]` when it comes") and the word rule (line ~381) updated; Not included: `$[…]` leaves the xonsh list and its example line goes.
  - `docs/glossary.md`: `$[…]` in Delimited form; a new entry **Uncaptured form** after Capture flags.
  - `docs/language_tour.md`: one sentence where `![…]` is introduced, if it has such a place.
  - `docs/differences_from_xonsh.toml`: the rows `$[cmd]` (now the same form, `Result` instead of `None`, decision 163; drop `unlearn`), "run, output to terminal", and the list of forms (line ~99); `gen_docs.py`.
- **Done**: `rg '\$\[' docs` finds no "error" sentence about it; `tests/test_docs.py` passes; ruff, mypy, the suite.
- **Files**: `docs/{language_reference,glossary,language_tour}.md`, `docs/differences_from_xonsh.toml` and its generated files.
