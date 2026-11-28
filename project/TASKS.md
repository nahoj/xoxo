# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done: git keeps it. Wishes not yet planned: `backlog/nahoj.md` (the PO's) and `backlog/agent-proposed.md`. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: `ARCHITECTURE.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

- [x] T28.1 Capture flags at the end of the form: syntax, completion, tests (decision 158)
- [ ] T28.2 Capture flags at the end of the form: docs (decision 158)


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


## Capture flags at the end of the form

The PO's request (2026-11-28): "replace $(-eo ...) syntax with $(... |-eo), likewise for ![ etc. $(... |'-eo') means pipe to cmd '-eo'". The design is decision 158: read it first, and decision 57 for the letters and defaults, which do not change. `$[…]` stays an error. T28.1 then T28.2; T28.2 may also go first (docs only).

### T28.1 Capture flags at the end of the form: syntax, completion, tests

One long session, mostly mechanical (about 120 test rows respelled), one commit (`T28.1: Capture flags at the end of the form`).

- **Concern**: the flags are read only right after the opener (`scan_ops._capture_flags`, `pos == frame.start + 2`); probed today: `$(ls |-e)` and `$(ls | -e)` pipe to a command `-e` (127); `--dump tokens` of `x = $(-eO ls |-e)` gives `CAPTURE_FLAGS[-eO] … PIPE[|] W_TEXT[-e]`.
- **Do**:
  - Scanner (`syntax/scan_ops.py`, `_bar`, before the plain `_pipe`): `|`, optional blanks, `-` and one or more ASCII letters, then a word end (whitespace, end of text, or one of `;|&<>)]}`) is one `Tok.CAPTURE_FLAGS` token from the `|` to the last letter, `.value` the letters. It is emitted in any U list (the parser places it). When the `|` is read in a `pipeline_only` frame (after `|$ `) inside the form, pop that frame first as `_value_pipe` does, so the token lands in the form's own list (`$(@ x |$ jq . |-e)`). Not after `|&`, `||`, `|>`, `|$ `. `|-`, `|-1`, `|-e.x`, `|'-e'` stay a pipe and a command word.
  - Scanner, the old form: `_capture_flags` (right after `$(`, `![`, `!(`, a flag word then whitespace) no longer emits a token: `state.error_at` over the flag word, message ``capture flags go at the end: `$(… |-e)` `` (the form's opener and closer from `FLAG_OPENER_TEXT` and the typed letters), hint ``quote a command named `-e`: `'-e'` ``; then the word is read as a normal word. `$( -e ls)`, `$(-)`, `$(-1)` are unchanged (commands). Update the comments of `_FLAGS`, `Tok.CAPTURE_FLAGS` and `FLAG_OPENERS` in `tokens.py`.
  - Parser (`syntax/parser.py`): a list ends at `CAPTURE_FLAGS` (as at the other pipeline ends). `_delimited` reads the lists, then an optional `CAPTURE_FLAGS`, then the closer; `_streams` takes the token after the lists instead of before them (letter spans: the letters are the last `len(value)` characters of the token). The error messages of `_streams` are unchanged. A `CAPTURE_FLAGS` not followed by the closer (`$(a |-e b)`, `$(a |-e; b)`) is an error at the token: "capture flags end the form", hint ``move it before the `)`; quote a command named `-e`: `| '-e'` `` (the form's closer, the token's letters). One in any other list (`ls |-e`, `$ ls |-e`, `( ls |-e )`, `{ ls |-e }`, `${ ls |-e }`, `@ x |$ cat |-e` at statement level): "capture flags only end `$(…)`, `![…]` or `!(…)`", the same hint without the first clause. `$(|-e)` is "missing command" as `$()` (check its span stays sensible). Lowering (`compiler/lower_u.py`) is unchanged but for docstrings.
  - Highlighting (`syntax/highlight.py`, `_open_form`): the token stays class `form`; check that the `_List` state after it is right (only the closer follows).
  - Completion (`completion/analyze.py`, `_is_flag_word`, `analyze_u.py`): the `CaptureFlags` context is now (a) the word `-` and letters at the cursor that is the only word of a command after a `PIPE` whose innermost enclosing delimited frame (through `pipeline_only` frames) has an opener in `FLAG_OPENERS` (`$(ls |-`, `$(ls | -`), and (b) a `CAPTURE_FLAGS` token that ends at the cursor (`$(ls |-e`); `opener` that form's, `typed` the letters. After a complete flag word and a blank (`$(ls |-e `) the context is `Nothing` (only the closer may follow). Right after `$(-`: no flag context any more (a command name; nothing matches). `ls |-` outside a form: as today (commands). `providers/flags.py` and `quoting.py` should need no change; the docstrings of `CaptureFlags` and the provider say where the word is.
  - Runtime hints (`runtime/types.py`): ``write `![… |-o]` `` and ``write `![… |-e]` ``. Docstrings in `runtime/semantics.py`, `syntax/nodes.py`, `parser.py`, `lower_u.py`, `completion/` with the old spelling: respelled (`rg '\$\(-|!\[-|!\(-' src`).
  - Tests: respell every old-form row (`rg -l '\$\(-|!\[-|!\(-' tests`: `tests/syntax/{test_parser,test_scanner_modes,test_status,test_highlight,test_statement_start,test_scan_cache,test_rule1}.py`, `tests/compiler/test_lowering.py`, `tests/completion/{contexts,test_engine}.py`, `tests/runtime/test_ops.py`, `tests/backend/test_xonsh_backend.py`, `tests/e2e/{test_scripts,test_repl}.py`, `tests/programs.py`, `tests/cases/{capturing,aliases}.xo`, `tests/fakes.py`, a comment), keeping what each row proves; recompute error spans. `test_rule1`'s fragment `"$(-e "` becomes `" |-e"`; `test_scan_cache`'s row keeps its rescanning shape with the flags moved before its `)`. New rows:
    - scanner (`test_scanner_modes.py`): `x = $(ls |-e)` → `… SUBST_OPEN[$(] W_TEXT[ls] CAPTURE_FLAGS[|-e] CLOSE[)]`; `x = $(ls | -eO )` → `CAPTURE_FLAGS[| -eO]`; `x = ![a; b |-oe]`; `j = !(pytest |-o)`; `x = $(ls |'-e')` and `x = $(ls |-1)` → `PIPE` and a word; `x = $(ls |-e.x)` → a word; `echo "$(ls |-e)"`; `x = $(@ y |$ jq . |-e)` (the token in the `$(` list).
    - parser (`test_parser.py`): the same forms' trees (`err+out` etc. as today's rows); `$(a && b |-e)` and `![a; b |-e]` cover the whole form; errors with spans: `$(-e ls)` (the old form, its message and hint), `![-oe ls]`, `$(a |-e b)`, `$(a |-e; b)`, `ls |-e`, `( ls |-e )`, `${ ls |-e }`, `$(|-e)`, and today's flag errors respelled (`$(ls |-o)`, `$(ls |-O)`, `![ls |-x]`, …).
    - status (`test_status.py`): `x = $(make |-e` → I; `x = $(make |-e)` → C; `x = $(-e make)` → X.
    - completion (`contexts.py`, `test_engine.py`): `x = $(ls |-` → flags `$(`, ``; `x = $(ls | -` → the same; `x = $(ls |-e` → flags `$(`, `e`; `![make |-o` → flags `![`, `o`; `!(make |-` → flags `!(`; `x = $(ls |-e ` → `Nothing`; `x = $(-` → not flags; today's engine rows respelled (`x = $(ls |-` offers `e`, `O`; `![make |-oe` offers nothing).
    - highlighting: `![make |-e] |> .err` → `form[![] u.command[make] form[|-e] form[]] pipe[|>] …`.
    - a case in `tests/cases/capturing.xo`: `$(sh -c 'echo a; echo b >&2' |-e)` gives both lines; `![a; b |-o].out` holds both lists' output.
  - By hand, once (xoxo-hands-on, temp HOME, `uv run env HOME=… xoxo -c …`): `print(repr($(sh -c "echo a; echo b >&2" |-e)))` prints `'a\nb'`; `$(-e ls)` shows the error and hint with carets; `--dump tokens` of `x = $(ls | -e )` shows one `CAPTURE_FLAGS`.
- **Done**: `rg '\$\(-[A-Za-z]|!\[-[A-Za-z]|!\(-[A-Za-z]' src tests` finds only the old-form error rows; the new rows pass; ruff, mypy, the suite, `-m perf` (scanner and completion change). Decision 158: correct it where the build differs.
- **Files**: `src/xoxo/syntax/{scan_ops,tokens,parser,highlight,nodes}.py`, `src/xoxo/completion/{analyze,analyze_u,contexts}.py`, `src/xoxo/completion/providers/flags.py`, `src/xoxo/compiler/lower_u.py`, `src/xoxo/runtime/{types,semantics}.py`, the tests above.

### T28.2 Capture flags at the end of the form: docs

One short session, one commit (`T28.2: Capture flags at the end of the form, docs`).

- **Concern**: the docs, the generated differences and a backlog line spell the old form (`rg '\$\(-|!\[-|!\(-' docs project/backlog tests/e2e/README.md`).
- **Do**:
  - `docs/language_reference.md`, Capture flags (keep the heading: code cites it): the first paragraph says where the word goes (after a `|`, last in the form, blanks allowed around it; it covers every list of the form); the examples respelled (`r = ![make -j8 |-oe]`, `log = $(make -j8 |-e)`, `j = !(pytest -x |-o)`, …); replace "A command name never starts with `-`, so the flag word takes nothing that works" with: after a `|`, an unquoted `-` and letters is always the flag word, an error anywhere but last in one of the three forms; a command of that name is quoted (`$(a |'-e')`); `$(-e L)`, xoxo's former spelling, is an error with a hint. Respell the other places of the file (Calls at statement start, the `![-o make; make test]` sentence, `${ L }` "takes no capture flags", the callable alias paragraph, the value-pipe and later examples).
  - `docs/language.md`, Capturing: the flags sentence and its example (`r = ![sh -c 'echo out; echo err >&2; exit 1' |-oe]`). `docs/glossary.md`: Capture and Capture flags (a word like `|-o`, `|-eO` before the closing bracket). `docs/interactive.md`: "after a capture flag word (`$(-e `)" goes from the command-name list; the flags list item becomes "after `|-` before the closer of `$(`, `![`, `!(`"; the example `$(-⇥` becomes `$(ls |-⇥`.
  - `docs/differences_from_xonsh.toml`: respell the rows "Explicit forms", `![-o cmd].out`, "run, capture stdout and stderr into an object", "capture stdout and stderr as one text"; add 158 to their `decisions`; then `uv run python tools/gen_docs.py`.
  - `project/backlog/agent-proposed.md`, "Terminal hand-off in a capture of stderr": `$(… |-e)`, `![… |-e]`, `$(bash -ic 'echo hi' |-e)`.
  - `tests/e2e/README.md`, step 6: `x = $(ls |-` Tab offers `e` and `O` only; `![make |-oe` Tab offers nothing.
  - `examples/rc.xo` and `project/skills/`: none use the form today (check with `rg`).
- **Done**: `rg '\$\(-[A-Za-z]|!\[-[A-Za-z]|!\(-[A-Za-z]' docs project/backlog tests/e2e/README.md examples` finds only the sentence about the former spelling; `tests/test_docs.py` passes; ruff, mypy, the suite (no `-m perf`).
- **Files**: `docs/{language_reference,language,glossary,interactive}.md`, `docs/differences_from_xonsh.toml` and its generated files, `project/backlog/agent-proposed.md`, `tests/e2e/README.md`.

