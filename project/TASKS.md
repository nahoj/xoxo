# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's) and `backlog/agent-proposed.md`. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: `ARCHITECTURE.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

T36 open. The last closed unit, T35 (mise, `$PATH = "$PATH"`, no "feature ownership" in the docs): `git show 6b1b2f3:project/TASKS.md`.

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

## `@name` in words, lone `$x`/`@x` at the prompt, two-way hints (T36)

The PO's wishes of 2026-12-08. Independent tasks.

### [ ] T36.1 `@name` and `@name(args)` in a word

- **Concern**: going from U to P in a list takes `@(…)`; `@x` is shorter.
- **Do**: in a bare U word, `@name` is `@(name)` and `@name(args)` is `@(name(args))`: same value and expansion (a list gives several words, combined with the rest of the word). `args` is P, scanned as in `@(…)`.
  - Where: at the start of a word or right after a closing quote; then the word ends or a quote opens (`@d"/out.txt"`, `"pre"@d`, `"$p"@latest`).
  - Unchanged, literal: `@` not followed by a letter or `_` (`@`, `@{u}`, `@~2`, `@-`, `@8.8.8.8`, `@.env`); `@` after other text (`user@host`, `--o=@x`, `-F f=@x`); inside `"…"`; the first word of a statement (decorators, decision 58).
  - Errors, nothing runs: bare text right after (`@types/node`, `@data.json`), hint `@(types)/node` or `'@types/node'`; `.attr`, `[…]` or a second call after (not supported yet), hint `@(…)`; one of `f r b u p g` then a quote (`@f"…"`), hint `@(f)"…"` or `@(f"…")`.
  - A `NameError` from such a word gets the hint `'@name'` (a literal word).
  - Highlighting as P; completion after `@` at a word start offers what it offers in `@(`; the LSP shadow file treats it as `@(…)`.
- **Docs**: language reference (words, expansion), language tour, `differences_from_xonsh.toml` (the `@` row, then `tools/gen_docs.py`).
- **Tests**: one row per case above, as tables.

### [ ] T36.2 Lone `$NAME` or `@name` at the prompt shows its value

- **Concern**: at the prompt, `$x` alone runs the value as a command and `@x` alone starts a decorator; one wants to see the value.
- **Do**: at the interactive top level, an input that is only `$NAME` or `@name` (blanks and a comment allowed) is read as `@ $NAME` / `@ name` and displayed. When the value is a `str` that is a command name (`Backend.command_names`), the next prompt's buffer is prefilled with `$ $NAME` / `$ @name`: Enter runs it. Scripts, blocks and longer inputs are unchanged; `$ $x` always runs. A top-level decorator at the prompt then needs Shift+Enter after `@name`; dotted ones (`@functools.cache`) are unchanged.
- **Docs**: `interactive.md`, `differences_from_xonsh.toml` if a row covers it.
- **Tests**: prompt rows (agent-tui or the REPL harness): a value, an unset name, a command name and its prefill, `@name` then Shift+Enter and a `def`.

### [ ] T36.3 Hints that give both readings

- **Concern**: a hint on an ambiguous form should give both readings, as `@(f)"…"` or `@(f"…")` (PO rule, `project/skills/xoxo-syntax-compiler`). Not every hint is ambiguous.
- **Do**: go over the hints (`compiler/bash_forms.py`, `runtime/notfound.py`, scanner and parser errors); where the text has two plausible meanings, give both. Leave the others.
- **Tests**: the changed hints' rows.

### [ ] T36.4 Prune the decisions

- **Concern**: `decisions.md` has about 195 entries (120 kB), many of them 15 lines long; reading it costs more than it gives (PO, 2026-12-08).
- **Do**: keep an entry only when AGENTS.md's rule wants it (something not done, or a reason and options that do not fit in a comment or a test); delete the rest, entries "Superseded by" included. Cut each kept entry to a few lines, as entries 1–30. The aim is a few dozen entries. Numbers are not reused.
- **Citations**: for a deleted entry, rewrite or drop each "decision N" in code, tests, docs and skills (`rg 'decisions? [0-9]+'`, about 210 today); `project/notes/` is left as it is.
- **Check**: no citation of a deleted number is left; the PO reads the result as one commit.

### [ ] T36.5 Bug (tâche et suivantes à écrire))

`mise doctor |head` outputs the whole mise doctor output. Whereas echo $(mise doctor |head) works: outputs only the first 10 lines.

### [ ] T36.6 Doc

`language_reference.md#How a statement starts` out of date: keywords like 'and or not' are not P at the top level.

### [ ] T36.7

I want a package (maybe under `interpreter` which already contains help,set_builtin,shopt,etc) with the definition of builtin commands in it, except if some can't easily be isolated there. Je n'ai pas d'idée préconçue sur le découpage en fichiers. Make it make sense, don't render sth ugly just to fit the task.

### [ ] T36.8

You noted this, can you fix it without me?

**Function aliases in a thread**: a destination per thread (decision 176 (a)), so that a capture or a redirected group works inside a function alias that is a stage of a pipeline: xoxo's swaps through xonsh's per-thread `STDOUT_DISPATCHER`/`STDERR_DISPATCHER`, explicit descriptors for the commands it starts. Found while planning T31.5 (2026-12-02).

### [ ] T36.9

J'aimerais que cette forme soit autorisée `L1 & L2`, ce qui ne devrait pas poser problème sachant que ... &; ... fonctionne. Mais étudie le fait que ce soit sain.

### [ ] T36.10

J'aimerais <() dans U, idem, seulement si c'est sain.

### [ ] T36.11 Étude complétion custom

J'aimerais qu'on puisse définir un compléteur custom pour une commande (on le peut en xonsh).  Étudie le sujet pour voir si on peut faire comme dans xonsh, ou quelque chose de différent si nécessaire. S'il y a plusieurs façons de faire et que ça mérite mon avis, écris juste une note, sinon, si tu es confiant, écrire les tâche(s) et implémentation directe.
