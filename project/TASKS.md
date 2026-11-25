# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done: git keeps it. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: `ARCHITECTURE.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number (T24.8). `SPEC.md` is gone (T24.7): its content is in `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

- M1–M23 are done and reviewed; their task texts are gone (git: `git show 3f93ab2:project/TASKS.md` for M1–M22, `git show cd8a542:project/TASKS.md` for M23).
- M24 (how the project documents itself after the MVP, the PO's `project/past_mvp.md`, 2026-11-23) is reviewed and fixed, T24.1–T24.8 done (git: `git show da90b91:project/TASKS.md`). Left of it: T24.9 (skipped for now) and T24.10 (the PO has yet to read the pages). M25 (REPL start-up and p-strings) is reviewed and fixed too, T25.1–T25.3 done (git: `git show 39c9a36:project/TASKS.md`).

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

- [ ] T24.9 The process: the milestones workflow, STATUS.md, the skills
- [ ] T24.10 More examples in the user docs

### [SKIP FOR NOW] T24.9 The process: the milestones workflow, STATUS.md, the skills

- **Concern**: `.claude/workflows/xoxo-milestones.js` encodes the build-phase process: ARCHITECTURE as "the reference", §17 rows with "Confirm" values, "decisions waiting for the author", `--pending`.
- **Do**: update its prompts to AGENTS.md: decisions as entries with "By:" and "Options:"; nothing waits for the PO by default, only questions that are the PO's go to STATUS.md; a review deletes the texts of done tasks once their fixes are done; a new behaviour goes to docs + case files + code, not to SPEC/ARCHITECTURE. Audit `project/skills/*` and drop what restates behaviour (keep how-to-work notes).
- **Done**: no prompt or skill mentions `--pending`, tags, "Confirm" or SPEC.md as a place to write.

### T24.10 More examples in the user docs

- **Concern**: the PO: the docs could use more examples. Rules in `docs/*.md` often have none, or one.
- **Do**: per page, an example for each rule that has none, typed as at the prompt, with what it prints when that helps. Prefer examples from real use (the PO's `examples/rc.xo`, the e2e rows). Keep pages readable: an example replaces a sentence where it can.
- **Done**: the PO has read the pages.

## Later

Wishes not yet planned (the future of the former ARCHITECTURE.md, moved here by T24.8).

- **Own runtime**: a possibility, not a plan (PO, 2026-11-17). Nothing is deferred to it. `Backend` would be implemented in pure Python (`os.posix_spawn`, or fork and exec, process groups, terminal hand-off), with Oils' `core/process.py` as the reference design.
- **Highlighting**: mark a command name that does not exist (fish's red), from the completion index when it is warm (runtime state, so not one of the lexical classes).
- **tree-sitter grammar** for editors without LSP support, checked against the completion context table and the scanner tests as a conformance suite. Not before such an editor is asked for: editors get xoxo through the language server (decision 123), which JetBrains IDEs (LSP4IJ), VS Code, Neovim and Helix speak.
- **Language server**: hover, definition and references through jedi on a whole-file shadow (decision 96 (c): every P region rendered, every U statement a typed placeholder, a position map back; xonsh-language-server's `jedi.Script` over its preprocessed file is the model); document symbols from the parser's AST; signature help; semantic tokens `range` for large files (VS Code); pull diagnostics; a `SyntaxWarning` of `compile()` as a Warning diagnostic (`warnings.catch_warnings` is process-wide and the check runs beside completion's threads).
- **Completion**: fish and bash persistent coprocesses; a static-tree cache for carapace; a narrowing cache; complete-while-typing (off; in-process kinds only if ever); keyword arguments and signatures from jedi in the meta column; jedi in a helper process (decision 88); the headers of earlier lines that enclose the cursor in jedi's shadow (decision 96 (c): `for p in ps:⏎    p.na⇥` needs the block structure of the buffer); the union of paths after a closed brace group (`{a,b}/fo⇥` gives a marker today); expanding a command alias for carapace.
- **Language**: streaming through `Job` (decision 57), splitting capture and `$=NAME`, a word-list form in P, arrow lambdas (decision 39), a `.xo` import hook, none-aware and composition operators.
- **Upstream**: propose to xonsh the fix of T25.2 (option (a): `Env` keeps the names of its pattern variables up to date where `_vars` and `_d` change, and scans only those), then remove `runtime/xonsh_env.py` and its compat rows when it is released (decision 151).
- **p-strings**: completion of `p"$HOME/` does not expand `$NAME` (a wish; `~` is handled).
- **Polish candidates**: `type` (decision 87, for the PO); a login shell; a hint for `@if a:` without the space (read as a xonsh decorator alias with the value-pipe hint); Enter on the still-empty first line of a block indents eight spaces, not four (`status.continuation_indent`); a ^C during xonsh's load at the REPL's start can still be lost (harmless); xonsh's two-line exception when one of its own aliases fails (`source-xonsh` of a missing file); xonsh's builtins are names of every session, so `@ ⇥` offers `aliases`, `events`, `printx`, `print_color`, `default_aliases`, `XonshError` among Python's; `$x{a,b}` reads `$x` then the braces (bash expands the braces first; `docs/differences_from_bash.md` says so); `for i in {1..3}` alone keeps Python's report; `$((x * 2))` cannot get the arithmetic hint (`*` is a glob before the command runs); a bash-form hint translates the condition word for word.
- **Terminal hand-off in a capture of stderr** (bug, found 2026-11-25): xonsh gives the terminal to a child with `tcsetpgrp(FD_STDERR, …)` (`xonsh.procs.jobs.give_terminal_to`); in `$(-e …)` or `![-e …]` fd 2 is the capture's file (`runtime.streams.destination`), the call fails with ENOTTY, which xonsh ignores, and the child is not in the foreground: `$(-e bash -ic 'echo hi')` ends with status 148 (bash stops itself), as does a `source-bash` function or `;` alias in such a capture (decision 154); bash runs `$(bash -ic … 2>&1)` fine. A fix gives the terminal through a descriptor that stays on the tty (the terminal fd saved before the swap, or `/dev/tty`).
- **Known, not planned**: `xoxo FILE` prints a `RecursionError` traceback for about 200 nested `(` in mode U; an alias text that xoxo refuses (`alias e='emacs &'`) fails its line of a `source-xoxo` file, so the rest of the file is not run (decision 136); `kill %1` is the program `kill` (no job specs); the `alias` listing holds `xpip` and `xpython` with this venv's paths (xonsh's defaults); a script that catches a failed `$(…)` and ends with a Python statement exits with that command's status (a script's status is `$?`, decisions 30 and 49); a sourced file whose command fails is reported twice (its own error, then `source FILE: exit status N`); a block indented with tabs under a nested header is Python's `TabError`.
- **The shadow's copy of the clause rule**: `completion.shadow._starts_clause` finds a same-line clause again from the token text, because the analysis drops the scanner's zero-width statement markers; passing the statement starts to the shadow would remove the copy.
