# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's) and `backlog/agent-proposed.md`. Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State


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
- **Tests first-class.** Table-driven, one row per behavior (`.xo` case files and tables: `tests/xocases.py`, `project/skills/xoxo-testing`). No test may touch the user's Xonsh or xoxo configuration: the autouse session fixture `isolated_home` sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a test starts, and a session check fails the run if the real home's xoxo directories changed.


## Wish list

Voici des choses sur lesquelles j'aimerais que tu travailles, en ordre approx de prio. Vois ce que tu peux faire. Étudie en mettant l'effort ce qu'il faut étudier. Repriorise si besoin.  La cohérence du langage et de l'implémentation prime sur les demandes individuelles. Pas d'obligation de tout réaliser.


Zsh 14.7.3 ‘=’ expansion
If a word begins with an unquoted ‘=’ and the EQUALS option is set, the remainder of the word is taken as the name of a command. If a command exists by that name, the word is replaced by the full pathname of the command.


j'aimerais que les valeurs python s'affichent bien dans la repl, genre au minimum les dict et list en json pretty-printed, regarder s'il existe des libs python qui ont de bons résultats dans différents cas, idéalement adaptation auto à la largeur du term. list[list] = tableau ?
2 situations:
- script / `{ "a": 1} |$ cat` need to be standard, such as just unformatted json
- repl can add fancy things up to visual and interactive
pas obligé que ce soit full auto surtout en non-interactif, ça peut être un appel ou autre syntaxe, mais |> json.dumps c'est lourd
réfléchir à plusieurs designs, impl directe si un meilleur choix se dégage, sinon une note.


more (all?) builtins grouped in @src/xoxo/interpreter/builtins/, unless makes the project worse.


make . a builtin alias for `source`. other very easy wins in bash/zsh/posix compat, like an alias for another cmd, etc.


regularity: all types of constructs that currently can't be nested or chained, eg "print(1); if True: ...", `(echo a; echo b) | cat`, autres.


des méthodes sur Job et Result qui exposent de façon cohérente, en plus de out/err, les versions bytes, streaming pour Job
lié : une conception d'une intégration de https://kellyjonbrazil.github.io/jc/ qui donne la possibilité de récupérer des valeurs structurées. Idée : res.outval ? None si inconnu ? type XoxoStr pour $() qui porte cette méthode ? envisager d'autres possibilités. impl directe si un meilleur choix se dégage, sinon une note.



- **A flaky test**: `tests/e2e/test_lsp.py::test_prepare_rename_and_rename` hangs past the 240 s guard in its second session (`rename_session`), under load only: twice in three full runs (3.13 and 3.14), once in five and six runs of `tests/e2e/test_lsp.py -n 8` beside 8 busy CPUs, before T37 too (T37 review, 2026-12-10). Suspects: the waits with no timeout in `jedi_session` (`start_io`, `shutdown_async`, `stop`) or the server's jedi job.
