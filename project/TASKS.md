# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done: git keeps it. Wishes not yet planned: `backlog/nahoj.md` (the PO's) and `backlog/agent-proposed.md`. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: `ARCHITECTURE.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

Task T32.1 (moved from T31's check) below, not written yet. The last closed unit, T31 (aliases, terminal, prompt echo, LSP rename): `git show ddc15d7:project/TASKS.md`.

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

## Held Enter after a command (T32)

### [ ] T32.1 No echo between prompt_toolkit's exit and the next prompt

- **Concern**: decision 177 turns ECHO off from `_read`'s start to prompt_toolkit's `pre_run` (T31 R2). The gap before, from prompt_toolkit's exit to `_read` (`Repl.run`: `_execute` of an empty input skipped, `_print_job_notices`, `sync_pwd`), is still in cooked mode: an Enter typed there is echoed. `tests/e2e/test_pty.py::test_enter_typed_while_the_prompt_is_computed_is_not_echoed` failed 1 of 20 runs beside a full `-n auto` run (T31 close, 2026-12-03): a bare `\r\n` right after the first prompt's exit (`\x1b[?2004l`).
- **Do**: to be written: ECHO off from prompt_toolkit's exit (or at least for an empty input) to the next `pre_run`, without running commands with echo off; decision 177's text follows.
- **Done**: the row passes 20 times in a loop with a full `-n auto` run beside it (Conventions, Flaky tests).

## to Write and implement

- J'aimerais que la complétion de la commande cd, lorsque l'argument chemin commence par \, propose `\<parent>\`, puis `\<parent>\<grandparent>\`, etc. puis qu'à la l'exec ça se transforme en ../../../ .
  -  pour l'instant, ça peut être implémenté dans la commande cd built-in, mais à terme, j'aimerais que cette fonctionnalité soit séparée du cœur de xoxo, soit chargée de façon optionnelle par l'utilisateur.

- J'aimerais que `docs/differences_from_bash.md` mentionne aussi zsh. A priori aux mêmes endroits, colonne "bash and zsh", car zsh souvent identique à bash, mais à voir.

- A `help NAME` command (as in bash and fish): the documentation of what `which -a NAME` finds, by kind, as zsh's `run-help` does (`/usr/share/zsh/functions/Misc/run-help`).
  - String alias: its expansion, then the help of its target. Function alias: its docstring and `file:line`.
  - Builtin: its parser's `format_help()`, else its docstring. Not through `--help`, whose `SystemExit` ends the shell (backlog: "which --help exits the shell").
  - `$PATH`: `man`, else `NAME --help` in `$PAGER` with stdin closed.
  - Several definitions: one line for each shadowed one; a file reached twice (`/bin` and `/usr/bin`, `os.path.samefile`) counts once.
  - `help` alone: its usage, and `help(obj)` for Python objects (no clash: `help(x)` is Python, `help x` a command).
  - Later: Alt-h on the command under the cursor, the line kept (zsh's widget); subcommands, as zsh's `run-help-git` and `run-help-sudo` (`git commit` → `man git-commit`, `sudo rm` → `man rm`).
