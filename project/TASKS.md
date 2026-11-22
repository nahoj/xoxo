# xoxo build plan

The history of done tasks and milestone reviews is in git. Lessons learned are in `project/skills/`.

Reference: `ARCHITECTURE.md` (cited as "A§n"). Language: `SPEC.md` (cited as "S§n").

## State

- Waiting on the PO, so not taken: decisions 85, 67 and `uv run python tools/gen_docs.py --pending`.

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
- **Tests first-class.** Table-driven, one row per behaviour (A§15). No test may touch the user's xonsh or xoxo configuration: the autouse session fixture `isolated_home` sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a test starts, and a session check fails the run if the real home's xoxo directories changed.


## Milestones

| | Milestone | Goal | Exit criteria |
|---|---|---|---|
| M18 | atuin through xonsh's events | atuin's own `atuin init xonsh` runs in xoxo; no atuin code in xoxo | T18.1 done; the suite, `-m perf` and 3.13 pass |

## Open, waiting on a PO decision

## M18

- [x] T18.0a M17 review fixes: an environment read from another thread uses xonsh's copy when it has one
- [x] T18.0b M17 review fixes: the modifyOtherKeys rows run a command and use a real pipe
- [ ] T18.1 The REPL fires xonsh's command and ptk events; atuin's own script replaces `shell.atuin`

### T18.0a M17 review fixes: an environment read from another thread uses xonsh's copy when it has one

- **Concern**: since T17.0f, `XonshBackend.env_str` and `env_strings` in any thread but the main one detype the whole environment on every call, without xonsh's cached copy. The review measured, with the 133 variables of its environment: `env_str("PWD")` from a thread 14.3 ms per call, from the main thread 1.1 µs (the cache), an uncached `detype()` 14.3 ms (`Env._find_var_pattern` for each variable). The REPL completes in a thread (`complete_in_thread=True`, `shell/repl.py`), so `ls ~/⇥` and `cd $HOME/⇥` (`completion/providers/paths.py`: `_home`, `_variable`) pay it on every Tab, against F2's 30 ms (A§13.8); so does carapace's `child_env`, and a `$X` read by xoxo code that runs in a thread (a function in a pipeline). `-m perf` cannot see it: its rows run in the main thread.
- **Files**: `src/xoxo/runtime/xonsh_backend.py` (`_detyped`), `tests/backend/test_xonsh_backend.py`, `project/ARCHITECTURE.md` §20 (the T17.0f bullet of "From the M16 review": one sentence on the cache).
- **Start**: M17 review; independent.
- **Done**:
  1. In a thread that is not the main one, `_detyped()` returns xonsh's cached copy when there is one and the thread has no overlay of its own (`env._detyped is not None and not env._overlay_stack`: the test `Env.detype` itself makes, xonsh 0.25 `environ.py`); else it detypes under the empty overlay, as today. Since T17.0f only the main thread stores that copy, and every write drops it, so a copy that is there is not the stale one of T17.0f. A comment names the two xonsh attributes.
  2. Rows in `test_xonsh_backend.py`: with the copy built (`env_strings()` in the main thread), `env_str("PATH")` from a thread calls `get_detyper` zero times (count the calls of the thread, `monkeypatch` of `type(env).get_detyper` as the T17.0f row does) and gives the main thread's value; after `env["XOXO_T18"] = "x"` in the main thread, the thread's next `env_str("XOXO_T18")` is `"x"`. The T17.0f row (`test_a_variable_set_while_another_thread_reads_the_environment_is_seen`) passes unchanged, and still fails with `_detyped` reduced to `return XSH.env.detype()` (check once, do not commit that).
  3. The commit message gives `env_str` from a thread before and after (the review's way: `timeit` of 200 calls in a `threading.Thread`, run as `uv run env HOME=… XDG_…=… python t.py`, never `env HOME=… uv run`: uv then rewrites `uv.lock`). The review's sketch of the fix gave 0.5 µs per call from a thread.
  4. Ruff, mypy, the suite, `-m perf`.
- **Refs**: A§20 (T17.0f's cause), A§13.8 (F2), A§10.5.
- **Pitfalls**: xonsh itself may call `detype()` from a thread (a process started in a callable alias's thread) and store the copy there: that race is xonsh's and reaches the main thread too; do not try to close it here. Do not cache a copy in xoxo: a write through `XSH.env` would not drop it.

### T18.0b M17 review fixes: the modifyOtherKeys rows run a command and use a real pipe

- **Concern**: T17.2's Done 3 says the REPL writes `\x1b[>4;1m` before each prompt and `\x1b[>4;0m` after it, "never while a command runs", and nothing when the output is not a terminal. `tests/e2e/test_repl.py::test_modify_other_keys_is_on_only_while_the_prompt_reads` runs no command (its inputs are ^D and ^C ^D), so it only checks that the writes pair up; `test_modify_other_keys_is_not_asked_when_output_is_not_a_terminal` makes `fileno` raise, which is not the case of `xoxo | cat` (a pipe, where `os.isatty` is False).
- **Files**: `tests/e2e/test_repl.py` only.
- **Start**: M17 review; independent.
- **Done**:
  1. A row that sends `echo a{ENTER}{CTRL_D}` to a `Repl` over `TerminalOutput` on a pty, and records `log[-1]` from a wrapper of `repl_module.run_source` (as the `ran` fixture does) at the moment the input runs: it is `\x1b[>4;0m`; the whole log is `[ON, OFF, ON, OFF]` (filter the log to these two strings first if the output writes others).
  2. The not-a-terminal row gives `TerminalOutput` the write end of an `os.pipe()` (closed after) instead of a `fileno` that raises; `\x1b[>4;1m` is not in the log.
  3. Ruff, mypy, `tools/test.py -n auto tests/e2e/test_repl.py` three times.
- **Refs**: T17.2; A§12 "Continuation".

### T18.1 The REPL fires xonsh's command and ptk events; atuin's own script replaces `shell.atuin`

- **Concern**: the PO's decision of 2026-11-22 (it replaces decision 106). No shell other than xoxo has atuin built in: `atuin init <shell>` prints a script that uses the shell's ordinary hooks. atuin's xonsh script (atuin 18.24.8: `atuin init xonsh --disable-up-arrow`) needs three xonsh events, `on_precommand`, `on_postcommand` and `on_ptk_create`, and runs on xonsh's runtime, which xoxo already has (`${...}` is the session's environment). Once xoxo's REPL fires those events, the rc file loads atuin as xonsh users do, and `shell.atuin`, `config.atuin` and `shopt`'s start-only rule go away. The rc lines:
  ```python
  import shutil
  from xonsh.built_ins import XSH
  if shutil.which("atuin"):
      XSH.builtins.execx($(atuin init xonsh --disable-up-arrow))
  ```
  `execx` is not in `builtins` in xoxo (`xonsh_backend.py`, PROBATIONAL) but is still on `XSH.builtins`; leave that as is. With no `glbs`, `execx` runs the script in a fresh dict: its handlers stay registered on `events`, and `events`, `aliases`, `__xonsh__` resolve through `builtins`.
- **Files**: `src/xoxo/shell/repl.py`, `src/xoxo/shell/hooks.py`, `src/xoxo/shell/atuin.py` (deleted), `src/xoxo/config.py`, `src/xoxo/shell/shopt.py`, `src/xoxo/shell/startup.py`; `tests/shell/test_atuin.py` (rewritten), `tests/shell/test_hooks.py` (the events rows), `tests/shell/test_shopt.py`, `tests/e2e/test_scripts.py` (`test_shopt_refuses_atuin_after_startup`), `tests/e2e/test_pty.py` (`test_atuin_records_each_input_with_its_status`), a new `tests/data/atuin_init_xonsh.xsh`; `project/ARCHITECTURE.md` (§12.2 rewritten, the module tree and table rows of `shell.hooks` and `shell.atuin`, §13 "History"'s atuin sentence), `project/architecture/decisions.md` (106, 117, a new 120), `docs/interactive.md`, `docs/keys.md`, `docs/config.md`, `docs/differences_from_xonsh.toml` (the history and `shopt` rows, plus a row for the events) then `uv run python tools/gen_docs.py`, `examples/rc.xo`.
- **Start**: independent of T18.0a–b.
- **Done**:
  1. `CommandHooks.before(text)` runs `config.before_command`, then `events.on_precommand.fire(cmd=text + "\n")` (xonsh passes the source with its newline; atuin strips it). `CommandHooks.after(...)` runs `events.on_postcommand.fire(cmd=text + "\n", rtn=status, out=None, ts=[t0, t1])`, then `config.after_command`. `t0`, `t1` are `time.time()` values, as in xonsh (`base_shell.py`); `seconds` for `after_command` stays monotonic. Both fire under the guard that `config.*_command` use today: `$?` kept, ^C stops the rest of that call. xonsh's `Event.fire` turns a handler's exception into a warning: check what the user sees and say it in §12.2. Do not add a second report.
  2. The text is the input as typed, its margin included. An input that starts with a blank is fired like any other, as xonsh does (`BaseShell.default` fires `on_precommand` before history, and only its history backends apply `$HISTCONTROL`'s `ignorespace`). atuin skips it itself: checked by the PO's session on atuin 18.24.8, `history start -- ' ls'` prints nothing, status 0. Its `history end` with the empty id then fails (`invalid value '' for '<ID>'`, status 2), but the script runs it as a `Popen` with stderr to devnull, so it says nothing. No workaround in xoxo.
  3. `on_ptk_create`: the REPL makes an empty `KeyBindings`, merges it after xoxo's own bindings and before `config.prompt_toolkit["key_bindings"]` (the user's still win), builds the `PromptSession`, then fires `events.on_ptk_create.fire(prompter=…, history=…, completer=…, bindings=…)` once (xonsh's names, `ptk_shell/__init__.py`). Bindings that handlers add to the object after the merge take effect: `merge_key_bindings` follows its parts' versions. A row checks a binding added in the handler.
  4. Only the interactive REPL fires these events: not the rc file, scripts, `xoxo -c` or `source` (the rule `before_command` already has, §12.2).
  5. Removed: `shell/atuin.py`, `Config.atuin`, the REPL's branch for it, `shopt.READ_AT_START`, `Shopt.started` and the refusal (nothing else uses them; check), the line in `startup.py`. `shopt` lists one name fewer.
  6. `tests/data/atuin_init_xonsh.xsh`: the output of `atuin init xonsh --disable-up-arrow` (18.24.8, with the version in a comment at the top), committed so that the suite does not need atuin. `test_atuin.py` runs it with `XSH.builtins.execx` in a REPL over a pipe input, with the fake `atuin` on `$PATH` (taught `uuid` and `__internal prepare-search-index`), and keeps the current rows' behaviour: `history start` before and `history end --exit S --duration N -- ID` after each input; `ATUIN_SESSION` kept or set by the `ATUIN_SHLVL` rule; ^R runs `search --interactive` with `ATUIN_QUERY`, and its choice replaces the line; `__atuin_accept__:` runs it; Up is not bound. One new row: an accepted choice that is incomplete (`if x:`) is run, and its compile error shows (it goes through `validate_and_handle`, not `handle_enter`, which is fine: the PO, 2026-11-22). Rows that tested `shell.atuin`'s own code (`uuid7_hex`, the "not found on $PATH" line, its marked hooks) go.
  7. The e2e row of `test_pty.py` (real atuin, temp home, skipped without atuin) uses the rc lines above instead of `config.atuin = True`. `test_shopt_refuses_atuin_after_startup` goes.
  8. Docs, tagged `[PO-via-agent]`: `docs/interactive.md`'s atuin section gives the rc lines with `--disable-up-arrow` and says that without it atuin takes Up (decision 98's Up stays xoxo's only then). The "nor sent to atuin" of the ignorespace paragraph becomes "atuin itself skips it". `docs/keys.md`'s ^R row, `docs/config.md`'s `atuin` row (removed), `examples/rc.xo` (the rc lines, commented out). `differences_from_xonsh.toml`: the REPL fires `on_precommand`, `on_postcommand` and `on_ptk_create` as xonsh does, and no other xonsh event, so a xonsh rc snippet using another event registers and never runs. Regenerate.
  9. Decisions: 120 (PO, 2026-11-22): the REPL fires xonsh's three events and atuin is loaded by its own `atuin init xonsh` from the rc file; options were (a) a `xoxo.contrib.atuin` module enabled from rc, (b) a snippet in `examples/rc.xo`; why: atuin ships every shell's integration, the hooks are the same as xonsh's, and other tools' xonsh scripts may work too. Mark 106 as replaced by 120, and change 117 (no start-only field left). `config.before_command` and `config.after_command` stay as the plain Python way.
  10. The commit message gives the startup cost of the rc lines (median of 10 `xoxo -c true` with an rc file that has them, against without, temp HOME and XDG as in A§12.2's T13.2 measurement): the script runs `atuin uuid` and a background `prepare-search-index`.
  11. Ruff, mypy, the suite, `-m perf` (the REPL's build is not a budgeted path, but the key bindings are).
- **Refs**: A§12.2, decisions 5, 98, 106, 117; atuin's script: `atuin init xonsh`; xonsh: `xonsh/shells/base_shell.py` (`default`), `xonsh/shells/ptk_shell/__init__.py` (`on_ptk_create`), `xonsh/events.py`.
- **Pitfalls**: the script reads `${...}` and `aliases` at call time, so they must be xonsh's live objects in the REPL (they are, through the backend: check with the e2e row). It calls `event.cli.renderer.erase()`: `event.cli` is ptk 3's deprecated alias of `event.app`, so it works but may warn: the suite shows warnings, check the ^R row. Do not edit the committed script to make a row pass: if it fails, the REPL differs from xonsh's, and that is the bug. xonsh's `events` may already have handlers from xonsh's own load; fire with them, as xonsh does. Remove the handlers a test registers (`events.on_precommand.discard`) in its teardown, or the next tests in the worker run them.
