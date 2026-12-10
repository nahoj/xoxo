# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's) and `backlog/agent-proposed.md`. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: `ARCHITECTURE.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

T36 closed (`@name` in words, lone `$x`/`@x` at the prompt, two-way hints, decisions pruned, function-alias streams, `L1 & L2`, `<(L)`), except T36.11, kept for the PO's choice. Its texts: `git show 08e5334:project/TASKS.md`.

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

## Next

### [x] T37 zsh's glob qualifiers

- **Concern**: a `(…)` glued to the end of a U word (a g-string's content included) holds glob qualifiers, as in zsh: `ls *(.)`, `rm -r build*(/N)`, `echo **/*.log(.n)`. Today it is the error "`(` inside a word", so no working line changes meaning. PO's choices, 2026-12-10:
  - the qualifier makes the word a glob even with no glob character (zsh): `f(N)` is `f` if it exists, nothing otherwise. Substituted values stay literal, as in any glob.
  - the set: `N` (no match gives nothing, whatever `failglob`), `D` (`dotglob` for this pattern), `.` regular files, `/` directories, `@` symbolic links, `*` executable regular files, `F` non-empty directories, `^` negates the qualifiers after it, `n` numeric sort (`f2` before `f10`): `natsort.natsorted` with its default algorithm, on the list already in code-point order so that ties (`a01`, `a1`) keep it; not `os_sorted` (locale, case and platform dependent). natsort becomes a dependency (`pyproject.toml`, ARCHITECTURE.md's list), imported on the first `n`. It differs from zsh's `(n)` on leading zeros (`a1b` before `a01c`): a row of `differences_from_bash.md`, `-` the tests after it follow links. Letters combine as in zsh (and). The file tests are zsh's: on the file itself, so a link is only `@`; after `-`, on its target, and a broken link fails `.`, `/`, `F`, `*` and passes `@` (`*(-@)`: the broken links). `-` is independent of `**`/`***`, which decide where the walk descends.
  - any other qualifier is an error that names it. A `|` inside is "not implemented yet": zsh's `*.(py|md)` is for later. No `o`/`O`, no `[a,b]`, no `e:…:` or `+func`.
- **Work**: a scanner frame for the qualifier list (its `[`, `,` are no brackets nor braces), highlighting, the parts and lowering, filtering and sorting after wcmatch in `runtime/expand.py`. With braces, every alternative gets the qualifier (`*.{py,md}(N)`). In command position it is an error, as a glob is.
- **Docs**: language_reference (the `(` rule, Expansion step 4), the tour's Globs, `differences_from_bash.md` (zsh rows; `(N)` beside the planned `nullglob`), `differences_from_xonsh.toml` then `tools/gen_docs.py`.
- **Exit**: case-file rows for each qualifier, a combination, `^`, `-` with a broken link and with `***`, `n` with leading zeros, braces, g-strings, a value that is not globbed, and the errors; `-m perf` (scanner).
