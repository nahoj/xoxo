# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done: git keeps it. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: `ARCHITECTURE.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number (T24.8). `SPEC.md` is gone (T24.7): its content is in `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

- M1–M23 are done and reviewed; their task texts are gone (git: `git show 3f93ab2:project/TASKS.md` for M1–M22, `git show cd8a542:project/TASKS.md` for M23).
- Now: M24, how the project documents itself after the MVP (the PO's `project/past_mvp.md`, 2026-11-23). T24.1–T24.4 were done in the session that wrote M24; the rest is for new sessions, in order. M25 (REPL start-up) is planned and independent of M24.

## Conventions for implementers

DO NOT use the workflow before it is updated in T24.9.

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

## M24: one home per fact

The PO's `project/past_mvp.md` (2026-11-23) and AGENTS.md "Where each kind of fact lives". Goal: each fact about xoxo is written once, in its home; `SPEC.md` is gone (done) and `ARCHITECTURE.md` is short. One commit per task, `T24.n: <title>`; ruff, mypy and the suite as usual (most tasks touch no code). The PO's choices for this milestone: no compiler templates; the "Python equivalents" live in the runtime, as the code that runs; a long decisions log is fine; no executable blocks in the user docs, but more examples.

- [x] T24.1 Who-decided tags out of the user docs; `gen_docs --pending` gone
- [x] T24.2 The decisions log as numbered entries, not a table; "By:" instead of "Confirm"
- [x] T24.3 `docs/glossary.md`
- [x] T24.4 `tools/test.py` runs `tests/test_layers.py` first and stops if it fails
- [x] T24.5 Test cases as `.xo` files: the golden table, then the script rows
- [x] T24.6 The runtime's semantic core: the constructs defined by the code that runs
- [x] T24.7 Empty SPEC.md into docs, tests and decisions; delete it
- [x] T24.8 Cut ARCHITECTURE.md to what spans modules
- [ ] T24.9 The process: the milestones workflow, STATUS.md, the skills
- [ ] T24.10 More examples in the user docs

### T24.5 Test cases as `.xo` files: the golden table, then the script rows

- **Concern**: `GOLDEN` in `tests/compiler/test_lowering.py` (source → `ast.unparse` of the lowering) and `COMMANDS` in `tests/e2e/test_scripts.py` (code, stdout, status) are the most readable statement of what xoxo means, but the xoxo text is inside Python string literals: escaped, not highlighted. In an `.xo` file the editor highlights it through xoxo-lsp (JetBrains, Neovim, Helix: `docs/xoxo-lsp.md`); IntelliJ cannot inject xoxo into a Python string (a custom file type is not an injectable language).
- **Design to propose, then build** (the PO looks at the first converted file before the rest is converted):
  - A case is xoxo text as typed, followed by its expectation in comment lines, so the file is still xoxo: `#> ` lines for the expected Python (golden) or stdout (scripts), `#? status 1`, `#! error: fragment` for a compile error, `#: interactive` before a case for the interactive lowering. Cases are separated by a blank line; a case that needs a blank line inside says so with a directive.
  - A small loader in `tests/` turns a file into `pytest.param`s with id `file:line` and the first line of the case; a failure shows the case's text, the expected and the actual side by side.
  - Group files by topic, mirroring the sections of `docs/` (modes, commands, captures, value pipes, failures, blocks, aliases…), not by test module. The glossary's terms name them.
  - Check how xoxo-lsp shows a file that holds cases with compile errors (it reads the file as one program): if one error spoils the highlighting of what follows, put error cases in their own files.
  - Python-only checks that do not fit a case (hypothesis, fakes with state) stay in Python.
- **Files**: `tests/compiler/test_lowering.py`, `tests/e2e/test_scripts.py`, a loader (for example `tests/xocases.py`), new `tests/cases/*.xo` (name to choose), `tests/test_docs.py` if docs link to cases.
- **Done**: `GOLDEN` and `COMMANDS` are gone from the Python files, every row is in a case file, the same number of tests pass (count before and after), and `tests/cases.py` (SPEC §14 and §12 lists) is folded in or justified.

### T24.6 The runtime's semantic core: the constructs defined by the code that runs

- **Concern**: SPEC §12 defines each construct by Python (`capture(thunk)` = `with subshell(), destination(Buffer()) as buf: …`), but that text is not the code and has drifted: it says `destination` uses a `ContextVar` and a `sys.stdout` proxy, decision 3 says `dup2` and no proxy. `runtime/ops.py` (634 lines) mixes the meaning of each form with plumbing (temp files, `_Plan`, alias resolution, `Group` dispatch).
- **Do**: separate a short module (name to choose, e.g. `runtime/semantics.py`) whose functions read as the definitions of the forms that `Ops` exposes (`run`, `start`, `feed`, `capture`, `result`, `subshell`, `block`, `check`, `text`, `display`), each a few lines composed of context managers and helpers (`subshell()`, `destination(…)`, `wiring(…)`), from the plumbing below it. `Ops` keeps its methods (the generated code's interface, decision-free), delegating or becoming those functions. Module docstring: "the meaning of each form; the lowering's golden cases show which form each construct becomes".
- **Constraints**: no change of behaviour; the golden cases unchanged; `tests/test_layers.py` updated for the new module; `-m perf` passes (execution speed is secondary but no measurable loss); no new indirection per call beyond a function call.
- **Done**: SPEC §12 and §13 can be deleted (T24.7) because their content is this module; ARCHITECTURE.md no longer describes it (T24.8).

### T24.7 Empty SPEC.md into docs, tests and decisions; delete it

- **Concern**: SPEC.md (57k chars) restates what `docs/`, the tests and the decisions say, and disagrees with them in places (its status line still says "Nothing here is settled"). It is cited about 114 times in 47 files (`rg 'S§|SPEC §|SPEC\.md' src tests docs tools project/skills .claude`).
- **Do**, section by section (2–3 sessions; S§1–5, S§6–10, S§11–15):
  - A rule a user needs: in `docs/` (`language.md`, or a new reference page when the tour would get unreadable: the PO deletes from user docs to keep them readable, so precise rules may need a reference page next to the tour).
  - An edge case: a test row (a case file once T24.5 is done), if none covers it; write the row, do not just move the sentence.
  - A reason or a rejected option not yet in the decisions log: added to the entry that made the choice.
  - History (the status line, "Changes from 0.3", `OPEN-x` labels, dated amendments): dropped; git has it.
  - S§12–13: replaced by T24.6's module.
  - Every citation of SPEC.md is then replaced by its new home, or removed.
- **Done**: `project/SPEC.md` deleted; `rg 'S§|SPEC'` finds nothing outside `project/notes/` and the decisions log's "Refs" (kept as history).

### T24.8 Cut ARCHITECTURE.md to what spans modules

- **Concern**: ARCHITECTURE.md is 303k chars (1744 lines), about ten times the user docs. Much of it copies the code (§5.1 tree, §6 data structures, §10.1 `Ops` signatures), the tests (§9.6 lowering examples, §13.8 budgets, §5.2 import rules), or is history (milestone tags in headings, §18 MVP scope, §17 now a pointer). Cited about 246 times in 148 files.
- **Do**: keep, short: principles, the data flow, processes and threads, the cross-module invariants (fd swap, temp files, which thread may touch `XSH.env`, latency budgets as rules with a pointer to their tests), the `Backend` seam, risks. A per-module description goes to that module's docstring if it says something the docstring does not. §20 "Future" goes to this file's "Later". The experiments of §4 (E1…, cited by decisions) stay, short. Replace citations as in T24.7.
- **Done**: ARCHITECTURE.md under about 30k chars; no section restates code, tests or decisions.

### [SKIP FOR NOW] T24.9 The process: the milestones workflow, STATUS.md, the skills

- **Concern**: `.claude/workflows/xoxo-milestones.js` encodes the build-phase process: ARCHITECTURE as "the reference", §17 rows with "Confirm" values, "decisions waiting for the author", `--pending`.
- **Do**: update its prompts to AGENTS.md: decisions as entries with "By:" and "Options:"; nothing waits for the PO by default, only questions that are the PO's go to STATUS.md; a review deletes the texts of done tasks once their fixes are done; a new behaviour goes to docs + case files + code, not to SPEC/ARCHITECTURE. Audit `project/skills/*` and drop what restates behaviour (keep how-to-work notes).
- **Done**: no prompt or skill mentions `--pending`, tags, "Confirm" or SPEC.md as a place to write.

### T24.10 More examples in the user docs

- **Concern**: the PO: the docs could use more examples. Rules in `docs/*.md` often have none, or one.
- **Do**: per page, an example for each rule that has none, typed as at the prompt, with what it prints when that helps. Prefer examples from real use (the PO's `examples/rc.xo`, the e2e rows). Keep pages readable: an example replaces a sentence where it can.
- **Done**: the PO has read the pages.

## M25: REPL start-up, two easy wins

The PO, 2026-11-24, after a measurement of the REPL's start (first prompt in a pty, median of 8, temp HOME: about 300 ms, with or without rc): imports about 250 ms (xoxo 100, of which 73 dataclasses for 41 ms; stdlib 95; prompt_toolkit 40; xonsh 30; pygments 20; wcwidth 15), `start_session` about 75 ms (`XSH.load` 55, of which xonsh's `Env()` about 50; `XonshStyle()` 14), `Repl()` 9. Independent of M24; either order. Start-up matters "to an extent" (A§1 principle 6): each task keeps its change small and states the gain measured the same way before and after (the method above: a pty, time to the first prompt, median of 8 after one cold run; and the phase alone with `time.perf_counter`). The dataclasses stay (the PO, 2026-11-24: none of the ways to precompile them is worth 40 ms; mypyc would be a study of its own, for speed in general).

- [ ] T25.1 xonsh's colour style built on first use
- [ ] T25.2 xonsh's variable patterns not scanned for every variable

### T25.1 xonsh's colour style built on first use

- **Concern**: `runtime/xonsh_shell.py` builds `XonshStyle(XSH.env.get("XONSH_COLOR_STYLE"))` in `_Frontend.__init__`, at `install` (from `XonshBackend.set_color_printer`, at every start): about 14 ms (pygments' style). It is read only when xonsh prints colour itself (`print_color`, `styler.styles` for `trace`, `xontrib list`, a traceback).
- **Do**: build the styler on first use (a property, or in `_styles()`), with the same result for every caller, `styler` included (xonsh code may read `XSH.shell.shell.styler` directly: check with `rg 'shell\.styler|\.styler\b'` in xonsh).
- **Done**: no `XonshStyle` before the first prompt (a row: a session started, no `xonsh.pyghooks.XonshStyle` instance created, or the import-time check if the module itself is no longer loaded); `trace` and `xontrib list` still print in colour (their existing rows pass); the gain measured.

### T25.2 xonsh's variable patterns not scanned for every variable

- **Concern**: xonsh's `Env._find_var_pattern(key)` (`xonsh/environ.py`, xonsh 0.25) scans every default variable (159) for a `VarPattern` default (2 of them), and the values in `_d`, each time a variable outside `DEFAULT_VARS` is set or typed (validator, converter, detyper: several calls per set). `Env()` does it for each inherited variable: about 50 ms with 123 variables in `os.environ`. Decision 145 met the same cost on every write (`$ARGS` swaps in callable aliases).
- **Options** (choose, say which and why in a decision entry):
  - (a) a fix in xonsh: keep the names of the pattern variables (defaults with a `VarPattern`, and values of `_d` that are one) up to date where `_vars` and `_d` change, and scan only those; a pull request upstream, and xoxo pins the version that has it.
  - (b) a patch in xoxo's backend (`runtime/xonsh_backend.py` or a `runtime/xonsh_*` module of its own, under `tests/test_layers.py`'s rule): replace `Env._find_var_pattern` with a version that scans a cached list of pattern variables, invalidated when `_vars` or a `VarPattern` value of `_d` changes; a compat row in `tests/backend/test_xonsh_compat.py` fails when xonsh's method changes (its source hash, or a behaviour row), so an upgrade sees it.
  - (c) both: (b) now, removed when (a) is released.
- **Constraints**: the same answers as xonsh's method for every key (a row with the two default patterns, a user-set `VarPattern`, one set to `None` to disable it); the threads that read `XSH.env` (`_detyped` in `xonsh_backend.py`, the completion threads) see no stale cache.
- **Done**: `Env()` at start-up and a write of a variable outside `DEFAULT_VARS` measured before and after (the start-up as above; decision 145's 300 `alias` lines through `source-xoxo` as a second measure); the suite passes on 3.13 and 3.14; `-m perf` passes.

### T25.3 p-strings

PO: I want p"..." strings in P code, working like /home/jg/perso/soft/xonsh-stuff/xonsh/docs/strings.rst.

Opus design, then either directly implement or separate sonnet session.

## Later

Wishes not yet planned (the future of the former ARCHITECTURE.md, moved here by T24.8).

- **Own runtime**: a possibility, not a plan (PO, 2026-11-17). Nothing is deferred to it. `Backend` would be implemented in pure Python (`os.posix_spawn`, or fork and exec, process groups, terminal hand-off), with Oils' `core/process.py` as the reference design.
- **Highlighting**: mark a command name that does not exist (fish's red), from the completion index when it is warm (runtime state, so not one of the lexical classes).
- **tree-sitter grammar** for editors without LSP support, checked against the completion context table and the scanner tests as a conformance suite. Not before such an editor is asked for: editors get xoxo through the language server (decision 123), which JetBrains IDEs (LSP4IJ), VS Code, Neovim and Helix speak.
- **Language server**: hover, definition and references through jedi on a whole-file shadow (decision 96 (c): every P region rendered, every U statement a typed placeholder, a position map back; xonsh-language-server's `jedi.Script` over its preprocessed file is the model); document symbols from the parser's AST; signature help; semantic tokens `range` for large files (VS Code); pull diagnostics; a `SyntaxWarning` of `compile()` as a Warning diagnostic (`warnings.catch_warnings` is process-wide and the check runs beside completion's threads).
- **Completion**: fish and bash persistent coprocesses; a static-tree cache for carapace; a narrowing cache; complete-while-typing (off; in-process kinds only if ever); keyword arguments and signatures from jedi in the meta column; jedi in a helper process (decision 88); the headers of earlier lines that enclose the cursor in jedi's shadow (decision 96 (c): `for p in ps:⏎    p.na⇥` needs the block structure of the buffer); the union of paths after a closed brace group (`{a,b}/fo⇥` gives a marker today); expanding a command alias for carapace.
- **Language**: streaming through `Job` (decision 57), splitting capture and `$=NAME`, a word-list form in P, arrow lambdas (decision 39), a `.xo` import hook, none-aware and composition operators.
- **Polish candidates**: `type` (decision 87, for the PO); a login shell; a hint for `@if a:` without the space (read as a xonsh decorator alias with the value-pipe hint); Enter on the still-empty first line of a block indents eight spaces, not four (`status.continuation_indent`); a ^C during xonsh's load at the REPL's start can still be lost (harmless); xonsh's two-line exception when one of its own aliases fails (`source-xonsh` of a missing file); xonsh's builtins are names of every session, so `@ ⇥` offers `aliases`, `events`, `printx`, `print_color`, `default_aliases`, `XonshError` among Python's; `$x{a,b}` reads `$x` then the braces (bash expands the braces first; `docs/differences_from_bash.md` says so); `for i in {1..3}` alone keeps Python's report; `$((x * 2))` cannot get the arithmetic hint (`*` is a glob before the command runs); a bash-form hint translates the condition word for word.
- **Known, not planned**: `xoxo FILE` prints a `RecursionError` traceback for about 200 nested `(` in mode U; an alias text that xoxo refuses (`alias e='emacs &'`) fails its line of a `source-xoxo` file, so the rest of the file is not run (decision 136); `kill %1` is the program `kill` (no job specs); the `alias` listing holds `xpip` and `xpython` with this venv's paths (xonsh's defaults); a script that catches a failed `$(…)` and ends with a Python statement exits with that command's status (a script's status is `$?`, decisions 30 and 49); a sourced file whose command fails is reported twice (its own error, then `source FILE: exit status N`); a block indented with tabs under a nested header is Python's `TabError`.
- **The shadow's copy of the clause rule**: `completion.shadow._starts_clause` finds a same-line clause again from the token text, because the analysis drops the scanner's zero-width statement markers; passing the statement starts to the shadow would remove the copy.
