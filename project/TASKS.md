# xoxo build plan

The history of done tasks and milestone reviews is in git. Lessons learned are in `project/skills/`.

Reference: `ARCHITECTURE.md` (cited as "A§n"). Language: `SPEC.md` (cited as "S§n").

## State

- Waiting on the PO, so not taken: decisions 85, 67, 68 and `uv run python tools/gen_docs.py
  --pending`.

## Conventions for implementers

- **Commands** (from the repo root; `uv run tools/test.py` takes the same arguments as
  `uv run pytest` and runs it in the sandbox: prefer it, AGENTS.md):
  - `uv sync`: create or refresh `.venv`
  - `uv run pytest -n auto`: tests in parallel with `pytest-xdist` (excludes `perf`; about
    80 s instead of 137 s on 8 cores); `uv run pytest`: the same serially, for debugging
    a failure that may depend on the order or the load
  - `uv run pytest -m perf`: latency budgets, always serial (`-n` with `-m perf` is
    refused by `tests/conftest.py`: other workers' load would make the budgets noise)
  - seeds 1–6: `uv run pytest -n auto --hypothesis-seed=N tests/syntax tests/completion
    tests/compiler` (the seed reaches every worker)
  - `uv run ruff check --fix && uv run ruff format`: lint and format
  - `uv run mypy src`: type check (strict)
  - all four must pass before a commit. `-m perf` must pass before a commit that
    touches a budgeted path (scanner, completion, lexer, jedi provider) and in the last
    task of a milestone (M8 review: it is not run for every task).
- **One commit per task.** Message: `T<id>: <title>`, a blank line, optionally a short
  body, then `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`. Tick the task's
  checkbox in this file in the same commit.
- **ARCHITECTURE.md is the reference.** If a task shows that it is wrong, ambiguous or
  incomplete, stop and report (what, where, options you see). Do not improvise a design.
- **Scope.** Do only what the task says. A construct the task does not cover is a
  diagnostic "not implemented yet", never a different reading (A§1 principle 5).
- **Clean code.** One concern per module as in A§5.3; respect the import rules of A§5.2
  (`tests/test_layers.py` enforces them). When a change does not fit the current
  structure, restructure instead of piling on. Type every public function.
- **Python versions.** 3.13 and 3.14 (decision 6). `-m perf` runs on 3.14 only. The
  last task of a milestone and its review also run the suite on 3.13, in the sandbox:
  `UV_PROJECT_ENVIRONMENT=.venv-py313 uv run --python 3.13 tools/test.py -n auto`
  (a venv under `/tmp` is hidden by the sandbox; a bare `pytest` fails at teardown when
  the PO's own xoxo session writes its history meanwhile).
- **Parallel tests.** Parametrize ids must not depend on the hash seed (no `repr` of a
  set: sort it), or xdist's workers collect different tests. A test that fails only
  under `-n` is fixed; if it cannot be, pin it with `@pytest.mark.xdist_group("name")`
  and write the reason next to it (the config would need `--dist loadgroup`).
- **Tests first-class.** Table-driven, one row per behaviour (A§15). No test may touch
  the user's xonsh or xoxo configuration: the autouse session fixture `isolated_home`
  sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a
  test starts, and a session check fails the run if the real home's xoxo directories
  changed.


## Milestones

| | Milestone | Goal | Exit criteria |
|---|---|---|---|
| M18 | | | |

## Open, waiting on a PO decision

## M18

- [x] T18.0a M17 review fixes: an environment read from another thread uses xonsh's copy when it has one
- [x] T18.0b M17 review fixes: the modifyOtherKeys rows run a command and use a real pipe

### T18.0a M17 review fixes: an environment read from another thread uses xonsh's copy when it has one

- **Concern**: since T17.0f, `XonshBackend.env_str` and `env_strings` in any thread but
  the main one detype the whole environment on every call, without xonsh's cached copy.
  The review measured, with the 133 variables of its environment: `env_str("PWD")`
  from a thread 14.3 ms per call, from the main thread 1.1 µs (the cache), an uncached
  `detype()` 14.3 ms (`Env._find_var_pattern` for each variable). The REPL completes in
  a thread (`complete_in_thread=True`, `shell/repl.py`), so `ls ~/⇥` and `cd $HOME/⇥`
  (`completion/providers/paths.py`: `_home`, `_variable`) pay it on every Tab, against
  F2's 30 ms (A§13.8); so does carapace's `child_env`, and a `$X` read by xoxo code that
  runs in a thread (a function in a pipeline). `-m perf` cannot see it: its rows run in
  the main thread.
- **Files**: `src/xoxo/runtime/xonsh_backend.py` (`_detyped`),
  `tests/backend/test_xonsh_backend.py`, `project/ARCHITECTURE.md` §20 (the T17.0f
  bullet of "From the M16 review": one sentence on the cache).
- **Start**: M17 review; independent.
- **Done**:
  1. In a thread that is not the main one, `_detyped()` returns xonsh's cached copy
     when there is one and the thread has no overlay of its own (`env._detyped is not
     None and not env._overlay_stack`: the test `Env.detype` itself makes, xonsh 0.25
     `environ.py`); else it detypes under the empty overlay, as today. Since T17.0f only
     the main thread stores that copy, and every write drops it, so a copy that is there
     is not the stale one of T17.0f. A comment names the two xonsh attributes.
  2. Rows in `test_xonsh_backend.py`: with the copy built (`env_strings()` in the main
     thread), `env_str("PATH")` from a thread calls `get_detyper` zero times (count the
     calls of the thread, `monkeypatch` of `type(env).get_detyper` as the T17.0f row
     does) and gives the main thread's value; after `env["XOXO_T18"] = "x"` in the main
     thread, the thread's next `env_str("XOXO_T18")` is `"x"`. The T17.0f row
     (`test_a_variable_set_while_another_thread_reads_the_environment_is_seen`) passes
     unchanged, and still fails with `_detyped` reduced to `return XSH.env.detype()`
     (check once, do not commit that).
  3. The commit message gives `env_str` from a thread before and after (the review's
     way: `timeit` of 200 calls in a `threading.Thread`, run as `uv run env HOME=…
     XDG_…=… python t.py`, never `env HOME=… uv run`: uv then rewrites `uv.lock`). The
     review's sketch of the fix gave 0.5 µs per call from a thread.
  4. Ruff, mypy, the suite, `-m perf`.
- **Refs**: A§20 (T17.0f's cause), A§13.8 (F2), A§10.5.
- **Pitfalls**: xonsh itself may call `detype()` from a thread (a process started in a
  callable alias's thread) and store the copy there: that race is xonsh's and reaches
  the main thread too; do not try to close it here. Do not cache a copy in xoxo: a write
  through `XSH.env` would not drop it.

### T18.0b M17 review fixes: the modifyOtherKeys rows run a command and use a real pipe

- **Concern**: T17.2's Done 3 says the REPL writes `\x1b[>4;1m` before each prompt and
  `\x1b[>4;0m` after it, "never while a command runs", and nothing when the output is
  not a terminal. `tests/e2e/test_repl.py::test_modify_other_keys_is_on_only_while_the_prompt_reads`
  runs no command (its inputs are ^D and ^C ^D), so it only checks that the writes
  pair up; `test_modify_other_keys_is_not_asked_when_output_is_not_a_terminal` makes
  `fileno` raise, which is not the case of `xoxo | cat` (a pipe, where `os.isatty` is
  False).
- **Files**: `tests/e2e/test_repl.py` only.
- **Start**: M17 review; independent.
- **Done**:
  1. A row that sends `echo a{ENTER}{CTRL_D}` to a `Repl` over `TerminalOutput` on a
     pty, and records `log[-1]` from a wrapper of `repl_module.run_source` (as the `ran`
     fixture does) at the moment the input runs: it is `\x1b[>4;0m`; the whole log is
     `[ON, OFF, ON, OFF]` (filter the log to these two strings first if the output
     writes others).
  2. The not-a-terminal row gives `TerminalOutput` the write end of an `os.pipe()`
     (closed after) instead of a `fileno` that raises; `\x1b[>4;1m` is not in the log.
  3. Ruff, mypy, `tools/test.py -n auto tests/e2e/test_repl.py` three times.
- **Refs**: T17.2; A§12 "Continuation".
