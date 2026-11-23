# xoxo: upcoming work

What comes next, and choices to revisit. A task's text is deleted once it is done, reviewed and its fixes are done: git keeps it. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: "A§n" is `ARCHITECTURE.md`, "S§n" is `SPEC.md` (both being emptied by M24).

## State

- M1–M22 are done and reviewed; their task texts are gone (git: `git show 3f93ab2:project/TASKS.md`). M23's fixes are done, not reviewed.
- Now: M24, how the project documents itself after the MVP (the PO's `project/past_mvp.md`, 2026-11-23). T24.1–T24.4 were done in the session that wrote M24; the rest is for new sessions, in order.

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
- **Scope.** Do only what the task says. A construct the task does not cover is a diagnostic "not implemented yet", never a different reading (A§1 principle 5).
- **Clean code.** One concern per module as in A§5.3; respect the import rules of A§5.2 (`tests/test_layers.py` enforces them). When a change does not fit the current structure, restructure instead of piling on. Type every public function.
- **Python versions.** 3.13 and 3.14 (decision 6). `-m perf` runs on 3.14 only. The last task of a milestone and its review also run the suite on 3.13, in the sandbox: `UV_PROJECT_ENVIRONMENT=.venv-py313 uv run --python 3.13 tools/test.py -n auto` (a venv under `/tmp` is hidden by the sandbox; a bare `pytest` fails at teardown when the PO's own xoxo session writes its history meanwhile).
- **Parallel tests.** Parametrize ids must not depend on the hash seed (no `repr` of a set: sort it), or xdist's workers collect different tests. A test that fails only under `-n` is fixed; if it cannot be, pin it with `@pytest.mark.xdist_group("name")` and write the reason next to it (the config would need `--dist loadgroup`).
- **Flaky tests.** A fix for a flaky row is checked by running that row (or its file) in a loop under load, for example `for i in $(seq 20); do uv run tools/test.py -n auto tests/…::row || break; done` with a full `tools/test.py -n auto` started beside it. Repeated full runs on a quiet machine are not an exit criterion: M19's sixteen found nothing, while M18's failure showed only under a load of 16–18 (PO, 2026-11-22). Otherwise one full run, plus the warnings summary check, is enough.
- **Tests first-class.** Table-driven, one row per behavior (A§15). No test may touch the user's xonsh or xoxo configuration: the autouse session fixture `isolated_home` sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a test starts, and a session check fails the run if the real home's xoxo directories changed.

## Choices to revisit

Each runs today as its decision says. Revisiting one is a task for when the PO picks it up; the options are in the decision's entry.

- 67. `$?` after an error reported at the prompt: a run-time error other than `CommandError` sets `$?` to `<returncode=1>`, a `CommandError` gives the failed command's `Result`, a syntax error leaves it alone. Options: only pipelines set `$?` (decision 30 as written); bash's rule (syntax errors set it too, to 2).
- 85. jedi without live objects: `jedi.Script` over the shadow source, free names declared from their importable types, so nothing is imported and no user object is touched (jedi's `Interpreter` calls `__getattr__`/`__dir__`).
- 88. jedi in a daemon thread of the shell with `gc.freeze()`. Option: a helper process (no shared GIL or collector, killable; costs a process, a pipe per request, a lifecycle).
- 135. String aliases are xoxo U: an alias of several commands in a pipeline, with `&` or in `!(…)` is an error (bash reads the text into the line); arguments always at the end; list alias words never expanded again; `@(x)` reads the top-level namespace.
- 137. Function aliases: alone they get `spec=None`, `stack=None`; in a pipeline their commands are not piped. Option (c) would fix that; its task, if picked: a function stage's commands follow its streams (`runtime.xonsh_aliases` puts the stage's fds in a `ContextVar`, `_Plan` adds `/dev/fd/N` redirects for the fds a command does not route; rows `f | cat`, `echo hi | f`, `f | f`; `/dev/fd/N` of a socket fails with ENXIO: a `RedirectError`).
- 138. Glob option names (`globfollow`, `dotglob`, `nocaseglob`), `globfollow` on by default (bash ≥ 4.3 never follows symlinks in `**`; xoxo follows them as Python's `glob` did).
- 142. Inside a user's alias named like a builtin (`alias cd='cd /tmp && pwd'`), the name runs the builtin. Options: the program of that name; bash's function rule (needs a `builtin` command).
- 143. The `$PWD` sync does not fire `on_chdir`. Option: fire it with the old `$PWD`, for xontribs and prompt tools.
- 144. A Python statement that ran commands without raising resets `$?` (`r = ![false]`, `if $ false: …`, a caught `$(…)` give 0). Option: bash's rule, the last command run outside a condition.

## M24: one home per fact

The PO's `project/past_mvp.md` (2026-11-23) and AGENTS.md "Where each kind of fact lives". Goal: each fact about xoxo is written once, in its home; `SPEC.md` is gone and `ARCHITECTURE.md` is short. One commit per task, `T24.n: <title>`; ruff, mypy and the suite as usual (most tasks touch no code). The PO's choices for this milestone: no compiler templates; the "Python equivalents" live in the runtime, as the code that runs; a long decisions log is fine; no executable blocks in the user docs, but more examples.

- [x] T24.1 Who-decided tags out of the user docs; `gen_docs --pending` gone
- [x] T24.2 The decisions log as numbered entries, not a table; "By:" instead of "Confirm"
- [x] T24.3 `docs/glossary.md`
- [x] T24.4 `tools/test.py` runs `tests/test_layers.py` first and stops if it fails
- [ ] T24.5 Test cases as `.xo` files: the golden table, then the script rows
- [ ] T24.6 The runtime's semantic core: the constructs defined by the code that runs
- [ ] T24.7 Empty SPEC.md into docs, tests and decisions; delete it
- [ ] T24.8 Cut ARCHITECTURE.md to what spans modules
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
- **Done**: SPEC §12 and §13 can be deleted (T24.7) because their content is this module; A§10.1–10.3 shrink to pointers (T24.8).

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

### T24.9 The process: the milestones workflow, STATUS.md, the skills

- **Concern**: `.claude/workflows/xoxo-milestones.js` encodes the build-phase process: ARCHITECTURE as "the reference", §17 rows with "Confirm" values, "decisions waiting for the author", `--pending`.
- **Do**: update its prompts to AGENTS.md: decisions as entries with "By:" and "Options:"; nothing waits for the PO by default, only questions that are the PO's go to STATUS.md; a review deletes the texts of done tasks once their fixes are done; a new behaviour goes to docs + case files + code, not to SPEC/ARCHITECTURE. Audit `project/skills/*` and drop what restates behaviour (keep how-to-work notes).
- **Done**: no prompt or skill mentions `--pending`, tags, "Confirm" or SPEC.md as a place to write.

### T24.10 More examples in the user docs

- **Concern**: the PO: the docs could use more examples. Rules in `docs/*.md` often have none, or one.
- **Do**: per page, an example for each rule that has none, typed as at the prompt, with what it prints when that helps. Prefer examples from real use (the PO's `examples/rc.xo`, the e2e rows). Keep pages readable: an example replaces a sentence where it can.
- **Done**: the PO has read the pages.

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

## Later

Wishes not yet planned: ARCHITECTURE.md §20 "Future" (moved here by T24.8).
