# xoxo build plan

The history of done tasks and milestone reviews is in git. Lessons learned are in `project/skills/`.

Reference: `ARCHITECTURE.md` (cited as "A§n"). Language: `SPEC.md` (cited as "S§n").

## State

- Bash glob classes that Python's `fnmatch` does not know (found 2026-11-22, decision 134): `[^a]` (fnmatch reads `^` as a member; bash, as `[!a]`) and `[[:alpha:]]` (fnmatch reads the class `[[:alph]` then a `]`) match silently otherwise than in bash. Options: an error with a hint (`[!a]`; spell the class out), or translate them before `glob`.
  - PO: it looks like `from wcmatch import glob` would help a lot. it could replace xoxo's use of stdlib glob, and possibly bracex and ~ expansion. you can challenge. idk if it covers all cases. if used, extglob option to expose to the user, off by default; 'follow' too, on by default; other options too if cheap and safe.

- `x = f(![a )])`: the `)` ends the `![` without a word and closes `f(`; the error falls on the `]` ("unmatched `]`"). Since decision 134 a `)` inside `{ L }`/`${ L }` is "unexpected `)`" at the `)`; the same for `![` would point at the right character.
  - PO: ok

PO: i want aliases implemented.
- `aliases['foo'] = ['bar']`, like xonsh except string aliases are interpreted as xoxo U.
- `alias foo=...` as another way to declare an alias defined as a string, so that one could `source-xoxo aliases.sh` that contains basic bash aliases.
- P2: aliases defined as P functions

order = agent's choice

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
- **ARCHITECTURE.md is the reference.** If a task shows that it is wrong, ambiguous or incomplete, stop and report (what, where, options you see). Do not improvise a design.
- **Scope.** Do only what the task says. A construct the task does not cover is a diagnostic "not implemented yet", never a different reading (A§1 principle 5).
- **Clean code.** One concern per module as in A§5.3; respect the import rules of A§5.2 (`tests/test_layers.py` enforces them). When a change does not fit the current structure, restructure instead of piling on. Type every public function.
- **Python versions.** 3.13 and 3.14 (decision 6). `-m perf` runs on 3.14 only. The last task of a milestone and its review also run the suite on 3.13, in the sandbox: `UV_PROJECT_ENVIRONMENT=.venv-py313 uv run --python 3.13 tools/test.py -n auto` (a venv under `/tmp` is hidden by the sandbox; a bare `pytest` fails at teardown when the PO's own xoxo session writes its history meanwhile).
- **Parallel tests.** Parametrize ids must not depend on the hash seed (no `repr` of a set: sort it), or xdist's workers collect different tests. A test that fails only under `-n` is fixed; if it cannot be, pin it with `@pytest.mark.xdist_group("name")` and write the reason next to it (the config would need `--dist loadgroup`).
- **Flaky tests.** A fix for a flaky row is checked by running that row (or its file) in a loop under load, for example `for i in $(seq 20); do uv run tools/test.py -n auto tests/…::row || break; done` with a full `tools/test.py -n auto` started beside it. Repeated full runs on a quiet machine are not an exit criterion: M19's sixteen found nothing, while M18's failure showed only under a load of 16–18 (PO, 2026-11-22). Otherwise one full run, plus the warnings summary check, is enough.
- **Tests first-class.** Table-driven, one row per behavior (A§15). No test may touch the user's xonsh or xoxo configuration: the autouse session fixture `isolated_home` sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a test starts, and a session check fails the run if the real home's xoxo directories changed.


## Milestones

| | Milestone | Goal | Exit criteria |
|---|---|---|---|
