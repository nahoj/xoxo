# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done: git keeps it. Wishes not yet planned: `backlog/nahoj.md` (the PO's) and `backlog/agent-proposed.md`. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: `ARCHITECTURE.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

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
- **Tests first-class.** Table-driven, one row per behavior (`.xo` case files and tables: `tests/xocases.py`, `project/skills/xoxo-testing`). No test may touch the user's xonsh or xoxo configuration: the autouse session fixture `isolated_home` sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a test starts, and a session check fails the run if the real home's xoxo directories changed.


## To do

-  J'aimerais pouvoir avoir de la complétion, si possible au moment d'écrire le texte d'un alias de type string, et surtout la complétion sur les arguments au lieu d'appel de l'alias.

-  Il faut qu'un alias avec un espace à la fin de la string traite donc le mot suivant comme un alias. Il faut que le mot suivant, s'il est un alias et a un espace à la fin de sa propre string, applique au mot suivant etc. eg "sudo sudo ll"

- **Terminal hand-off in a capture of stderr** (bug, found 2026-11-25): xonsh gives the terminal to a child with `tcsetpgrp(FD_STDERR, …)` (`xonsh.procs.jobs.give_terminal_to`); in `$(… |-e)` or `![… |-e]` fd 2 is the capture's file (`runtime.streams.destination`), the call fails with ENOTTY, which xonsh ignores, and the child is not in the foreground: `$(bash -ic 'echo hi' |-e)` ends with status 148 (bash stops itself), as does a `source-bash` function or `;` alias in such a capture (decision 145); bash runs `$(bash -ic … 2>&1)` fine. A fix gives the terminal through a descriptor that stays on the tty (the terminal fd saved before the swap, or `/dev/tty`).

- **A destination in a pipelined function alias** (bug, found in the T29 review, 2026-11-29): in xonsh's `ProcProxyThread` (a function alias in a pipeline, decision 137) a swap of descriptors (`runtime.streams.destination`) races with the pipeline. With `def _g(args): $ { echo seen; } > /dev/null; print("kept")` as alias `g`, `$(g | tr a-z A-Z)` in a loop gives `'SEEN\nKEPT'` (the redirection ignored) and now and then `''` with the text on the terminal. `$[…]` (decision 163) is caught the same way: in a pipeline its output is captured. A fix: the alias's thread gets its own destination (no process-wide swap), or a pipelined alias that swaps is an error.

-  Si dans le terminal, au prompt, je maintiens Entrée appuyée, je vais avoir de nombreuses lignes qui apparaissent rapidement et certaines contiennent le prompt Starship et d'autres sont vides.  J'imagine que c'est parce que la génération du prompt par Starship n'est pas terminée au moment où le \n suivant est traité.  Je me demande s'il y aurait un truc qui permettrait d'éviter cet effet et d'avoir le prompt sur toutes les lignes. Par exemple, en répétant le dernier prompt obtenu, si la génération Starship prend plus de temps que le temps entre deux \n.  À faire seulement si c'est à peu près propre ou si c'est une bidouille mais bien délimitée. Je ne veux pas que pour faire beau on casse une logique du shell interactif qui soit plus importante que cet aspect esthétique un peu gadget.

- ajoute le renommage au LSP


