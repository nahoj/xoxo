# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's), `backlog/agent-proposed.md` and `backlog_xonsh` (changes to Xonsh). Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `../docs/language/reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

M73, T74, T75 and M76 are done and reviewed; their tasks: `git show 9693d33:project/TASKS.md` (M73), `git show 1a4bca9:project/TASKS.md` (T74, T75), `git show 5308616:project/TASKS.md` (T76.1 to T76.3), `git show d69bbb3:project/TASKS.md` (M76's design, T76.4, T76.5).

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

To plan:

- the xoxo README intro + examples should be rewritten. First an intro for people who don't know xonsh "xoxo is an experimental shell ... It is a rework of Xonsh ...", then an "If you know Xonsh" intro. The first examples in the readme should be replaced with a new tape gif. To the extent possible, it and further text examples should show a realistic shell scenario rather than forced examples like "a" |> print.
  - the "if you know Xonsh" part can take inspi from https://github.com/xonsh/xonsh/discussions/6702 but shorter, and should briefly mention P NAME == U $NAME, inheritance of caller dyn env, and subshell isolation (experimental).

- there should be in the docs/ an intro to xoxo coming from Xonsh, either as a separate doc of as a static (md-defined) intro to the differences md and html docs.
  - should have a "survival kit" like:
    source-xonsh file.xsh  # An alias to Xonsh's native `source` command
    source file.xsh        # Detects file type
    @.imp.xonsh.built_ins.XSH.builtins.evalx("Xonsh expression")
    from xonsh.built_ins import XSH
    XSH.builtins.execx("Xonsh code")

- :

@@ TZ = ZoneInfo("Europe/Paris")
xoxo: prompt: ExpansionError: $TZ: a ZoneInfo has no text form; a command cannot receive it
hint: `del $TZ`, or another name for the value
xoxo: right prompt: ExpansionError: $TZ: a ZoneInfo has no text form; a command cannot receive it
hint: `del $TZ`, or another name for the value
xoxo$$ echo hi
File "<xoxo-9>", line 1
echo hi
^^^^^^^
xoxo: $TZ: a ZoneInfo has no text form; a command cannot receive it
hint: `del $TZ`, or another name for the value

→ could check on assign that the value detypes to an str?

- **`__file__` in a script**: `d = __file__ |> os.path.dirname` in `xoxo s.xo` is a `NameError`; Python and xonsh scripts have it (seen with xoxo 0.1.0, 2026-12-27; not looked into).

- (from plumbum) accepted exit codes: a command where 1 is an answer (`grep`, `diff`) should still raise on 2 (Plumbum: `retcode=(0, 1)`). Today: capture a `Result` and test `.returncode`. `Result.check_returncode` (`runtime/types.py`) could take the codes, for a start.

- agent-proposed polish candidates

- Background functions and subshells: f & and ( … ) & are jobs without a pid, and fg and bg refuse them.
  - fg, bg and disown, as xoxo builtins, should have some way to work on threaded subshells if doable

- `local -x PATH="$PATH:/x"` and `( P=$P:/x; cmd )` raise, with a hint: the name is new from the start of the function or subshell (design §8.3). `export PATH=…` and `$P = …` work.
  - find a sensible design in which it works
