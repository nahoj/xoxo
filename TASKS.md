# xoxo build plan (MVP)

Reference: `ARCHITECTURE.md` (cited as "A§n"). Language: `SPEC.md` (cited as "S§n").
Milestones M1–M11 are detailed and reviewed (M9's tasks by its design task T9.1; M10
held only the M9 review's fixes, T10.0a–c, and its review fixed its own findings; M11,
everyday use, was detailed by the direction session after M10 from the author's notes of
2026-11-18 and A§20's polish, and accepted with fixes). M12 starts with the M11 review's
fixes (T12.0a–b); its design task T12.1 (2026-11-19) detailed the rest (the author's
note 1 and their choice of 2026-11-19). M12 was accepted by its review (2026-11-19); M13 starts with
its one fix (T13.0a), then the author's priorities of 2026-11-19 (atuin, docs), planned
by the direction session after M12. M13 was accepted by its review (2026-11-19); M14
holds its two test fixes (T14.0a–b), then bash habits (planned by the direction session
after M13). M14 was accepted by its review (2026-11-19); M15 holds its fixes
(T15.0a–e), and its scope is the next direction session's.
M7 completed the MVP (A§18); M8 and M9 follow the author's post-MVP order (A§18 "After
the MVP"), with the same loop: implementer sessions, one commit per task, then a
review.


## Conventions for implementers

- **Commands** (from the repo root):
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
  last task of a milestone and its review also run the suite on 3.13:
  `UV_PROJECT_ENVIRONMENT=/tmp/xoxo-py313 uv run --python 3.13 pytest -n auto`.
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
| M1 | Walking skeleton | The whole pipeline end to end for literal commands and `\|` pipelines. | `uv run xoxo -c 'ls -la \| grep py'` prints the matching lines; the REPL runs the same line; scaffold, lint, types, layers and xonsh compat tests green. |
| M2 | Scanner, input status, completion contexts | The full mode scanner of A§7, `status()` with multiline REPL input, and table-driven `text\|cursor → context` analysis. | Scanner tables, rule-1 property and `status` tables pass; the completion context table (A§13.1, study §3.2) passes for every MVP row; REPL accepts `ls \|⏎ grep py`; analyze ≤ 1 ms p99 on 2 kB (missed: 2.7 ms; restated by decision 44, met in T4.2). |
| M3 | Unix words, redirections, stdin values | M2 review fixes and scanner restructure; every U word form and redirection of S§5 runs on xonsh, with temp-file wiring. | SPEC §14 lines that are pure U run in `xoxo -c`; expansion tables pass; `Ops.run` captures and stdin values pass with FakeBackend and real processes. |
| M4 | Completion engine | Per-keystroke analysis independent of buffer size; candidates in the REPL: commands, paths, env vars, `~user`, Python names, carapace arguments, xoxo quoting. | `xoxo --complete` works; Tab works in the REPL; scan cache, routing, ranking, quoting round-trip and properties pass; budgets F1 (decision 44), F2, F3, F5–F7 met. |
| M5 | Python side | Python statements and blocks, P regions with holes, `$ L`, `?(L)`, `$(L)`, `@(X)`, `$NAME`, `$?`, errors at xoxo positions. | Lowering golden table for these forms; tracebacks and syntax errors point at xoxo spans; Python completion on executed names. |
| M6 | Chains and semantics | Value pipes, `&&`/`\|\|`, groups, subshells, destination, captures, background, failure and display rules. | All SPEC §14 lines in the MVP run; failure-rule and display tables pass. |
| M7 | Shell complete | M6 review fixes and the author's decisions 41, 51–55, 58, 59, 61; rc file, prompt, history, Tab on an empty command name, job notices, scripts on ^C and stdin, errors at the prompt, signals, completion follow-ups, README, CI. | The decided language is implemented (no `.rc`, `?(`, "Today …" left); the manual agent-tui scenarios of `tests/e2e/README.md` pass on Python 3.12; the suite and `-m perf` pass on 3.12 and 3.14; the CI workflow's steps pass locally (no remote yet: the author pushes). Met (M7 review); the MVP is complete. |
| M8 | Highlighting and Python inference | M7 review fixes (T8.0a–d); highlighting over the shared scan (A§12.1); jedi on shadow Python for calls, subscripts, literals and value-pipe stages (A§13.9), decided by a measurement first; smart case (A§13.6). | The REPL colors by mode and token kind within F8; Tab after `f(x).`, `d["k"].`, `"a".`, `x \|> f \|> .` completes through jedi within F4, with the P2 traps green and a marker on timeout; the M7 review fixes pass their rows; the suite and `-m perf` pass on 3.12 and 3.14; seeds 1–6; the manual scenarios pass. Met (M8 review), but for two F2 rows of `-m perf` on 3.12 after jedi's warm-up; fixes in T9.0a–c. |
| M9 | One-line nested blocks | M8 review fixes (T9.0a–c); Coconut-like one-line nested blocks (`with …: for …: print(…)`, `if a: if b: x()` then `else` binding; S§2, decisions 91–96, designed in T9.1; 93 and 94 for the author, built as their interims): scanner errors, the nesting plan, the rewriting to indented Python, Python's messages at source lines, rows after header colons, the line's headers in jedi's shadow. | The T9.0 rows pass. S§2's one-line blocks run as specified: the SPEC §14 nesting lines in `xoxo -c` and at the prompt; the plan table and the collapse property pass (seeds 1–6); tracebacks and syntax errors (with Python's `line N`) point at the source; completion and highlighting rows after header colons pass; the suite, `-m perf` (F1, F4, F8 unchanged) and seeds 1–6 of the scanner properties pass on 3.12 and 3.14; the manual scenarios pass. Met (M9 review), but for `@ ` before a compound header (S§2: not a header) and a ^C before `main`'s guard; fixes in T10.0a–c. |
| M10 | M9 review fixes | T10.0a–c (`@ ` before a compound header, ^C before `main`, tidying). | The T10.0 rows pass; the suite, `-m perf` and seeds 1–6 pass on 3.12 and 3.14. Met (M10 review, which also fixed its own findings); what follows is the direction session's (M11, polish, A§20). |
| M11 | Everyday use | The author's notes 2 and 4 of 2026-11-18 (`NOTES/2026-11-18_author-notes.md`): Enter runs a whole input from anywhere on its last line, Alt+Right and Ctrl+Right take a word of the grey suggestion, Up with a prefix searches the history (decisions 97, 98); one completion candidate leaves no menu, smart case through carapace's file values (decision 86), xonsh's builtins out of `@ ⇥`; `from xoxo import CommandError, Result, Job` (decision 99); messages for a bare `$(…)` and `@if`; `source FILE` runs xoxo (decisions 56, 100); no `pty.fork` in the test process. | Enter in the middle of `echo abc` runs it; `ec` Alt+Right gives `echo `, `ec` Up the last `echo` entry; `cd my⇥⏎` runs at once; `cat readm⇥` finds `README.md` with carapace present; `try: x = $(false)` ⏎ `except CommandError:` catches after `from xoxo import CommandError`; `source f.xo` defines its names in the session and `source .venv/bin/activate` points to `source-bash`; the T11 rows pass; no DeprecationWarning from the tests' own code; the suite, `-m perf` and seeds 1–6 pass on 3.12 and 3.14; the manual scenarios pass (new: 24, 25). Met (T11.7, 2026-11-18: suite, `-m perf`, seeds 1–6 on 3.14; suite and `-m perf` on 3.12; scenarios 1–4, 7, 15, 21, 22, 24, 25 by hand with agent-tui on 3.12, carapace present). Met (M11 review), with two gaps. `cd my⇥⏎` with a directory whose name needs quoting still continues the open quote (the task's rows used a file). Under load a pipeline's last status can read 0, the flake of `test_statuses`. Fixes in T12.0a–b. |
| M12 | Clause lines in Python's columns | The M11 review's fixes (T12.0a–b), Python 3.14 only (T12.0c); then the author's note 1 and their choice of 2026-11-19, designed by T12.1 (`NOTES/2026-11-19_clause-columns-design.md`): a line of nested headers reads as each header on its own line at its column, so a clause on the next line lines up with its header (`if a: for f in fs: g(f)` ⏎ `else:` is the `if`'s, `      else:` the loop's; `@ if a: x()` ⏎ `  else:`), a clause on the same line takes the innermost header that can (`if a: if b: x() else: y()`), and a block after such a line is indented past its header's column (decisions 92, 93 answered, 95, 102–105; 103 interim). | The T12.0 rows pass; the review's stress of a 3-command pipeline gives no wrong status; `cd my⇥⏎` runs with a directory `my dir/`; the S§2 examples run in `xoxo -c` and at the prompt as their comments say; `@ if a: x()` ⏎ `else: y()` is the column error; `if a: $ make else: echo no` is decision 105's error; Enter after `with open(p) as fh: for line in fh:` indents 24 spaces; the plan table, the column-collapse property and the golden rows pass; the suite, `-m perf` and seeds 1–6 pass on 3.14; manual scenario 22 passes. Met (M12 review, 2026-11-19). The criteria's columns hold for `open(p)`; with `open("/etc/hostname")` the next line starts at column 38 (T12.5). One flaky test, not caused by M12: a jedi job outlives its test (T13.0a). |
| M13 | atuin, and docs the author can read | T13.0a (a jedi job outlives its test); then the author's priorities of 2026-11-19 in their order (`NOTES/2026-11-19_author-notes.md`): command hooks and atuin (decision 106, A§12.2); the differences from xonsh as TOML, rendered as `XONSH.md` and a sortable `docs/xonsh.html` (decision 107); a small `docs/` whose sections are tagged for the author's approval, a short README, a STATUS of ≤ 30 lines, and `tools/gen_docs.py --pending` for what waits on the author (decision 108, A§16.1). | T13.0a's rows pass; ten runs of `pytest -n auto` in a row with no failure and no warnings summary; with `config.atuin = True` (temp home), `echo one` and `false` appear in `atuin search` with statuses 0 and 1, ^R puts atuin's choice in the buffer, Up keeps xoxo's prefix walk; a hook that raises is one line and `$?` is unchanged by hooks; `tools/gen_docs.py --check` passes and `docs/xonsh.html` groups by domain and by reason; every section of `docs/*.md` carries a known tag or none, and every relative link resolves; README ≤ 100 lines, STATUS ≤ 30; the suite, `-m perf`, ruff and mypy pass; manual scenarios 1, 7, 24 and 26 pass. Met (T13.6, 2026-11-19: suite, `-m perf`, ruff, mypy; scenarios 1, 7, 24, 26 by hand with agent-tui in a temp home, the real atuin database untouched; the e2e row with the real atuin in `tests/e2e/test_pty.py`). Met (M13 review, 2026-11-19). One row failed once in T13.6's run (T14.0a); the jedi fixture skips a provider still being imported (T14.0b). |
| M14 | Bash habits get a hint | T14.0a–b (the M13 review's test fixes); then what a bash or zsh user types out of habit and xoxo rejects with Python's "invalid syntax", a misleading message or a silent wrong run: compound statements (`for …; do …; done`, `if [ … ]; then … fi`, `while`/`until`, `case … esac`, `function f`, `f() {`), `$((…))`, `${#NAME}`, backquotes, `<<EOF`, `[[`, `type NAME`, `local`/`declare`/`set`, a subscript typed alone (`d["a"]`). One message and one hint each, on error paths only (A§11 "Bash forms"). No SPEC change, no new decision. | The T14.0 rows pass; ten runs of `pytest -n auto` in a row with no failure and no warnings summary. Each row of A§11's "Bash forms" table gives its message and hint in `xoxo -c` and at the prompt (table `tests/compiler/test_bash_forms.py`; two rows through a pty); `if [ -f x ]; then echo y; fi` no longer says "Perhaps you forgot a comma?"; `echo $((1+2))` shows the hint `@(1+2)`; a valid line with the same words (`$ echo for do done`, `echo '$((1+2))'`, `for f in fs: $ echo do`) runs as before; no change to `syntax/` (scanner, parser, `status()`, highlighting: their tables unchanged); the suite, `-m perf`, ruff and mypy pass; manual scenario 27 passes. Met (T14.3, 2026-11-19: suite and `-m perf` pass; ten runs of `pytest -n auto` with no failure and no warnings summary; every row of the table by hand in `xoxo -c`; scenarios 1, 7 and 27 with agent-tui in a temp home). Met (M14 review, 2026-11-19). Bash's other layout (`do`/`then` on the next line, a multi-line `case`) and `$(( 1 + 2 ))` with blanks keep the old reports; `for ((…))` and `select` have no row (T15.0a–c). |
| M15 | Next: the direction session's | T15.0a–e (the M14 review's fixes: three for the hints, two for the tests); the rest planned by the direction session. | The T15.0 rows pass; `for f in *` ⏎ `do` ⏎ `echo $f` ⏎ `done` and `if [ -f x ]` ⏎ `then` … in `xoxo -c` get the bash-form message and hint; `echo $(( 1 + 2 ))` gets `@(1 + 2)`; a ResourceWarning shows in the warnings summary (pyproject) and none is left; ten runs of `pytest -n auto` in a row with no failure and no warnings summary; the rest set by the direction session. |


## M1 — Walking skeleton

- [x] T1.1 Project scaffold and tooling
- [x] T1.2 Source positions and diagnostics
- [x] T1.3 Token types and a minimal scanner
- [x] T1.4 xoxo AST nodes and a minimal parser
- [x] T1.5 Runtime value types and the Backend protocol
- [x] T1.6 Session, Ops.run and FakeBackend
- [x] T1.7 Minimal lowering and `compile_xoxo`
- [x] T1.8 XonshBackend
- [x] T1.9 Execution path and `xoxo -c` / `xoxo FILE`
- [x] T1.10 Bare REPL

### T1.1 Project scaffold and tooling

- **Concern**: the empty package and every tool of A§16.
- **Files**: `pyproject.toml`, `uv.lock`, `.python-version` (3.14), `.gitignore`
  (add `.venv/`, `__pycache__/`, `.mypy_cache/`, `.pytest_cache/`, `.ruff_cache/`),
  `.pre-commit-config.yaml`, `.github/workflows/test.yml`, `README.md` (5–10 lines: what
  xoxo is, `uv sync`, `uv run xoxo`), `src/xoxo/__init__.py` (`__version__`),
  `src/xoxo/__main__.py`, `src/xoxo/cli.py` (`main()` with `--version` only),
  `src/xoxo/config.py` (A§5.3), empty subpackages `syntax`, `compiler`, `runtime`,
  `completion`, `completion/providers`, `shell` with `__init__.py`,
  `tests/conftest.py` (markers `e2e`, `perf`), `tests/test_layers.py`.
- **Start**: repo with `SPEC.md`, `ARCHITECTURE.md`, `NOTES/`.
- **Done**: `uv sync` works; `uv run xoxo --version` prints the version; `uv run pytest`,
  `ruff check`, `ruff format --check`, `mypy src` pass. `test_layers.py` parses every
  module under `src/xoxo` with `ast` and checks the rules of A§5.2 (including: only
  `runtime/xonsh_backend.py` imports `xonsh`; only `shell` and `completion/ptk.py` import
  `prompt_toolkit`); it has a self-test with a fake bad module.
- **Refs**: A§5.1, A§5.2, A§16; template `../xontrib-template` (uv/hatchling variant).
- **Pitfalls**: `src/` layout (hatchling finds it); pin `xonsh==0.25.*`; mypy override
  for `xonsh.*` (`ignore_missing_imports`, `follow_imports = "skip"`); pytest default
  `addopts = "-m 'not perf'"`.

### T1.2 Source positions and diagnostics

- **Concern**: offsets, lines, columns (including UTF-8 byte columns) and error rendering.
- **Files**: `src/xoxo/syntax/source.py`, `src/xoxo/syntax/diagnostics.py`,
  `tests/syntax/test_source.py`, `tests/syntax/test_diagnostics.py`.
- **Start**: T1.1.
- **Done**: `SourceFile.line_col`, `.offset`, `.utf8_col`, `.line_text` and `Span`
  tested on ASCII, multibyte (`é`, emoji), CRLF-free multi-line text and empty input.
  `XoxoSyntaxError.render()` produces the format of A§11 (file, line, source line,
  carets under the span, `xoxo: message`, `hint: …`), tested by a table including a span
  on a multibyte line and a span crossing a line end (carets to end of line).
- **Refs**: A§5.3 (`syntax.source`, `syntax.diagnostics`), A§11.
- **Pitfalls**: Python AST columns are UTF-8 byte offsets (E5); caret columns are
  character columns.

### T1.3 Token types and a minimal scanner

- **Concern**: the token/frame vocabulary and a scanner for literal commands only.
- **Files**: `src/xoxo/syntax/tokens.py` (all of A§6.1), `src/xoxo/syntax/keywords.py`
  (lists of A§7.3–7.4), `src/xoxo/syntax/scanner.py`, `tests/syntax/test_scanner.py`.
- **Start**: T1.2.
- **Done**: `scan(src, default=Mode.U, stop=None) -> ScanResult` handles: statement
  starts at line start and after `;` (emits `STMT_U`), bare words (`W_TEXT` with
  `space_before`), `|`, `;`, `NEWLINE`, `#` comments at word start, blank lines. Any other
  character that starts something A§7 defines (quotes, `$`, `@`, `(`, `&`, `<`, `>`,
  `\`, …) yields an `ERROR` token with the diagnostic "not implemented yet" and scanning
  continues. Never raises. `stop=n` returns the open frame stack at `n`. Test table rows
  `(text, [(token text, kind, mode)])`, plus a row per "not implemented yet" character.
- **Refs**: A§6.1, A§7.1, A§7.2 (only the `U_LIST` statement frame for now), A§7.5.
- **Pitfalls**: the token vocabulary is defined in full now so later tasks only add
  scanning code; keep one function per frame kind (A§7.1).

### T1.4 xoxo AST nodes and a minimal parser

- **Concern**: AST data types and parsing of literal pipelines into a `Module`.
- **Files**: `src/xoxo/syntax/nodes.py` (all of A§6.2), `src/xoxo/syntax/parser.py`,
  `src/xoxo/syntax/__init__.py` (re-exports), `tests/syntax/test_parser.py`
  (with a compact s-expression printer for nodes in the test module or `tests/sexpr.py`).
- **Start**: T1.3.
- **Done**: `parse(src)` builds `Module(body=PRegion(kind="module"))` whose pieces are
  whitespace/newline text and `Hole(UList)` per U statement; a `UList` has one operand, a
  `PRegion(kind="expr")` holding one `Hole(UPipeline)`; pipelines of `UCommand`s with
  `Word(Lit(..., quoted=False))` parts. The first `ERROR` token, and any token kind the
  parser does not handle yet, raises `XoxoSyntaxError` ("not implemented yet" for the
  latter). Tests: `ls -la`, `ls -la | grep py`, `a; b`, two lines, comments, an error row.
- **Refs**: A§6.2, A§8.

### T1.5 Runtime value types and the Backend protocol

- **Concern**: the values that cross the seam and reach users.
- **Files**: `src/xoxo/runtime/types.py`, `src/xoxo/runtime/backend.py`,
  `tests/runtime/test_types.py`.
- **Start**: T1.1.
- **Done**: `Command`, `Redirect`, `Result`, `Job` (class with `wait`/`done`, used from
  M6), `CommandError`, `ExpansionError`, `RedirectError` as in A§6.4; `Backend` and `Proc`
  protocols exactly as A§10.5. Tests: `Result` truth, `inverted()`, `repr` (`<rc=0>`,
  `<rc=1 err='…'>` truncated), `Result == 0` and `Result == "x"` raise `TypeError`,
  `Result == Result` by value, hashable; `CommandError` message format.
- **Refs**: A§6.4, A§10.5, S§6.1, S§9.3.

### T1.6 Session, Ops.run and FakeBackend

- **Concern**: the ABI object of generated code, minimal: `cmd` and `run` without
  streams.
- **Files**: `src/xoxo/runtime/session.py`, `src/xoxo/runtime/ops.py`,
  `src/xoxo/runtime/streams.py` (only `flush_std` now), `src/xoxo/runtime/__init__.py`,
  `tests/fakes.py` (`FakeBackend`: records the `Command` lists it starts, returns scripted
  statuses), `tests/runtime/test_ops.py`.
- **Start**: T1.5.
- **Done**: `Ops.cmd(argv)` with constant strings → `Command`; `Ops.run(cmds, joins)`
  flushes `sys.stdout`/`sys.stderr`, starts through the backend, waits, builds `Result`
  (`rc` = last status, `rcs`, `cmd` display string), sets `Session.last_result`;
  `Ops.last()`. Parameters `capture`, `stdin`, `bang` and `Ops` methods of A§10.1 not yet
  needed raise `NotImplementedError` with the milestone that adds them. Tests over
  FakeBackend: recorded commands, statuses, `$?` update.
- **Refs**: A§10.1, A§10.4.
- **Pitfalls**: flush `sys.stdout` and `sys.stderr` before every pipeline start, or Python
  output and child output interleave wrongly (E4).

### T1.7 Minimal lowering and `compile_xoxo`

- **Concern**: xoxo AST → Python AST → code object, for literal pipelines.
- **Files**: `src/xoxo/compiler/abi.py`, `src/xoxo/compiler/lower.py`,
  `src/xoxo/compiler/__init__.py`, `tests/compiler/test_lowering.py`,
  `tests/compiler/test_abi.py`.
- **Start**: T1.4, T1.6.
- **Done**: `compile_xoxo(src, interactive=True)` returns a code object; each U statement
  becomes an expression statement `__xoxo__.run([__xoxo__.cmd([...]), ...],
  joins=(...))` with node locations from the source spans; the source is registered in
  `linecache` (A§9.1). Golden test table `source → ast.unparse(lowered)` (seed rows: A§9.6
  first example, `a; b`, two lines). `test_abi.py`: every name in `compiler/abi.py` exists
  on `runtime.ops.Ops` (the test may import both; the compiler may not import runtime).
  An exec test runs compiled code against `Ops` over FakeBackend.
- **Refs**: A§9.1, A§9.4, A§10.1.
- **Pitfalls**: `linecache` entry with `mtime=None`; `ast.fix_missing_locations`; until M6
  no `check()` wrapping (all statements lowered as interactive top level).

### T1.8 XonshBackend

- **Concern**: the only xonsh adapter, minimal: start pipelines and report statuses.
- **Files**: `src/xoxo/runtime/xonsh_backend.py`, `tests/conftest.py` (session-scoped
  `xonsh_session` fixture), `tests/backend/test_xonsh_backend.py`,
  `tests/backend/test_xonsh_compat.py`.
- **Start**: T1.5.
- **Done**: `XonshBackend(namespace)` loads `XSH` as A§10.6 (own `Execer` instance kept as
  `XSH.execer`, env pins); `start(commands, background=False)` builds `cmds` with `"|"`
  joins and `envs`, calls `run_subproc(cmds, captured="hiddenobject", envs=...)`;
  `XonshProc.wait()` normalizes statuses (proc `None` → 127, `-n` → `128+n`); `env`,
  `env_str`, `take_exit`, `command_names`, `dirstack`, `chdir` as A§10.6
  (`setup_interactive` too, exercised in T1.10). Tests with real processes: statuses of
  `sh -c 'exit 3'`, `pipestatus` of a 3-command pipeline, a `">"` argument stays an
  argument, per-command env, command not found → 127, `sh -c 'kill -TERM $$'` → 143,
  `exit 3` alias → `take_exit() == 3`. Compat test: xonsh version range, `run_subproc`
  signature, `CommandPipeline.end/proc/pipestatus/returncode`, `XSH.exit`, `DIRSTACK`,
  `_setup_controlling_terminal`, `ignore_sigtstp`, `commands_cache.all_commands`, and
  "uncaptured last command of a `hiddenobject` pipeline writes to fd 1" (child output to a
  `dup2`-swapped fd 1).
- **Refs**: A§4 (E1, E7, E8), A§10.5, A§10.6.
- **Pitfalls**: only `captured="hiddenobject"`; set `XONSH_SUBPROC_CMD_RAISE_ERROR=False`
  and `XONSH_CAPTURE_ALWAYS=False`; `XSH.load` once per process (session fixture);
  `exit` raises `SystemExit` inside `run_subproc` (catch it in `start`, report through
  `take_exit`); xonsh prints its own "command not found" message.

### T1.9 Execution path and `xoxo -c` / `xoxo FILE`

- **Concern**: build a session, compile, execute, report errors, CLI entry points.
- **Files**: `src/xoxo/shell/startup.py`, `src/xoxo/shell/execute.py`,
  `src/xoxo/shell/errors.py` (minimal: syntax errors via `render()`, other exceptions as
  a traceback with frames inside `xoxo/` removed), `src/xoxo/cli.py` (`-c`, `FILE
  [ARGS…]`, `--no-rc` accepted, `--dump {tokens,ast,python}`),
  `tests/e2e/test_scripts.py`, `tests/test_cli.py`.
- **Start**: T1.7, T1.8.
- **Done**: `xoxo -c 'echo hi | tr a-z A-Z'` prints `HI`; the exit status of `xoxo -c`
  and `xoxo FILE` is the `rc` of `$?` after the last statement (1 on a syntax error, with
  the rendered error on stderr); `sys.argv` is `[FILE, ARGS…]`; `--dump tokens|ast|python`
  prints the scan, the s-expression and `ast.unparse` of the lowered module.
  e2e tests run `python -m xoxo` in a subprocess with a temp `HOME`.
- **Refs**: A§5.3 (`cli`, `shell.*`), A§11, A§12 (startup), decision 37.

### T1.10 Bare REPL

- **Concern**: a single-line prompt loop that runs inputs.
- **Files**: `src/xoxo/shell/repl.py`, `src/xoxo/shell/prompt.py` (`config.prompt`,
  default `"$ "`), `src/xoxo/cli.py` (no args → REPL), `tests/e2e/test_repl.py`.
- **Start**: T1.9.
- **Done**: `uv run xoxo` shows a prompt; Enter runs the line (compiled as `<xoxo-N>`);
  ^C at the prompt clears the line; ^C during a command interrupts it and the loop
  continues (`$?` = 130); ^D on an empty line exits; `exit` exits with its status.
  `setup_interactive()` is called. Test with `create_pipe_input` + `DummyOutput`: two
  inputs run in order, output checked through a `dup2`-captured fd 1. Manual check
  (agent-tui): `ls -la | grep py` works; `sleep 5` + ^C returns to the prompt.
- **Refs**: A§12, A§4 (E6, E8).
- **Pitfalls**: call `xonsh.main._setup_controlling_terminal()`, `ignore_sigtstp()` and
  set `$XONSH_INTERACTIVE` (via `backend.setup_interactive`) before the first command, or
  full-screen programs and ^Z misbehave; do not use ptk's `patch_stdout`.


## M2 — Scanner, input status, completion contexts

- [x] T2.1 Python string lexer (`pylex`)
- [x] T2.2 Frame stack and P text
- [x] T2.3 Statement-start classification
- [x] T2.4 U word parts
- [x] T2.5 U operators, redirections and captures
- [x] T2.6 Mode switches between U and P
- [x] T2.7 Rule-1 property and scanner benchmark
- [x] T2.8 `status()`
- [x] T2.9 Multiline REPL input
- [x] T2.10 Completion contexts for U positions
- [x] T2.11 Completion contexts for P positions and the full table

The parser of M1 keeps rejecting every new token kind as "not implemented yet" (except
continuation tokens, which it skips); M3 and M5 teach it the new forms. `W_TEXT` is the
one kind it already accepts and lowers as a constant: once T2.4 lets glob characters
(`*`, `?`, `[`) and a leading `~` into `W_TEXT`, the parser must reject such unquoted
words ("globs: not implemented yet", "tilde expansion: not implemented yet") until M3
expands them, or `ls *.py` would silently pass a literal `*.py` (A§1 principle 5).

### T2.1 Python string lexer (`pylex`)

- **Concern**: lex any Python string literal starting at an offset.
- **Files**: `src/xoxo/syntax/pylex.py`, `tests/syntax/test_pylex.py`.
- **Start**: T1.3.
- **Done**: `scan_py_string(text, pos) -> StringScan` (end offset or "unclosed", prefix
  flags, and for f/t-strings the spans of replacement fields, nested per PEP 701,
  including format specs and `!r`). Table rows: all prefixes (`r b u f t rb br fr rf tr
  rt`, any case), single/triple quotes, escaped quotes, raw strings ending in `\`,
  `f"{x["k"]}"`, `f"{f'{y}'}"`, `f"{x:{w}}"`, `f"{{literal}}"`, unclosed at end of text.
  Cross-check: for each complete row, `ast.parse` of the literal succeeds and its
  `end_col_offset` agrees.
- **Refs**: A§5.3 (`syntax.pylex`), A§7.4, decision 6.

### T2.2 Frame stack and P text

- **Concern**: the scanner's frame machinery, and P regions as opaque Python with brackets
  and strings.
- **Files**: `src/xoxo/syntax/scanner.py`, `tests/syntax/test_scanner.py`.
- **Start**: T2.1.
- **Done**: the `Frame` stack of A§6.1/A§7.2 drives scanning, with the root `MODULE`
  frame always at the bottom (it holds `stmt_default`, so the scanner keeps no default
  of its own; `stop=n` between statements returns `[MODULE]`: update T1.3's stop rows);
  ERROR tokens take the mode of the text they are in; `P_REGION`, `P_BRACKET`,
  `P_STR`, `P_FFIELD` frames work; P text yields `PY`, `PY_STR`, `PY_OPEN`/`PY_CLOSE`,
  `NEWLINE` (only at bracket depth 0), `CONT` (backslash-newline, newlines inside
  brackets), `SEMI`, `COMMENT`, `INDENT`; `HEADER_COLON` per A§7.4 (first `:` at depth 0
  after a header keyword, not a lambda's, not `:=`); `stmt_default` per A§7.2 (indented
  line or after a header colon → P). For this task, a statement is P when `default=Mode.P`
  or it is indented or after a header colon (classification proper is T2.3). Mismatched
  closers are `ERROR`. Table rows for each.
- **Refs**: A§6.1, A§7.1, A§7.2, A§7.4.

### T2.3 Statement-start classification

- **Concern**: decide U or P at every statement start.
- **Files**: `src/xoxo/syntax/scanner.py`, `tests/syntax/test_statement_start.py`.
- **Start**: T2.2.
- **Done**: rules 1–6 of A§7.3 in order, with `STMT_U`/`STMT_P`, `OPEN_U`, `OPEN_P`,
  `DECORATOR_AT`, `FILE_DEFAULT_P` tokens. Table rows: `$ type ls`, `@ x = 1`, `@deco`,
  `@@` first line (P default for the file) and elsewhere (ERROR), `x = 5`, `x += 1`,
  `$EDITOR = "vim"`, `d["a b"] = 1`, `x =5` (U), `x=5` alone (ERROR at parse, see T2.5),
  `a, b = 1, 2` / `d[a + b] = 1` / `x: int = 1` at top level (ERROR, hint `@ `), `import
  json`, `if x:`, `else:`, `try:`, `import-im6 -x`, `in.telnetd`, `as -o x.o x.s` (U),
  `type ls`, `match x:` (P), statement after `;` and after a header colon.
- **Refs**: A§7.3, decisions 15, 16, 20; review P1, P2.
- **Pitfalls**: OPEN-1 is the one look-ahead: lex the first word with U word rules
  (quotes respected), then look for a standalone assignment operator followed by
  whitespace.

### T2.4 U word parts

- **Concern**: everything inside a U word.
- **Files**: `src/xoxo/syntax/scanner.py`, `tests/syntax/test_scanner_words.py`.
- **Start**: T2.2.
- **Done**: escapes (decision 14 / review G6: `\` escapes only U-special characters,
  else kept); `'…'`, `'''…'''` (`W_SQ`, `W_TSQ`, `U_SQ` frame when unclosed); `"…"`,
  `"""…"""` (`U_DQ` frame, `DQ_*` tokens, inner `$NAME`, `${NAME}`, `$?`, escapes `\\ \"
  \$ \@`, lone `$` literal); `VAR`, `VAR_BRACED`, `VAR_DEFAULT` (literal default without
  whitespace or `}`), `STATUS`; `$` + other outside quotes → ERROR; glued string prefix
  (`f"…"`) → ERROR with hint; `#` comment only at word start; brace patterns → ERROR "not
  implemented yet" (`{}`, `{x}`, `HEAD@{1}` stay literal); `(` inside a word → ERROR;
  `@` literal except `@(`; at command position `ENV_ASSIGN`, `GROUP_OPEN`, `BANG`.
  `$(` and `@(` emit their tokens and push frames (contents handled in T2.6). Table
  rows including SPEC §14 words (`'\bfoo\b'`, `user@host`, `HEAD~3`, `{} \;`).
- **Refs**: A§7.5, S§5.1, S§5.2, decision 14.

### T2.5 U operators, redirections and captures

- **Concern**: operator tokens in U and the line/continuation rules.
- **Files**: `src/xoxo/syntax/scanner.py`, `tests/syntax/test_scanner_ops.py`.
- **Start**: T2.4.
- **Done**: longest-match operator list of A§7.5; `|$ ` only before whitespace
  (`ls |$PAGER` is `|` + `$PAGER`); `?>` only after whitespace (`ls file?>out` is a glob
  + redirect); `RPIPE` reported "not implemented yet" by the parser later, not here;
  redirect forms incl. `2>&1`, `1>&2`, `>&2`; target-less capture marking (A§7.5) with
  rows for `?(make -j8 &>)`, `make 2> &&`, `a | b 2>`; `&` followed by text in a list →
  ERROR (review P5, `make 2> &1`); newline inside group/`$(`/`?(` is `SEMI` (G1);
  trailing `|`, `|&`, `|>`, `?>`, `|$`, `<|`, `&&`, `||`, `\` continue the line;
  `in_header` colon (`if $ scp host: x` vs `if $ grep -q error: log`); a statement made
  only of `NAME=value` → ERROR.
- **Refs**: A§7.5, S§3.2, S§4.3, S§5.4, S§10, decision 33.

### T2.6 Mode switches between U and P

- **Concern**: every transition between the two modes.
- **Files**: `src/xoxo/syntax/scanner.py`, `tests/syntax/test_scanner_modes.py`.
- **Start**: T2.3, T2.5.
- **Done**: in P: `$NAME`, `$?`, `$(` and `?(` (push `U_LIST`), `$ ` open form legal only
  under the conditions of A§7.4 (rows: `if $ …:`, `return $ make`, `not $ …`, `for x in
  $ ls:`, `x = $ make` ERROR, `print($ ls)` ERROR), `@` matmul, `=>` "not implemented
  yet", `&&`/`||` ending a P stage only in a list context else ERROR with hint, `|$ `
  pushing a `pipeline_only` U frame, f-string fields accept `$NAME` and reject `$(`, `?(`,
  `$ `. In U: value pipes push a P stage that ends per A§7.2; `@(` pushes `P_REGION`
  closed by its `)`; `$(` contents scanned as a list. Nested rows from the completion
  study (e.g. `echo "@(f"{$(ls |> .sp`, row 63) produce the expected frame stacks.
- **Refs**: A§7.2, A§7.4, S§7, review C1.

### T2.7 Rule-1 property and scanner benchmark

- **Concern**: prove modes are decided by the prefix, and measure speed.
- **Files**: `tests/syntax/test_rule1.py`, `tests/syntax/test_scanner_perf.py` (marker
  `perf`), `tests/cases.py` (SPEC §14 and §12 examples as shared data).
- **Start**: T2.6.
- **Done**: hypothesis test: for texts built from a grammar of fragments (SPEC §14
  lines, words, operators, quotes, brackets), the mode of every token in `scan(t[:n])` at
  a token boundary `n` equals its mode in `scan(t)`, except the declared OPEN-1 case.
  Benchmark: `scan` of 100 B / 2 kB / 10 kB mixed text; 2 kB p99 ≤ 3 ms in CI (3× the
  1 ms budget). If over budget, report before optimizing.
- **Refs**: A§7.1, A§13.8, review "Is rule 1 achievable?", E9.

### T2.8 `status()`

- **Concern**: is the REPL input complete?
- **Files**: `src/xoxo/syntax/status.py`, `tests/syntax/test_status.py`.
- **Start**: T2.6.
- **Done**: `status(text) -> InputStatus` per A§12 bullet "status(text)". Table rows:
  unclosed `'`, `"`, `(`, `$(`, `@(`, `?(`, group; trailing `|`, `&&`, `|>`, `\`; `if x:`
  (incomplete), `if x: y()` (complete), a two-line block without the final blank line
  (incomplete) and with it (complete), decorator line alone (incomplete), trailing
  capture `make 2>` and trailing `&` (complete), an ERROR token (invalid).
- **Refs**: A§12, S§10, review "Incomplete input", P9.

### T2.9 Multiline REPL input

- **Concern**: Enter key behaviour and auto-indent.
- **Files**: `src/xoxo/shell/keys.py`, `src/xoxo/shell/repl.py`,
  `tests/e2e/test_repl.py`.
- **Start**: T1.10, T2.8.
- **Done**: key bindings of A§12 "Continuation" (Enter at end → `status`; incomplete →
  newline + indentation, +4 after a header colon; Enter elsewhere or Alt+Enter →
  newline; Enter with the completion menu open accepts the candidate). Pipe-input tests:
  `ls |⏎ grep py` runs as one input; an unclosed quote continues; `if` block waits for
  the blank line (it fails to run with "not implemented yet" until M5, which is the
  expected output).
- **Refs**: A§12, A§4 (E6).
- **Pitfalls**: with `create_pipe_input`, keys sent in one burst can race a threaded
  completer; send Tab and following keys with small delays (E6).

### T2.10 Completion contexts for U positions

- **Concern**: `analyze(text, cursor)` for U positions.
- **Files**: `src/xoxo/completion/contexts.py`, `src/xoxo/completion/analyze.py`,
  `tests/completion/contexts.py` (the table), `tests/completion/test_contexts.py`.
- **Start**: T2.6.
- **Done**: contexts `CmdName`, `CmdArg`, `Redir`, `EnvAssignVal`, `EnvVar`, `User`,
  `Nothing` (A§13.1) with `prefix`, `quote`, `span`, `argv` (`Word(raw, value)`).
  Table rows from completion study §3.2 for U positions: 1–4, 9–15, 18–26, 33, 34 (first
  half), 36, 38, 41, 44–46, 48–50, 53, 54, 60, 61, 64, and P8 pairs (auto-inserted
  closers after the cursor do not change the result). Expected values are compact
  constructors, one row per line.
- **Refs**: A§13.1, completion study §3.2, §4.1, §4.8.
- **Pitfalls**: analyze must not look at any runtime state (it takes no `Sources`); the
  OPEN-1 first word is a command while it is being typed (row 4). At a statement start
  take the default mode from the scan (`MODULE`/frame `stmt_default` and the indentation
  rule of A§7.2), do not re-derive it.

### T2.11 Completion contexts for P positions and the full table

- **Concern**: `analyze` for P positions; complete the table and its properties.
- **Files**: `src/xoxo/completion/analyze.py`, `tests/completion/contexts.py`,
  `tests/completion/test_properties.py`, `tests/completion/test_analyze_perf.py`
  (marker `perf`).
- **Start**: T2.10.
- **Done**: contexts `Py` (bases `Names`, `Attr(chain)`, `Typed(cls)`, `Module`) and
  `PyStrPath`. `Typed(str)` after a U stage and `|> .` / `|> it.`, and after `$(…).`;
  `Typed(Result)` after `$?.` and `?(…).`. A base that is not a name chain or a known
  type (call results, subscripts, `it[0].x`) gives `Nothing(reason="needs inference")`
  in the MVP. Remaining study rows: 5–8, 16, 17, 27, 30, 32, 34 (second half), 35, 37,
  39, 40, 42, 43, 47, 55–57, 62, 63; rows for later features (28, 29, 31, 51, 52, 58, 59)
  are present and marked `xfail(reason="later: …")`. Properties: prefix property
  (`kind(analyze(t[:c], c)) == kind(analyze(t, c))` for random suffixes, excluding
  OPEN-1). Benchmark: analyze 2 kB p99 ≤ 3 ms in CI.
- **Refs**: A§13.1, A§13.8 (F1), completion study §3.2, §4.4, §4.8.


### M2 review (outcome)

Accepted with fixes. 1529 tests, ruff, mypy and `-m perf` (at the 3 ms CI threshold)
pass. Deviations, all accepted and now in ARCHITECTURE.md: the scanner's split into
`scan_*` modules and `starts` (restructured in T3.1–T3.2: mixins and one all-kinds
`Frame` record hid a missing concept, per-kind frame state), `Tok.CAPTURE`,
`ScanResult.next_default`, prefix semantics of `scan(stop=n)`, non-frozen `Token`,
post-hoc ERROR tokens (the parser must then raise the earliest, T3.0),
`status()` INVALID for an unclosed one-quote Python string, `continuation_indent`,
`CmdArg.index` as a property, `Module.members`, `completion/command.py` and
`python.py` (renamed in T3.0), parser merging adjacent text and rejecting unquoted
globs/`~` until T3.6, E501 ignored in tests, `STATE_VARS`. Perf miss (2.7 ms p99 on 2 kB
against 1 ms): budget restated per keystroke and met with line-start checkpoints
(decision 44, A§13.8), T4.1–T4.2. Defects: T3.0.


## M3 — Unix words, redirections, stdin values

- [x] T3.0 M2 review fixes
- [x] T3.1 Frame classes per kind
- [x] T3.2 Scanner handlers as modules
- [x] T3.3 Conversions (`runtime.convert`)
- [x] T3.4 Word expansion (`runtime.expand`)
- [x] T3.5 Parser: words and env assignments
- [x] T3.6 Lowering of words and env assignments
- [x] T3.7 XonshBackend redirections
- [x] T3.8 Temp files and `Ops.run` streams
- [x] T3.9 Redirection syntax
- [x] T3.10 `|&` and `! p`
- [x] T3.11 Pure-U SPEC lines end to end

Lessons from M2 that apply here: glob and tilde errors live in the parser until T3.6;
`W_TEXT` is bare source text (glob and tilde active); `ENV_ASSIGN`, `REDIR` and
`CAPTURE` tokens exist without AST nodes so far; tokens are in emission order, not
strictly in source order (A§7.6). `$(…)`, `@(…)` and captures stay "not implemented
yet" in the parser (M5, M6).

### T3.0 M2 review fixes

- **Concern**: the defects found in the M2 review; no new feature.
- **Files**: as listed per fix, with their tests.
- **Start**: M2.
- **Done**: each fix below, with the rows named; the four checks pass.
  1. `src/xoxo/syntax/scan_u.py:25-30` (`_DQ_TEXT`): a `$` that ends a prefix inside
     `"…"` is swallowed as text, because `\$(?![A-Za-z_{(?])` succeeds at the end of
     the text: `echo "a $¦` gives `CmdArg`, not `EnvVar("", in_dq=True)` (outside
     quotes `env $¦` is right). Add `|\Z` to the look-ahead of both patterns so that
     `_u_dollar` decides (it already keeps a lone `$` literal at the end of a whole
     text). Rows: scanner `show('echo "a $', stop=9)` → `… DQ_TEXT[a ] VAR[$]`; whole
     text `echo "a $"` unchanged; context `echo "a $¦` → `EnvVar("", False, True, …)`.
  2. `src/xoxo/completion/command.py:76` (`read_command`) and
     `src/xoxo/completion/analyze.py:34`: ERROR tokens inside the word at the cursor
     are skipped, so the prefix silently drops characters: `?(ls).¦` gives
     `CmdName("?ls.")`, `print($(ls).¦` gives `CmdName("print($(ls).")` with a raw
     prefix. A current word that holds an ERROR token gives `Nothing(<its message>)`
     (A§7.6). Rows for both, plus `ls (x) fo¦` (error in an earlier word: still
     `CmdArg`).
  3. `src/xoxo/completion/contexts.py:13` (`Quote`): add `"'''"` and `'"""'`, the
     open quote as written (A§13.1); `_Reader.__init__` in `analyze.py` reads it from
     the frame (`QuoteFrame.closer` after T3.1; `Frame.closer` now). Rows: `echo
     '''ab¦`, `echo """ab¦`.
  4. Rename `src/xoxo/completion/command.py` → `analyze_u.py` and
     `src/xoxo/completion/python.py` → `analyze_p.py` (A§5.1): M4 adds
     `providers/commands.py` and `providers/python.py`.
  5. `src/xoxo/syntax/parser.py:65-68`: the parser raises the first ERROR in list
     order; post-hoc errors are appended later than errors after them in the text
     (`FOO=$(x $)` reports the `$` at 8 before `NAME=value alone` at 0). Raise the
     diagnostic with the smallest start (A§7.6). Row in `test_parser.py`.
  6. `tests/completion/test_properties.py:21,31`: both properties hold by
     construction (`analyze` scans only `text[:cursor]`, so appending a suffix cannot
     change anything) and test nothing. Replace them with a property against the full
     scan: for a cursor at the end of a token of `scan(t)` that is not one of the
     growable endings of `test_rule1` and not in an OPEN-1 statement, a U context
     (`CmdName`, `CmdArg`, `Redir`, `EnvAssignVal`, `EnvVar`, `User`) means that
     token's mode is U, and `Py`/`PyStrPath` that it is P (`Nothing` is skipped).
  7. `tests/syntax/test_rule1.py:20,23`: (a) `LOOK_AHEAD = 3` hides the last three
     characters of every prefix; measured over 23k random texts with no look-ahead,
     the only mismatch at the end of a prefix is `|$` growing into `|$ ` (two
     characters): set it to 2 and say so. (b) `char_modes` compares characters that
     one scan leaves uncovered (whitespace) with a whole-literal ERROR token of the
     other, so the property fails on `f'{if $ a:\n    &&f'@(?>|$}=\n` (default P)
     although every mode agrees; hypothesis has not drawn it yet, so CI would flake
     one day. Compare only characters covered in both scans; add the text as a row.
  8. `src/xoxo/syntax/status.py:101-109` (`_starts_block`): builds the rest of the
     token list at every header colon (quadratic on long blocks); look at the next
     non-comment token only.
  9. Per-call allocations in the scan's hot path: `scan_p.py:100` (a dict of bound
     methods per operator), `pylex.py:83` (`PREFIXES | {""}`, a new set for every
     Python name), `scan_pforms.py:137` and `starts.py:53` (`tuple(...)` per call).
     Module-level constants.
- **Refs**: A§7.6, A§12, A§13.1, A§13.8.

### T3.1 Frame classes per kind

- **Concern**: one frame class per state shape (A§6.1); behaviour unchanged.
- **Files**: `src/xoxo/syntax/tokens.py`, the `scan_*` modules,
  `src/xoxo/syntax/status.py`, `src/xoxo/completion/analyze*.py`, tests that read
  frames.
- **Start**: T3.0.
- **Done**: `Frame` (base: `kind`, `start`, `opener`), `ModuleFrame`, `UListFrame`,
  `QuoteFrame`, `PFrame`, `PRegionFrame`, `PBracketFrame`, `PFieldFrame`,
  `PStringFrame` as in A§6.1. `list_ctx`, `pipeline_only` and `delimited` are
  properties of `UListFrame` computed from `opener`; `scan_state._DELIMITERS`,
  `scan_ops.delimited`, `closed_by_paren` and `status._DELIMITERS` use them or one
  shared set. `stmt_default` exists only on `ModuleFrame` (M2 sets it on every
  `U_LIST` and never reads it there). `PStringFrame.string` and
  `PFieldFrame.replacement` are required, so the `assert … is not None` before their
  uses go. The whole suite passes unchanged, including the token tables; `-m perf` no
  slower.
- **Refs**: A§6.1, A§7.2.
- **Pitfalls**: dataclass inheritance with defaults: give subclass fields `kw_only=True`
  (or defaults) so that a required field never follows a defaulted one; keep
  `slots=True`; `kind` stays a field (consumers switch on it, and `U_DQ`/`U_SQ` share
  `QuoteFrame`).

### T3.2 Scanner handlers as modules

- **Concern**: replace the mixin class by modules of functions over `ScanState`
  (A§7.1); behaviour unchanged.
- **Files**: `src/xoxo/syntax/scanner.py`, `scan_state.py`, `scan_module.py`,
  `scan_ops.py`, `scan_u.py`, `scan_p.py`, `scan_pforms.py`.
- **Start**: T3.1.
- **Done**: `ScanState` keeps the state and the shared helpers (`emit`, `error`,
  `error_at`, `not_implemented`, `space_before`, a single `space_after`, `at_eol`,
  `line_end`, `skip_blanks`, `push`, `pop`, `touch`, `mode_of`, `bracketed`,
  `paren_closes_below`); each handler module exports its handlers (`scan_module`,
  `scan_u_list`, `scan_u_dq`, `scan_p`, `scan_p_str`) taking `(state, frame)`, and its
  helpers are module-private without the `_u_`/`_p_`/`_pf_` prefixes; `scanner.scan`
  dispatches through one table keyed by frame kind; what M2 duplicated exists once
  (`_u_space_after`/`_pf_space_after`, `_VALUE_PIPES`, `_AFTER_AMPERSAND`, `_NAME`,
  the two `&`-ends-the-statement checks); the imports between handler modules form a
  DAG (`scan_ops` → `scan_u`, `scan_p` → `scan_pforms`, all → `scan_state`). Suite
  unchanged; `-m perf` no slower.
- **Refs**: A§7.1, A§5.1.
- **Pitfalls**: `emit` stays the one hot path (keep its inlined `space_before`); a
  module function costs what a bound method costs, so no speed argument either way;
  do not merge modules back into one file (one concern per module).

### T3.3 Conversions (`runtime.convert`)

- **Concern**: the conversion tables of S§8.
- **Files**: `src/xoxo/runtime/convert.py`, `tests/runtime/test_convert.py`.
- **Start**: T3.0 (independent of T3.1–T3.2).
- **Done**: `to_args(value) -> list[str]` (S§8.1), `to_scalar(value) -> str` (the
  scalar rows only; used inside `"…"`, where a list is an error, decision 14),
  `decode(data: bytes) -> str` (UTF-8, `surrogateescape`), `strip_text(text) -> str`
  (all trailing newlines), `to_stdin_bytes(value) -> bytes` (S§8.3). Errors are
  `ExpansionError` naming the type. Table rows: one per spec row, plus `True`
  (error, though `bool` is an `int`), `None`, a `Result`, `[1, "a", Path("p")]`,
  `[]` (no argument), `[["x"]]` (error: an element must be a scalar row), `range(3)`,
  a generator, `b"\xff"` round trip through `decode`/`os.fsencode`, `"a\n\n"` →
  `"a"`, `""` and `"x\n"` to stdin unchanged.
- **Refs**: S§8, A§10.2, decisions 14, 27.
- **Pitfalls**: test `str`, `bytes` and `bool` before the iterable and number rows; a
  `dict` is an iterable (its keys), per the spec, with no special case.

### T3.4 Word expansion (`runtime.expand`)

- **Concern**: S§5.3 steps 2–4 over the word part tuples of A§9.4.
- **Files**: `src/xoxo/runtime/expand.py`, `tests/runtime/test_expand.py`.
- **Start**: T3.3.
- **Done**: `expand_word(parts, env) -> list[str]` and `expand_one(parts, env) -> str`
  (exactly one result, else `ExpansionError` "expands to N words"), where `parts` are
  `("lit", s)`, `("bare", s)`, `("env", name)`, `("env_default", name, default)`,
  `("status",)`, `("value", x)`, `("scalar", x)`, and `env` is a small protocol
  defined in `expand.py`: `env_str(name) -> str | None` and `last_status() -> int`
  (`Ops` passes the backend's and the session's). Tilde on a leading `bare` part (`~`,
  `~/x`, `~user/x`; an unknown user stays literal, as in bash), `$HOME` from
  `env_str`; variables never split; unset → error naming it; `${X:-d}` when unset or
  empty; `value` lists multiply the word left to right (`@(names).txt`); glob per
  A§10.2 when a `bare` part has `*`, `?` or a balanced `[…]` and the word has no `://`.
  Table rows: each part kind; `a~` and `HEAD~3` (no tilde); `$X` holding spaces (one
  word); in a temp dir `*.py`, `**/*.py`, `.*`, hidden files excluded from `*`, `[ab]`,
  unmatched `[`, `[]`, `'*'` quoted + bare `.py` (the star literal), `https://x/?a=1`,
  no match (error naming the pattern), a home directory holding `[` (escaped).
- **Refs**: S§5.1, S§5.3, A§10.2, decisions 29, 32, 45.
- **Pitfalls**: everything that is not a `bare` part (tilde results, variable values,
  `value` parts) is `glob.escape`d before globbing; `glob.glob(pattern,
  recursive=True)` with the default `include_hidden=False` gives the spec's dot rule;
  sort the matches; no filesystem access unless a glob is active.

### T3.5 Parser: words and env assignments

- **Concern**: every M3 word part and `NAME=value` prefixes in the AST.
- **Files**: `src/xoxo/syntax/parser.py`, `src/xoxo/syntax/nodes.py` (only if a field
  is missing), `tests/syntax/test_parser.py`.
- **Start**: T3.2.
- **Done**: words from `W_TEXT` (`Lit(quoted=False)`), `W_ESC` (`Lit(quoted=True)` of
  the escaped character; backslash-newline adds nothing), `W_SQ`/`W_TSQ` (quoted
  `Lit` of the content), `DQ_OPEN…DQ_CLOSE` (`Lit(in_dq=True)` for `DQ_TEXT` and
  `DQ_ESC`, `Var`/`Status` with `in_dq=True`), `VAR`, `VAR_BRACED`, `VAR_DEFAULT`
  (`Var(name, default)`), `STATUS`; adjacent `Lit`s with the same flags merge;
  `ENV_ASSIGN` + its value word → `EnvAssign(name, Word)` (`FOO= cmd` gives an empty
  word). A quote frame left open at the end of a whole text (`U_SQ`, `U_DQ`) is an error
  "unclosed quote" at its opener. `SUBST_OPEN`, `PSUBST_OPEN`, `CAPTURE` stay "not
  implemented yet". The glob/`~` guard stays. sexpr rows: `echo 'a b' "c $X d" e\ f`,
  `rg '\bfoo\b' src`, `echo "x\"y" "a\qb"`, `echo ${X:-d} $?`, `echo a"b"'c'` (one
  word, three parts), `EDITOR=vim git rebase`, `A=1 B="x y" cmd`, `FOO= cmd`,
  `echo '''a⏎b'''`, unclosed `'` and `"`.
- **Refs**: A§6.2, A§7.5, A§8, S§5.1, S§5.2.
- **Pitfalls**: inside `"…"` every token belongs to the open word whatever its
  `space_before` (as in `completion/analyze_u.py`); a `Lit`'s text is the value (quotes
  removed, escapes applied), its span the source span; the M1 rule "`a\⏎b` is one word"
  must survive.

### T3.6 Lowering of words and env assignments

- **Concern**: words and `NAME=value` prefixes to `Ops` calls; `Ops.word`, `Ops.cmd`
  complete.
- **Files**: `src/xoxo/compiler/lower.py`, `src/xoxo/compiler/abi.py`,
  `src/xoxo/runtime/ops.py`, `src/xoxo/syntax/parser.py`, `src/xoxo/shell/errors.py`,
  `tests/compiler/test_lowering.py`, `tests/runtime/test_ops.py`,
  `tests/e2e/test_scripts.py`.
- **Start**: T3.4, T3.5.
- **Done**: a word whose parts are quoted `Lit`s and bare `Lit`s with no `*`, `?`, `[`
  and no leading `~` lowers to a constant; any other word to `O.word(("bare", "*.py"),
  ("lit", "x"), ("env", "HOME"), ("env_default", "X", "d"), ("status",))` (A§9.4);
  env prefixes to `O.cmd(argv, env=[("EDITOR", word)])`. `Ops.word` expands with the
  session (`backend.env_str`, `last_result.rc`); `Ops.cmd` flattens list words and
  expands env values with tilde, no glob, exactly one string (decision 45). The
  parser's glob/`~` guard goes; a glob in command position is an error (S§5.1).
  `ExpansionError` reaches the user as one line `xoxo: <message>` (carets come with M5,
  A§11). Golden rows: `ls *.py`, `echo ~/x`, `echo $HOME "$HOME/x"`, `EDITOR=vim git
  rebase -i HEAD~3` (all words constant: `HEAD~3` has no tilde), `echo '*' a\*`
  (constants), `echo ${X:-d}`. e2e: `xoxo -c 'echo $HOME'`; a glob in a temp dir; no match → message
  and status 1; `FOO=bar sh -c 'echo $FOO'`.
- **Refs**: A§9.4, A§10.1, A§10.2, A§11, decision 45.
- **Pitfalls**: keep `lit` and `bare` pieces apart in `O.word` even when adjacent
  (globbing depends on it); the leading `~` is bare only in the first part; `abi.py`
  gains `WORD` and `test_abi.py` checks it.

### T3.7 XonshBackend redirections

- **Concern**: every `Redirect` reaches xonsh in its tuple form (A§10.6).
- **Files**: `src/xoxo/runtime/xonsh_backend.py`, `tests/backend/test_xonsh_backend.py`,
  `tests/backend/test_xonsh_compat.py`.
- **Start**: T3.0.
- **Done**: `start` maps `Redirect(0,"r",p)` → `("<", p)`, `(1,"w",p)` → `(">", p)`,
  `(1,"a",p)` → `(">>", p)`, `(2,"w",p)` → `("2>", p)`, `(2,"a",p)` → `("2>>", p)`,
  `(2,"dup",1)` → `("2>&1",)`, `(1,"dup",2)` → `("1>&2",)`; a target xonsh cannot open
  raises `RedirectError` (message with the path). Real-process rows per form, plus a
  missing directory; compat rows: each tuple form still accepted by `run_subproc`.
- **Refs**: A§10.5, A§10.6, E2.
- **Pitfalls**: targets are paths, never int fds (E2: the threadable predictor reads
  argv); find out which exception xonsh raises for an unopenable target and test it.

### T3.8 Temp files and `Ops.run` streams

- **Concern**: captures, stdin values, `bang` and `|&` in `Ops.run` (A§10.1).
- **Files**: `src/xoxo/runtime/streams.py` (`TempDir`, `temp_path`),
  `src/xoxo/runtime/session.py`, `src/xoxo/runtime/ops.py`, `src/xoxo/shell/startup.py`
  (remove the temp dir at exit), `tests/fakes.py`, `tests/runtime/test_ops.py`,
  `tests/backend/test_xonsh_backend.py`.
- **Start**: T3.3, T3.7.
- **Done**: one private temp dir per session (`mkdtemp(prefix="xoxo-")`); `run` steps
  (1)–(5) of A§10.1: `|&` → `Redirect(2, "dup", 1)` on the left command;
  `capture="out"` → `Redirect(1, "w", tmp)` on the last command; `"err"` →
  `Redirect(2, "a", tmp)` on every command; `"both"` both; `stdin=value` →
  `to_stdin_bytes` into a temp file, `Redirect(0, "r", tmp)` on the first command;
  outputs decoded (not stripped) into `Result.out`/`err`; temp files deleted, also on
  exceptions; `bang` → `inverted()` before `$?` is set. FakeBackend writes scripted
  outputs to `w`/`a` targets and records redirects. Real processes: captured `printf
  'a\nb'`, stderr of a three-command pipeline, a stdin value through `wc -l`, `|&`, no
  file left in the temp dir.
- **Refs**: A§10.1, A§10.3, S§8.3, E2.
- **Pitfalls**: `2>` capture appends the same file on every command; flush before start
  (E4); the temp dir is per session, not per call.

### T3.9 Redirection syntax

- **Concern**: redirections from the source to the backend.
- **Files**: `src/xoxo/syntax/parser.py`, `src/xoxo/compiler/lower.py`,
  `src/xoxo/compiler/abi.py`, `src/xoxo/runtime/ops.py`, `tests/syntax/test_parser.py`,
  `tests/compiler/test_lowering.py`, `tests/runtime/test_ops.py`,
  `tests/e2e/test_scripts.py`.
- **Start**: T3.6, T3.8.
- **Done**: `REDIR` + target word → `Redir(fd, op, target)` (A§6.2: `2>&1` → `fd=2,
  op="dup", target=1`; `&>` → `op="&>"`); `O.cmd(argv, redirects=[O.redir(1, ">",
  word), …])`; `Ops.redir(fd, op, target) -> list[Redirect]` (target expanded to
  exactly one string; `&>`/`&>>` give two; `<<< word` writes the word plus a newline to
  a temp file, S§5.4). Rows: every operator of A§7.5, a target with `$X`, a glob target
  matching two files (error), `cat <<< "a b"`, `sort < f > g 2>> e`. e2e: output to a
  file, append, `2>&1` merged into a pipe.
- **Refs**: A§6.2, A§9.4, A§10.1, S§5.4, decision 28.
- **Pitfalls**: `CAPTURE` tokens stay "not implemented yet" until M6; redirect order is
  kept as written (decision 28 for `2>&1`).

### T3.10 `|&` and `! p`

- **Concern**: the two remaining pipeline operators.
- **Files**: `src/xoxo/syntax/parser.py`, `src/xoxo/compiler/lower.py`,
  `tests/syntax/test_parser.py`, `tests/compiler/test_lowering.py`,
  `tests/e2e/test_scripts.py`.
- **Start**: T3.8.
- **Done**: `PIPE_AMP` joins (`joins=("|&",)`), `BANG` → `UPipeline.bang` →
  `bang=True`. Rows: `make |& tee log`, `! grep -q x f`, `! a | b`. e2e: `! false`
  then `echo $?` prints 0; `sh -c 'echo e >&2' |& tr a-z A-Z` prints `E`.
- **Refs**: A§8, A§9.4, S§3.2.

### T3.11 Pure-U SPEC lines end to end

- **Concern**: the M3 exit check.
- **Files**: `tests/e2e/test_scripts.py`, `tests/compiler/test_lowering.py`.
- **Start**: T3.9, T3.10.
- **Done**: each pure-U line of SPEC §14 (`ls -la | grep py`, `EDITOR=vim git rebase -i
  HEAD~3`, `find . -name '*.orig' -exec rm {} \;`, `rg '\bfoo\b' src`, `ssh user@host
  uptime`, `echo "exit status: $?"`) has a golden lowering row, and runs in `xoxo -c` in
  a temp dir where its commands are harmless (stand-ins through `PATH` scripts for
  `git`, `rg`, `ssh`). Lines that need `&&`, groups or `@(…)` stay for M5–M6.
- **Refs**: S§14, M3 exit criteria.


### M3 review (outcome)

Accepted with fixes. 1948 tests (28 s, of which e2e ≈ 24 s), `-m perf` 5/5, ruff and
mypy strict pass. T3.1–T3.2 did what they promised: one frame class per state shape,
handler modules with a DAG of imports, no duplicated helpers; the scanner reads more
simply than after M2. Deviations accepted and in ARCHITECTURE.md: `glob=False` on
`expand_word`/`Ops.word` for `NAME=value` (decision 45), "exactly one string" in
`Ops.cmd`, the lazy `TempDir` with `TempFiles` and `Session.close` at exit, `|&`
skipping the stderr capture of its command (now part of a general rule, T4.0 fix 4),
`RedirectError` without xonsh's prefix, `in_header` on the two frame classes that have
it, `touch` ignoring non-P frames, compact `sexpr` forms, the `$(x)` examples in three
tests (they must change again in T5.8). Rejected: here-string files made while words
are expanded and adopted by `run` through their directory (T4.0 fix 3). Findings
ruled: `<<<` is not globbed (decision 47); xonsh's refusal of stdout redirected
mid-pipeline and of one fd redirected twice becomes a compile error (decision 46);
`1>&2` ignoring a later `2> f` is documented with decision 28. No workaround before the
own runtime. Defects: T4.0 (a redirection alone crashes the parser; found by fuzzing
`compile_xoxo`, now a property).

Lessons: a "not implemented yet" example must be a construct outside the MVP (`?>`,
`{a,b}`), or the next milestone rewrites the test; a hypothesis property "compiles or
raises `XoxoSyntaxError`" over the fragment grammar finds crashes that tables miss;
e2e tests dominate the suite's time (A§15): one `xoxo -c` per behaviour that needs a
real process, several statements per run.


## M4 — Completion engine

- [x] T4.0 M3 review fixes
- [x] T4.1 Resumable scans (`syntax.scan_cache`)
- [x] T4.2 Cached analysis (`Analyzer`)
- [x] T4.3 Sources and result types
- [x] T4.4 Ranking
- [x] T4.5 Insertion and quoting
- [x] T4.6 Providers: commands, env, users
- [x] T4.7 Provider: paths
- [x] T4.8 Provider: Python static
- [x] T4.9 Provider: carapace
- [x] T4.10 Routes
- [x] T4.11 Engine
- [x] T4.12 `xoxo --complete`
- [x] T4.13 REPL completion
- [x] T4.14 Budgets F2, F3, F5–F7

Lessons from M2 that apply here: spans are buffer-relative; `EnvVar` and `User` spans
cover the name only; `CmdArg.prefix` is the whole word (a provider that completes
`--format=%` splits it); a word with a substitution has `value=None` and a raw prefix
(A§13.1, A§13.6); Python providers must handle `Names`, `Attr`, `Typed(str | Result)`,
`Module(dotted, members)`; contexts never depend on runtime state, candidates do.

### T4.0 M3 review fixes

- **Concern**: the defects found in the M3 review; no new feature.
- **Files**: as listed per fix, with their tests.
- **Start**: M3.
- **Done**: each fix below, with the rows named; the four checks pass.
  1. `src/xoxo/syntax/parser.py:212-218` (`_command`): a command made only of
     redirections (`> f`, `< f`, `2>&1`, `> f; ls`) reaches `assert token is not
     None` and crashes with `AssertionError` instead of a diagnostic (946 of 60k
     random texts of the `test_rule1` fragments). Raise "missing command" at the
     first redirection (A§8). Rows in `test_parser.py`. Add the property that found it,
     in `tests/compiler/test_lowering.py`: `compile_xoxo` of texts drawn from
     `test_rule1.FRAGMENTS`, `tests.cases.ALL` and redirection fragments (`> f`,
     `2>&1`, `<<< x`, `|&`, `! `, `FOO=1 `) raises nothing but `XoxoSyntaxError`.
  2. `src/xoxo/compiler/lower.py:116-120` (`_redir`): a `<<<` word is globbed, so
     `cat <<< a*` fails with "no match". Lower it with `glob=False` (decision 47).
     Golden rows `cat <<< a*` (constant `'a*'`), `cat <<< ~/x`
     (`O.word(('bare', '~/x'), glob=False)`).
  3. Here-strings made by `run` (A§6.4, A§10.1): `src/xoxo/runtime/ops.py:117-120`
     (`Ops.redir` writes the temp file while the words are expanded) and
     `ops.py:181-184` (`run` adopts every `r` target whose parent is the temp dir): an
     expansion error in a later word leaves the file until the session ends, the
     adoption guesses ownership from a path, and `start` (M6) would need it again.
     `Ops.redir(0, "<<<", w)` returns `[Redirect(0, "here", w)]` and touches no file;
     `_wire` writes each `here` redirect (`to_stdin_bytes(w + "\n")`) to a file of
     the pipeline's `TempFiles` and puts `Redirect(0, "r", path)` in its place. Add
     `"here"` to `Redirect.mode` (`runtime/types.py:15`); remove `TempDir.owns` and
     `TempFiles.adopt` (`streams.py:29-31`, `55-57`). Rows: `redir(0, "<<<", "a b")`
     makes no file; `run` gives the backend an `r` redirect whose file holds `a b\n`
     and is gone afterwards; with a FakeBackend whose `wait` raises
     `KeyboardInterrupt`, no file is left.
  4. `ops.py:31-55` (`_wire`): wiring is added even for an fd that the command
     redirects itself, so `a 2> f |& b` gives xonsh two stderr redirections ("Multiple
     redirections for stderr"), and so would `?(a 2> /dev/null | b 2>)` in M6. Add a
     wiring redirect to a command only for an fd that neither its own redirections
     nor its `|&` route (S§3.3 "written redirections override this wiring", A§10.1);
     the `|&` special case of the `err` loop becomes this rule. Rows over FakeBackend
     (`|&` after `2> f`; `err` capture with `2> /dev/null` on the first command), and
     one real-process row in `tests/backend/test_xonsh_backend.py`
     (`sh -c 'echo e >&2' 2> f |& cat` writes `e` to `f`).
  5. Decision 46 in the parser (`parser.py` `_pipeline`/`_command`): redirections
     that xonsh refuses at run time become compile errors "not implemented yet" with
     carets: stdout (`>`, `>>`, `&>`, `&>>`, `1>&2`, `>&2`) on a command followed by
     `|`/`|&`; stdin (`<`, `<<<`) on a command after one; one fd redirected twice in a
     command (`&>` counts for 1 and 2). Rows: `echo o 1>&2 | cat`, `a > f | b`,
     `a 2>&1 >/dev/null | b`, `a | b < f`, `echo x | cat <<< y`, `cat < f <<< x`,
     `a 2> f 2> g`, `a &> f 2>&1`; still accepted: `a 2>&1 | b`, `a < f | b > g`,
     `a > f 2>&1`, `a 2>&1 > f`, `a 2> f |& b` (fix 4 makes it run). Extend
     `tests/backend/test_xonsh_compat.py:152` to the stdin and the twice cases
     (`Multiple inputs for stdin`, `Multiple redirections for stderr`), and add a
     compat row pinning the dup orders of decision 28 (`2> f 1>&2` leaves `f` without
     the stdout line).
  6. One "exactly one string" check: `runtime/expand.py:69-73` (`expand_one`) is
     used by no code; `Ops.redir` (`ops.py:109-112`) and `Ops.cmd` (`ops.py:151-154`)
     each count the expanded list themselves. Remove `expand_one` and its tests
     (`tests/runtime/test_expand.py:238-261`); one private helper in `ops.py` serves
     both, with the messages they give now; move any row not yet in `test_ops.py`
     there.
  7. One glob rule: `lower.py:165` (`_constant`) takes any `*`, `?`, `[` for a glob,
     while the parser (`parser.py:66`) and `runtime.expand` use the pattern in which
     an unclosed `[` is literal, so `x[` lowers to a needless
     `O.word(('bare', 'x['))` (golden row `test_lowering.py:66`). Move the pattern to
     `syntax/nodes.py` as `GLOB`, with a `Lit.has_glob` property (unquoted and
     matching), used by `_check_command_name` and `_constant`; the equality test
     (`test_parser.py:118`) compares `nodes.GLOB` with `expand._GLOB`; the golden
     row becomes `'x['` (A§9.4).
- **Refs**: A§6.4, A§8, A§9.4, A§10.1, A§10.6, decisions 28, 46, 47.
- **Pitfalls**: do fix 4 before fix 5, or `a 2> f |& b` (accepted by the parser)
  still fails at run time; the e2e tests that check redirection messages keep passing
  (`test_redirection_errors_are_one_line_with_status_1` uses unopenable targets).

### T4.1 Resumable scans (`syntax.scan_cache`)

- **Concern**: line-start checkpoints and a scan cache (A§7.1, decision 44).
- **Files**: `src/xoxo/syntax/tokens.py` (`Checkpoint`, `ScanResult.checkpoints`),
  `src/xoxo/syntax/scanner.py`, `src/xoxo/syntax/scan_state.py`,
  `src/xoxo/syntax/scan_module.py`, `src/xoxo/syntax/scan_cache.py`,
  `tests/syntax/test_scan_cache.py`, `tests/syntax/test_scanner_perf.py`.
- **Start**: T3.2.
- **Done**: `scan` records `Checkpoint(offset, stmt_default, statement_seen, tokens,
  diagnostics)` (the last two are counts) at each line start reached through a
  `NEWLINE` token with only `MODULE` on the stack, and can start from one;
  `ScanCache().scan(text, stop=None)` returns a result equal to `scan(SourceFile(…,
  text), stop=stop)`: it finds the first offset where `text` differs from the cached
  text, resumes from the last checkpoint at or before it (earlier tokens, diagnostics
  and checkpoints copied), or scans from 0. Hypothesis: random programs and random edit
  sequences (insert, delete, replace, at random offsets, in strings, brackets,
  continuations, an `@@` first line), each step equal to a full scan (tokens, stack
  kinds, diagnostics, `next_default`). Rows for the non-checkpoints: after `\⏎`, inside
  `(`, inside `'''`, after a trailing `|`. Perf: after a one-character edit on the last
  line of a 10 kB buffer, ≤ 1 ms p99 (CI 3 ms); full-scan guard 2 kB ≤ 3 ms p99, CI
  threshold 9 ms (replaces the M2 threshold of 3 ms, which the full scan only just
  meets).
- **Refs**: A§7.1, A§13.8, decision 44, completion study §3.3 item 2.
- **Pitfalls**: resume on the whole text with `pos = offset`, not on `text[offset:]`, so
  spans stay buffer-relative and `space_before` sees the newline; a prefix scan
  (`stop`) and a whole scan agree on every checkpoint (whole lines before it) but not
  after the last one, so copy only what precedes the checkpoint; keep one snapshot and
  replace it whole (ptk's completion thread may overlap the next call); the cache only
  saves time: no result may depend on it.

### T4.2 Cached analysis (`Analyzer`)

- **Concern**: per-keystroke analysis in time independent of the buffer size.
- **Files**: `src/xoxo/completion/analyze.py`, `analyze_u.py`, `analyze_p.py`,
  `tests/completion/test_properties.py`, `tests/completion/test_analyze_perf.py`.
- **Start**: T4.1.
- **Done**: `Analyzer` holds a `ScanCache`; `Analyzer().analyze(text, cursor) ==
  analyze(text, cursor)` (hypothesis over random edits and cursors); the readers walk
  only the tokens of the statement at the cursor (from the last checkpoint, found by
  bisection), instead of copying every token (`analyze_p._Reader.real`) or iterating
  from 0 (`read_command`). F1 tests per A§13.8: cold on a 300-char statement ≤ 1 ms p99;
  cached, last-line edit on 10 kB ≤ 1 ms p99 (CI 3 ms both).
- **Refs**: A§13.1, A§13.8, decision 44.
- **Pitfalls**: a statement inside brackets can span many lines: its cost is its length,
  which is the documented bound; `analyze` stays a pure function of `(text, cursor)`.

### T4.3 Sources and result types

- **Concern**: what providers read (`Sources`) and return.
- **Files**: `src/xoxo/completion/sources.py`, `src/xoxo/completion/results.py`,
  `src/xoxo/shell/sources.py`, `src/xoxo/runtime/backend.py` (`env_doc`),
  `src/xoxo/runtime/xonsh_backend.py`, `tests/fakes.py` (`FakeSources`,
  `FakeBackend.env_doc`), `tests/shell/test_sources.py`, `tests/backend/test_xonsh_backend.py`.
- **Start**: T3.0.
- **Done**: `Sources` protocol of A§13.2 (with `env_str`); `SessionSources(session)`
  over the backend (`command_names`, `env`, `env_str`, `env_doc`) and the namespace;
  `Backend.env_doc` (A§10.5, A§10.6); `Candidate(name, kind, meta="", display=None,
  nospace=False)` with `kind` one of `command`, `keyword`, `alias`, `file`, `dir`,
  `env`, `user`, `py`, `value`; `ProviderResult(candidates, marker=None)`;
  `Completions(items, markers)` with `Completion(text, start, end, display, meta)`.
  Tests: `SessionSources` over FakeBackend; `env_doc` of a documented xonsh variable.
- **Refs**: A§10.5, A§13.2, A§13.3, completion study §4.2.
- **Pitfalls**: `Sources.namespace()` returns the live dict: providers read it with
  `getattr_static` only (criterion P2).

### T4.4 Ranking

- **Concern**: a total, documented order (A§13.6).
- **Files**: `src/xoxo/completion/rank.py`, `tests/completion/test_rank.py`.
- **Start**: T4.3.
- **Done**: case-sensitive prefix match; sort key `(hidden, provider_rank,
  name.casefold(), name)`; hidden (`_`, `.`) only when the prefix starts with it; duplicates by name
  removed (first kept). Rows per rule; hypothesis: shuffled input gives the same
  output.
- **Refs**: A§13.6, completion study §4.5, criterion P4.

### T4.5 Insertion and quoting

- **Concern**: the text inserted for a candidate in its context (A§13.6).
- **Files**: `src/xoxo/completion/quoting.py`, `tests/completion/test_quoting.py`.
- **Start**: T4.3, T3.6.
- **Done**: `insertion(cand, ctx) -> (text, start)` for no quote, `'`, `"`, `'''`, `"""`
  and Python strings; directories keep the quote open and end with `/`; finished words
  get the closing quote and one space unless `nospace`; `${NAME` → `${NAME}`; raw-prefix
  words (`value is None`) insert after the last `/` only. Hypothesis round trip: for
  names drawn from all printable characters (space, quotes, `$`, `@(`, `*`, `?`, `[`,
  `{a,b}`, `~` and `#` at the start, `!`, `=`), insert into `cmd ¦` in each quote
  context, then parse (M3 parser) and expand (M3 `expand_word` with a fake env, globs
  in an empty dir) → exactly `[name]`; Python strings round trip through
  `ast.literal_eval`.
- **Refs**: A§13.6, completion study §4.7, S§5.1, S§5.2.
- **Pitfalls**: `NAME=` at command position would become an env assignment, a leading
  `!` a bang, a brace pattern an error: the round trip finds these, so start it early.

### T4.6 Providers: commands, env, users

- **Concern**: the three simple in-process providers.
- **Files**: `src/xoxo/completion/providers/commands.py`, `env.py`, `users.py`,
  `tests/completion/test_providers.py`.
- **Start**: T4.3.
- **Done**: commands: `Sources.commands()` plus `STATEMENT_KEYWORDS` when
  `stmt_start`; env: names with doc as meta, braced or not; users: `pwd.getpwall()`
  read once per process. Rows over `FakeSources`.
- **Refs**: A§13.3, A§13.5.

### T4.7 Provider: paths

- **Concern**: file and directory names for `CmdArg`, `Redir`, `EnvAssignVal`,
  `PyStrPath`, and directories only for `cd`/`pushd`.
- **Files**: `src/xoxo/completion/providers/paths.py`, `tests/completion/test_paths.py`.
- **Start**: T4.3.
- **Done**: relative to `Sources.cwd()`; `~`, `~user`, `$NAME/`, `${NAME}/` prefixes
  resolved through `Sources` (A§13.6); words with `$(`, `@(`, `$?` → marker; hidden
  entries only when the typed basename starts with `.`; `os.scandir` with
  `DirEntry.is_dir()`; an unreadable directory → marker. Rows in a temp dir.
- **Refs**: A§13.3, A§13.6, F2.
- **Pitfalls**: the prefix is the decoded value (`'a b` → `a b`), except raw prefixes;
  a symlink to a directory is a directory.

### T4.8 Provider: Python static

- **Concern**: `Py` contexts without running user code (A§13.5).
- **Files**: `src/xoxo/completion/providers/python.py`,
  `tests/completion/test_python_provider.py`.
- **Start**: T4.3.
- **Done**: `Names` (namespace ∪ builtins ∪ keywords); `Attr(chain)` walked with
  `inspect.getattr_static` from the namespace; `Typed(cls)` from the class;
  `Module(dotted)` from a `pkgutil.iter_modules` list cached at warm-up, `members` only
  for modules in `sys.modules`. No-exec property: a namespace of trap objects
  (`__getattr__`, `__dir__`, properties, descriptors and module `__getattr__` that
  record calls) is never touched.
- **Refs**: A§13.5, completion study §4.4, criterion P2.
- **Pitfalls**: `dir(obj)` calls `__dir__`: list `type(obj).__mro__` dicts and the
  instance `__dict__` (via `getattr_static`) instead; PEP 562 module `__getattr__` and
  `__dir__` are user code too.

### T4.9 Provider: carapace

- **Concern**: arguments from carapace (A§13.4).
- **Files**: `src/xoxo/completion/providers/carapace.py`,
  `tests/completion/test_carapace.py`, `tests/completion/fake_carapace.py` (a script).
- **Start**: T4.3.
- **Done**: `carapace <cmd> export <cmd> <argv…> <prefix>` with decoded words; JSON
  `values`, `nospace`, `messages`; `carapace --list` parsed for the route; a timeout
  (`config.completion_timeout`) kills the process and returns the marker `carapace:
  timed out`, a failure `carapace: failed`. Fake script cases: 10 ms answer, 3 s answer,
  bad JSON, messages only, nospace.
- **Refs**: A§13.4, E10, criterion P4.
- **Pitfalls**: a word with `value=None` cannot be passed: marker, no call; record what
  carapace returns for `--opt=` prefixes (whole word or value) in a fixture before
  writing the split; kill the process on timeout so no zombie remains.

### T4.10 Routes

- **Concern**: which provider answers which context (A§13.3).
- **Files**: `src/xoxo/completion/routes.py`, `tests/completion/test_routes.py`.
- **Start**: T4.6–T4.9.
- **Done**: `ROUTES` and `arg_route(cmd, sources)` resolved once per command and cached
  (builtin spec `cd`/`pushd` → directories > carapace if listed > paths); aliases
  resolved only to choose the route. F7: fake providers count calls for every row of
  the context table: only routed providers run.
- **Refs**: A§13.3, completion study §4.2, F7.

### T4.11 Engine

- **Concern**: orchestration (A§13.7).
- **Files**: `src/xoxo/completion/engine.py`, `src/xoxo/completion/__init__.py`
  (`complete`), `tests/completion/test_engine.py`.
- **Start**: T4.2, T4.4, T4.5, T4.10.
- **Done**: `Engine(sources).complete(text, cursor) -> Completions`: `Analyzer` →
  route → providers → rank → insertion; `Nothing` gives its reason as a marker;
  warm-up in a daemon thread (commands index, carapace list, module list); provider
  timeouts end in markers. Properties: runtime independence (perturbed `FakeSources`
  change candidates, never the context), stable order with shuffled providers.
- **Refs**: A§13.7, A§13.8, criteria P1–P4.
- **Pitfalls**: nothing completion-related may be imported before the first prompt
  (F5): the shell creates the engine lazily.

### T4.12 `xoxo --complete`

- **Concern**: completion from the command line, for debugging and tests.
- **Files**: `src/xoxo/cli.py`, `tests/test_cli.py`.
- **Start**: T4.11.
- **Done**: `xoxo --complete TEXT [--cursor N]` prints JSON (`context`, `items` with
  `text`, `start`, `end`, `display`, `meta`, and `markers`); runs without a REPL;
  e2e rows for a command, a path in a temp dir, an env var, a Python attribute.
- **Refs**: A§5.3 (`cli`), A§16.

### T4.13 REPL completion

- **Concern**: Tab in the REPL.
- **Files**: `src/xoxo/completion/ptk.py`, `src/xoxo/shell/repl.py`,
  `tests/e2e/test_repl.py`.
- **Start**: T4.11.
- **Done**: `XoxoCompleter(engine)` yields ptk `Completion`s (start position relative to
  the cursor, display, meta) and shows markers; `PromptSession(completer=…,
  complete_in_thread=True, complete_while_typing=False)`; pipe-input tests: `gz⇥` →
  `gzip ` with a fake index, Enter accepts the menu candidate, keys typed while a slow
  fake provider runs are not lost (F6). Manual agent-tui scenario noted for M7.
- **Refs**: A§12, A§13.7, E6.
- **Pitfalls**: send Tab and following keys with small delays (E6); `ptk` is imported
  only by `shell` and `completion/ptk.py` (`test_layers.py`).

### T4.14 Budgets F2, F3, F5–F7

- **Concern**: the M4 exit check of A§13.8.
- **Files**: `tests/completion/test_perf.py`.
- **Start**: T4.13.
- **Done**: F2 (engine over a temp dir of 1k entries and a 5k-command index, p95 ≤ 30
  ms warm), F3 (fake carapace 10 ms / 3 s), F5 (`python -X importtime -m xoxo -c ''`
  imports no `xoxo.completion`; first `complete` ≤ 200 ms), F6 (from T4.13), F7 (from
  T4.10) under `-m perf`, thresholds at 3×.
- **Refs**: A§13.8, completion study §1.2, §4.8.

### M4 review (outcome)

Accepted with fixes. 2445 tests (40 s), `-m perf` 21/21, ruff and mypy strict pass.
The design held: one scanner feeds analysis, one provider per context, contexts never
read the runtime, and the round trip through the compiler pins insertion for hostile
names in every quote context. `--complete` on about 150 tricky inputs gave the expected
kind every time. Deviations accepted and in ARCHITECTURE.md: `ProviderResult.ordered`
and `.prefix`; aliases routed as typed (A§13.3); `completion` importing `config`; dict
reads instead of `inspect.getattr_static` (A§13.5); carapace's measured behaviour
(A§13.4); `Engine.context()`; a failing provider is a marker (now any failure in
`complete`, T5.0 fix 5); the scanner fix for `a\ #b`; the T4.0 extras. Changed:
the stored `raw` flag on `Redir`/`EnvAssignVal` becomes a `word: Word` on every word
context, from which `raw` and `tilde` are derived (fix 1); `Engine.warm_up()` returns
no thread and runs in the shell's warm-up thread (fix 5); routes give at most one
provider (fix 2). Findings ruled: xonsh's `CommandsCache` is not thread-safe (a Tab
during the warm-up can see the old, empty index; no corruption under the GIL); xoxo
serializes its calls with a lock rather than giving up the warm-up thread (A§10.6,
A§13.7). F2 is exceeded only by command names with an empty or one-letter prefix (5.3k
names: 33–38 ms p95 here); a quoting fast path brings it to 24 ms, streaming is the
next step if needed (A§13.8). Defects: T5.0 (a `\~/` word lists and inserts the home
directory; a metaclass hook runs during Python completion; carapace sees neither the
session's environment nor `/dev/null` as stdin; `$HOME/…` words of carapace commands
and command names with `/` complete nothing).

Lessons: a flag computed from decoded text loses what the source said (an escaped `~`
decodes like a real one): keep the source word (`Word.raw`) next to the value and derive
flags from it; a round-trip test is only as good as its typed-prefix table (it had no
`\~/`); a trap test must put the trap on every object the code inspects, the
descriptor's class included; perf thresholds at 3× hide a budget already missed: read
the measured p95, not only the verdict; anything a subprocess sees (env, stdin, cwd)
must come from the session, not from `os`.


## M5 — Python side

- [x] T5.0 M4 review fixes
- [x] T5.1 Positions: `PosMap` and byte columns
- [x] T5.2 Parser: Python statements, `$NAME` and `$?` in P
- [x] T5.3 Rewriting P regions (`compiler.prewrite`)
- [x] T5.4 Lowering P regions: parse, remap, substitute
- [x] T5.5 `$ L` and `?(L)`
- [x] T5.6 `@(X)`
- [x] T5.7 Destination and subshell
- [x] T5.8 `$(L)` and `Ops.capture`
- [x] T5.9 Effect rule and display
- [x] T5.10 Errors at xoxo positions
- [x] T5.11 M5 end to end

Lessons from M1–M3 that apply here: the scanner already handles every P form (M2): if a
task seems to need a scanner change, stop and report; the parser trusts the frames
(where `$ ` is legal, where a header ends) and does not re-derive them; tables over
token kinds (`_REDIRECTS`, `_JOINS` in the parser) keep the grammar readable; every
compile path keeps the property of T4.0 ("compiles or raises `XoxoSyntaxError`"), and
each task adds its fragments to it; a "not implemented yet" example in a test must be a
construct outside the MVP (`?>`, `{a,b}`); e2e only where a real process or terminal is
needed (A§15). Out of M5 and still "not implemented yet": value pipes, `&&`/`||`,
groups, `&`, captures (M6). Failure rules are M6: every U statement stays unchecked, as at the
interactive top level, except that `$(…)` raises (decision 18) from T5.8. Completion
already handles `$(…)`, `@(…)`, `$?` (contexts, the paths marker, carapace not asked
about such a word): M5 changes no completion rule; `$X = …` and `$EDITOR = "vim"`
statements are P, which the "second word" quoting already covers (A§13.6).

### T5.0 M4 review fixes

- **Concern**: the defects found in the M4 review, and two routing gaps the review
  counts as M4 scope (A§13.3 as updated: fixes 2 and 3).
- **Files**: as listed per fix, with their tests.
- **Start**: M4.
- **Done**: each fix below, with the rows named; the four checks pass.
  0. Delete the empty file `f` at the repo root (added by the T4.0 commit).
  1. Tilde from the source, not the value (A§13.1, A§13.6). Today `rm -r \~/⇥`,
     `ls '~'/⇥` and `ls "~"/⇥` list `$HOME` and insert `~/name`, which then means the
     home directory: `paths._tilde_is_real` (`providers/paths.py:175-181`) and
     `quoting._word` (`quoting.py:93`) test the decoded prefix, where `\~` and `~`
     are the same. `contexts.py`: `Word.tilde` property (`raw.startswith("~")`);
     `CmdName` (`:26`), `Redir` (`:56`) and `EnvAssignVal` (`:67`) carry `word: Word`
     (the word typed so far; for `EnvAssignVal` the part after `=`) instead of the
     stored `raw` flag; `raw` (`word.value is None`) is a property on all four, and
     `CmdArg.word` is `argv[-1]` (`analyze.py:87, 138, 143, 152, 155, 170` build
     them). `_tilde_is_real` and `_word` use `ctx.word.tilde`. Rows in
     `test_paths.py` (`ls \~/`, `ls '~'/` list `./~`) and `test_quoting.py`
     (`ls \~/¦` + `inside` → `ls \~/inside `); the round trip's `TYPED`
     (`test_quoting.py:202-217`) gains `("\\~/", "~/")` and `("'~'/", "~/")`.
  2. One route, read from the word (A§13.3). `cat $HOME/.co⇥`, `vim $XDG_CONFIG_HOME/⇥`
     give only `carapace: not asked…` for every carapace command (`carapace.py:54-58`).
     `routes.py:43-69`: `ROUTES: dict[type[Context], Provider | None]`;
     `route(ctx, sources) -> Provider | None`; a `CmdArg` goes to the builtin spec of
     `argv[0]`, else to `PATHS` when `ctx.raw` or the prefix starts with a literal
     `~` (`not ctx.word.tilde`: carapace would read it as home), else carapace if
     listed, else `PATHS`. `engine.py:39-51` runs that one provider (no loop, no marker
     de-duplication). The carapace marker stays for an earlier word with a
     substitution. Rows in `test_routes.py` (F7 table gains `git $HOME/x¦`,
     `git \~/x¦`, `cd $HOME/¦`) and `test_engine.py`.
  3. Command names with a `/` (A§13.3): `./run⇥`, `~/bin/x⇥`, `.venv/bin/py⇥` complete
     nothing today. `routes.route`: a `CmdName` whose prefix contains `/` →
     `EXECUTABLES = partial(paths.provide, executables=True)` (directories, and files
     for which `os.access(entry.path, os.X_OK)`); `paths.provide` accepts `CmdName`.
     Rows in `test_paths.py`, `test_routes.py`, and `test_quoting.py` (`./a b` at a
     command → `'./a b' `).
  4. P2 hole (A§13.5): `providers/python.py:102-105` `_is_data_descriptor` calls
     `hasattr(type(obj), "__set__")`, which runs a metaclass `__getattr__` or
     `__getattribute__` of the descriptor's class (`@ a.d.⇥` with `d = D()`,
     `D(metaclass=M)`: `M.__getattr__('__set__')` ran). Look `__set__`/`__delete__` up
     in `_class_dict(k)` for `k` in `_mro(type(obj))`. Trap row: give `TrapDescriptor`
     the metaclass `TrapMeta` (`tests/completion/test_python_provider.py:147`).
  5. Threads and failures (A§10.6, A§13.7). `runtime/xonsh_backend.py:150-155`
     `command_names` under a module-level `threading.Lock` (xonsh's `update_cache`
     records the new mtimes and alias checksum before it builds the new dict: a Tab
     during the warm-up gets the old, empty one). `engine.py:54-66`: `warm_up()` runs
     the three steps in the calling thread, each in `contextlib.suppress(Exception)`
     (today an exception in the thread prints a traceback over the prompt); only
     `LazyCompleter` (`shell/completer.py:40-50`) starts a thread. `Engine.complete`
     (`engine.py:32-52`): one `try` around analysis, provider, rank and insertion; any
     exception → `Completions(markers=("completion failed: <type>: <msg>",))`. Rows:
     a raising `commands()` during `warm_up` (no exception, the next call works); a
     monkeypatched `analyze` that raises gives the marker; a second thread calling
     `command_names` while the first is inside xonsh's `update_cache` (monkeypatched to
     wait on an `Event` after a `$PATH` change) gets the new names, not the old dict
     (`tests/backend/test_xonsh_backend.py`).
  6. carapace's process (A§13.4): `providers/carapace.py:24-26, 70-79` run with
     `env=sources.child_env()` and `stdin=subprocess.DEVNULL`, the binary found with
     `shutil.which("carapace", path=<that env's PATH>)`; `executable`, `commands` and
     `provide` take `sources` (route already has them, fix 2). New
     `Sources.child_env() -> Mapping[str, str]` (`completion/sources.py`):
     `SessionSources` gives `{name: backend.env_str(name)}` for every set name;
     `FakeSources` its env. Rows over `fake_carapace.py`: a variable set in the
     sources reaches the script; the script reads stdin and gets EOF at once.
  7. F2 (A§13.8): `quoting.py:121` `_bare` returns `("", name)` at once when
     `name` has none of `_SPECIAL | _SPECIAL_AT_START | _NO_BACKSLASH | {"@", "="}`
     (`frozenset.isdisjoint`); measured on 5.3k commands, empty prefix: 26 → 18 ms
     median, 33 → 24 ms p95. `quoting.py:104-106` (`_finish`): drop the dead
     `cand.nospace` test after the early return. The round trip covers the fast path.
  8. `paths._decode_source` (`providers/paths.py:131-135`) drops the backslash of an
     unquoted `\c` for any `c`, while the scanner keeps `\b` (decision 14). Move
     `scan_u._ESCAPABLE` (`syntax/scan_u.py:18`) to `syntax/tokens.py` as
     `U_ESCAPABLE`, used by both. Row: `nocmd \b$X/` lists `\b<value of X>/`.
- **Refs**: A§10.6, A§13, completion study §1.1 (P2, P4, P7), §1.2 (F2).
- **Pitfalls**: fix 1 before fix 2 (the route reads `word.tilde`); the `${X:-¦` case
  (`analyze.py:182`) builds a `CmdArg` whose `argv[-1]` is the whole word: leave it
  (M7); keep `analyze` free of runtime reads (the new fields are text).

### T5.1 Positions: `PosMap` and byte columns

- **Concern**: rewritten-text positions back to source positions (A§9.2, E5).
- **Files**: `src/xoxo/compiler/posmap.py`, `src/xoxo/syntax/source.py`
  (`offset_of_utf8`), `tests/compiler/test_posmap.py`, `tests/syntax/test_source.py`.
- **Start**: T5.0.
- **Done**: a `PosMap` built while text is emitted (`copy(src_start, text)`, same
  length; `replace(src_span, new_text)`); `to_source(offset, *, end=False)` (inside a
  replaced piece: the piece's source start, or its source end for an end position);
  `remap(tree, posmap, rewritten, src)` moves every node's `lineno`, `col_offset`,
  `end_lineno`, `end_col_offset` from the rewritten text to the source (UTF-8 byte
  columns on both sides); `map_syntax_error(error, posmap, rewritten, src, names) ->
  XoxoSyntaxError` (placeholder names in the message replaced by the hole's source
  text). `SourceFile.offset_of_utf8(line, col)` inverts `utf8_col`. Rows: a copy-only
  map is the identity; a placeholder shorter and one longer than its hole; a hole over
  two lines replaced by a one-line name (later lines move up); a dropped `@ ` at a
  line start; multibyte text before and after a hole (`é = $X`); an end position at
  the end of a replaced piece; a `SyntaxError` on a multibyte line.
- **Refs**: A§9.2, A§11, E5.
- **Pitfalls**: `SyntaxError.offset`/`end_offset` are 1-based character columns, AST
  columns 0-based UTF-8 bytes; `end_offset` may be 0 or `None` (one character);
  nodes without positions (`arguments`, `comprehension`, contexts) are skipped, and
  end positions may be `None`; index line starts once per text, not per node.

### T5.2 Parser: Python statements, `$NAME` and `$?` in P

- **Concern**: P text in the AST: the module region's pieces and its simplest holes.
- **Files**: `src/xoxo/syntax/parser.py`, `src/xoxo/syntax/sexpr.py`,
  `tests/syntax/test_parser.py`.
- **Start**: T5.0.
- **Done**: a `STMT_P` statement contributes its source text to the module region up
  to its end (A§8); P tokens (`PY`, `PY_STR`, `PY_OPEN`/`PY_CLOSE`, `INDENT`,
  `NEWLINE`, `CONT`, `COMMENT`, `HEADER_COLON`, `DECORATOR_AT`) are text; `VAR` in P →
  `Hole(EnvRef)`, `STATUS` in P → `Hole(StatusRef)`, also inside f-string fields
  (`f"{$HOME}/x"` scans as `PY_STR VAR PY_STR`); `OPEN_P` at a statement start and
  `FILE_DEFAULT_P` are dropped (the text pieces split around them); a U statement
  after a `HEADER_COLON` or on an indented line (`STMT_U OPEN_U`) is a hole like a
  top-level one, its span starting at the `$`. One reader collects P pieces until a
  given closing token, so that T5.6 reuses it for `@(…)`. `OPEN_U` and `RESULT_OPEN`
  in P, `SUBST_OPEN`, `PSUBST_OPEN` stay "not implemented yet" (T5.5–T5.8); the
  lowering keeps rejecting P text until T5.4. `sexpr` renders `EnvRef` as `$NAME` and
  `StatusRef` as `$?`. Rows: `x = 5`, `@ x = 1`, `import json`, `$EDITOR = "vim"`,
  `del $X`, `print($HOME, $?)`, `@ y = f"{$HOME}/x"`, `@@⏎x = ls`, `$ type ls`, a
  `for` block holding `$ echo a` on its second line, `for f in xs: $ echo a`, a
  decorator line before a `def`, comments and blank lines inside a block.
- **Refs**: A§6.2, A§7.3, A§8, S§2, S§6.1.
- **Pitfalls**: text pieces are exact source slices (A§6.2): never re-emit text from
  token values; the text between holes must be Python once each hole is a name (the
  `$ ` belongs to its hole); `STMT_U` has zero width, so a hole's span starts at its
  first real token.

### T5.3 Rewriting P regions (`compiler.prewrite`)

- **Concern**: a `PRegion` to Python text with placeholders, and its `PosMap`; nothing
  is parsed.
- **Files**: `src/xoxo/compiler/prewrite.py`, `tests/compiler/test_prewrite.py`.
- **Start**: T5.1, T5.2.
- **Done**: `rewrite(region, src, names) -> Rewritten(text, holes, posmap)`: text
  pieces copied, each hole replaced by `__xh{n}__` with `n` from `names` (one counter
  per compilation, shared by nested regions), the `holes` dict keyed by placeholder;
  an `expr` region wrapped in `(`…`)` (A§9.2). The value-pipe rows of A§9.2 are M6 (the
  parser still rejects those tokens). Rows: text, holes and posmap for `x = $HOME`,
  `print($?)`, `@ x = 1` (dropped sigil), a U statement in a block, a hole spanning a
  continuation line, an `expr` region holding a newline.
- **Refs**: A§9.2.
- **Pitfalls**: a pure function of its input (no parsing, no AST); placeholders must
  not collide with user names (`__xh` is reserved; say so in the module docstring).

### T5.4 Lowering P regions: parse, remap, substitute

- **Concern**: the module region through `ast.parse`, with U statements, `$NAME` and
  `$?` substituted.
- **Files**: `src/xoxo/compiler/lower.py`, `src/xoxo/compiler/__init__.py`,
  `tests/compiler/test_lowering.py`, `tests/compiler/test_positions.py`.
- **Start**: T5.3.
- **Done**: `lower_module` rewrites the module region, `ast.parse(mode="exec")`, remaps
  (T5.1), then substitutes (A§9.2): a U statement's placeholder `Expr` takes the M3
  lowering (`O.run(…)`), `EnvRef` → `O.env['NAME']` in the placeholder's context,
  `StatusRef` → `O.last()`; a load-only hole in a store or `del` position, and any
  placeholder left after substitution, is an ERROR at the hole. `compile_xoxo` turns
  `SyntaxError` from `ast.parse` (mapped) and from `compile()` (already in source
  positions, A§9.1) into `XoxoSyntaxError`. Golden rows: `x = 5`, `@ x = 1`,
  `$EDITOR = "vim"` → `O.env['EDITOR'] = 'vim'`, `$X += 'a'`, `del $X`,
  `print($HOME, $?)`, `@ y = f"{$HOME}/x"`, `import json` then a U statement, a `for`
  block with a `$ ` statement, every M1–M3 row unchanged. Error rows: `$? = 1`,
  `f($X=1)`, `def f($X): pass`, `x = (1 +` (position mapped), `return 1` at top level
  (compile-time error), a syntax error after a multibyte hole. Exec rows over
  FakeBackend: `@ x = 1` then `print(x)`; `$X = 'a'` then `echo $X` passes `a`.
  `test_positions.py`: a `NameError` on `y = undefined_é` (second line, after a U
  statement and a hole) has `co_positions()` at the source span of `undefined_é`.
- **Refs**: A§9.1, A§9.2, A§9.4 (`$NAME`, `$?`), A§11, E5.
- **Pitfalls**: remap before substituting (A§9.2); an unset `$NAME` read raises
  whatever `XSH.env` raises (a `KeyError`): test the message, it is what users see;
  no fast path for modules made only of U statements (one code path; execution speed
  is not a goal); `interactive` still changes nothing here (T5.9).

### T5.5 `$ L` and `?(L)`

- **Concern**: the two forms that give P the `Result` of a U list.
- **Files**: `src/xoxo/syntax/parser.py`, `src/xoxo/syntax/sexpr.py`,
  `src/xoxo/compiler/lower.py`, `tests/syntax/test_parser.py`,
  `tests/compiler/test_lowering.py`, `tests/e2e/test_scripts.py`.
- **Start**: T5.4.
- **Done**: `OPEN_U` in P → `Hole(UList(context="open"))` up to the end of its U
  frame (header colon, statement end, the `)` of an enclosing form);
  `RESULT_OPEN … CLOSE` → `Hole(ResultForm)`; both lower to the list's `O.run(…)`
  (one pipeline until M6). `?(a; b)` and `?(a⏎b)` are errors (A§8). Golden rows:
  `if $ git diff --quiet: print("clean")`, `while not $ ping -c1 -W1 h > /dev/null:
  time.sleep(1)`, `ok = ?(git diff --quiet)`, `return $ make` in a `def`,
  `if $ grep -q x f: y()`, `@ True and $ true`. Exec rows over FakeBackend:
  `if $ false: …` takes the `else`; `r = ?(ls)` holds the `Result`. One e2e script:
  `if $ test -d /: print("yes")`.
- **Refs**: A§6.2, A§7.4, A§9.4, S§4.1, S§7, decision 18.
- **Pitfalls**: `$ L` at a statement start is a U statement (T5.2), not this form;
  where `$ ` is legal is the scanner's decision (A§7.4); `?(…)` never raises.

### T5.6 `@(X)`

- **Concern**: Python values in words.
- **Files**: `src/xoxo/syntax/parser.py`, `src/xoxo/syntax/sexpr.py`,
  `src/xoxo/compiler/lower.py`, `tests/syntax/test_parser.py`,
  `tests/compiler/test_lowering.py`, `tests/runtime/test_ops.py`.
- **Start**: T5.4.
- **Done**: `PSUBST_OPEN … CLOSE` in a word → `PySubst(region)`, the region read by the
  P reader of T5.2 (holes inside: `@($HOME)`), lowered as an `expr` region (rewrite,
  `ast.parse(mode="eval")`, remap, substitute) into the part `("value", X)`, or
  `("scalar", X)` inside `"…"` (A§9.4). `@(list)` in command position needs nothing
  more (`Ops.cmd` flattens); `@(x)` alone as a top-level U statement is an ERROR with
  hints `$ @(x)` / `@ x` (decision 34). Golden rows: `git commit -m @(f"wip {n}")`,
  `echo "Hello $USER, you have @(len(todo)) items"` (A§9.6), `@(build) clean`,
  `wc -l @(f)`, `echo @(names).txt`, `echo @($HOME)`, `echo @(⏎  x)`, `@(x)` (error),
  `@(x = 1)` (mapped syntax error). Exec rows over FakeBackend: a list multiplies the
  word, a list inside `"…"` is an `ExpansionError`, `@([])` alone → "the command
  expands to no word", a `Path` and an `int` become strings.
- **Refs**: A§6.2, A§9.2, A§9.4, S§3.4, S§5.1, S§8.1, decisions 14, 34.
- **Pitfalls**: the placeholder counter is the compilation's (T5.3); `:=` in `@(…)` of
  a top-level command is legal Python and binds in the module (only `$(…)` bodies
  forbid it, T5.8); `@(…)` holes are evaluated when the word is, left to right
  (decision 29).

### T5.7 Destination and subshell

- **Concern**: the runtime pieces of `$(L)` (A§10.3); groups reuse them in M6.
- **Files**: `src/xoxo/runtime/streams.py` (`destination`),
  `src/xoxo/runtime/subshell.py`, `tests/runtime/test_destination.py`,
  `tests/runtime/test_subshell.py`, `tests/fakes.py`.
- **Start**: T5.0.
- **Done**: `destination({fd: path})` (a context manager: flush, `saved = os.dup(fd)`,
  open the target, `os.dup2` onto `fd`, and on exit flush, restore, close; nested
  uses restore in order; restored on exceptions). `subshell(backend)` (a context
  manager: snapshot cwd, env, dirstack and umask; restore all on exit, also on an
  exception or `SystemExit`). Rows with real children (`sh -c 'echo x'`) and `print`
  under `destination({1: tmp})`, fd 1 restored afterwards, a nested swap, fd 2;
  subshell rows: `backend.chdir` restored, a changed and an added variable, a
  `pushd`, the umask, restore after an exception. FakeBackend gains whatever env and
  dirstack behaviour these rows need.
- **Refs**: A§10.3, A§10.5, A§14, E4, E7, decisions 3, 42.
- **Pitfalls**: flush `sys.stdout` and `sys.stderr` at every swap (E4); pytest
  captures fd 1 itself: assert on the target file, not on `capfd`; the saved fd from
  `os.dup` is not inheritable, the `dup2` target is (children must inherit it);
  restore the environment in place through `backend.env` (delete added keys, reset
  changed ones), never by replacing the mapping: xonsh holds references to it; copy
  values (`$PATH` is a mutable list).

### T5.8 `$(L)` and `Ops.capture`

- **Concern**: command substitution, in words and in P.
- **Files**: `src/xoxo/syntax/parser.py`, `src/xoxo/syntax/sexpr.py`,
  `src/xoxo/compiler/lower.py`, `src/xoxo/compiler/abi.py`,
  `src/xoxo/compiler/checks.py`, `src/xoxo/runtime/ops.py`, `tests/fakes.py`,
  parser/lowering/ops tests, `tests/compiler/test_checks.py`,
  `tests/e2e/test_scripts.py`, and the three tests below.
- **Start**: T5.6, T5.7.
- **Done**: `SUBST_OPEN … CLOSE` → `Capture(body)` (lists separated by `SEMI`), as a
  word part (`("value", …)`, `("scalar", …)` in `"…"`) and in P (`Hole(Capture)`);
  lowered to `O.capture(lambda: A, lambda: B…)` (A§9.4). `Ops.capture(*thunks)` per
  A§10.3: inside `subshell` and `destination({1: tmp})`, the value of the last thunk;
  a `Result` that failed → `CommandError(result)` (decision 18), else
  `strip_text(decode(tmp))`; a `SystemExit` from `exit` inside → a `Result` with
  that status (so `$(exit 3)` raises); any other value unchanged (value pipes, M6).
  `checks`: `await`, `yield`, `yield from`, `:=` inside a `$(…)` body are compile
  errors "not supported inside `$(…)` yet" (decision 26). Golden rows:
  `n = $(git rev-list --count HEAD)`, `echo $(date)`,
  `echo "$(git log -1 --format="%h")"`, `x = $(a; b)`, `echo $(echo $(echo a))`,
  `echo $(echo @(x := 1))` (error). Ops rows: value
  stripped, failure raises with the `Result`, `$(exit 3)`, cwd restored after
  `$(cd /tmp)`. e2e (one script): `echo $(echo a b)` prints `a b` (one argument),
  `n = $(printf '3\n\n')` then `print(n * 2)` prints `33`. The three tests that use
  `$(x)` as "not implemented yet" (`tests/e2e/test_repl.py`,
  `tests/shell/test_execute.py`, `tests/test_cli.py`) switch to `echo {a,b}`; the
  REPL continuation test keeps a real two-line `$(…)`. The insertion round trip
  (`tests/completion/test_quoting.py`, `PLACES`) gains a place inside a capture:
  `echo $(cat ¦)`, read back from the inner command.
- **Refs**: A§9.4, A§10.1, A§10.3, S§4.1, S§4.4, S§5.2, S§8.1, S§8.2, decisions 18,
  22, 26, 27.
- **Pitfalls**: FakeBackend writes nothing to fd 1, so give it scripted stdout written
  to the current fd 1 (the swapped one) for commands without an `out` target; the
  capture runs while the outer words are expanded, before the outer pipeline starts
  (decision 29, and A§10.1: its temp files are its own); a `$(…)` inside a class body
  does not see the class's names (A§9.4): one row documents it.

### T5.9 Effect rule and display

- **Concern**: what a P expression statement may be, and what the REPL shows.
- **Files**: `src/xoxo/compiler/checks.py`, `src/xoxo/compiler/lower.py`,
  `src/xoxo/compiler/abi.py` (`DISPLAY`), `src/xoxo/runtime/ops.py` (`display`),
  `tests/compiler/test_checks.py`, `tests/compiler/test_lowering.py`,
  `tests/e2e/test_repl.py`.
- **Start**: T5.8.
- **Done**: with `interactive=True`, a P expression statement in the module body is
  `O.display(expr)` (`sys.displayhook`, A§10.1); everywhere else (blocks, function
  bodies, `interactive=False`) `checks.check_effect` per A§9.5: a call, `await`,
  `yield`, a U form (`$ L`, `?(…)`), a string or `...`; anything else, a bare `$(…)`
  included, is a compile error at the statement with hint "prefix with `$ ` to run it
  as a command". U statements are unchanged. Rows: `@ 1 + 1` (interactive: shows `2`;
  script: error), `make`, `ls -la`, `wc -l @(f)` in a block (errors), `f()`, `"doc"`,
  `...`, `?(ls)` in a block (fine), `$(ls)` alone in a block (error), `@ None` (shows
  nothing), `@ True and $ true` (shows `<rc=0>`, S§9.3). REPL e2e: `@ 1 + 1⏎` prints
  `2`.
- **Refs**: A§9.5, A§10.1, S§2, S§9.3, decision 21.
- **Pitfalls**: "interactive top level" is the module body of a REPL entry, never a
  block's body; display of value pipes and lists is M6.

### T5.10 Errors at xoxo positions

- **Concern**: runtime errors reported at the xoxo source (A§11).
- **Files**: `src/xoxo/compiler/__init__.py` (`source_of`), `src/xoxo/shell/errors.py`,
  `src/xoxo/shell/execute.py`, `src/xoxo/syntax/diagnostics.py`,
  `tests/shell/test_errors.py`, `tests/compiler/test_positions.py`,
  `tests/e2e/test_scripts.py`.
- **Start**: T5.9.
- **Done**: `compile_xoxo` registers each `SourceFile` (A§9.1); `report(exc, *,
  interactive)`: `ExpansionError`/`RedirectError` → `xoxo: <message>` plus the source
  line and carets of the innermost frame whose file is a registered xoxo source (its
  `co_positions()` at `tb_lasti`); `CommandError` → one line `xoxo: make -j8: exit
  status 2` at the interactive top level, with line and carets elsewhere; other
  exceptions → the trimmed traceback (Python draws its own carets from the remapped
  positions: check it). One caret renderer for these and `XoxoSyntaxError.render`.
  Rows: unset `$NOPE` in a word (carets under the word), no glob match, a redirect
  to a missing directory, `x = $(false)` in a script, a `NameError` inside a function
  called from a later line (two xoxo frames), the E5 scenario without value pipes:
  `x = $(echo a) + undefined_é` with the caret under `undefined_é`.
- **Refs**: A§9.1, A§11, E5.
- **Pitfalls**: `co_positions()` columns are UTF-8 bytes
  (`SourceFile.offset_of_utf8`); positions may be `None` (fall back to the line); the
  innermost frame is inside `xoxo/runtime`, the one to show is the innermost xoxo
  source frame.

### T5.11 M5 end to end

- **Concern**: the M5 exit check.
- **Files**: `tests/e2e/test_scripts.py`, `tests/e2e/test_repl.py`,
  `tests/compiler/test_lowering.py`, `tests/cases.py`.
- **Start**: T5.10.
- **Done**: golden rows for every SPEC §14 line within M5 (`$ type ls`,
  `git commit -m @(f"wip {n}")`, `echo "Hello $USER, you have @(len(todo)) items"`,
  `for f in Path("src").rglob("*.py"): $ wc -l @(f)`, `if $ git diff --quiet:
  print("clean")`, `while not $ ping -c1 -W1 @(host) > /dev/null: time.sleep(1)`) and
  the A§9.6 examples without value pipes or lists; one `xoxo FILE` e2e run executes
  the runnable ones with `PATH` stand-ins, plus `@ x = 1`, a block holding `$ cmd`,
  and `n = $(git rev-list --count HEAD)`; REPL e2e: `@ answer = 42⏎` then `@ ans⇥`
  inserts `answer` (M4's Python provider over the live namespace). Lines that need
  `|>`, `&&`, `?>` or groups stay for M6.
- **Refs**: S§14, A§9.6, M5 exit criteria.

### M5 review (outcome)

Accepted with fixes. 2825 tests (50 s), `-m perf` 21/21, ruff and mypy strict pass. The
whole suite also passes on Python 3.12.16 and 3.13.18 (the position and caret tests are
not gated by version; only the t-string rows of `test_pylex.py` are), and the error
reports of the E5 scenario, a failed `$(…)` in a function and an unset variable are the
same on 3.12, 3.13 and 3.14: 3.12 support stands (decision 6). The design held: one
reader of P pieces serves the module and `@(…)`; positions move to the source before
the holes are substituted, so each hole carries its own span and Python draws its own
carets on the xoxo line (E5 reproduced); the effect and display rules match decisions
18 and 21; `$(…)` restores cwd, environment, dirstack and umask and turns `exit` into a
status. Deviations accepted and in ARCHITECTURE.md: `Text` pieces with spans (A§6.2),
`rewrite` without `src`, `compiler/lower_u.py` with a callback for `@(X)` (A§5.3), one
`_region` reader and "empty statement" (A§8), the two scanner fixes (A§7.3), the T5.0
extras (keyword-named commands quoted, A§13.6), `report(exc, *, interactive)` and the
shared `location_lines` (A§11). Defects (T6.0): a comment inside `?(…)`, or on its own
line between the lists of `$(…)`, is a syntax error; `f"{$HOME=}"` prints the
placeholder (`__xh0__='/h'`); the subshell deep-copies the whole environment (9.3 ms per
`$(…)` on xonsh's 277 variables, and `PROMPT_FIELDS` cannot be copied); `echo @()` runs
`echo` with no argument (the wrapping parentheses make an empty tuple); the caret finder
skips a frame whose instruction has no position instead of using its line; three small
duplications. Ruled: the one-line `CommandError` rule at the prompt reads `co_name ==
"<module>"`, so a failure inside a nested `$(…)` (a lambda) at the prompt gets carets:
accepted (A§11). A user name `__xh0__` would be taken for a placeholder: reserved by the
docs; a diagnostic can wait (M7).

Lessons: a rewriting that adds text (the parentheses of an `expr` region) can make legal
what the user did not write: test the empty form of every bracket; anything Python
copies from the source text into a value (`f"{x=}"`) shows the rewritten text; a
snapshot measured on FakeBackend's five variables says nothing about xonsh's 277:
measure state copies on the real backend; a version claim needs a run on that version
(Conventions now say how).


## M6 — Chains and semantics

- [x] T6.0 M5 review fixes
- [x] T6.1 Lists: `&&`, `||` and `@ X`
- [x] T6.2 Failure rules: `O.check` and statement wrapping
- [x] T6.3 Destination with redirections and `Ops.subshell`
- [x] T6.4 Groups
- [x] T6.5 Value pipes: parsing and rewriting
- [x] T6.6 Value pipes: lowering `|>`
- [x] T6.7 `<|` and `|$`
- [x] T6.8 Capture forms: syntax (`![…]`, `!(…)`, flags)
- [x] T6.9 Capture forms: lowering and runtime (`O.result`, `$(` flags)
- [x] T6.10 Background: `p &`, `!(p)`, `Job`
- [x] T6.11 M6 end to end

Lessons from M5 that apply here: the scanner already emits every M6 token (check with
`xoxo --dump tokens -c '…'`): if a task seems to need a scanner change, stop and report,
and after any scanner change run the rule-1, statement-start and scan-cache properties
with extra seeds (`--hypothesis-seed=1` to `6`). In the parser, `_ulist` (to become
`_list`) is where operands, `@ X` tails and groups attach, and `_PIPELINE_ENDS` /
`_NOT_IMPLEMENTED` say what is still refused: each task removes its own rows and no
other. In the compiler, `_Substitution.visit_Expr` (`lower.py`) and `ULowering.ulist`
are where display, the effect rule, `O.check` and the interactive/script split are
decided; nothing else may test `interactive`. `Ops.capture` already turns `SystemExit`
into a status and passes a non-`Result` value through; decision 57 removes that (T6.9).
FakeBackend writes a command's scripted stdout to the live fd 1 when it has no `out`
target, so captures and group redirections can be tested without processes. Lowering
stays one code path per form (no fast paths: execution speed is not a goal); every new
compile path joins the "compiles or raises `XoxoSyntaxError`" property. Still "not
implemented yet" after M6: `{a,b}`, `! ( … )`, `&` on lists and groups (decision 8).

Specified on 2026-11-17, not implemented, for the M6 review to put in its fix task:
decisions 41 (call at statement start is P), 51 (`CommandError` base class), 52
(reserved xonsh forms), 53 (mode after `;`), 54 (`.returncode`, `.pipestatus`; about 15
uses in `src/`), 55 (`$LAST_RETURN_CODE`), 58 (decorator aliases), 59 (`~` after `=`),
60 (prompt), 61 (named redirections). Do not implement them in M6 tasks. Decision 57
(capture forms) **is** M6: T6.5 adds its "ends in U" check, T6.8–T6.10 implement the rest
(rewritten on 2026-11-17; they replace the former "target-less captures" and
"`?(p &)`" tasks).

### T6.0 M5 review fixes

- **Concern**: the defects found in the M5 review.
- **Files**: as listed per fix, with their tests.
- **Start**: M5.
- **Done**: each fix below, with the rows named; the four checks pass.
  1. Comments between lists (A§8). `x = ?(ls # c⏎)` gives "unclosed `?(`",
     `x = ?(ls⏎# c⏎)` "`?(…)` holds one list", `x = $(ls⏎# c⏎b)` "missing command":
     `_result_form` (`parser.py:235-255`) never skips a `COMMENT`, and `_capture`
     (`:417-437`) skips one only right after a list (a comment line scans as
     `COMMENT CONT`, with no `SEMI`). One reader `_lists(opener, context) ->
     tuple[UList, ...]` that skips `COMMENT` and `SEMI` tokens between lists and stops
     at `CLOSE` ("unclosed `$(`" / "missing command" as today); `_capture` builds its
     `Capture` from it, `_result_form` adds the "holds one list" check (more than one
     list); groups reuse it (T6.4). Rows in `test_parser.py`: the three inputs above,
     `x = $(# c⏎ls)`, `x = ?(⏎ls⏎)`.
  2. Debug f-strings (A§9.2). `@ print(f"{$HOME=}")` prints `__xh0__='/h'`: Python
     copies the source text of `{x=}` into a `Constant` of the `JoinedStr`, here the
     rewritten text. `_Substitution.visit_JoinedStr` (`lower.py:120-173`): in each `str`
     `Constant` of `values`, replace this region's placeholder names by their holes'
     source text. Rows: `f"{$HOME=}"` gives `$HOME='/h'`, `f"{$? = }"` gives
     `$? = <rc=0>`, `f"x {y}"` is unchanged.
  3. Subshell snapshot (A§10.3). `subshell.py:26, 39-44` deep-copies every variable:
     9.3 ms per `$(…)` on xonsh's environment (277 names, mean of 100 calls), and
     `PROMPT_FIELDS` cannot be deep-copied (kept by reference). Copy with `copy.copy`
     the values that are a `MutableSequence`, `MutableMapping` or `MutableSet` (`$PATH`
     is an `EnvPath`), keep the others by reference (strings, numbers, paths), keep the
     `try` for a container whose copy fails. Rows in `test_subshell.py`: a dict value
     changed in place is restored; the xonsh row (`:100`) also undoes
     `$PATH.append(…)`. Put the time measured after the change in the commit body (no
     perf test).
  4. `@()` (A§8). `echo @()` runs `echo` alone: the region is wrapped in `(`…`)`
     (A§9.2) and `()` is an empty tuple. `_py_subst` (`parser.py:439-446`): a region with
     no token but newlines, comments and blanks is an ERROR "empty `@()`" at the form.
     Rows: `echo @()`, `echo @( )`, `echo @(⏎)`; `echo @(())` stays legal (an explicit
     empty tuple: no argument, S§8.1).
  5. Caret finder (A§11). `errors.py:79-83` skips a frame whose instruction has no
     position (`line is None`: `continue`), and builds `list(co_positions())` to index it
     with `tb_lasti // 2`, which is `-1` when `tb_lasti` is `-1` (the `traceback` module
     guards that case). Read the entry with `next(itertools.islice(code.co_positions(),
     lasti // 2, None))` when `lasti >= 0`; otherwise, or when its line is `None`, use
     `entry.tb_lineno` and the whole line. Row: a `types.TracebackType(None, frame, -1,
     2)` over a frame of compiled xoxo code gives line 2, whole.
  6. One placeholder pattern. `posmap.py:123` and `lower.py:38` each compile
     `__xh\d+__`, `prewrite.PLACEHOLDER` formats it. `prewrite` exports
     `PLACEHOLDER_RE`, which `lower` imports; `map_syntax_error` (`posmap.py:126-143`)
     replaces the keys of `names` with `str.replace` (a name ends in `__`, so `__xh1__`
     is not inside `__xh10__`) and needs no pattern.
  7. One exit status. `shell/execute.py:12-15` `exit_code` and `runtime/ops.py:86-89`
     `_exit_status` are the same function: keep `runtime.convert.exit_status`, used by
     `Ops`, `shell.repl`, `cli` and the tests of `test_execute.py`.
  8. `parser.py:68-70` `_NO_STATEMENT` is unused while `_empty_statement` (`:195-205`)
     spells the same set again: use the constant.
  9. `tests/shell/test_errors.py:14-26`: `run` returns `(status, [])`; return the
     status.
- **Refs**: A§8, A§9.2, A§10.3, A§11.
- **Pitfalls**: fix 1 is the list reader that groups reuse: give it the opener (for the
  messages) and the context, nothing group-specific; fix 2: run its rows on 3.12 too
  (Conventions), the f-string AST changed in 3.12.

### T6.1 Lists: `&&`, `||` and `@ X`

- **Concern**: U lists of pipelines, in every list context (A§8 grammar).
- **Files**: `src/xoxo/syntax/parser.py`, `src/xoxo/syntax/sexpr.py`,
  `src/xoxo/compiler/lower_u.py`, `tests/syntax/test_parser.py`,
  `tests/compiler/test_lowering.py`.
- **Start**: T6.0.
- **Done**: `_list(opener, context)` replaces `_ulist` (`parser.py:464-474`): an operand
  (`_pipeline`), then while `AND_AND`/`OR_OR`: after the operator, `OPEN_P` starts the
  tail `@ X`, a `PRegion(kind="expr")` read by `_region` up to the end of the list, which
  must be the last operand (ERROR "`@ X` must be the last operand", hint `if`); anything
  else is another operand. `_region` takes a set of ender tokens instead of one
  `closer` (`_PIPELINE_ENDS` plus `AND_AND`, `OR_OR`, `AMP` for a tail).
  `_statement`, `_open_form` and `_lists` call `_list`; the "`@(…)` alone" check
  (decision 34) stays for a list of one operand. `sexpr`: `(and A B)`, `(or A B)`
  folded left, the tail as its region. `ULowering.ulist` (`lower_u.py:64-68`): operands
  folded left into `BoolOp` (`a || b && c` → `(A or B) and C`, decision 10); the tail
  through the `expression` callback. Remove `AND_AND`, `OR_OR` from `_NOT_IMPLEMENTED`.
  Golden rows: `test -d build || mkdir build && cd build` (unchecked until T6.2),
  `make && @ notify()`, `a && b || c && d`, `x = $(cd /tmp && pwd)`, `r = ?(a || b)`,
  `if $ a && b: x()`, `root = $(cd @(d) && git rev-parse --show-toplevel)` (S§14).
  Error rows: `a &&` at the end of a script ("missing command after `&&`"),
  `&& a`, `a && @ x && b`. Exec rows over FakeBackend: `false && echo x` starts one
  command, `false || echo x` two; `$?` after `false && b` is `false`'s;
  `?(true && @ 5)` is `5`.
- **Refs**: A§6.2, A§8, A§9.4, S§3.1, S§4.1, decisions 7, 9, 10, 22.
- **Pitfalls**: bash precedence: `&&` and `||` are equal and left associative, unlike
  Python's `and`/`or`; a `BoolOp` keeps the value of the operand that decided
  (`false || false` is the second `Result`), which is what `?(…)` returns; the
  operand-ends-in-U check (O-IJ) needs value pipes and comes with T6.5; nothing raises
  until T6.2.

### T6.2 Failure rules: `O.check` and statement wrapping

- **Concern**: when a failed command raises (decision 18, A§9.5).
- **Files**: `src/xoxo/compiler/abi.py`, `src/xoxo/compiler/lower.py`,
  `src/xoxo/compiler/lower_u.py`, `src/xoxo/runtime/ops.py`,
  `src/xoxo/shell/execute.py`, `tests/compiler/test_lowering.py`,
  `tests/runtime/test_ops.py`, `tests/shell/test_errors.py`,
  `tests/shell/test_execute.py`, `tests/e2e/test_scripts.py`.
- **Start**: T6.1.
- **Done**: `Ops.check(value)`: `value`, or `CommandError` when it is a failed `Result`
  (`abi.CHECK`). `ULowering.ulist(node, *, checked)`: a checked list wraps its last
  operand, `A and O.check(B)`, a lone pipeline `O.check(P)`; never a tail `@ X` or a
  lone `! p`. `_Substitution.visit_Expr` passes `checked` for a U statement outside the
  interactive top level (A§9.5); `$ L` as a value, `?(…)` and the lists of `$(…)` are
  never checked. `run_source` returns `CommandError.result.rc` for a failed command
  (decision 49), 1 for other errors. Golden rows: A§9.6 `test -d build || mkdir build
  && cd build (script)` and the `for … $ wc -l @(f)` row; `make` at the interactive top
  level (unchanged); a `def` body holding `make` compiled with `interactive=True`
  (wrapped); `if $ make: …`, `x = ?(make)`, `! true` in a script (not wrapped). Exec
  rows: a script `false⏎echo after` stops at `false` with `xoxo: false: exit status 1`
  under the line and carets, and status 1; `make` scripted to 2 gives status 2;
  `false || true` and `false && x` do not raise; at the interactive top level `false`
  sets `$?` and prints nothing.
- **Refs**: A§9.5, A§10.1, A§11, S§9.2, decisions 18, 30, 49.
- **Pitfalls**: "interactive top level" is the module body of a REPL entry only (a block
  typed at the prompt is checked); `xoxo -c` is a script (`cli.py:71`); command not
  found is rc 127 and raises in a script like any failure; `O.check` returns its
  argument unchanged so `$?` and the value stay what `run` made; the e2e tests that ran
  failing commands in scripts may now stop early: fix the scripts, not the rule.

### T6.3 Destination with redirections and `Ops.subshell`

- **Concern**: the runtime of groups (A§10.3, decision 23).
- **Files**: `src/xoxo/runtime/streams.py`, `src/xoxo/runtime/ops.py`,
  `src/xoxo/compiler/abi.py`, `tests/runtime/test_destination.py`,
  `tests/runtime/test_ops.py`, `tests/compiler/test_abi.py`.
- **Start**: T6.0.
- **Done**: `destination(redirects: Sequence[Redirect])` (`streams.py:76-96`) replaces
  the `{fd: path}` mapping: in the written order, `r` opens read-only onto 0, `w`
  truncates, `a` appends, `dup` is `os.dup2(target, fd)` of the current target; restore
  in reverse as today. `Ops.subshell(*thunks, redirects=())`: `here` redirects written
  to temp files first (as `run` does); then one private helper shared with `capture`
  (`ops.py:232-259`): the thunks in turn inside `subshell(backend)` and
  `destination(…)`, the value of the last, `SystemExit` → `Result(status, (status,),
  cmd="exit")`. `capture` passes `[Redirect(1, "w", tmp)]`. `abi.SUBSHELL`. Rows with
  real children (as T5.7): `>`, `>>`, `2>`, `&>` (`w` then `dup 2→1`), `<`,
  `> f 2>&1`, `2>&1 > f` (stderr stays: decision 50), `1>&2`. Ops rows over
  FakeBackend: `subshell` restores cwd after `cd`; `exit 3` inside gives `<rc=3>`
  without raising; the value of the last thunk; temp files removed after an error.
- **Refs**: A§10.1, A§10.3, S§3.3, S§4.4, decisions 3, 23, 28, 42, 50.
- **Pitfalls**: flush at both ends (E4); one fd may be named twice on a group
  (`&> f 2> g`: decision 46 is about xonsh's commands only): save each fd once and
  restore it to the original, not to an intermediate target; a target that cannot be
  opened is a `RedirectError` and restores what was swapped (existing row).

### T6.4 Groups

- **Concern**: `( L ; L … )` with redirections, as a pipeline's only element.
- **Files**: `src/xoxo/syntax/parser.py`, `src/xoxo/syntax/sexpr.py`,
  `src/xoxo/compiler/lower_u.py`, `tests/syntax/test_parser.py`,
  `tests/compiler/test_lowering.py`, `tests/e2e/test_scripts.py`.
- **Start**: T6.2, T6.3.
- **Done**: `GROUP_OPEN` where a command may start → `Group(_lists(…, "group"),
  redirects)`; redirections after the `)` are read as a command's (`_redirect`); the
  decision 46 refusals do not apply (xoxo swaps the fds itself). Checks (A§8): a group
  with another element in its pipeline (`(a; b) | c`, `a | (b)`) is an ERROR (S§3.2);
  `! ( … )` and a capture after a group are "not implemented yet"; `()` is "missing
  command". Lowering (`lower_u.py:99-101` today refuses it): a pipeline that is a group
  → `O.subshell(lambda: A, lambda: B, redirects=[O.redir(…), …])`; the group's lists are
  checked when the statement holding the group is (A§9.5: `(false; echo x)` in a script
  raises at `false`, like bash's `set -e` in a subshell). Remove `GROUP_OPEN` from
  `_NOT_IMPLEMENTED`. Golden rows: `(cd src && make)` (A§9.6, interactive and script),
  `(cd src; make) > log`, `(a; b) &> f`, `x = $( (cd /; pwd) )`,
  `if $ (cd x && make): y()`. Error rows: the three checks above. Exec rows over
  FakeBackend: `(cd /tmp)` then the cwd is unchanged; `(exit 3)` sets `$?` to 3 and
  the script goes on. e2e: `(cd / && pwd) > out` then `cat out` prints `/`, and the
  shell's own cwd has not moved.
- **Refs**: A§6.2, A§8, A§9.4, A§9.5, A§10.3, S§3.2, S§4.4, decisions 22, 23, 42.
- **Pitfalls**: inside the group a newline is `;` (decision 22); `( … ) &` is T6.10's
  error, not this task's; a group inside `$(…)` is a subshell in a subshell (each
  restores; nothing special).

### T6.5 Value pipes: parsing and rewriting

- **Concern**: chains in the xoxo AST and in the rewritten text; no lowering yet.
- **Files**: `src/xoxo/syntax/nodes.py` (`Pipe`, `Guard`), `src/xoxo/syntax/parser.py`,
  `src/xoxo/syntax/sexpr.py`, `src/xoxo/compiler/prewrite.py`,
  `src/xoxo/compiler/abi.py` (sentinel names), `tests/syntax/test_parser.py`,
  `tests/compiler/test_prewrite.py`.
- **Start**: T6.1.
- **Done**: pieces per A§6.2: `VPIPE`/`LPIPE` in P → `Pipe(span, op)`; `UPIPE` →
  `Pipe(span, "|$")` and `Hole(UPipeRHS(pipeline))` for the U pipeline after it (read
  by `_pipeline`, which now also ends at value-pipe tokens); a `PY_OPEN` whose bracket
  holds a `Pipe` at its own depth → `Guard` (the parser keeps a stack of open P
  brackets); a `Pipe` ending a line spans the newline and the next line's indentation
  (the next token's start). A list operand whose pipeline is followed by a value pipe is
  `PRegion(kind="expr")`: `Hole(UPipeline)` then the pieces `_region` reads up to the
  list's enders. Checks (A§8): an operand followed by `&&`/`||` must end in a U stage
  (pipeline, `x |$ p`, `p <| x`), else ERROR hint `if …:` / `and` (O-IJ); chained `<|`
  ERROR hint `x |> g |> f` (O-G); a pipeline given stdin twice (`x |$ a <| y`,
  `x |$ a < f`) ERROR. `prewrite` emits the rows of A§9.2 (`| __xoxo_vp__ |`,
  `| __xoxo_lp__ |`, `| __xoxo_up__ |` before the hole's placeholder,
  `__xoxo_it__.name` for a function side starting with `.name`, `__xoxo_paren__(`),
  each with its `PosMap` entry. Until T6.6 the substitution refuses a sentinel name
  ("`|>`: not implemented yet" at its `Pipe`). Parser rows (sexpr): `ls -la |>
  .splitlines() |> len`, `@ rows |> json.dumps |$ jq .`, `p <| x`, `@ f <| g(x)`,
  `@ (x |> f) | y`, `ls |>⏎    len`, `x = $(git log) |> len`, `make && x |$ p`;
  prewrite rows: text and `PosMap` for each, a `"|>"` inside a string untouched;
  error rows for the three checks, and for a fourth (decision 57): the last operand of a
  `$(…)` or `?(…)` list must end in U, so `x = $(git log |> len)` is an ERROR with hint
  `$(git log) |> len`.
- **Refs**: A§6.2, A§8, A§9.2, S§6.2, decisions 11, 12.
- **Pitfalls**: text pieces stay exact source slices: a sentinel is never searched for
  in text; `.name` only when the `.` is followed by an identifier start (`|> .5 * it`
  is a float); a P statement made only of Python with pipes (`@ rows |> f`) is a module
  region holding `Pipe` pieces, not a list; the region of an operand starts at the
  pipeline's hole, so its span starts at the first word.

### T6.6 Value pipes: lowering `|>`

- **Concern**: chains to calls (A§9.3).
- **Files**: `src/xoxo/compiler/vpipes.py` (new), `src/xoxo/compiler/lower.py`,
  `src/xoxo/compiler/checks.py` (`free_it`), `src/xoxo/compiler/abi.py` (`TEXT`),
  `src/xoxo/runtime/ops.py` (`text`), `tests/compiler/test_vpipes.py`,
  `tests/compiler/test_lowering.py`, `tests/compiler/test_checks.py`,
  `tests/compiler/test_positions.py`, `tests/runtime/test_ops.py`.
- **Start**: T6.2, T6.5.
- **Done**: `vpipes`: split the left spine of a `BitOr` at sentinel names (none: not a
  chain; a `__xoxo_paren__(…)` call is unwrapped and ends the spine, which keeps
  `(x |> f) | y` apart from `x |> (f | y)`), join the operands between two sentinels
  back with `|`, and fold per A§9.3 with a callback for a first stage that is a
  `Hole(UPipeline)` placeholder (`O.text(O.run(P, capture="out"))`, built by
  `ULowering`). `v |> f` → `F(V)`; `.m(…)` → `V.m(…)`; free `it` → `(lambda it: G)(V)`.
  `_Substitution.visit_BinOp` folds after visiting its children (inner chains first).
  `checks.free_it`; `check_function_side(stage, "a value pipe")` on each stage put in a
  lambda. `Ops.text(result)`: check, then `strip_text(result.out)`. Statement rules
  (A§9.5): a U statement whose operand is a chain ending in P is displayed at the
  interactive top level and unchecked elsewhere; the effect rule accepts a value pipe.
  Golden rows: `n = $(git rev-list --count HEAD) |> int` and `ls -la |> .splitlines()
  |> len (interactive)` (A§9.6), `rm @($(fd -e pyc).splitlines())` (S§14),
  `@ x |> f(it, 1)`, `@ x |> (lambda v: v)`, `@ x |> g |> f`, `@ y = x |> len > 3`
  (a `Compare`), `@ y = not x |> f`, `@ y = x |> f if c else g`, `@ (x |> f) | y`, a
  chain inside a function side, `@ x |> [i for i in it]`. Exec rows over FakeBackend:
  `echo a b |> .split()` gives `['a', 'b']`; a failed first stage raises
  `CommandError`; `$(echo 3) |> int` is `3`. Positions: a `NameError` in a function
  side has its carets under the name (`test_positions.py`).
- **Refs**: A§9.2, A§9.3, A§9.5, A§10.1, S§6.2, S§8.2, S§9.3, decisions 11, 21, 25, 26.
- **Pitfalls**: `F(V)` evaluates `f` before `v` (decision 25); `it` bound by a lambda
  parameter or a comprehension target is not free; generated `Call`/`Lambda` nodes take
  the span of the stage they replace (Python's carets come from them).

### T6.7 `<|` and `|$`

- **Concern**: Python values as stdin (S§8.3).
- **Files**: `src/xoxo/compiler/vpipes.py`, `src/xoxo/compiler/lower_u.py`,
  `src/xoxo/compiler/abi.py` (`FEED`), `src/xoxo/runtime/ops.py` (`feed`),
  `tests/compiler/test_lowering.py`, `tests/runtime/test_ops.py`,
  `tests/e2e/test_scripts.py`.
- **Start**: T6.6.
- **Done**: `p <| x` (U left) → `O.run(P, stdin=X)`; `f <| x` (P left) → `F(X)`;
  `v |$ p` → `O.feed(V, [cmds], joins=…)`, `V` evaluated before the words of `p`;
  a pipeline on the left of `|$` gives its captured stdout (S§8.3:
  `ls |$ wc -l` → `O.feed(O.text(O.run(ls, capture="out")), …)`); `p <| x |> f`
  captures `p`. `Ops.feed(value, cmds, **kw)` is `run(cmds, stdin=value, **kw)`.
  Display (decision 21): `|$` and `p <| x` statements show nothing. Golden rows:
  `jq '.[] | .name' <| json.dumps(rows)`, `@ rows |> json.dumps |$ jq '.[] | .name'`
  (A§9.6, S§14), `ls |> it.upper() |$ wc -l`, `cat <| x |> len`. Exec rows over
  FakeBackend: the stdin file holds the §8.3 bytes (a list → one line per item); the
  order of evaluation of both forms; `$?` is set. e2e: `@ ["a", "b"] |$ wc -l` prints
  `2`.
- **Refs**: A§9.3, A§10.1, S§6.2, S§8.3, decisions 12, 21.
- **Pitfalls**: the stdin temp file is made inside `run` (A§10.1), never while words
  are expanded; a `|$` operand ends in U and may be followed by `&&` (T6.5's check).

### T6.8 Capture forms: syntax (`![…]`, `!(…)`, flags)

- **Concern**: decision 57 in the scanner, parser and completion analysis: `?(` becomes
  `![`, `!(` is new, capture flags; `?>` and target-less captures go (S§4.1–§4.3, S§7).
- **Files**: `src/xoxo/syntax/tokens.py`, `scan_state.py`, `scan_pforms.py`,
  `scan_u.py`, `scan_ops.py`, `scan_p.py`, `status.py`, `nodes.py`, `parser.py`,
  `sexpr.py`, `starts.py`; `src/xoxo/completion/analyze_u.py`, `analyze_p.py`,
  `contexts.py`; `src/xoxo/compiler/lower.py`, `checks.py` (renames only);
  `tests/syntax/`, `tests/completion/`.
- **Start**: T6.7.
- **Done**: tokens as A§6.1: `RESULT_OPEN` is `![` (closed by `]` at `square == 0`,
  A§7.5), `JOB_OPEN` is `!(`, `CAPTURE_FLAGS` after `$(`, `![`, `!(` (A§7.4); `CAPTURE`
  and `RPIPE` removed (`?` is a glob character, `x ?> f` in P is Python's syntax error).
  `![`/`!(` at a statement start make it P (A§7.3 rule 6, the `![` half; the `(` half is
  decision 41, not this task: here only a first word starting with `![` or `!(`); in a
  U word elsewhere, ERROR (A§7.5). Nodes as A§6.2: `ResultForm(body, streams)`,
  `JobForm(pipeline, streams)`, `Capture.streams`, `UPipeline.capture` removed, list
  context `"job"`. Parser checks (A§8): flag letters and no-op flags; the three forms end
  in U (T6.5's check extended to `![`/`!(`); `!(…)` is one pipeline of commands; `&`
  inside a form is an ERROR (hint `!(p)`); `![…]` holds one list. `status`: an unclosed
  `![`/`!(` is `INCOMPLETE`. Completion: `Typed(Result)` after `![…].`, `Typed(Job)`
  after `!(…).`, a `CaptureFlags` context right after `$(-`, `![-`, `!(-` (candidates
  `o`, `e`, `O`, `E` with a one-word description), command position after the flag word.
  Lowering: `ResultForm` without streams lowers as `?(L)` did (`L`) until T6.9. Rows
  (scanner, sexpr, errors): `![make]`, `![-oe make -j8]`, `x = ![[ -f x ]]`,
  `![ls *.[ch]]`, `!(make)`, `!(-o pytest)`, `$(-e make)`, `$(-eO make)`,
  `echo $(-e make)`, `![-e make].err` at statement start (P), `$(⏎ls)`; errors:
  `$(-o ls)`, `$(-O ls)`, `![-O ls]`, `![-x ls]`, `!(a && b)`, `!((a; b))`,
  `!(ls |> len)`, `![ls |> len]`, `$(ls |> len)`, `![make &]`, `echo ![ls]`,
  `echo !(ls)`, `ls >` (no target), `?(ls)` (a glob then `(`: the U-word `(` error).
  Completion rows: `$(-⇥`, `![-o ⇥` (commands), `@ ![ls].⇥`, `@ !(ls).⇥`.
- **Refs**: A§6.1, A§6.2, A§7.2–A§7.5, A§8, A§13.1, S§2, S§4, S§7, decisions 8, 52, 57.
- **Pitfalls**: `[`/`]` are word characters in U, so the `]` closing `![` is found by
  counting (`square`), quotes and escapes excluded; a flag word is `-` + letters +
  whitespace, so `$(-)` and `$(-1)` are commands (and then a "no command" style error is
  fine); after any scanner change run the rule-1, statement-start and scan-cache
  properties with seeds 1–6 (M6 lessons); the `?(` spelling disappears everywhere,
  including test tables and `--dump` fixtures.

### T6.9 Capture forms: lowering and runtime (`O.result`, `$(` flags)

- **Concern**: `![…]` and `$(…)` with their streams (S§4.3, A§10.3); the `Result`
  properties.
- **Files**: `src/xoxo/compiler/lower.py`, `lower_u.py`, `abi.py` (`RESULT`),
  `src/xoxo/runtime/ops.py`, `streams.py`, `types.py`, `tests/compiler/test_lowering.py`,
  `tests/runtime/test_ops.py`, `tests/runtime/test_types.py`, `tests/fakes.py`.
- **Start**: T6.8.
- **Done**: `![L]` → `O.result(lambda: L, capture=…)` always (one path per form);
  `$(L)` → `O.capture(…, streams=…)`. `Ops.result` and `Ops.capture` as A§10.3
  (`capture` no longer passes a non-`Result` value through). `Result.out`/`.err` are
  properties raising `NotCapturedError(AttributeError)` with the flag as hint when the
  stream was not captured (A§6.4). Golden rows: `r = ![-oe make -j8]` (A§9.6),
  `ok = ![git diff --quiet]`, `n = $(git rev-list --count HEAD) |> int`,
  `log = $(-e make)`. Exec rows over FakeBackend: `![-o echo hi].out == "hi\n"`;
  `.err` with `-e`; both with `-oe` and kept apart; `![-o a && b].out` holds both
  commands' output; `![echo hi].out` raises `NotCapturedError` whose message names
  `![-o …]`; `$(-e sh -c 'echo a; echo b >&2; echo c')` is `"a\nb\nc"` (real
  processes, order exact); `$(-eO …)` holds stderr only and stdout reaches the
  destination; a failed `![…]` does not raise and sets `$?`; a failed `$(-e …)` raises.
- **Refs**: A§6.4, A§9.4, A§9.6, A§10.1, A§10.3, S§4.1, S§4.3, S§12, decisions 3, 18, 27,
  57.
- **Pitfalls**: `![…]` is not a subshell (cwd changes inside it persist), `$(…)` is;
  `.out`/`.err` are not stripped (decision 27); the destination swap also captures what
  Python code writes during `L` (decision 3), as `$(…)` already does.

### T6.10 Background: `p &`, `!(p)`, `Job`

- **Concern**: background pipelines and job values (S§4.2, decisions 8, 57).
- **Files**: `src/xoxo/syntax/parser.py`, `src/xoxo/compiler/lower_u.py`,
  `src/xoxo/compiler/abi.py` (`START`), `src/xoxo/runtime/ops.py` (`start`),
  `src/xoxo/runtime/types.py` (`Job`), `tests/fakes.py`, `tests/syntax/test_parser.py`,
  `tests/compiler/test_lowering.py`, `tests/runtime/test_ops.py`,
  `tests/backend/test_xonsh_backend.py`.
- **Start**: T6.9.
- **Done**: `AMP` ending a list: legal only after a single pipeline of commands (no
  group, no value pipe, no `&&`/`||`) at statement level; else an ERROR (decision 8).
  `UList.background` → `O.start([cmds], joins=…)`; `JobForm` → `O.start([cmds],
  joins=…, capture=…)` (per-pipeline capture of A§10.1 step (1)). `Ops.start`: steps
  (1)–(2) of `run`, then `backend.start(…, background=True)`, returning a `Job` whose
  `wait()` does step (4) (read and delete the temp files, build the `Result`, set
  `$?`), once. `Job.__bool__` and `Result` attribute names raise with the hint
  `.wait()` (A§6.4). A background statement is never checked or displayed; a `!(…)`
  statement at the interactive top level displays the `Job`. Remove `AMP` from
  `_NOT_IMPLEMENTED`. Golden rows: `make &`, `j = !(sleep 1)`, `j = !(-oe make)`.
  Error rows: `a && b &`, `(a; b) &`, `ls |> len &`. Exec rows over FakeBackend:
  `background=True` recorded; `wait()` returns the captured `Result` and is idempotent;
  the temp files exist until `wait`; `bool(j)` and `j.out` raise with the hint. Backend
  row: a real `!(sleep 0.1)`, `wait()` gives returncode 0, `done`.
- **Refs**: A§6.4, A§8, A§10.1, A§10.3, S§4.1, S§4.2, decisions 8, 33, 40, 57.
- **Pitfalls**: a job keeps the destination it started with (fds inherited at start,
  A§10.3); xonsh prints job notifications in interactive mode; `$?` is set by `wait`,
  not by `start` (decision 30: a pipeline sets it when it ends).

### T6.11 M6 end to end

- **Concern**: the M6 exit check.
- **Files**: `tests/e2e/test_scripts.py`, `tests/e2e/test_repl.py`,
  `tests/compiler/test_lowering.py`, `tests/cases.py`, `tests/runtime/test_ops.py`.
- **Start**: T6.10.
- **Done**: golden rows for every SPEC §14 line in the MVP and every A§9.6 example;
  `test_the_other_spec_lines_are_not_implemented_yet` keeps no line (or is removed).
  One `xoxo FILE` e2e run executes the runnable lines with `PATH` stand-ins (`git`,
  `make`, `fd`, `jq` as small scripts). A failure-rule table over FakeBackend
  (statement form × interactive top level / script → raises or not: U statement, last
  and non-last operand, tail, `![…]`, `!(…)` then `.wait()`, `$ L` value, `! p`,
  `$(…)`, `$(-e …)`, group, chain ending in P, `|$`, background) and a display table
  (decision 21: P expression, `None`, chain ending in P, pipeline, group, `&&`, `||`,
  `|$`, `p <| x`, `![…]`). REPL e2e: `ls |> len⏎` prints a number; `false⏎` prints
  nothing, then `@ $?⏎` shows `<rc=1>` (decision 54 renames it `<returncode=1>` in the
  M6 review's fixes). Destination rows with real children for groups:
  `(echo a; sh -c 'echo b >&2') &> f`. The suite passes on Python 3.12 (Conventions).
- **Refs**: S§14, A§9.5, A§9.6, M6 exit criteria.

### M6 review (outcome)

Accepted with fixes. 3391 tests pass (1 skipped, 6 xfailed, 56 s); `-m perf` 21/21,
four runs on 3.14 and one on 3.12, none flaky (the T6.2 failure did not come back);
hypothesis seeds 1–6 on `tests/syntax`, `tests/completion` and `tests/compiler`, 2747
tests each; ruff and mypy strict clean. On Python 3.12: 3383 passed, 9 skipped, 6
xfailed. The exit criteria are met: every SPEC §14 line in the MVP is lowered and runs
(`test_every_spec_line_is_lowered`), and the failure-rule and display tables pass. The
design held: one `_list` reader serves statements, `$(…)`, `![…]`, `!(…)` and groups;
value pipes are pieces of the region and are folded after Python has parsed it
(Appendix A), so their precedence is Python's; each capture form has one mechanism
(decision 57) and no threadable guessing is left; `Job.wait` is the one place where a
background pipeline sets `$?`.

Deviations accepted and recorded in ARCHITECTURE.md: T6.10a (decision 62);
`PRegion.ends_in_u` (A§6.2, A§9.2); the `(` of a call is never a guard (A§8); an `@ X`
tail in `$(…)`, `![…]`, `!(…)` is an error (decision 57: the list ends in U); `![` and
`!(` in an f-string field get Python's own error (A§7.4); the `![`/`!(` half of rule 6
is tried before rule 4 (A§7.3); a trailing redirection with no target is `INVALID`
(A§12); `Result` is a hand-written class (A§6.4); FakeBackend writes a command's stderr
to the live fd 2; `XONSH_INTERACTIVE=False` until `setup_interactive` (A§10.6); the
`&` messages (A§8); the 6.9 ms subshell snapshot (A§10.3); a last operand `! p` is
never checked (A§9.5). Turned into a fix: the unchecked P statement whose chain ends in
U, left open by T6.7 (decision 63, T7.0a).

Defects (T7.0a): a group's lists are checked in every operand; a group as a chain
stage (`(…) |> f`, `(…) <| x`, `x |$ (…)`) raises, ignores its stdin or is "not
implemented yet"; `JOB_OPEN` is missing from the guard openers; a P statement that is a
chain ending in U is never checked; token kind names in "not implemented yet" messages
(found by fuzzing); `&& a` names `&`. Tidying (T7.0b): the single-pipeline match and the
delimited-form reader are written three times each in the parser, steps (1)–(2) of
`run` twice in `Ops`; `Rewritten.pipes` is dead; module docstrings are stale; a test
run leaves about 50 empty `/tmp/xoxo-*` directories. Found by trying the shell:
`$ @thread echo hi` runs and `$ @error_raise false` prints a xonsh traceback (decision
64); a command not found prints three lines from xonsh, one localized (decision 70);
`echo hi | xoxo` warns "Input is not a terminal" and draws prompts (decision 69).

Lessons: a set of token kinds spelled in two places drifts (`_OPENERS` missed
`JOB_OPEN` when `!(` came): derive such sets from `syntax.tokens`; a lowering path that
ignores keyword arguments it is given (`_run` dropped `capture` and `stdin` for groups)
passes every test that does not combine them: when a node kind is allowed in a new
position, add one row per keyword of that position; fuzzing finds messages nobody would
write a row for, so the fuzz property should also check the messages; trying the
language at the prompt as a user found a third of the defects: each milestone's last
task should include a few minutes of that.


## M7 — Shell complete

- [x] T7.0a M6 review fixes: defects
- [x] T7.0b M6 review fixes: tidying and test hygiene
- [x] T7.0c `Result` names, `CommandError`, `$LAST_RETURN_CODE` (decisions 54, 51, 55)
- [x] T7.0d Statement starts: calls, `;`, decorator aliases (decisions 41, 53, 58, 64)
- [x] T7.0e Unix words: xonsh forms, `~` after `=`, named redirections (decisions 52, 59, 61)
- [x] T7.1 rc file and configuration
- [x] T7.2 Prompt
- [x] T7.3 History and auto-suggest
- [x] T7.4 Tab on an empty command name
- [x] T7.5 Background jobs at the prompt
- [x] T7.6 Scripts: ^C and standard input
- [x] T7.7 Errors at the prompt: `$?` and command not found
- [x] T7.8 Signals and the temp directory
- [x] T7.9 Completion follow-ups
- [x] T7.10 Reserved placeholder names
- [x] T7.11 README and manual scenarios
- [x] T7.12 CI
- [x] T7.13 M7 end to end

The T7.0 tasks come first and in order: T7.0c–e implement the author's decisions of
2026-11-17 that M6 left out (41, 51–55, 58, 59, 61; 56 and 60 are T7.1 and T7.2), so
that the shell the rest of M7 polishes speaks the final language. After T7.0e no
`.rc`, `.rcs`, `<rc=`, `?(` or "Today …" remark is left in `src/`, `tests/`, `XONSH.md`
or ARCHITECTURE.md (except the `?(` error row of `test_parser.py`). Each task that
changes a behaviour named in `XONSH.md` updates that row in the same commit.

Decisions 67 and 68 wait for the author; T7.7 and T7.6 implement their interim choice
behind one function each, so that the other options are a one-function change. Decisions
62–66, 69 and 70 are light and implemented as written in A§17.

From M6 for M7 implementers: `ULowering` (`lower_u.py`) and `_Substitution`
(`lower.py`) are the only places that decide checks and display; `Ops` builds every
`Result`; `XonshBackend` is the only module that imports xonsh, so anything about
xonsh's job table, aliases or messages goes there, behind `Backend` methods that take
and return plain data (A§10.5). The REPL is tested with ptk pipe input (`tests/e2e/
test_repl.py`); things a pipe cannot show (terminal ownership, ^Z, the y/n question,
notices between prompts) also get a manual agent-tui scenario in `tests/e2e/README.md`
(T7.11). After any scanner change run the rule-1, statement-start and scan-cache
properties with `--hypothesis-seed=1` to `6`.

### T7.0a M6 review fixes: defects

- **Concern**: the defects found in the M6 review.
- **Files**: `src/xoxo/compiler/lower_u.py`, `src/xoxo/compiler/lower.py`,
  `src/xoxo/runtime/ops.py`, `src/xoxo/syntax/parser.py`; tests as named per fix.
- **Start**: M6.
- **Done**: each fix below with its rows; the four checks pass.
  1. Group lists checked only in the last operand (A§9.5). `ULowering.ulist`
     (`lower_u.py:81`) passes `checked` to every operand, so in a script
     `(false; echo in) || echo x` raises at `false` (bash runs `echo in`, then
     nothing else). Pass `checked=checked and index == len(ulist.operands) - 1`.
     Rows in the `FAILURES` table (`test_lowering.py:954`), in a script, as bash
     `set -e` behaves: `(false; echo in) || echo x` does not raise (runs `false`,
     `echo in`; not `echo x`); `(false; echo in) && echo x` does not raise (runs all
     three); `echo a && (false; echo b)` raises at `false` (runs `echo a`, `false`).
  2. A group as a chain stage (A§9.4). Today `(echo a; echo b) |> len` raises
     `NotCapturedError`, `(cat) <| "hi"` ignores the value (the group reads the
     terminal), `x |$ (cat; echo z)` is "this command form: not implemented yet":
     `_run` (`lower_u.py:175`) sends a group to `_subshell` without `capture` and
     `stdin`, and `feed` (`:166`) reaches `_cmd` (`:208`). (a) `Ops.subshell(*thunks,
     stdin=NO_STDIN, redirects=(), capture="")` (A§10.1, A§10.3): a `stdin` value is
     written to a temp file of the call (`to_stdin_bytes`) and becomes
     `Redirect(0, "r", tmp)` ahead of the group's redirections; `capture` does what
     `Ops.result` does around the subshell, through one private helper that both
     methods call. (b) `_subshell(group, *, checked, capture="", stdin=None)` emits
     `stdin=` before `redirects=` (so the value is evaluated before the group's redirect
     targets, as `O.feed` evaluates it before the words) and `capture=`; `_run` and
     `feed` route a lone group there, and wrap it in `O.text(…)` when `capture` as for
     a pipeline. (c) `_cmd` only ever sees a `UCommand` (the parser puts a group only
     alone in a pipeline): its `unsupported` path becomes an `assert`. (d) The lists of
     a group in a chain stage are checked like those of a lone group (fix 1): while
     `_operand` lowers a chain operand through `self._expression`, keep its `checked` in
     an attribute that `run`/`feed` pass on (save and restore it: chains nest through
     `$(…)`). (e) `_reads_stdin` (`parser.py:889`) also returns a group's `<`/`<<<`
     redirection, so `x |$ (cat) < f` is "stdin is given twice". Golden rows:
     `(echo a; echo b) |> len`, `(cat) <| "hi"`, `@ "x" |$ (cat; echo z)`,
     `(echo a) |$ wc -l`. Exec rows over FakeBackend: the stdin temp file holds the
     §8.3 bytes and is removed; `capture` gives `.out` from every list of the group;
     `cd` inside does not stay. e2e: `@ "hi" |$ (cat; echo z) |> .split()` prints
     `['hi', 'z']`.
  3. Guards after `!(` (A§8). `@ x = (!(true) |> (lambda j: 1)) | 2` raises
     `TypeError` (`function | int`): `parser._OPENERS` (`:79`) lacks `JOB_OPEN`, so the
     `)` of `!(` closes the outer `(` in `_guard_indices` (`:897`). Use
     `PAREN_OPENERS | {Tok.PY_OPEN}` from `syntax.tokens`; delete `_OPENERS`. Rows:
     the sexpr of `(!(true) |> f) | g` has a guard; the line above gives `x == 3`.
  4. A P statement that is a chain ending in U is checked outside the interactive top
     level (decision 63, A§9.5): in `_Substitution.visit_Expr` (`lower.py:147`), after
     `generic_visit`, wrap `node.value` in `O.check` when it is not shown and
     `id(node.value) in self._ends_in_u`. The `FAILURES` row
     `("@ 'x' |$ cat", [(1,)], False, False)` becomes raising in a script; add
     `@ f(x) |$ cat` (script: raises), and at the prompt the same rows neither raise
     nor display.
  5. Messages (A§8). (a) `_not_implemented` (`parser.py:162`) falls back to the token
     kind's name: fuzzing found "W_TEXT: not implemented yet" for
     `{1} @( \⏎ ![-o  it ) not ` and "PY: not implemented yet" for
     `@( |$  a ; it $( ]`. Keep the `_NOT_IMPLEMENTED` lookup for `OPEN_U`; any other
     kind is "unexpected `<source text of the token>`". Rows in `test_diagnostics.py`:
     the two inputs (message and span). The fuzz property
     (`test_compiling_raises_nothing_but_syntax_errors`, `test_lowering.py:1063`) also
     asserts that no message names a token kind (`not re.search(r"\b[A-Z][A-Z_]{2,}\b",
     message)`; adjust if a legitimate message has capitals). (b) `&& a` at a statement
     start says "missing command before `&`" with a one-character caret
     (`_lone_amp`, `:281`, sees the first of two `AMP` tokens): when the next token is
     an `AMP` that starts where this one ends, the message is "missing command before
     `&&`" over both, as `|| a` already is. Row: `&& a`.
- **Refs**: A§8, A§9.4, A§9.5, A§10.1, A§10.3, decisions 18, 21, 63.
- **Pitfalls**: fix 2's capture helper must give `Ops.result` exactly today's
  behaviour (its rows in `test_ops.py` stay as they are); a group's stdin file is made
  inside `Ops.subshell`, never while words are expanded (A§10.1); fix 4 must not wrap a
  chain ending in P (`@ ls |> len` stays a display at the prompt and an unchecked
  expression elsewhere).

### T7.0b M6 review fixes: tidying and test hygiene

- **Concern**: duplication, dead code, stale docstrings and leftovers of the test run.
- **Files**: `src/xoxo/syntax/parser.py`, `src/xoxo/runtime/ops.py`,
  `src/xoxo/compiler/prewrite.py`, `src/xoxo/compiler/lower_u.py`,
  `src/xoxo/compiler/lower.py`, `tests/conftest.py`, `tests/e2e/*.py`,
  `tests/compiler/test_prewrite.py`, `tests/compiler/test_lowering.py`.
- **Start**: T7.0a.
- **Done**:
  1. Parser: `_background` (`parser.py:333`), `_job_pipeline` (`:401`) and
     `_lone_subst_pipeline` (`:815`) each match "a list that is one operand holding
     one `Hole(UPipeline)`, no tail": one helper `_single_pipeline(ulist) -> UPipeline
     | None`, each caller keeps its own message. `_result_form` (`:362`), `_job_form`
     (`:381`) and `_capture` (`:747`) each read opener, flags, lists and closer: one
     helper `_delimited(opener, context) -> (streams, lists, span)` that each calls.
  2. `Ops`: steps (1)–(2) of `run` (`ops.py:194`) and `start` (`:240`), and the
     building of the `Result`, become two private helpers (A§10.1); `run`, `start` and
     `Job`'s `finish` call them.
  3. `prewrite.Rewritten.pipes` is filled by `rewrite` but read only by
     `test_prewrite.py:118`: remove the field, its list in `rewrite` and that
     assertion.
  4. Stale docstrings: `parser.py:1-6` ("Pipelines of commands … so far"),
     `lower_u.py:1-12` ("Only pipelines of words are lowered so far"),
     `lower.py:40-50` ("Failure rules are M6: every U statement is lowered as an
     interactive top-level one"), `ops.py:1-6` ("the other methods say which milestone
     adds them"): say what the module does now, in one or two lines, with its A§
     section.
  5. Temp directories. A full test run leaves about 47 empty `/tmp/xoxo-*`
     directories from unit tests and 3 from e2e (sessions that never call
     `Session.close`). A session-scoped autouse fixture in `tests/conftest.py` points
     `tempfile.tempdir` at a `tmp_path_factory` directory (and restores it); the e2e
     helpers that start `python -m xoxo` pass `TMPDIR` set to a pytest temp dir; the
     `Session` fixtures close their session at teardown. Done when `ls -d /tmp/xoxo-* |
     wc -l` is the same before and after `uv run pytest`.
  6. The seed-6 run of the hypothesis suites shows one `SyntaxWarning`: find its test
     with `-W error::SyntaxWarning --hypothesis-seed=6`; if it comes from compiling a
     random text (Python warns about `x is 1` and the like), ignore `SyntaxWarning`
     inside that property only.
- **Refs**: A§8, A§9.2, A§10.1, A§10.3, A§15.
- **Pitfalls**: helpers keep each caller's own error message and span (the message
  rows of `test_parser.py` and `test_diagnostics.py` must not change); do not let the
  `tempfile.tempdir` fixture hide a real leak in `TempDir` (a test that checks
  `Session.close` removes the directory stays as it is).

### T7.0c `Result` names, `CommandError`, `$LAST_RETURN_CODE` (decisions 54, 51, 55)

- **Concern**: the user-visible names of the runtime values (S§6.1, S§13, A§6.4).
- **Files**: `src/xoxo/runtime/types.py`, `ops.py`, `session.py`, `subshell.py`;
  `src/xoxo/shell/execute.py`, `repl.py`; `tests/runtime/test_types.py`,
  `test_ops.py`, `test_subshell.py`, `test_expand.py`;
  `tests/backend/test_xonsh_backend.py`; `tests/compiler/test_lowering.py`,
  `test_vpipes.py`; `tests/syntax/test_parser.py`; `tests/e2e/test_repl.py`,
  `test_scripts.py`; `tests/completion/` (one row); ARCHITECTURE.md §6.4.
- **Start**: T7.0b.
- **Done**:
  1. Decision 54: `Result.returncode` and `Result.pipestatus` replace `rc` and `rcs`,
     constructor keywords included; no alias. `repr` `<returncode=0>`,
     `<returncode=1 err='…'>`. The `__eq__` message says `.returncode`. `Job`'s
     `_RESULT_NAMES` (`types.py:120`) lists the new names. About 16 uses in `src/`
     (`types.py` 8, `ops.py` 2, `execute.py:28-29`, `repl.py:52`; `cli.py` and
     `complete.py` only have the unrelated `rc=` of `start_session`) and 70 in
     `tests/`.
  2. `Result.stream()` (`types.py:79`, used by tests only) and
     `Result.with_streams()` (`:83`, one caller) go: `Ops.result` builds the new
     `Result` itself (A§10.3); tests that checked "not captured" with `stream(…) is
     None` use `pytest.raises(NotCapturedError)` or a test helper. The stored texts are
     renamed `_stdout`/`_stderr`: with `_out`/`_err`, Python appends "Did you mean:
     '_out'?" to the `NotCapturedError` of `![ls].out` (an `AttributeError`). Row: the
     message of `![ls].out` has no "Did you mean".
  3. Decision 51: `CommandError(subprocess.CalledProcessError)`. `__init__(result)`
     calls the base with `returncode`, `cmd`, `output` and `stderr` taken from the
     result (the captured texts, or `None` when not captured: read the slots, never
     the raising properties), and keeps `.result`. `__str__` stays the one line
     `make -j8: exit status 2` (`shell.errors` prints it). Rows: `except
     subprocess.CalledProcessError` catches a failed `$(false)`; `e.returncode`,
     `e.cmd`, `e.output` of `$(-e sh -c 'echo x; exit 3')`.
  4. Decision 55: `Session.last_result` becomes a property whose setter also sets
     `backend.env["LAST_RETURN_CODE"]` to the status (an `int`); the session sets it
     once at creation. The three writers (`Ops.run`, `Job.wait`'s continuation, the
     REPL's ^C) go through it. `runtime.subshell` leaves `LAST_RETURN_CODE` out of the
     restore, so `$(false)` and `(false)` leave it at 1, like `$?`. Rows over
     FakeBackend: after `false`, `$LAST_RETURN_CODE == 1` in P; after a failed
     `$(false)` caught in P, 1; after `j.wait()`, the job's status; e2e script
     `![false]⏎echo $LAST_RETURN_CODE` prints 1 (`![…]` never raises, so the script
     goes on).
  5. Completion: `Typed(Result)` lists the new names: rows `@ ![ls].re⇥` →
     `returncode`, `@ $?.pi⇥` → `pipestatus`. REPL e2e: `false⏎@ $?⏎` shows
     `<returncode=1>`. ARCHITECTURE.md §6.4: remove the "M6 state" sentences this task
     makes false.
- **Refs**: A§6.4, A§10.3, A§10.4, A§14, S§6.1, S§13, decisions 30, 51, 54, 55.
- **Pitfalls**: `CalledProcessError.__init__` sets `stdout` as an alias of `output`:
  do not define a property of that name on `CommandError`; `$LAST_RETURN_CODE` is an
  env var, so a subshell restore that misses the exclusion resets it silently (the
  `$(false)` row catches that); `XONSH.md` already describes decisions 51, 54, 55: check
  its rows still match, change nothing else there.

### T7.0d Statement starts: calls, `;`, decorator aliases (decisions 41, 53, 58, 64)

- **Concern**: the statement-start rules the author decided on 2026-11-17 (S§2,
  A§7.2, A§7.3), and the xonsh aliases behind decision 58.
- **Files**: `src/xoxo/syntax/starts.py`, `scan_module.py`, `scan_state.py`;
  `src/xoxo/runtime/xonsh_backend.py`; `tests/syntax/test_statement_start.py`,
  `test_scanner_modes.py`, `test_diagnostics.py`, `test_rule1.py` (fragments);
  `tests/completion/contexts.py`; `tests/backend/test_xonsh_backend.py`;
  `tests/e2e/test_scripts.py`; ARCHITECTURE.md §7.3 (remove the "M6 state" paragraph).
- **Start**: T7.0c.
- **Done**:
  1. Decision 41, rule 6's `(` half: in `classify_statement` (`starts.py:41`), after
     rule 5 and before the default, a first word (as `_first_word_end` delimits it)
     that holds a `(` outside quotes, escapes, `$(…)` and `@(…)` makes the statement P.
     Today `print("hi")`, `os.getcwd()` and `f(x) |> str` are "`(` inside a word".
     Rows (P): `print("hi")`, `os.getcwd()`, `obj.m(a, b)`, `x[0](1)`,
     `$PATH.append("/x")`, `f(x) |> str`, `print(⏎"a")` (the look-ahead stops at the
     line end, and `print(` already has the `(`). Rows (U, unchanged): `f (x)` (the
     group error), `$(which python) -V`, `@(cmd) a`, `'f(x)'`, `f\(x\)`, `(cd src)`,
     `echo f(x)` (not the first word: the U error). e2e: `xoxo -c 'print("hi")'`.
  2. Decision 53, the mode after `;`: `_statement` (`scan_module.py:53`) records the
     mode the statement started in on the `ScanState`; a `;` read by `scan_module`
     sets `line_default` to it, and a line end resets it as today (so checkpoints are
     unchanged). Rows (modes): `@ x = 3; print(x)` and `import os; os.getcwd()` P
     throughout; `ls; cd src` U; in a block, `    $ make; echo done` U for both;
     `x = 1; ls -la` P for both (`ls - la`: in a script the effect rule, at the prompt
     a `NameError`); `if a: b(); c` P. Completion rows: `@ x = 3; pr⇥` (Python
     names), `ls; c⇥` (command names), `import os; os.getc⇥` (attributes).
  3. Decision 58, rule 3's error: `@` + a dotted name (+ one balanced `(…)` on the
     same line), then whitespace, then anything but a comment or the line end, is an
     ERROR over the text after the name: "xonsh decorator aliases are not supported",
     hint by name: `thread`, `unthread` → "run the command alone: capture is fixed by
     the form (`$(…)`, `![…]`)"; `json`, `jsonl`, `yaml`, `toml`, `xml`, `lines`,
     `path`, `paths` → "convert the output with a value pipe: `cmd |> json.loads`" (the
     right function per name: `.splitlines()` for `lines`, `Path` for `path`); any other
     name → the value-pipe hint. Today `@thread echo hi` is Python's "invalid syntax".
     PEP 614 decorators with no whitespace after the name (`@buttons[0].clicked`)
     stay Python's to judge. Rows: `@thread echo hi`, `@json curl x`, `@deco  # c` (no
     error), `@deco(1)` (no error), `@deco(1) x` (error).
  4. Decision 64: `XonshBackend.__init__` deletes every alias whose name starts with
     `@` from `XSH.aliases` (13 in xonsh 0.25: `@thread`, `@unthread`, `@json`, …).
     Today `$ @thread echo hi` prints `hi`, `$ @error_raise false` prints a xonsh
     traceback, and command-name completion offers `\@error_ignore`. Rows: no alias
     name starts with `@` (backend); `$ @thread echo hi` gives status 127; completion
     of `\@⇥` offers nothing from aliases (`test_xonsh_compat.py` keeps a row saying
     xonsh still defines them, so a rename in xonsh is noticed).
  5. Seeds 1–6 of the rule-1, statement-start and scan-cache properties pass; add
     `print(x)`, `os.f(`, `; ` and `@thread x` to the rule-1 fragments.
- **Refs**: A§7.2, A§7.3, A§10.6, S§2, decisions 41, 53, 58, 62, 64.
- **Pitfalls**: completion of `os.getc⇥` at a statement start stays a command name
  until a `(` is typed: only the first word decides, and rule 1 allows that look-ahead
  (`test_rule1.py` already exempts statement starts); `_first_word_end` stops at `)`
  but not at `(`, so `print("a b")` is one first word, and so is `(cd` in `(cd src)`:
  a `(` at the very start is a group and rule 6 does not look at it; rule 3's error must not fire on
  `@` + whitespace (rule 1, the P sigil) or on `@(` (a U command or a P decorator,
  S§2).

### T7.0e Unix words: xonsh forms, `~` after `=`, named redirections (decisions 52, 59, 61)

- **Concern**: the U-word rules the author decided on 2026-11-17 (S§3.2, S§5.1, S§5.4,
  A§7.5, A§10.2).
- **Files**: `src/xoxo/syntax/scan_u.py`, `scan_ops.py`; `src/xoxo/runtime/expand.py`;
  `src/xoxo/compiler/lower_u.py` (`_constant`); `src/xoxo/completion/quoting.py`;
  `tests/syntax/test_diagnostics.py`, `test_scanner_words.py`,
  `test_scanner_ops.py`; `tests/runtime/test_expand.py`;
  `tests/compiler/test_lowering.py`; `tests/completion/test_quoting.py`;
  `tests/e2e/test_scripts.py`; `XONSH.md`.
- **Start**: T7.0d.
- **Done**:
  1. Decision 52. (a) A word starting with `$[`: today "`$` must be followed by a
     name, `{`, `(` or `?`" with hint "write `\$` or quote it"; now "`$[…]` is xonsh's
     form", hint "write the command alone, or `$ cmd` where a value is expected".
     (b) A word starting with `@$(`: today `echo @$(echo a b)` prints `@a b`; now an
     ERROR "`@$(…)` is xonsh's form", hint "`@($(cmd).split())` (splitting is not in
     the language yet)". `x@$(cmd)` (not at the word start) stays `@` + `$(`. (c) A
     command whose first word starts with `$NAME=`: today `$FOO=1 env` is "$FOO is not
     set"; now an ERROR "`$NAME=value` before a command is xonsh's form", hint
     `FOO=1 env`. `$FOO = 1` (an assignment, rule 4) is unchanged. Rows for each, and
     each "unchanged" case.
  2. Decision 59. `runtime.expand` expands `~` and `~user` after any unquoted `=` in
     a `bare` part, as at the word start: `--prefix=~/x`, `a=~`, `x=~root/y`; not
     `'='~`, `=\~`, `"~"`. `lower_u._constant` (`lower_u.py:297`) treats only a leading
     `~` as non-constant: a bare part with `=~` is not a constant either. Completion:
     `quoting.insertion` escapes a `~` that would follow an unquoted `=` (`a=\~b`), and
     the round-trip property's alphabet includes `=` and `~` so it checks that. Today
     `echo --prefix=~/x` prints `--prefix=~/x`. e2e: `echo --prefix=~/x` prints the
     home path.
  3. Decision 61. A word that is exactly `o`, `e`, `a`, `out`, `err` or `all`
     directly followed by `>` or `>>`, and a word made of two of these names around `>`
     or `>&` (`e>o`, `err>out`, `o>&e`), are an ERROR with the bash spelling as hint:
     `e>`/`err>` → `2>`, `o>`/`out>` → `>`, `a>`/`all>` → `&>` (and `>>` forms
     likewise), `e>o`/`err>out`/`e>&o` → `2>&1`, `o>e`/`out>err`/`o>&e` → `1>&2`.
     Today `echo e> f` writes `e` into `f`. Unchanged: `echo e >f`, `echo 'e'>f`,
     `echo x2> f` (`x2` then `>`), `2> f`. Rows for each.
  4. `XONSH.md`: the rows for `@$(cmd)`, `$FOO='bar' cmd` and `e>` lose their "Today
     … / not implemented yet" remarks; the `$[…]` row matches the new hint; the status
     line says "after T7.0".
- **Refs**: A§7.5, A§9.4, A§10.2, A§13.6, S§3.2, S§5.1, S§5.4, decisions 45, 52, 59, 61.
- **Pitfalls**: the `$[` and `@$(` checks belong where the word starts (`scan_u`),
  not in the parser (completion must see the ERROR in the word, A§7.6); the decision 61
  check looks at the word glued to the operator, so it lives where `>` is read
  (`scan_ops`) and needs the start of the word before it; after the scanner changes
  run the three properties with seeds 1–6.

### T7.1 rc file and configuration

- **Concern**: `rc.xo` (decisions 36, 65), the settings object, `source-xonsh`
  (decision 56).
- **Files**: `src/xoxo/config.py`, `src/xoxo/shell/startup.py`, `src/xoxo/cli.py`,
  `src/xoxo/runtime/xonsh_backend.py`, `tests/conftest.py`, `tests/shell/test_startup.py`
  (new), `tests/backend/test_xonsh_backend.py`, `tests/e2e/test_repl.py`,
  `tests/e2e/test_scripts.py`.
- **Start**: T7.0e.
- **Done**: `config.rc_path() -> Path`: `$XDG_CONFIG_HOME/xoxo/rc.xo`, else
  `~/.config/xoxo/rc.xo`, read when called. `start_session(interactive=True, rc=True)`
  runs it after `setup_interactive`, as A§12 says: through `run_source(…,
  interactive=False)` in the session's namespace; a missing file is skipped silently;
  an unreadable one gives one line (`open_script`'s) and the shell starts; an error in
  it is reported as in a script (`rc.xo`'s path and line, carets) and the shell starts;
  `exit N` in it ends `xoxo` with `N` (`cli._repl` catches the `SystemExit` that
  `start_session` lets through). `xoxo FILE`, `xoxo -c` and (T7.6) stdin scripts never
  read it: `cli` passes `rc=False` for them, and `--no-rc` still parses there.
  `XonshBackend.__init__` adds the alias `source-xonsh` for xonsh's `source`
  (`XSH.aliases["source"]`), decision 56; `source` itself stays xonsh's until xoxo's
  `source` (post-MVP). Rows (startup, FakeBackend or a real session as each needs): an
  rc defining a function and a variable, both usable afterwards; an rc whose line 1
  fails (`false`) stops there, reports `rc.xo:1`, and the session starts; `--no-rc`;
  `xoxo -c` with an rc that would print something prints nothing extra; `from
  xoxo.config import config⏎config.prompt = "> "` in rc changes `config.prompt`;
  `source-xonsh f.xsh` runs a xonsh file (backend).
- **Refs**: A§12 (rc file), A§14 (Settings), S§13, decisions 36, 56, 65.
- **Pitfalls**: no test may read the real `~/.config/xoxo/rc.xo`: the conftest and the
  e2e helpers set `XDG_CONFIG_HOME` to a temp dir (M1 conventions); the rc runs before
  the completion warm-up and before the first prompt, so F5 (first prompt) is measured
  with no rc; the `config` object is shared state: tests that change it restore it
  (a fixture).

### T7.2 Prompt

- **Concern**: the default prompt (decision 60) and a robust prompt callable (A§12).
- **Files**: `src/xoxo/config.py`, `src/xoxo/shell/prompt.py`, `src/xoxo/shell/repl.py`,
  `src/xoxo/runtime/session.py` (if a save/restore helper is needed),
  `tests/shell/test_prompt.py` (new), `tests/e2e/test_repl.py`.
- **Start**: T7.1.
- **Done**: `Config.prompt` defaults to `"xoxo$ "` (today `"$ "`). `prompt_text(session)`
  calls a callable once per prompt (as today: the REPL passes the text, not the
  callable, so ptk does not call it on every redraw), with `session.last_result` saved
  before and set back after (through the T7.0c setter, so `$LAST_RETURN_CODE` follows):
  `$?` at the next input is the user's last command, not the prompt's. An exception in
  the callable prints one line `xoxo: prompt: <type>: <message>` on stderr, the first
  time only until the callable succeeds again, and the default prompt is used.
  `KeyboardInterrupt` in the callable gives the default prompt for that prompt. Rows:
  default text; a callable's ANSI text is used; after `false`, a callable that runs
  `$(true)` leaves `$?` at `<returncode=1>`; a raising callable: default prompt, one
  line, not repeated on the next prompt; e2e (pipe input): `false⏎@ $?⏎` with a
  command-running prompt still shows `<returncode=1>`.
- **Refs**: A§12 (Prompt), decisions 30, 55, 60.
- **Pitfalls**: the callable runs on the main thread between inputs, where `Ops` is
  free (not in ptk's completion thread); the docs keep writing examples after `$ `
  (decision 60's note), so README and XONSH.md examples do not change.

### T7.3 History and auto-suggest

- **Concern**: prompt_toolkit's history, as decided (decision 5).
- **Files**: `src/xoxo/shell/repl.py`, `tests/shell/test_repl.py`,
  `tests/e2e/test_repl.py`, `tests/completion/test_perf.py` (F5 with a history file).
- **Start**: T7.2.
- **Done**: `Repl` builds its `PromptSession` with `history=FileHistory(path)` for
  `path = config.history_path` read at construction (after the rc ran), its directory
  created with mode 0700; an `OSError` there gives `InMemoryHistory()` and one line
  `xoxo: history: <path>: <reason>; not saved`; and
  `auto_suggest=AutoSuggestFromHistory()`. Nothing else (no `history` command, no
  dedup, no size limit: ptk's defaults; atuin users disable nothing). Rows (pipe
  input, `history_path` in a temp dir): two inputs are appended to the file in order;
  a multi-line input is one entry and Up recalls it whole; blank inputs are not stored;
  an unwritable directory gives the warning and the shell runs; with `echo hello` in
  the history, typing `ec` then Right arrow (ptk's accept-suggestion) gives
  `echo hello`; ^R (ptk's reverse search) finds an entry.
- **Refs**: A§12 (History), A§14, decision 5.
- **Pitfalls**: never touch the user's history file in tests (`config.history_path`
  set by a fixture, restored after); ptk loads `FileHistory` in a background thread:
  check F5 (first prompt) with a 10 000-entry file; auto-suggest runs on every keystroke
  but reads only the history, which is not the completion engine (F1 is unaffected).

### T7.4 Tab on an empty command name

- **Concern**: decision 48: ask before listing every command.
- **Files**: `src/xoxo/shell/keys.py`, `src/xoxo/shell/completer.py`,
  `src/xoxo/completion/ptk.py`, `src/xoxo/completion/engine.py` (a flag),
  `tests/shell/test_keys.py`, `tests/e2e/test_repl.py`, `tests/completion/test_perf.py`.
- **Start**: T7.3.
- **Done**: Tab when no menu is open and the context at the cursor is `CmdName` with an
  empty prefix (an empty buffer, after `|`, `&&`, `;`, `$(`): the shell prints
  "Display all N possibilities? (y or n)" above the prompt (`run_in_terminal`), `N` =
  the size of the command-name list (plus keywords at a statement start), without
  ranking; then the next key is read by bindings active only while the question is
  pending: `y`, `Y` or space opens the menu of every name (the engine lists them only
  now); any other key closes the question and is dropped, the buffer unchanged. Tab with
  a non-empty prefix (`l⇥`) behaves as today. Rows (pipe input): Tab on an empty
  buffer prints the question; then `n`: no menu; then `y`: a menu of `N` items; Tab
  after `ls | `: the question; Tab after `l`: no question. The F2 perf row for an
  empty prefix measures the listing after "y" (unchanged numbers).
- **Refs**: A§12 (Tab), A§13.7, A§13.8 (F2), decision 48; bash's
  `completion-query-items`.
- **Pitfalls**: the context is computed by the engine, which `LazyCompleter` builds in
  a thread at the first prompt: if it is not ready, build it synchronously (as the
  first Tab does today) rather than guessing from the text; the question must not
  appear for an empty `CmdArg` (`ls ⇥` lists files).

### T7.5 Background jobs at the prompt

- **Concern**: job notices (decision 66), stopped jobs at exit, job control checked
  by hand (E8).
- **Files**: `src/xoxo/runtime/backend.py`, `src/xoxo/runtime/xonsh_backend.py`,
  `src/xoxo/runtime/ops.py`, `src/xoxo/runtime/session.py`, `src/xoxo/runtime/types.py`,
  `src/xoxo/compiler/lower_u.py`, `src/xoxo/shell/repl.py`, `src/xoxo/shell/startup.py`,
  `tests/fakes.py`, `tests/runtime/test_ops.py`, `tests/backend/test_xonsh_backend.py`,
  `tests/backend/test_xonsh_compat.py`, `tests/compiler/test_lowering.py`,
  `tests/e2e/test_repl.py`, `tests/e2e/README.md` (T7.11 writes the file; add the
  scenario there or in a note for it).
- **Start**: T7.4.
- **Done**: (1) xonsh's own line for a background start (a `repr` of its job dict,
  printed by `xonsh.procs.jobs.add_job`, `jobs.py:493`, when `$XONSH_INTERACTIVE`) is
  never printed. Preferred: `XonshBackend.start(background=True)` sets
  `$XONSH_INTERACTIVE` False around `run_subproc` and back; keep it only if `jobs`,
  `fg`, `bg` and ^Z still work on such a job (manual scenario); otherwise suppress the
  print another way inside the backend, pinned by a compat row. (2) `Proc` gains
  `job_number: int | None` (xonsh's number for a background start; FakeBackend counts).
  (3) `p &` lowers to `O.start([…], announce=True)`; `Ops.start` with `announce` on an
  interactive session (`Session.interactive`, set by `start_session`) prints `[N] PID`
  (last pid) and records the job in the session;
  `!(p)` announces nothing. (4) Before each prompt the REPL asks the session for the
  announced jobs that ended and prints, per job, bash's line: `[N]+  Done` padded to
  bash's width then the command, or `Exit S`, or the signal name (`Killed`,
  `Terminated`, …) for 128+n; the `+`/`-` marks as xonsh's `format_job_string(…,
  "posix")` (`jobs.py:447`) computes them. Reaping a job reads its status without
  setting `$?` (decision 66: nothing waited for it). (5) ^D with stopped jobs prints
  bash's "There are stopped jobs." once and stays; a second ^D exits (xonsh's
  `clean_jobs`, `jobs.py:516`, does this for `exit`: reuse it through a backend
  method). Rows: FakeBackend: `announce` prints `[1] <pid>` only on an interactive
  session; reaping gives `Done`/`Exit 2`/`Killed` lines and does not change `$?`;
  lowering golden: `sleep 1 &` → `O.start([…], announce=True)`, `j = !(sleep 1)`
  without it. Real backend: no line from xonsh for a background start in an
  interactive session; `job_number` matches `jobs`. e2e (pipe input): `sleep 0.2 &⏎`
  prints `[1] ` and a pid; after a later input, `[1]+  Done` and `sleep 0.2`.
- **Refs**: A§10.5, A§10.6, A§12 (Job control), A§14 (Job table), decisions 8, 30, 66;
  xonsh `procs/jobs.py` `_clear_dead_jobs` (`:420`), `format_job_string` (`:447`),
  `print_one_job` (`:477`), `add_job` (`:493`), `clean_jobs` (`:516`).
- **Pitfalls**: notices are printed between inputs on the main thread, never from a
  signal handler or thread (the terminal belongs to ptk while the prompt is up); a job
  that ended while a foreground command ran is reported before the next prompt, after
  that command's output; `jobs` reads xonsh's table, which also holds `!(p)` jobs: that
  is xonsh's behaviour and stays.

### T7.6 Scripts: ^C and standard input

- **Concern**: decisions 68 (interim) and 69.
- **Files**: `src/xoxo/cli.py`, `src/xoxo/shell/execute.py`, `tests/test_cli.py`,
  `tests/e2e/test_scripts.py`.
- **Start**: T7.5.
- **Done**: (1) Decision 69: `xoxo` without `-c` or FILE whose stdin is not a terminal
  reads stdin to the end and runs it as `SourceFile("<stdin>", text)` with
  `interactive=False`, `rc=False`, `sys.argv = ["<stdin>"]`, exit status as a script.
  Today `echo 'echo hi' | xoxo` prints "Warning: Input is not a terminal (fd=0)." and
  prompts around `hi`. (2) Decision 68, interim, in one function of `cli`
  (`_interrupted(session) -> NoReturn`) so that the author's other options are a
  one-function change: a `KeyboardInterrupt` out of a script (FILE, `-c`, stdin)
  prints nothing, closes the session (temp dir), sets SIGINT to `SIG_DFL` and kills the
  process with SIGINT. Today: Python's traceback through xoxo and xonsh frames
  (`jobs.py` `proc_untraced_waitpid`), status 130. Rows (e2e, real processes):
  `echo 'echo hi' | xoxo` prints exactly `hi\n`, status 0; `printf 'false\necho no\n' |
  xoxo` status 1, no `no`; `xoxo < file.xo`; a script `sleep 10` started in its own
  session and sent SIGINT to its process group (as a terminal's ^C does) dies of
  SIGINT (`returncode == -2` without `uv run` in between), prints no traceback, and
  leaves its `TMPDIR` empty.
- **Refs**: A§12 (Scripts), A§17 decisions 49, 68, 69.
- **Pitfalls**: run the e2e processes with `sys.executable -m xoxo`, not `uv run`
  (uv turns a death by signal into an exit status); `sys.stdin.isatty()` is the test,
  so `xoxo < /dev/null` runs an empty script (status 0), as bash does.

### T7.7 Errors at the prompt: `$?` and command not found

- **Concern**: decisions 67 (interim) and 70.
- **Files**: `src/xoxo/shell/execute.py`, `src/xoxo/runtime/xonsh_backend.py`,
  `tests/shell/test_execute.py`, `tests/backend/test_xonsh_backend.py`,
  `tests/backend/test_xonsh_compat.py`, `tests/e2e/test_repl.py`,
  `tests/e2e/test_scripts.py`.
- **Start**: T7.6.
- **Done**: (1) Decision 67, interim, in one function of `execute`
  (`_status_after(error) -> Result | None`): after a reported error at the
  interactive top level, `$?` becomes `<returncode=1>` (cmd empty) for a run-time
  error that is not a `CommandError`; a `CommandError` leaves `$?` as `run` set it (the
  failed command); a syntax error (nothing ran) leaves it unchanged. Rows (pipe input
  or FakeBackend): `@ 1/0⏎@ $?` → `<returncode=1>`; `echo $UNSET⏎@ $?` →
  `<returncode=1>`; `@ x = $(false)⏎@ $?` → the failed `false`; `true⏎@ (⏎)⏎@ $?` →
  `<returncode=0>`; ^D then exits with `$?`'s status. (2) Decision 70: before calling
  `run_subproc`, `XonshBackend.start` resolves each command's first word as xonsh
  will (an alias; a word with `/`: the file; else xonsh's executable lookup through its
  commands cache); when one is not found it writes `xoxo: NAME: command not found` to
  fd 2 (so the current destination applies), starts nothing and returns a finished
  proc with status 127 for every command (M1–M6's statuses). xonsh's
  `$SUGGEST_COMMANDS` is pinned False. Rows (real backend): `nosuch` prints exactly that
  line and gives 127; `nosuch | cat` likewise; an alias, an absolute path, `./x` with the
  exec bit, a name in a `$PATH` directory added during the session run as before; a
  directory name and a non-executable file give what xonsh gives today, minus xonsh's
  "For full traceback" line. In a script, the failure rule then reports
  `xoxo: nosuch a: exit status 127` with carets (accepted: it names the statement).
  `XONSH.md` §4 already describes this (M6 review).
- **Refs**: A§10.6, A§12 (Errors at the prompt), decisions 18, 30, 67, 70; xonsh
  `procs/specs.py:687-721` (message, `suggest_commands`, `on_command_not_found`),
  `tools.py:1175` (`command_not_found`: Debian's handler, the localized line),
  `tools.py:1190` (`suggest_commands`), `tools.py:1255` ("For full traceback set").
- **Pitfalls**: a pre-check that disagrees with xonsh's resolution is worse than
  xonsh's noise: every row above runs against real xonsh, and
  `test_xonsh_compat.py` pins the lookup function used; the check costs one lookup per
  command, so keep it to the commands cache (no `$PATH` walk).

### T7.8 Signals and the temp directory

- **Concern**: a shell ended by SIGTERM or SIGHUP leaves no temp dir (A§10.3).
- **Files**: `src/xoxo/shell/startup.py`, `src/xoxo/runtime/session.py`,
  `src/xoxo/runtime/xonsh_backend.py` (hang up jobs), `tests/e2e/test_scripts.py`,
  `tests/e2e/test_repl.py` or the manual scenarios.
- **Start**: T7.7.
- **Done**: `start_session` installs handlers for SIGTERM and SIGHUP that close the
  session (temp dir), and for SIGHUP on an interactive session first send SIGHUP to
  xonsh's jobs (bash); then they restore `SIG_DFL` and kill the process with the same
  signal. First list what xonsh already installs after `start_session`
  (`signal.getsignal`) and keep its behaviour for what it handles (terminal setup, E8).
  Today (M6 review, measured): a `xoxo -c 'x = $(echo a)⏎sleep 5'` killed by SIGTERM or
  SIGHUP leaves its `/tmp/xoxo-*` directory. Rows (e2e, `sys.executable -m xoxo`, own
  process group, `TMPDIR` a temp dir): SIGTERM → `returncode == -15`, `TMPDIR` empty;
  SIGHUP → `-1`, empty; the REPL (pipe input, a long `sleep` running) on SIGHUP →
  `-1`, empty. The SIGINT row of T7.6 still passes.
- **Refs**: A§10.3, A§12 (Signals), A§14.
- **Pitfalls**: the handler runs between bytecodes on the main thread: it must only
  remove files and re-kill, never print through ptk or touch xonsh's job table beyond
  sending signals; a child started in the foreground gets the terminal's signals
  itself (interactive) and xoxo's handler runs once it is back.

### T7.9 Completion follow-ups

- **Concern**: the completion gaps left from the M4 review and found in M6.
- **Files**: `src/xoxo/completion/` (`analyze_u.py`, `contexts.py`, `routes.py`,
  `providers/paths.py`, `providers/flags.py`, `providers/carapace.py`, `rank.py`,
  `quoting.py`, `ptk.py`), `tests/completion/`.
- **Start**: T7.8.
- **Done**:
  1. Markers outside the menu: a lone marker is applied by ptk as a completion and
     the menu closes, so `ls nosuch/⇥` shows nothing: show markers in ptk's bottom
     toolbar (or as a non-insertable menu row: pick the one ptk supports without
     inserting text) until the next keystroke.
  2. A marker when the first name of an attribute chain is not defined
     (`x = os.pa⇥` without `import os`): today silent.
  3. `${X:-¦` completes paths in the default part: today "no directory before a
     substitution" (`CmdArg.raw` comes from the whole word).
  4. The value of `--opt=value` and `a=b` arguments: paths complete the part after the
     first unquoted `=` (`--prefix=/us⇥`, and `--prefix=~/⇥` with decision 59); today
     the whole word is taken as a path ("No such file or directory: --prefix=/").
     Insertion keeps the `--opt=` part.
  5. Capture flags: `CaptureFlags` gets the opener and the letters already typed, and
     the provider offers only letters that change something (S§4.3): after `$(-`:
     `e`, `O`; after `![-` or `!(-`: `o`, `e`; after `$(-e`: `O`; nothing after
     `![-oe`. Today the four letters always.
  6. Carapace file lists come in its own order (`cat ~/⇥` by codepoint, `cd ~/⇥` by
     casefold): sort within one tag by the A§13.6 key.
  7. F2 streaming only if command names exceed 30 ms p95 on the target machines
     (A§13.8); measure and record the number in the commit body either way.
  Rows: one per item in `tests/completion/contexts.py` or the provider tests; the
  quoting round trip passes with `--hypothesis-seed=1` to `6`.
- **Refs**: A§13.1, A§13.3, A§13.6, A§13.8, S§4.3, M4 review (outcome), decision 59.
- **Pitfalls**: every new context field keeps `analyze` free of runtime state
  (criterion P1); item 1 must not delay the menu (F2); item 4 must not route `NAME=`
  at command position (that is `EnvAssignVal`, unchanged).

### T7.10 Reserved placeholder names

- **Concern**: a user name of the form `__xh<digits>__` is taken for a placeholder
  (M5 review).
- **Files**: `src/xoxo/syntax/parser.py`, `tests/syntax/test_diagnostics.py`.
- **Start**: T7.9.
- **Done**: a `PY` token of P text matching `PLACEHOLDER_RE` (or the sentinel names
  `__xoxo_vp__`, `__xoxo_lp__`, `__xoxo_up__`, `__xoxo_it__`, `__xoxo_paren__`) is an
  ERROR "`__xh0__` is a name reserved by xoxo" at the name; inside strings it stays
  text (A§9.2 already skips string constants). Rows: `@ __xh0__ = 1`,
  `@ print(__xoxo_vp__)`, `@ "__xh0__"` (no error).
- **Refs**: A§9.2, M5 review (outcome).
- **Pitfalls**: the check reads tokens (the parser has them), not text, so a name in
  a comment or a string never trips it.

### T7.11 README and manual scenarios

- **Concern**: user documentation and the release checklist (A§15).
- **Files**: `README.md`, `tests/e2e/README.md` (new).
- **Start**: T7.10.
- **Done**: `README.md`: what xoxo is (two paragraphs from `NOTES/INTENT.md`), install
  and run (`uv tool install .`, `uv run xoxo`), using it as a terminal's shell (the
  terminal emulator's command; a login shell is not supported yet), a ten-line tour
  (U by default, `@ ` and `$ `, `$(…)`, `![…]`, `!(…)`, value pipes, blocks), the rc file
  with the settings (`prompt`, `history_path`, `completion_timeout`, `carapace`) and
  the starship example, history (prompt_toolkit's; atuin works alongside), completion
  (carapace for arguments), reserved names (`__xh…__`, `__xoxo_…__`), links to
  `SPEC.md`, `XONSH.md` and `ARCHITECTURE.md`. Examples are written after `$ ` as the
  docs do (decision 60). `tests/e2e/README.md`: the manual agent-tui scenarios, each
  with the keys to send and what to see: Tab menus (commands, paths, carapace, the y/n
  question of T7.4), auto-suggest and ^R, ^Z then `jobs` then `fg`, `sleep 2 &` and its
  notices, ^C during `sleep` (status 130), `less` full screen, a multi-line `for`
  block with continuation and indentation, a pasted multi-line block (bracketed paste),
  the starship prompt if installed, SIGHUP by closing the terminal (no temp dir left).
- **Refs**: A§12, A§15, decisions 5, 36, 48, 60, 65, 66.
- **Pitfalls**: every example in the README runs as written on the built shell (try
  each once); keep it short: the SPEC and XONSH.md are the references.

### T7.12 CI

- **Concern**: the workflow on the lowest and newest supported Python, with the perf
  step (M7 exit criteria).
- **Files**: `.github/workflows/test.yml`.
- **Start**: T7.11.
- **Done**: the matrix runs the suite on 3.12, 3.13 and 3.14 and the perf step on 3.12
  and 3.14 (`if:` on the step); the perf step loses `|| [ $? -eq 5 ]` (there are perf
  tests now); `carapace` is not installed on the runner, so its tests must skip
  cleanly (check). The repository has no remote yet: run each step's command locally in
  a clean clone with `UV_PROJECT_ENVIRONMENT` per version (3.12 and 3.14) and record
  the results in the commit body; the author pushes. If a perf budget fails only
  because of a slow machine, say so in the commit body instead of raising the budget.
- **Refs**: A§13.8, A§16, M7 exit criteria.
- **Pitfalls**: the workflow must not read the developer's config (the test fixtures
  already isolate xonsh's and xoxo's; check `HOME` is not needed); check that the
  action versions in the file exist when the remote is set up (a note in the commit
  body).

### T7.13 M7 end to end

- **Concern**: the M7 exit check.
- **Files**: `tests/e2e/test_repl.py`, `tests/e2e/test_scripts.py`,
  `tests/e2e/README.md`, `NOTES/STATUS.md`.
- **Start**: T7.12.
- **Done**: on Python 3.12 (`UV_PROJECT_ENVIRONMENT=/tmp/xoxo-py312 uv run --python
  3.12 …`): the full suite, `-m perf`, and every manual scenario of
  `tests/e2e/README.md` run with agent-tui against `python -m xoxo` with a temp
  `HOME`-like setup (`XDG_CONFIG_HOME`, `XDG_STATE_HOME` in a temp dir, an rc that sets
  a prompt callable); each scenario's result goes in the commit body. One e2e REPL row
  per M7 task that a pipe can show is present (T7.2–T7.7). A few minutes of free use
  of the shell (M6 lessons) with what is found either fixed (if small) or listed in
  `NOTES/STATUS.md` for the M7 review.
- **Refs**: M7 exit criteria, A§12, A§15.

### M7 review (outcome)

Accepted with fixes; **the MVP is complete**. Runs of the review (2026-11-18): Python
3.14, 3707 passed, 1 skipped, 6 xfailed (97 s); Python 3.12, 3699 passed, 9 skipped, 6
xfailed; `-m perf` 22/22 three times (3.14 twice, 3.12 once), none flaky; hypothesis
seeds 1–6 on `tests/syntax`, `tests/completion` and `tests/compiler`, 2916 passed each;
ruff, ruff format and mypy strict clean; a full run leaves the count of `/tmp/xoxo-*`
unchanged. The exit criteria hold: no `.rc`, `<rc=`, `?(` (but the parser's error row)
or "Today" remark is left; the suites and budgets pass on 3.12 and 3.14; T7.12 ran the
CI steps in a clean clone; the manual scenarios pass on 3.12 except scenario 11 (the
bottom toolbar), which agent-tui cannot draw and the author checks in a terminal
(decision 79). Every item of A§18 "In" is built.

Tried by hand (HOME, XDG_* and TMPDIR in a scratch dir): scripts through `-c` and
stdin; the REPL through agent-tui on 3.14 and 3.12 (prompt, Tab question then `n`, ^C,
`y`; path menus; job notices; `!(…)` jobs; a block; ^Z, `jobs`, ^D twice, `fg`, ^C;
errors and `$?`; `cd -`; `history`; `x |> len`; hang-up with a running `sleep` leaves
no process and no temp dir). The design held: `XonshBackend` is still the only module
that touches xonsh, and every M7 behaviour that needed xonsh's internals sits behind a
`Backend` method or an alias change there, pinned by compat rows; the `last_result`
setter keeps `$?` and `$LAST_RETURN_CODE` one; `shell.execute` holds every script
entry point and the one function per interim decision (67, 68) that T7.6–T7.7 asked
for; markers left the menu without touching the engine (`on_markers`).

Deviations accepted and recorded in ARCHITECTURE.md: T7.5 wraps xonsh's
`print_one_job` and has its own ^D check (decision 80, A§10.6, A§12); T7.6's ^C logic
lives in `shell.execute` (`guarded`, `_interrupted`; `cli` cannot import the runtime);
T7.7 uses `locate_executable` (decision 82) and pins `$SUGGEST_COMMANDS` and
`$XONSH_SHOW_TRACEBACK`; T7.8's handlers replace xonsh's (decision 83); T7.9 shows
markers in the bottom toolbar (decision 79), does not stream F2 (12.5–13 ms median,
14–17 ms p95 for an empty or one-letter prefix) and asks carapace about a `${X:-`
default for a command it knows (A§13.3); T7.10's `RESERVED_NAME` lives in
`syntax.keywords` (the parser cannot import the compiler; A§5.3); T7.11's README uses
`which` because S§14's `$ type ls` fails (decision 87, for the author); T7.0c's
`$LAST_RETURN_CODE` is exported to children, as xonsh does (decision 77); T7.0d leaves
`?(ls)` at a statement start to Python's "invalid syntax" (`?(` was never xonsh's;
A§20); T7.1 resets `$?` after the rc (decision 81); ^C at the Tab question counts as
"any other key" (A§12); `job_mark` of a job xonsh already cleared is `+` (A§12). The
tilde after `a=` listed as open by T7.0e is escaped since T7.9 (`a=\~x`; the round-trip
alphabet has `=~`). The README's "atuin works alongside" was wrong (atuin needs shell
hooks): corrected by this review.

Turned into fixes (T8.0): a failed `$(…)` drops what it captured
(`CommandError.output` is `None`, decision 78); `jobs` and `fg` print xonsh's job
dicts, and `fg` then ^C leaves `$?` at 0 (decision 74); after ^R, Enter only ends the
search and the next Enter inserts a newline (decision 76); a history file whose
directory disappears makes ptk raise at the next save; `history` prints xonsh's "backend
is not ready" text (decision 72); a command not found ignores `2>/dev/null`, and `x`,
`export`, `alias` get no hint (decision 73); `cd -` prints nothing (decision 75); test
isolation of HOME and XDG only for tests that boot xonsh (the T7.3 incident); the
prompt's "reported once" flag is a class attribute; `analyze._OPENERS` spells the
opener texts a second time.

Lessons: the manual scenarios said "`jobs` lists it", and a list that was a Python
`repr` passed: a scenario names the exact text to see. A wrapper around one
third-party function, pinned by a compat row (T7.5), costs less than toggling global
state and keeps xonsh's other duties. Isolation that only some tests request leaks
through the first script that runs outside them: make it autouse. A library's "safe
mode" is a claim to test with the trap namespace before designing on it: jedi's runs
user code (A§13.9).


## M8 — Highlighting and Python inference

- [x] T8.0a M7 review fixes: errors and commands
- [x] T8.0b M7 review fixes: job lines
- [x] T8.0c M7 review fixes: line editing, history file, `cd -`
- [x] T8.0d M7 review fixes: test isolation and tidying
- [x] T8.1 Highlighting classes (`syntax.highlight`)
- [x] T8.2 Highlighting in the REPL (`shell.lexer`, shared scan, F8)
- [x] T8.3 jedi: measurement and design check
- [x] T8.4 Shadow Python (`completion.shadow`)
- [x] T8.5 jedi provider
- [x] T8.6 jedi through value-pipe stages
- [x] T8.7 Smart case
- [x] T8.8 M8 end to end

The first post-MVP milestone, in the author's order (highlighting, completion, then
nested blocks). The T8.0 tasks come first and in order. T8.1–T8.2 (highlighting) and
T8.3–T8.6 (jedi) are independent of each other but are done in this order; T8.3
writes no product code: it measures and settles decision 85 before T8.4–T8.5 build on
it, and if it changes the design it updates A§13.9 and the Done lists of T8.4–T8.6 in
the same commit (stop and report instead if the change is large). T8.7 is last and
small: decision 86 waits for the author's confirmation like every "light" decision,
so it is built as the interim.

From M7 for M8 implementers: `XonshBackend` stays the only importer of xonsh, and
user-facing text comes from xoxo's layers (T8.0a moves the last piece out of the
backend); jedi is imported only by `completion/providers/jedi.py`, never before the
first prompt (F5), and no object of the session reaches it (P2, decision 85). Every
manual scenario names the exact text to see. Never run anything against the real HOME:
tests have an autouse isolation after T8.0d, and every manual run uses temp
`HOME`/`XDG_*`/`TMPDIR` (`tests/e2e/README.md`, Setup). After a scanner change, run the
rule-1, statement-start and scan-cache properties with seeds 1–6 (M8 does not plan
one).

### T8.0a M7 review fixes: errors and commands

- **Concern**: what the shell says when a command fails or is not found (decisions 72,
  73, 78).
- **Files**: `src/xoxo/runtime/backend.py`, `src/xoxo/runtime/notfound.py` (new),
  `src/xoxo/runtime/ops.py`, `src/xoxo/runtime/xonsh_backend.py`, `tests/fakes.py`,
  `tests/runtime/test_ops.py`, `tests/runtime/test_notfound.py` (new),
  `tests/backend/test_xonsh_backend.py`, `tests/backend/test_xonsh_compat.py`,
  `tests/e2e/test_repl.py`, `tests/e2e/test_scripts.py`, `tests/test_layers.py` (the
  new module), `XONSH.md`.
- **Start**: M7 review.
- **Done**:
  1. Decision 78. In `Ops.capture` (`ops.py`), a failed last `Result` raises
     `CommandError` of a new `Result(value.returncode, value.pipestatus, out, err,
     value.cmd)` that holds the text the capture read (decoded, not stripped, as `.out`
     always is: decision 27): streams `out` or `both` → `out=text`, `err=None`; `err` →
     `err=text`, `out=None`. `$?` stays the pipeline's own `Result` (unchanged). Today
     `e.output` is `None` for every failed `$(…)`. Rows (`test_ops.py`, FakeBackend with
     scripted output): `$(…)` of a command writing `x\n` and failing with 3 →
     `e.output == "x\n"`, `e.stderr is None`, `e.returncode == 3`; `-e` (merged) →
     `.output` holds both streams in order, `.stderr is None`; `-eO` → `.output is
     None`, `.stderr` the text. e2e script: `try:⏎    x = $(sh -c "echo out; exit
     4")⏎except subprocess.CalledProcessError as e:⏎    print(repr(e.output))` prints
     `'out\n'`. The one-line report (`str(e)`) does not change.
  2. Decision 73, the message moves. `Proc` gains `not_found: int | None` (A§10.5): the
     index of the first command the backend could not find, or `None`.
     `XonshBackend.start` keeps deciding (`_not_found`, unchanged) but no longer writes:
     it returns `_ExitedProc(*[127] * n, not_found=i)`; `XonshProc` and every fake set
     `not_found = None` (FakeBackend: a command whose name it is told is missing gives
     `not_found`). `Ops.run` and `Ops.start` call one private helper right after
     `backend.start` (before the plan's files are read): when `proc.not_found` is set it
     writes `runtime.notfound.not_found_message(name, session.namespace)` where that
     command's stderr goes, read from its wired redirections (`plan.wired[i]`, so the
     capture files that `_wire` added count): the last fd-2 redirection with mode `w`
     or `a` → that file, opened in that mode; a fd-2 `dup` to 1 → the last fd-1
     redirection with mode `w` or `a`, if any; otherwise the current fd 2
     (`os.write(2, …)` after `flush_std()`). An `OSError` on the file → the current fd
     2. Rows (`test_ops.py`): `nosuch` → fd 2; `nosuch 2> f` → `f` holds the line and fd
     2 nothing; `nosuch 2>> f` appends; `nosuch &> f`; `nosuch 2>&1 > f` → `f`
     (decision 28); `nosuch 2>&1 | cat` → fd 2; `![-e nosuch].err` and `$(-e nosuch)`
     hold the line (the capture's file); `nosuch &` writes the line and announces no
     job. e2e script: `nosuch 2>/dev/null || echo missing` prints only `missing` (the
     script goes on: the left operand of `||` is not checked).
  3. Decision 73, the hint. `runtime/notfound.py` (stdlib only; A§5.3):
     `not_found_message(name: str, namespace: Mapping[str, object]) -> str` returns
     `xoxo: NAME: command not found\n`, then at most one `hint: …\n` line: for a
     `name.isidentifier()` that is a key of `namespace` (not of `builtins`):
     "`NAME` is a Python name: `@ NAME` for its value"; else by name: `export` →
     "set a variable with `$NAME = \"value\"`, or `NAME=value cmd` for one command";
     `unset` → "`del $NAME`"; `alias` → "`aliases[\"name\"] = \"cmd args\"`"; `history`
     → "the history is prompt_toolkit's: Up, and ^R to search"; `type` → "`which NAME`
     says what a name runs". Rows (`test_notfound.py`, a table): each name with and
     without a namespace entry; `print` (a builtin, not in the namespace) gets none. e2e
     REPL (pipe input): `x = [1]⏎x |> len⏎` prints the not-found line, the hint, then
     `xoxo: x: exit status 127` (the value pipe's `CommandError`, decision 18).
  4. Decision 72. `XonshBackend.__init__` deletes `XSH.aliases["history"]` (next to the
     `@` aliases). Rows: backend: no `history` alias; compat: xonsh still defines one
     (a rename is noticed); e2e REPL: `history⏎@ $?⏎` shows the not-found line, its
     hint and `<returncode=127>`.
  5. `XONSH.md`: §4's command-not-found row (the hint, the line follows `2>`), §9's
     history row ("no `history` command; it says where history is").
- **Refs**: A§10.5, A§10.6, A§12 (Errors at the prompt, History), decisions 18, 27, 28,
  51, 70, 72, 73, 78.
- **Pitfalls**: the backend still decides "not found" (it knows aliases and the
  runtime's lookup); `Ops` only writes the words. The message goes out before the
  plan's files are read, so a capture sees it. `Ops` must not grow a second copy of
  `_wire`'s rules: read the final redirections of the wired command. `namespace` is
  read, never called (a key test, no `getattr`).

### T8.0b M7 review fixes: job lines

- **Concern**: decision 74: `jobs`, `fg` and `bg` in bash's words.
- **Files**: `src/xoxo/runtime/jobs.py`, `src/xoxo/runtime/xonsh_backend.py`,
  `tests/runtime/test_ops.py` (or a new `tests/runtime/test_jobs.py` for the line
  formats), `tests/backend/test_xonsh_backend.py`,
  `tests/backend/test_xonsh_compat.py`, `tests/test_layers.py` (`xonsh_backend` may
  import `runtime.jobs`, A§5.2), `tests/e2e/README.md` (scenarios 8 and 9 with the
  exact lines), `XONSH.md` (§9, job control).
- **Start**: T8.0a.
- **Done**:
  1. `runtime.jobs.job_line(number, mark, state, cmd) -> str`: bash's
     `[1]+  Stopped                 sleep 30` (the column of `notice_line`, which
     becomes a call of it); `state` is `Running`, `Stopped`, or `status_text(code)`
     for an ended job; a running background job's command ends with ` &`, as bash.
     Rows: each state, the padding, a mark of `-` and of a space.
  2. `XonshBackend.__init__` replaces the aliases `jobs`, `fg` and `bg` with xoxo
     functions of the module (xonsh's callable-alias signature, `(args, stdin=None)`
     returning `(out, err, status)`; `fg` and `bg` keep xonsh's `@unthreadable`, so
     they run on the main thread with the terminal). They read xonsh's table only
     through `get_jobs()` and `get_tasks()`. `jobs`: one `job_line` per job in
     increasing number, mark by `job_mark`, state from xonsh's `status` ("running",
     "stopped"/"suspended", "done"). `fg`, `bg`: the job argument is none, `N`, `%N`,
     `+`, `%+`, `%%`, `-` or `%-` (anything else: `fg: %x: no such job`, status 1;
     no job: `fg: no current job`, status 1, bash's words); `fg` prints the command,
     `bg` prints `[N]+ cmd &`, then each calls xonsh's `resume_job(args, wording)` with
     the job number and xonsh's own print silenced (T7.5's `_SILENT`); `fg` returns the
     job's status as `XonshProc.wait` normalizes it (148 if it was stopped again),
     read from the job's pipeline after the resume; `bg` returns 0.
  3. Rows (backend, real processes): `sleep 0.3 &` then `jobs` prints
     `[1]+  Running                 sleep 0.3 &`; `sh -c 'sleep 0.2; exit 3' &` then
     `fg %1` prints `sh -c 'sleep 0.2; exit 3'` and gives 3; `fg %9` and `fg` with no
     job give bash's messages and 1; compat: `resume_job`'s signature, the `status`
     values, `fg.__xonsh_threadable__ is False`. Manual scenario 9: `sleep 30`, Ctrl+z,
     `jobs` prints `[1]+  Stopped                 sleep 30`; `fg` prints `sleep 30`;
     Ctrl+c; `@ $?` shows `<returncode=130>`.
- **Refs**: A§10.6, A§12 (Job control), decisions 66, 74, 80; xonsh `procs/jobs.py`
  `jobs` (`:583`), `resume_job` (`:596`), `fg` (`:639`), `bg` (`:651`).
- **Pitfalls**: xonsh's "Stopped" line after ^Z is a signal message of its pipeline
  (`pipelines.py:58`) and stays; `jobs` output goes to the alias's stdout (so
  `jobs | cat` works), error messages to its stderr; never change xonsh's job table
  beyond what `resume_job` does.

### T8.0c M7 review fixes: line editing, history file, `cd -`

- **Concern**: decisions 75 and 76; the history file going away mid-session.
- **Files**: `src/xoxo/shell/keys.py`, `src/xoxo/shell/repl.py`,
  `src/xoxo/runtime/xonsh_backend.py`, `tests/shell/test_keys.py`,
  `tests/e2e/test_repl.py`, `tests/backend/test_xonsh_backend.py`,
  `tests/backend/test_xonsh_compat.py`, `tests/e2e/README.md` (scenario 7),
  `XONSH.md` (a `cd -` row in §9).
- **Start**: T8.0b.
- **Done**:
  1. Decision 76. A binding for Enter with `filter=is_searching`: call
     `prompt_toolkit.search.accept_search()`, put the default buffer's cursor at the end
     of its text, then `handle_enter(buffer)`. The existing `~is_searching` binding is
     unchanged. Rows (pipe input, `send_later` as T7.3's): with `echo hello` in the
     history, `^R hel ⏎` prints `hello` with no second Enter; T7.3's
     `test_ctrl_r_searches_the_history` (`{CTRL_R}hel{ENTER}{CTRL_E}{ENTER}`) is
     rewritten to that. Scenario 7 of `tests/e2e/README.md` says so.
  2. History file errors. `make_history` returns a `FileHistory` subclass whose
     `store_string` catches `OSError`: the first time it prints the same line as at
     startup (`xoxo: history: <path>: <reason>; not saved`); entries stay in ptk's
     memory list (ptk's `append_string` adds them before `store_string`). Row (pipe
     input): delete the history directory after the first input; the second input
     runs, one warning line, no traceback, Up still recalls both.
  3. Decision 75. `XonshBackend.__init__` wraps `XSH.aliases["cd"]`: after a `cd -`
     that succeeds, the wrapper returns xonsh's result with the new directory and a
     newline as stdout (bash prints `$PWD`). Rows (backend): `cd /tmp` prints nothing;
     `cd /tmp` then `cd -` prints the first directory; `cd -` with no `$OLDPWD` keeps
     xonsh's message and status. Compat: `xonsh.dirstack.cd` returns `(out, err,
     status)`.
- **Refs**: A§12 (Continuation, History, `cd -`), decisions 5, 75, 76.
- **Pitfalls**: the search binding must not fire with the completion menu open or
  outside a search; the `cd` wrapper keeps xonsh's threadability attributes, if `cd`
  has any (it has none in 0.25: a compat row says so).

### T8.0d M7 review fixes: test isolation and tidying

- **Concern**: the T7.3 incident (a run wrote the real `~/.local/state/xoxo/history`),
  state kept in classes, a second spelling of the opener texts.
- **Files**: `tests/conftest.py`, the e2e helpers (`tests/e2e/*.py`),
  `src/xoxo/shell/prompt.py`, `src/xoxo/shell/repl.py`, `tests/shell/test_prompt.py`,
  `src/xoxo/syntax/tokens.py`, `src/xoxo/completion/analyze.py`,
  `src/xoxo/completion/providers/python.py`, `tests/syntax/` (one row).
- **Start**: T8.0c.
- **Done**:
  1. `isolated_home` (`conftest.py`) becomes session-scoped and **autouse**: every test,
     and every process a test starts, sees `HOME` and each of `STATE_VARS` in a temp
     dir (today only the tests that boot xonsh do). The e2e helpers pass the same
     values to `python -m xoxo`. A session-scoped autouse check records, before the
     run, whether `~/.local/state/xoxo`, `~/.config/xoxo` and `~/.cache/xoxo` exist and
     their mtimes, with the real home from `pwd.getpwuid(os.getuid()).pw_dir`, and
     fails at the end of the session naming any that changed. The "Tests first-class"
     convention at the top of this file says so (it names the xonsh fixture today).
  2. `prompt._Failing.reported` (a class attribute shared by every session) becomes
     the state of an object that `Repl` owns and passes to `prompt_text`; the tests stop
     resetting a class attribute.
  3. `analyze._OPENERS` (`Tok` → opener text) moves to `syntax.tokens` as
     `FLAG_OPENER_TEXT`, next to `FLAG_OPENERS`; a row asserts its keys are
     `FLAG_OPENERS` (M6 lesson: sets of token kinds live in `syntax.tokens`).
  4. `providers/python.py`: the "is not defined" return (`return iter(\n()\n), f"…"`)
     names its marker first, so it reads as one line.
- **Refs**: TASKS conventions ("No test may touch the user's … configuration"), A§15,
  M6 and M7 lessons.
- **Pitfalls**: with `HOME` patched for every test, rows that expect a real home
  directory (paths provider `~/` rows, `config.rc_path()`) read it from the fixture;
  the end-of-session check must not create the directories it looks at.

### T8.1 Highlighting classes (`syntax.highlight`)

- **Concern**: tokens → styled spans, a pure function (A§12.1).
- **Files**: `src/xoxo/syntax/highlight.py` (new), `tests/syntax/test_highlight.py`
  (new).
- **Start**: T8.0d.
- **Done**: `Styled(start, end, cls)` (frozen dataclass, slots) and `spans(text: str,
  result: ScanResult) -> list[Styled]`, with the classes and the command-position rule
  of A§12.1, read from `Tok`, `Token.mode` and `Token.space_before`. A word of several
  parts gets one span per part; every part of a command's first word is `u.command`.
  Zero-width tokens give no span. Rows (a compact rendering, `cls[text]` per span, gaps
  omitted), one per class and per command-position rule: `ls -la | grep py`;
  `FOO=1 make -j4` (`u.assign[FOO=]`, then `make` is the command);
  `cat < f.txt | wc -l` (`<` and `f.txt` are not the command); `! grep x f`;
  `(cd src; ls)`; `a && b || c; d &`; `echo "a $HOME @(x)" 'b' \$`;
  `x = $(git log -1) |> len`; `@ print(x)`; `$ type ls`; `print(1)` (`p.builtin`);
  `if x: pass`; `match = 3` (an assignment, `match` is a name); `match x:` (keyword);
  `for f in fs: $ wc -l @(f)`; `@deco`; `@@` (first line of a file); a U comment and
  a P comment; `![-e make] |> .err`; `@ "x" |$ cat`; `jq . <| data`; `echo e> f`
  (`error`); `ls {a,b}` (`error`). Property (hypothesis, the rule-1 fragments of
  `test_rule1.py`): spans are in order, do not overlap and stay in the text; a span's
  mode prefix is its token's mode; every `ERROR` token is covered by `error` spans. Every
  SPEC §14 line and `tests.cases.mixed_text` gives spans without an exception.
- **Refs**: A§6.1, A§7, A§12.1, decision 84.
- **Pitfalls**: decide command position from tokens, never by re-reading text (the
  scanner decided where words end, and `space_before` says where a word starts); a
  `$ ` statement inside a block is a U list; a value pipe's U stage after `|$ ` starts
  with a command; keep `syntax` free of ptk (A§5.2).

### T8.2 Highlighting in the REPL (`shell.lexer`, shared scan, F8)

- **Concern**: the ptk side of A§12.1 and the scan shared with completion.
- **Files**: `src/xoxo/shell/lexer.py` (new), `src/xoxo/shell/repl.py`,
  `src/xoxo/shell/completer.py`, `src/xoxo/completion/engine.py`,
  `src/xoxo/completion/analyze.py`, `src/xoxo/config.py`, `tests/shell/test_lexer.py`
  (new), `tests/shell/test_lexer_perf.py` (new, marker perf), `tests/shell/test_repl.py`,
  `tests/e2e/README.md` (a scenario), `README.md` (settings), `XONSH.md` (§9: a
  highlighting row).
- **Start**: T8.1.
- **Done**: `XoxoLexer(cache: ScanCache)` (a ptk `Lexer`): `lex_document(document)`
  scans `document.text` once through the cache and returns `get_line(n)`, which builds
  the fragments of line `n` from `syntax.highlight.spans` (bisect over the span starts;
  a line past the end gives `[]`), each with style `class:xoxo.<mode> class:xoxo.<cls>`
  (for example `class:xoxo.u class:xoxo.u.command`). `make_style(overrides) -> Style`:
  the default classes of A§12.1 (ANSI color names, no backgrounds, chosen so that
  `u.command` and `p.keyword` stand out and `u.word`/`p.name` stay plain), updated by
  `overrides`. `Config` gains `highlight: bool = True` and `style: dict[str, str]`
  (default empty). `Repl` builds one `ScanCache` and passes it to `XoxoLexer` and to
  `session_completer(…, cache=cache)`, which gives it to `Engine(sources,
  cache=cache)` and on to `Analyzer(cache)` (`Analyzer()` without one still makes its
  own: the CLI and tests). `PromptSession(lexer=…, style=…)`; with `config.highlight`
  False, no lexer. Rows: the fragments of a two-line input, line by line; a
  `config.style` override reaches the style; `highlight=False` → no lexer; the lexer
  and the analyzer hold the same cache object; an input typed at the prompt still runs
  the same (pipe input). Perf (F8, A§13.8): a one-character edit at the end of a
  10 kB `tests.cases.mixed_text` buffer, `lex_document` plus `get_line` for its last 40
  lines, ≤ 2 ms p99 (CI 3×); a 300-character statement from an empty cache ≤ 1 ms p99.
  F5's import check still passes (the lexer imports nothing from `completion`).
  Manual scenario (exact colors are the style's; the scenario checks classes by their
  ANSI codes in `agent-tui screenshot`): `ls -la | grep py` shows `ls` and `grep` in
  the command style; typing `x = 1` turns `x` from the command style to a Python name
  as `=` comes; `echo e> f` shows `e>` in the error style; `config.highlight = False`
  in the rc gives a plain prompt.
- **Refs**: A§12.1, A§13.7, A§13.8 (F1, F5, F8), A§14, decision 84.
- **Pitfalls**: ptk calls the lexer on the UI thread at each render and caches it per
  text: no work in `get_line` beyond its line; the cache is shared with the completion
  thread, which is safe only because `ScanCache` replaces its snapshot whole (do not
  add mutable state to it); the default style must read on dark and light terminals.

### T8.3 jedi: measurement and design check

- **Concern**: settle decision 85 and the warm-up list by measurement (A§13.9) before
  any product code.
- **Files**: `pyproject.toml`, `uv.lock` (jedi), `NOTES/2026-11-19_jedi-measurement.md`
  (new; the script in an appendix, as in the completion study), `ARCHITECTURE.md`
  (§13.8, §13.9, decision 85's row).
- **Start**: T8.2.
- **Done**:
  1. `jedi>=0.19` is a dependency (`uv add jedi`); the 3.12 environment syncs.
  2. A script (in the note's appendix, run with `uv run python -I`, never under `src/`
     or `tests/`) measures, on 3.12 and 3.14, for the shapes of A§13.9's measurement
     list plus `it`-chains (`__xoxo_v0__ = …; it = …; it[0].`): import time; first
     completion in a fresh process with an empty jedi cache directory; warm median and
     p95 over 20 runs. For (A) `jedi.Interpreter` over a namespace filtered to plain
     objects (modules without `__getattr__`, instances whose class chain defines no
     `__getattr__`, `__getattribute__`, `__dir__` and whose metaclass is `type`) and
     (B) `jedi.Script` with `InterpreterEnvironment()` over the shadow source with the
     declarations of A§13.9.
  3. P2: the trap objects of `tests/completion/test_properties.py`, plus an instance
     whose class defines `__getattr__`, `__getattribute__`, `__dir__`, a property, a
     `__wrapped__` property; a class with a metaclass `__getattribute__`; a module
     object with a module `__getattr__`; a list holding a trap; a dict whose values are
     traps. For each design and each trap: does it fire. And imports: `sys.modules`
     before and after a completion whose declarations name a pure-Python module not yet
     imported (it must stay unimported) and a compiled module that is imported.
  4. The warm-up: which shapes to infer once so that the first Tab on each measured
     shape is ≤ 300 ms (F4); how long that warm-up takes; while it runs in its thread,
     the extra latency of a keystroke in a ptk pipe-input session and whether any key
     is lost.
  5. The outcome, in A§13.9 and decision 85's row: design (B) stays unless (A) passes
     every trap of item 3, containers included; the warm-up list; the F4 numbers in
     A§13.8. If the outcome changes what T8.4–T8.6 say, update them in this commit; if
     the change is large (neither design passes P2, or F4 cannot hold), stop and report.
- **Refs**: A§13.8 (F4), A§13.9, completion study §1.1 (P2), §1.2 (F4), §4.4,
  decision 85.
- **Pitfalls**: point `jedi.settings.cache_directory` at a temp dir per cold run (the
  run's `HOME` is a temp dir too); measure cold numbers in fresh processes; the GIL
  measurement needs the warm-up and the typing in one process.

### T8.4 Shadow Python (`completion.shadow`)

- **Concern**: the expression before a `.` as plain Python, from the tokens (A§13.9).
- **Files**: `src/xoxo/completion/shadow.py` (new), `src/xoxo/completion/contexts.py`
  (`Expr`, `Shadow`), `src/xoxo/completion/analyze_p.py`,
  `src/xoxo/shell/complete.py` (`--complete` JSON of the new base),
  `tests/completion/contexts.py`, `tests/completion/test_shadow.py` (new),
  `tests/completion/test_properties.py`.
- **Start**: T8.3.
- **Done**: `Shadow(source: str, line: int, column: int, free_names: tuple[str, ...],
  env: tuple[tuple[str, str], ...])` (`env`: placeholder → variable name; the
  provider types them, analysis reads no runtime state) and `Expr(shadow)` as a
  `PyBase`. `shadow_of(text, cursor, tokens, dot) -> Shadow | Nothing` walks back from
  the `.` at `tokens[dot]` over one primary (A§13.9) within the statement's tokens; the
  source is the preamble (placeholder declarations; `from xoxo.runtime.types import
  Result, Job` only when used) plus `text[start:dot] + "." + prefix` with each xoxo
  form replaced by its placeholder. `analyze_p` returns `Py(Expr(…), prefix, span)`
  where it returned `_INFERENCE` for a base after a `.`, when `shadow_of` finds a
  primary; the other `Nothing` reasons stay. Rows (`test_shadow.py`, text with `¦` →
  shadow source and free names): `f(x).¦`; `d["k"][0].up¦`; `"a b".spl¦` (no free
  name); `Path(p).parent.na¦`; `$(ls).split()[0].st¦` (`__xoxo_s0__: str`);
  `![ls].out.spl¦` (`Result`); `$HOME.spl¦` (an `env` placeholder); `(a + b).¦`;
  `x[1:2].¦`; `obj.m(a, b=f(c)).¦`; `[1, 2].¦`; `{1: 2}.¦`; `f(x)(y).¦`;
  `print(f(x).¦` (the primary starts at `f`); `y = g().¦`; `if f().¦`;
  `[i for i in x][0].¦`; `ls @(f(x).na¦` and `ls @(f(x).na¦)` (P8: the same shadow).
  The rows of `tests/completion/contexts.py` that were `Nothing("needs inference")`
  become `Py(Expr(…))`; every other row is unchanged. Properties: P1 and P8 as today.
- **Refs**: A§13.1, A§13.9, completion study §4.4, criteria P1, P8.
- **Pitfalls**: never walk before the statement's first token (`_statement_tokens`);
  value-pipe stages are T8.6: here `x |> f(y).¦`'s base is `f(y)`, and `|> .a` and `it`
  keep their MVP contexts; a static base (`os.pa¦`, `$(ls).¦` → `Typed`) must stay
  static: only `_INFERENCE` sites change.

### T8.5 jedi provider

- **Concern**: `Expr` bases answered by jedi (A§13.9).
- **Files**: `src/xoxo/completion/providers/jedi.py` (new),
  `src/xoxo/completion/routes.py`, `src/xoxo/completion/engine.py` (warm-up),
  `src/xoxo/completion/sources.py`, `src/xoxo/shell/sources.py` (the kind of an env
  value), `src/xoxo/config.py` (`jedi: bool = True`), `tests/fakes.py` (FakeSources),
  `tests/completion/test_jedi.py` (new), `tests/completion/test_jedi_perf.py` (new,
  marker perf), `tests/completion/test_properties.py`, `tests/completion/test_perf.py`
  (F5, F6), `tests/test_layers.py` (jedi only in this module), `tests/conftest.py`
  (jedi's cache dir), `README.md`, `tests/e2e/README.md` (a scenario).
- **Start**: T8.4.
- **Done**: as A§13.9, with T8.3's outcome: declarations of the free names from
  `Sources.namespace()` (type rules of A§13.9, reading classes through `type.__dict__`
  with the helpers of `providers/python.py`, moved to a shared private module if both
  need them); env placeholders typed through `Sources` (`str`, or `list[str]` for a
  sequence value); jedi in one worker thread, a wait of
  `config.completion_timeout`, the marker `python: jedi timed out`, a one-entry answer
  cache keyed by the shadow source; the markers `python: jedi is not available`,
  `python: jedi is off`, ``python: `x` cannot be inferred``; candidates matching the
  prefix with jedi's `type` as meta; `ROUTES` sends `Py` with an `Expr` base to jedi;
  `Engine.warm_up()` imports jedi and runs T8.3's list W2 (A§13.9); `jedi.settings.cache_directory
  = $XDG_CACHE_HOME/xoxo/jedi`, set once. Rows (`test_jedi.py`, real jedi): each shape
  of A§13.9's list gives its expected names; `rows[0].pa¦` with `rows = [Path("x")]`
  gives `parent`…; a free name of a class defined at the prompt (not importable) gives
  the marker; the P2 trap namespace of `test_python_provider.py`, plus a list holding a trap, a dict of traps and a plain instance holding a trap, run over jedi rows fires
  no trap; `sys.modules` is the same before and after; a monkeypatched slow jedi gives
  the timeout marker, and a second call with the same text answers from the cache;
  `config.jedi = False` and a failing import give their markers. Perf (F4): warm p95 ≤
  150 ms per shape (CI 3×); after `warm_up()`, the first completion of each warmed
  shape ≤ 300 ms. F5: `python -X importtime -m xoxo -c pass` imports no jedi; F6: keys
  typed while a slow jedi answers are not lost. Manual scenario: `from pathlib import
  Path⏎Path("x").re⇥` shows `read_text`, `read_bytes`, …; `@ "a b".upper().sp⇥`.
- **Refs**: A§5.2, A§13.3, A§13.8 (F4–F6), A§13.9, A§14, criteria P2, P4, decision 85.
- **Pitfalls**: no object of the session reaches jedi (no `Interpreter`: T8.3 measured it
  firing traps); a class's `__qualname__` is read with `type.__dict__["__qualname__"]`; `jedi.settings` are process-wide: set them once, in the provider; the
  worker thread is a daemon and never prints; a jedi exception becomes the engine's
  `completion failed` marker like any provider's.

### T8.6 jedi through value-pipe stages

- **Concern**: the input of a value-pipe stage after Python stages (A§13.9, study
  §4.4's shadow).
- **Files**: `src/xoxo/completion/shadow.py`, `src/xoxo/completion/analyze_p.py`,
  `tests/completion/test_shadow.py`, `tests/completion/contexts.py`,
  `tests/completion/test_jedi.py`.
- **Start**: T8.5.
- **Done**: where `_pipe_value` returns `_INFERENCE` today (a stage whose input is not
  a plain name or a U pipeline), the shadow assigns one placeholder per stage, left to
  right from the chain's first operand: `A |> f |> .m() |> it[0].¦` →
  `__xoxo_v0__ = A`, `__xoxo_v1__ = f(__xoxo_v0__)`, `__xoxo_v2__ = __xoxo_v1__.m()`,
  `it = __xoxo_v2__`, then `it[0].`. A U first stage gives `__xoxo_v0__: str` (`|>`
  after U, S§8.2); a `|$` stage gives `Result`; `f <| x` gives `f(x)`. A stage is an
  `it` stage when one of its `PY` tokens is the name `it` (a stage that binds `it`
  itself is then read as one: harmless for completion, and simpler than `free_it`,
  which lives in the compiler), a `.`-stage when it starts with `.`, else a function
  applied to the value. The chain's first operand starts after the nearest token, at
  the chain's bracket depth, among: the statement start (`STMT_P`, `@ `), an opening
  bracket, `,`, `=` and the augmented assignments, `:`, a comparison operator, `not`,
  `and`, `or`, `if`, `else`, `lambda`, `return`, `yield`, `in`, `assert`, `del` (S§3.1:
  value pipes sit above comparisons). Rows: `json.loads(s) |> it["items"][0].¦`;
  `@ x |> f |> .¦`; `ls |> .splitlines() |> it[0].¦` (U first stage);
  `y = d |> .get("k") |> .¦`; `if xs |> len |> .bit¦` (`len` gives an `int`: jedi
  offers `bit_length`); over jedi, the expected names for three of them. The MVP's static
  rows (`ls |> .spl¦` → `Typed(str)`, `@ x |> .ap¦` with a plain name) are unchanged.
- **Refs**: A§13.9, S§3.1, S§6.2, completion study §4.4.
- **Pitfalls**: only the shapes that were `Nothing` change; a chain inside `@(…)` or
  `$(…)` starts at its opener; an incomplete earlier stage (an unclosed bracket) means
  the cursor is inside it, not after the chain.

### T8.7 Smart case

- **Concern**: decision 86 (A§13.6).
- **Files**: `src/xoxo/completion/rank.py`, the providers that filter by prefix
  (`commands`, `paths`, `env`, `python`, `jedi`), `src/xoxo/completion/results.py`
  (a tier), `tests/completion/test_rank.py`, `tests/completion/test_paths.py`,
  `tests/completion/test_quoting.py`, `tests/completion/test_properties.py`.
- **Start**: T8.6.
- **Done**: a prefix with no uppercase letter matches case-insensitively too; exact-case
  matches form tier 0 and the others tier 1; the sort key becomes `(tier, hidden,
  provider_rank, name.casefold(), name)`. A prefix with an uppercase letter matches
  exactly. Insertion writes the candidate's own spelling (a path is written again
  whole already; a source-text word keeps its head up to the last `/`, the name after
  it is the candidate's). Carapace's values are not filtered again. Rows: `ls readme¦`
  with `readme.txt` and `README.md` → `readme.txt` then `README.md`; `ls READ¦` → only
  `README.md`; `$path¦` → `PATH`; a command `Xvfb` for `xv¦`; `@ os.environ.Get¦`
  (an uppercase letter: exact only). The quoting round trip and the order property
  (shuffled providers) pass with seeds 1–6.
- **Refs**: A§13.6, completion study P5, P6, decision 86.
- **Pitfalls**: the hidden rule still looks at the typed prefix (`.`, `_`); an empty
  prefix is tier 0 for everything (no change); F2's numbers must not move (measure the
  empty and one-letter command prefix again and record them in the commit body).

### T8.8 M8 end to end

- **Concern**: the M8 exit check.
- **Files**: `tests/e2e/README.md`, `tests/e2e/test_repl.py`, `NOTES/STATUS.md`.
- **Start**: T8.7.
- **Done**: on 3.12 and 3.14: the suite, `-m perf`, seeds 1–6 of the three scanner
  properties and of the quoting round trip; every manual scenario of
  `tests/e2e/README.md` (the new ones: highlighting, jedi, `x |> len`'s hint, `jobs`
  and `fg`, ^R then Enter, `cd -`) with agent-tui and temp `HOME`/`XDG_*`/`TMPDIR`,
  each result in the commit body, with the exact text seen. A few minutes of free use
  of the shell; what is found is fixed if small or listed in `NOTES/STATUS.md` for the
  M8 review.
- **Refs**: M8 exit criteria, A§12.1, A§13.9, A§15.

### M8 review (outcome)

Accepted with fixes (T9.0a–c). Runs of the review (2026-11-18): Python 3.14, 4176
passed, 1 skipped, 4 xfailed (124 s); Python 3.12, 4168 passed, 9 skipped, 4 xfailed
(123 s); `-m perf` 53/53 on 3.14 (51 s), 51/53 on 3.12 (55 s: F2's `cmd-` and empty
rows, 118–140 ms p95 against 90, fail when they run after the jedi rows and pass alone,
24 ms; jedi's heap in the cycle collector, fixed by T9.0c); hypothesis seeds 1–6 on
`tests/syntax`, `tests/completion` and `tests/compiler`, 3282 passed each; ruff, ruff
format and mypy strict clean; a full run leaves the count of `/tmp/xoxo-*` unchanged.
The exit criteria hold but `-m perf` on 3.12; the gaps below are turned into fixes.

Tried by hand (HOME, XDG_* and TMPDIR in a scratch dir): the REPL through agent-tui
(ANSI codes of `ls -la | grep py && x = 1`, `if True: y = $(ls -1 | wc -l) |> int  # n`,
`echo "a $HOME" @(x) e> f`; `pathlib.Path("x").re⇥` lists `read_bytes`, `read_text`, …;
`os.getcwd().spl⇥`, `os.path.join("a", "b").spl⇥`, `os.environ.get("HOME").spl⇥` list
nothing); the REPL in a pty (the first prompt in 240 ms with jedi on or off: F5 holds;
^D 0–2.5 s after it, during the warm-up on an empty jedi cache, about 150 runs); the
provider in-process (traps, imports, GC pauses, memory); the highlighting window
property with 20 000 extra examples; a 10 kB bracketed literal at the prompt.

The design held: jedi is imported by its provider only and after the first prompt;
`syntax.highlight` is a pure function of the scan; the lexer and the analyzer share one
`ScanCache` safely (a snapshot replaced whole); the shadow is a function of the text
(P1, P8 green); smart case is one function (`rank.tier`) that every in-process provider
calls.

Deviations accepted and recorded in ARCHITECTURE.md: T8.2's `spans(text, result,
start, end)` window per statement instead of one reading and a bisect per line (A§12.1,
decision 90; correct: every checkpoint resets the reading, and no scanner error crosses
a line; T9.0b fixes its cost on one long statement); T8.5 declares a module only when
jedi reads it from a file (decision 89; T9.0a adds frozen modules); T8.6 types a Unix
pipeline and a `|$` stage as `str`, which S§3.2 and S§6.2 say (the task said `Result`);
T8.0b leaves ended jobs out of `jobs` (decision 74); jedi's worker is a thread of its
own rather than A§13.9's `ThreadPoolExecutor` (the interpreter joins an executor's
threads at exit); T8.1's class `p.variable` and the group's parentheses as
`u.operator`; T8.7 leaves carapace's values on exact matching; the default colours
(decision 84, for the author: weak spots measured in A§12.1).

Answers to the points the orchestrator raised: `-m perf` at 50 s is fine for CI but not
for every task: the conventions now ask for it on budgeted paths and at a milestone's
end, and T9.0c removes the repeated warm-ups (target ≤ 25 s). F4's 450 ms threshold is
the project's 3× rule and stays; typing during the warm-up keeps every key (p95 21–29 ms
on a first session), and its worst stalls are full GC collections holding the GIL
(83–93 ms on 3.12, under 26 ms on 3.14), which no thread priority, step size or yield
reaches; after the warm-up, every full collection walks jedi's 400 k objects (F2's 5k
names: 24 → 108–140 ms p95 on 3.12). The cheap fix is `gc.freeze()` after jedi's import
and after each warm-up shape: measured, F2 back to 20–23 ms and the worst warm-up pause
77 → 29 ms on 3.12 (30 → 10 ms on 3.14); T9.0c does it, and decision 88 (a helper
process instead) is for the author. The hidden imports are wider
than recorded (package `__init__`s run) and the `_is_read` filter misses frozen modules:
T9.0a. The flaky ^C test was the test's own race: it read `/proc/<pid>/cmdline` of
children that can end in between (xonsh's `uname -p` at startup, the `echo` of
`$(echo a)`), and in the `[code]` variant matched "sleep" in a not-yet-exec'd child's
copy of the shell's command line; fixed by the review (one `wait_for_child` helper for
the three tests that polled `/proc`, by argv[0], skipping vanished children).

Turned into fixes (T9.0): `os.…().⇥` and every frozen stdlib module give a marker
instead of candidates; `cls in (list, …)` runs a user metaclass's `__eq__` and
`env_is_sequence` a user `__class__` (P2); jedi's `__import__` of a compiled module runs
its packages' `__init__.py` and swaps `sys.path` (P2, decision 85); a long bracketed
statement re-read for every visible line (171 ms per keystroke at 10 kB); `-m perf` 50 s;
^C in the first half second of a script prints a traceback (decision 68); ^D during the
warm-up left the process alive in 2 runs of about 150 (cause not found: SIGABRT with
the fault handler printed nothing, so the end of finalization); `cd -` before any `cd`
prints `$PWD` (decision 75); jedi's heap slows every later in-process completion on
3.12 (`-m perf` fails two F2 rows there); a stale docstring and a substring test.

Lessons: a trap list covers every protocol a check can reach, not only attribute access:
`==` through a metaclass and `isinstance` through `__class__` were both missed and one
new trap found both. A rule about loaders measured on the modules the tests use
(`pathlib`, `subprocess`) missed the most common one (`os` is frozen): a row per kind of
loader. "No import" needs the import system's rule that a submodule imports its
packages first. A cost bounded "per statement" is tested with the worst statement (one
long literal), not only with typical text. A budget is measured in the process as the
user has it: F2 passed alone and failed with jedi warmed up beside it. A flaky test may be the test: three copies of
one polling loop had the same race; one helper now.


## M9 — One-line nested blocks

- [x] T9.0a M8 review fixes: what jedi is told and what it may import
- [x] T9.0b M8 review fixes: highlighting per statement
- [x] T9.0c M8 review fixes: `-m perf` time, jedi's heap and GC, ^C at startup, ^D during the warm-up, small fixes
- [x] T9.1 Design: one-line nested blocks (an Opus session, no code)
- [x] T9.2 Scanner: what may follow a header colon or a `;`
- [x] T9.3 Python's messages and warnings at source lines
- [x] T9.4 The nesting plan (`syntax.nesting`)
- [x] T9.4c Tests in parallel (`pytest-xdist`)
- [x] T9.5 Nested lines lowered
- [x] T9.6 Completion and highlighting after header colons
- [x] T9.7 jedi: the line's headers in the shadow (optional)
- [ ] T9.4b U after a header colon at top level (only if decision 94 is answered U; after M10's T10.0a when it comes)
- [x] T9.8 M9 end to end

The author's third post-MVP wish: Coconut's statement nesting
(`with open(p) as fh: for line in fh: print(line.rstrip())`, `if a: if b: x()` then
`else:` binding to the innermost header). S§2 ("One-line blocks") stated it in three
sentences before T9.1; decision 38 kept it out of the MVP. It changes the language, so
it starts with a design task.

Order: the T9.0 tasks were independent of T9.1; a Sonnet implementer did them (a, b,
c) while T9.1, which wrote no code, ran in its own Opus session. T9.1's design is in
`NOTES/2026-11-18_nested-blocks-design.md` (questions, options, probes of Coconut 3.2.0
and xonsh) and folded into SPEC §2, §10, §14, §15 and A§7.3, §8.1, §9.2, §13.9, §17
(decisions 91–96). The author was not there to answer: T9.2 and later build the
interims, and the two decisions that are the author's are built so that the answer is
cheap. **93** (ambiguous `else`) is built as an error with its final wording, which
refuses exactly the disputed texts, so either alternative later changes no working
program. **94** (mode after a header colon) needs nothing: its interim is today's
behaviour; if the author answers U, T9.4b is added after T9.6.

Then: T9.3 is independent and may come first; T9.2 → T9.4 → T9.5 → T9.6 → T9.7 →
T9.8. T9.7 is optional (decision 96, light): drop it if time is short, and T9.6's rows
for header-bound names stay markers.

From M8 for M9 implementers: jedi is imported by `completion/providers/jedi.py` only,
never before the first prompt (F5), and after T9.0a it imports nothing itself;
highlighting reads statements between checkpoints (decision 90), so a change to where
checkpoints fall shows in F8; every manual run uses temp `HOME`/`XDG_*`/`TMPDIR`
(`tests/e2e/README.md`, Setup). After T9.0c, `-m perf` takes about 30 s (29 s on 3.14,
32 s on 3.12): run it on budgeted paths and at the milestone's end, as the conventions
say. The ^D "hang" of the M8 review was the harness's race, not xoxo's: a pty reaches
EOF before the child is reapable, so a test that reads a pty to EOF polls `waitpid`
(up to 10 s) rather than calling it once (`tests/e2e/test_pty.py`).

From T9.1 for M9 implementers: Python parses every block; xoxo decides only the depth
of each line (`syntax.nesting`, A§8.1), and a text with no nest point must lower
exactly as before (golden table unchanged). The scanner gains no state that crosses a
line: checkpoints and the highlighting window (decision 90) stay as they are. Run the
rule-1, statement-start and scan-cache properties with seeds 1–6 after T9.2, and
`-m perf` after T9.2 and T9.7. The golden table, the "no nest point, no change"
property and the collapse property land with the rewriting (T9.5), not after it.

### T9.0a M8 review fixes: what jedi is told and what it may import

- **Concern**: criterion P2 and the declarations of A§13.9 (decisions 85, 89).
- **Files**: `src/xoxo/completion/providers/jedi.py`, `src/xoxo/shell/sources.py`,
  `tests/completion/test_jedi.py` (and its trap module text),
  `tests/completion/test_jedi_compat.py` (new), `tests/completion/test_properties.py`,
  `tests/shell/` or `tests/backend/test_xonsh_backend.py` (the `env_is_sequence`
  rows), `pyproject.toml`, `uv.lock`, `ARCHITECTURE.md` (§13.9, decision 85's row).
- **Start**: M8 review.
- **Done**:
  1. Frozen modules (decision 89). `_LOADERS` gains `importlib.machinery.FrozenImporter`
     (jedi skips a spec whose origin is `frozen` and reads the module's file through
     `PathFinder`). Rows (`test_jedi.py`, real jedi): `@ os.getcwd().spl` → `split`,
     `splitlines`; `@ os.path.join("a", "b").spl`; `@ os.environ.get("H").spl`;
     `@ io.StringIO("x").getv` → `getvalue`; `@ codecs.lookup("utf-8").na` → `name`;
     a `DECLARATIONS` row `("@ o.f(x).", {"o": os}, "import os\nimport os as o\no.f(x).")`.
     Today each gives the marker "`os` cannot be inferred" on 3.12 and 3.14 (seen in the
     REPL by the review); `os` is the most common module at a prompt.
  2. Identity only. `_declare`'s `cls in (list, tuple, set, frozenset, dict)` compares
     with `==`, which calls a user metaclass's `__eq__` (the review's trap fired five
     times on `@ t.m().up⇥`): test with `is`. The trap module gains a metaclass with a
     recording `__eq__` (and `type`'s `__hash__`) and an instance of its class; rows: a
     shape over it fires nothing, through jedi and through the static provider; the P2
     property of `test_properties.py` gets the same trap.
  3. `SessionSources.env_is_sequence` reads the type, not the value: `isinstance(value,
     Sequence)` reads a user `__class__` (the ABC check). `cls = type(value)`, then
     `issubclass(cls, Sequence) and not issubclass(cls, (str, bytes))`. Rows: an env
     value whose class has a recording `__class__` property records nothing; with the
     real backend, `$PATH` (xonsh's `EnvPath`) is still a sequence.
  4. The import guard (decision 85). jedi imports with `__import__` in one function,
     `jedi.inference.compiled.access.load_module(inference_state, dotted_name,
     sys_path)`, which also swaps `sys.path` process-wide; the import system first runs
     the `__init__.py` of the packages above the module (the review saw `yaml`,
     `yaml.cyaml` and `yaml._yaml` imported by `m.f().get_⇥` with `def f(): import
     yaml; return yaml.CLoader("")`). `_load()` replaces that module attribute once with
     a wrapper: a name in `sys.modules` → `access.create_access_path(inference_state,
     sys.modules[name])` (what the original returns after its import, with no swap);
     anything else → `None` (the original's answer for a module it cannot import). The
     review's prototype kept every row of `ROWS` passing. Rows: a trap-dir module with
     `def f(): import M; return M` for a compiled stdlib module `M` that the test process
     has not loaded (the first of `syslog`, `_lsprof`, `mmap`, `_curses` not in
     `sys.modules`; skip if none): `@ lazy.f().⇥` leaves `M` unloaded and emits no
     warning; `sys.modules` is the same before and after every row of `ROWS`. Compat
     (`test_jedi_compat.py`): `load_module`'s parameters are `(inference_state,
     dotted_name, sys_path)`; `access.create_access_path` exists; jedi's in-process path
     (`jedi.inference.compiled.subprocess.functions.load_module`) reaches the wrapper (a
     counting wrapper sees the call for a source that imports a compiled module); `_load`
     twice wraps once.
  5. `pyproject.toml`: `jedi>=0.19,<0.21` (the wrapper is pinned by compat rows, as
     xonsh's internals are; a new jedi is a deliberate upgrade, risk 2 of A§19).
  6. A§13.9's "Imports" paragraph says that jedi imports nothing; decision 85's row
     drops the exception.
- **Refs**: A§13.9, A§19 (risks 2, 9), decisions 85, 89, criterion P2.
- **Pitfalls**: the wrapper never imports (no `importlib` fallback); `create_access_path`
  is jedi's internal API like `load_module`: both pinned; the wrapper is installed under
  the provider's lock, before the worker runs a job.

### T9.0b M8 review fixes: highlighting per statement

- **Concern**: decision 90; F8 for one long statement.
- **Files**: `src/xoxo/syntax/highlight.py`, `src/xoxo/shell/lexer.py`,
  `tests/shell/test_lexer.py`, `tests/shell/test_lexer_perf.py`,
  `tests/syntax/test_highlight.py`, `ARCHITECTURE.md` (§12.1, §13.8 if the numbers
  differ).
- **Start**: T9.0a.
- **Done**:
  1. `syntax.highlight.window(result, start, end) -> tuple[int, int]`: the text offsets
     of the checkpoint at or before `start` and of the first at or after `end` (0 and
     the text's end past the ends), from the bisect that `_token_range` does today (one
     helper for both).
  2. `XoxoLexer.lex_document`: `get_line(n)` takes the window of its line and keeps
     `spans(text, result, a, b)` per window in a dict local to that `lex_document` call,
     so the lines of one statement read its tokens once. Today a 300-line dict literal
     (10 kB, no checkpoint inside its brackets) costs 171 ms per keystroke (40 visible
     lines × the whole statement). Rows: 40 lines of one bracketed literal → `spans`
     runs once (counted with monkeypatch); 40 one-line statements → one run per line;
     the line-by-line fragment rows and "the fragments rebuild the text" unchanged.
  3. Perf (F8, A§13.8): a keystroke at the end of that literal (before its closing `}`),
     `lex_document` plus the last 40 lines, ≤ 20 ms p99 (CI 3×: 60 ms); the two F8 rows
     unchanged.
  4. The window property (`test_the_spans_of_a_line_are_those_of_the_whole_text_that_touch_it`)
     samples, besides `FRAGMENTS`, atoms that cross lines: triple quotes of both kinds,
     `"`, `$(`, `(`, a backslash at a line end, a newline, an indent (the review ran
     20 000 such examples green; the row keeps it so if the scanner's errors change).
- **Refs**: A§12.1, A§13.8 (F1, F8), decision 90.
- **Pitfalls**: no state on the lexer object (ptk caches `lex_document`'s result per
  document); the scan of a long statement (9 ms at 10 kB) is decision 44's known limit,
  not this task's.

### T9.0c M8 review fixes: `-m perf` time, jedi's heap and GC, ^C at startup, ^D during the warm-up, small fixes

- **Concern**: the time of the perf run, jedi's objects in every collection (decision
  88's interim), decision 68 before the session exists, a rare hang at exit, decision
  75's first `cd -`, tidying.
- **Files**: `tests/completion/test_jedi_perf.py`, `tests/completion/test_perf.py`,
  `src/xoxo/completion/providers/jedi.py`, `src/xoxo/cli.py`,
  `src/xoxo/shell/execute.py`, `tests/e2e/test_scripts.py`, `tests/e2e/test_repl.py`,
  `src/xoxo/runtime/xonsh_backend.py`, `tests/backend/test_xonsh_backend.py`,
  `src/xoxo/completion/analyze_p.py`, `src/xoxo/completion/shadow.py`, `XONSH.md`
  (the `cd -` row).
- **Start**: T9.0b.
- **Done**:
  1. `-m perf` time (A§13.8). It went from 24 tests in 8 s to 53 in 50 s, 42 s of it in
     `test_f4_warm_p95`, which runs the whole warm-up in each of its 29 cases. One
     module-scoped fixture warms up once; the p95 is measured on one shape per family:
     `"a b".upper().spl`, `rows[0].pa`, `d["k"].up`, `Path("x").re`,
     `subprocess.run(["x"]).std`, `re.match("a", "b").gr`,
     `collections.Counter("ab").most`, `![ls].out.spl`, `ls |> .splitlines() |>
     it[0].st`, `if xs |> len |> .bit`; every shape stays a correctness row of
     `test_jedi.ROWS`. The commit body gives the run's time before and after (target
     ≤ 25 s on this machine).
  2. jedi's heap and the cycle collector (A§13.8, decision 88). After the warm-up jedi
     leaves 400 k tracked objects in the shell, and every full collection walks them:
     F2's 5k command names went from 24 to 108–140 ms p95 on 3.12 (18 → 50 ms on 3.14),
     and `-m perf` on 3.12 fails `test_f2_in_process_kinds[cmd-]` and `[]` when they run
     after `test_jedi_perf.py`. `warm_up()` calls `gc.freeze()` after `_load()` and after
     each shape of `WARM_UP` (the review measured, on an empty jedi cache: F2 20–23 ms
     p95 on 3.12 afterwards; the worst collection during the warm-up 77 → 29 ms on 3.12,
     30 → 10 ms on 3.14; the warm-up's time unchanged). A comment says why and what it
     costs (a cycle among frozen objects that dies later is kept). Rows (perf): F2's
     `cmd-` and empty rows after a warm-up in the same process (a fixture that warms
     jedi up first), ≤ 90 ms p95 on 3.12 and 3.14; the whole `-m perf` passes on 3.12.
     Note in A§13.9 whether a later big module (a first `numpy` inference) needs a
     freeze too: measure F2 after one; if it does, freeze after a job whose answer took
     more than 0.5 s, not after every job.
  3. ^C before the session exists (decision 68). ^C in the first half second of
     `xoxo -c …` or `xoxo FILE` prints a Python `KeyboardInterrupt` traceback from an
     import (seen by the review). `cli.py` keeps only `argparse` and `sys` (and
     `__version__`) at module level and imports the rest in `main()`; `main()` catches a
     `KeyboardInterrupt` that comes before `guarded` (or the REPL's loop) takes over and
     dies of SIGINT with no output, through the same function as `_interrupted` (which
     closes the session first). Row (e2e, delays 0.05, 0.2 and 0.4 s after the start,
     its own process group): `xoxo -c 'sleep 5'` then SIGINT → status `-2`, stderr
     empty, the temp dir empty, whatever moment the signal lands.
  4. ^D during the warm-up. ^D 0–2.5 s after the first prompt, with an empty jedi cache,
     left the process alive after the REPL had ended in 2 runs of about 150 in the
     review (`NOTES/STATUS.md`). Find the cause: a pty, a random delay,
     `PYTHONFAULTHANDLER=1` (SIGABRT printed nothing, which points to the end of
     interpreter finalization), and a native stack (`gdb -p` or `eu-stack -p`, after
     `prctl(PR_SET_PTRACER, PR_SET_PTRACER_ANY)` in the child before `exec`) of a
     process still there 10 s after ^D. Fix it if it is xoxo's (its daemon threads, a
     lock at exit); report it with the stack if it is CPython's or a library's. Row
     (e2e): ^D 0.3 s after the first prompt with an empty jedi cache exits 0 within 10 s
     and leaves no temp dir.
  5. Decision 75: `cd -` before any `cd` (`$OLDPWD` unset, empty or `.`, xonsh's start
     value) gives bash's `cd: OLDPWD not set` on stderr and status 1 (today it prints
     `$PWD`). Rows (backend); XONSH.md's `cd -` row.
  6. Tidying: `analyze_p.py`'s module docstring still says the input of a value-pipe
     stage after Python stages is `Nothing` (T8.6 made it a shadow);
     `shadow._attribute_or_keyword` tests `text_of(i - 1) in "(,"`, a substring test
     that an empty text passes: `in ("(", ",")`.
- **Refs**: A§13.8, A§13.9, decisions 68, 75, 88; M8 review.
- **Pitfalls**: the ^C row must not depend on timing to pass (any moment gives the same
  result); `cli` must stay importable without xonsh for `--version`.

### T9.1 Design: one-line nested blocks (an Opus session of its own, no code)

A separate Opus session after the M8 review, in parallel with T9.0. It drafts the
language, records the choices, stops for the author, and once the author has answered
details T9.2 and later in this file (as a review details the next milestone).

- Read S§2, decision 38, A§7.3–§7.4 (header colons, statement starts), A§9.5, A§12.1,
  A§13.1, A§13.9, and Coconut's `DOCS.md` ("Statement Nesting", around line 3020, and
  the compound-statement sections it links: `match`, `case`, `if`/`else`).
- Draft the S§2 section as `NOTES/<date>_one-line-blocks.md`: which headers may nest on
  one line (`if`, `elif`, `else`, `for`, `while`, `with`, `try`, `except`, `finally`,
  `def`, `class`, `async` forms, `match`/`case`); where a clause on the next line binds
  (`else`, `elif`, `except`, `finally`, `case`: the innermost header, as S§2 says) and
  whether it may itself be followed by headers on its line (Coconut's `else: match …:`);
  an indented block after a line of nested headers (belongs to the innermost); `;` and
  simple statements after the last header; U statements there (`for f in fs: if
  f.is_file(): $ wc -l @(f)`: the mode after each header colon); decorators; how
  `status()` decides continuation for such a line in the REPL; how errors and
  tracebacks point into it; what stays an error.
- M8 parts the design must say something about: highlighting after a header colon
  (`_soft_keyword_starts` looks for the colon of its statement; `match`/`case` after a
  colon on the same line; command position after a colon) and its window per
  statement (decision 90: a line of nested headers is one statement between
  checkpoints); completion contexts after each colon (statement-start rules); the
  shadow of A§13.9: its walk-back and its value-pipe chains stop at a header colon
  (`_BOUNDARY_TOKENS`), and a name bound by a header of the same line (`for f in fs:
  f.na⇥`) is not in the namespace, so it gets the marker; whether the shadow should
  carry the line's headers as Python (`for f in fs:` lets jedi infer `f` from `fs`) is
  a choice to record.
- Each choice goes into A§17 as a decision marked **yes (author)**, with options and an
  interim; the session stops there for the author (the SPEC text is the author's to
  accept). After the answer, the same session (or a new Opus one) details T9.2 and
  later, with Files, Done rows, Refs and Pitfalls, and sets the M9 exit criteria in the
  milestone table.

Outcome (2026-11-18): `NOTES/2026-11-18_nested-blocks-design.md` (the note's name
differs from the one planned above); decisions 91–96 in A§17, 93 and 94 for the author;
SPEC §2's "One-line blocks" rewritten from its draft (without the mode after a colon,
decision 94); T9.2–T9.8 below and the M9 exit criteria. The author was asleep, so the
session did not stop: the tasks build the interims (see the order above).

### T9.2 Scanner: what may follow a header colon or a `;`

- **Concern**: the statement starts of a line after a colon or a `;` (A§7.3, decision
  91).
- **Decisions**: 91.
- **Files**: `src/xoxo/syntax/scan_state.py` (`after_stmt`), `src/xoxo/syntax/scan_module.py`,
  `src/xoxo/syntax/scan_p.py` (`_header_colon`), `src/xoxo/syntax/starts.py` (the
  backslash),
  `tests/syntax/test_diagnostics.py`, `tests/syntax/test_statement_start.py`,
  `tests/syntax/test_status.py`, `tests/syntax/test_highlight.py`,
  `tests/syntax/test_rule1.py` and `tests/syntax/test_scan_cache.py` (their generators).
- **Start**: T9.1.
- **Done**:
  1. `ScanState.after_stmt`: what ended the previous statement of the line
     (`HEADER_COLON` with its header word, or `SEMI`), None at a line start; set where
     those tokens are emitted, reset where `statement_mode` is.
  2. The errors of A§7.3's new paragraph. Rows (`test_diagnostics.py`, text → message
     substring and span): `if a: else: b()` → "`else` starts its own line" at `else`;
     `if a: x() else: y()` stays Python's error (no statement start before `else`: the
     row records today's message); `try: x(); except E: y()` → at `except`;
     `if a: elif b: c()`; `if a: finally: b()`; `match x: case 1: f()` → "the cases of
     `match` go on the next lines" at `case`; `match x: y()` → same at `y`;
     `for x in xs: case 1: f()` → "`case` starts its own line"; `x(); if a: y()` → "a
     compound statement cannot follow `;`" at `if`; `if a: @dec` → "a decorator starts
     its own line" at `@`; `x(); @dec` → same. Unchanged: `sleep 1 & for x in y: z()`
     (the `&` error of review P5).
     Not errors: `if a: case(x)`, `if a: match(y)`, `x = 1; match(y)`, `if a: case = 1`,
     `if a: match = {}` (soft keywords without a header colon); `if a: @ x()` (the `@ `
     sigil); `if a: if b: x()`, `with a: for b in c: d()`, `else: for x in y: z()`,
     `def f(): for x in y: yield x`, `async def f(): async for x in g(): await x`,
     `class A: def f(self): return 1`, `case 1: if a: f()` (inside a match block).
  3. The backslash: after a header colon or a `;`, a backslash-newline is skipped before
     the statement is classified. Rows (`test_statement_start.py`): `if a: \⏎  if b: x()`
     → the second `if` is a header (its colon a `HEADER_COLON`); `if a: \⏎  $ ls` → `$ `
     is a sigil; `x = 1; \⏎ y = 2`.
  4. Statement-start rows after colons (`test_statement_start.py`): the mode of each
     statement of `if a: for f in fs: $ wc -l @(f); echo done` (P, P, U, U);
     `if $ test -d x: $ cd x; make` (P, U, U: decision 53 after the `;`);
     `for f in fs: rm @(f)` (P); `if a: x: int = 1` (P, no P2 error).
  5. `status` rows: `if a: for b in c:` `INCOMPLETE` with `continuation_indent` four
     spaces; `    if a: for b in c:` eight; `if a: if b: x()` `COMPLETE`;
     `if a: for b in c:⏎    f(b)` `INCOMPLETE`, with a trailing empty line `COMPLETE`;
     `if a: else: b()` and `if a: @dec` `INVALID` (today `COMPLETE` and `INCOMPLETE`).
  6. Highlighting rows: `if a: else: b()` → `error[else]`; `x(); if a: y()` →
     `error[if]`; the soft-keyword rows of item 2 keep `p.name`.
  7. The fragment pools of the rule-1 and scan-cache generators gain `if a: `,
     `for x in y: `, `else: `, `match x: `, `case 1: `, `; ` and `\⏎` so that the new
     state is exercised; both properties and the statement-start property pass with
     seeds 1–6.
- **Refs**: A§7.1, A§7.3, A§7.6, A§12 (`status`), S§2, decision 91.
- **Pitfalls**: decide the clause and compound errors at the header colon, not at the
  keyword (`case(x)` is a call); `after_stmt` must reset at every line start and newline
  or a resumed scan differs from a full one (scan-cache property); the backslash skip
  must not cross a newline that is not escaped; F1 and F8 (`-m perf`): the change is a
  field test at each statement start.

### T9.3 Python's messages and warnings at source lines

- **Concern**: line numbers inside Python's own texts (A§9.1, A§9.2, A§11). A latent bug
  since M6 (a trailing value pipe joins lines); nesting makes it common.
- **Decisions**: 95 (the part that is not to confirm).
- **Files**: `src/xoxo/compiler/posmap.py`, `src/xoxo/compiler/lower.py`,
  `tests/compiler/test_posmap.py`, `tests/compiler/test_positions.py`.
- **Start**: T9.1 (independent of T9.2).
- **Done**:
  1. `map_syntax_error` replaces each `on line N` of the message by the source line of the
     start of rewritten line N (`PosMap.to_source` of that offset). Rows: `x = [1] |>⏎
     len⏎if x:⏎print(1)` → "expected an indented block after 'if' statement on line 3"
     (today "line 2"); `x = [1] |>⏎  len⏎y = (1,⏎  2]` → "closing parenthesis ']' does
     not match opening parenthesis '(' on line 3"; a message without a line is unchanged.
  2. `_parse` runs `ast.parse` under `warnings.catch_warnings(record=True)` and issues each
     warning again with `warnings.warn_explicit(message, category, src.name,
     source_line)`. Row: `x = [1] |>⏎  len⏎y = "\d"` gives one `SyntaxWarning` at
     `<string>` (or the file's path) line 3 (today `<unknown>:2`); a file run twice in a
     session warns as Python's own filters decide.
  3. The same rows on 3.12 and 3.14 (message texts differ between versions: assert on the
     line number, not the whole message).
- **Refs**: A§9.1, A§9.2, A§11, E5.
- **Pitfalls**: replace only `line N` after `on ` (a message may quote user text with
  digits); compile runs on the main thread only, so `catch_warnings` (process-wide) is
  safe there, but never call it from completion; keep the warning's category.

### T9.4 The nesting plan (`syntax.nesting`)

- **Concern**: the depth of each line of a nested text and the binding of clauses (A§8.1,
  decisions 92, 93).
- **Decisions**: 91 (what a nest point is), 92 (binding), 93 (interim: the error).
- **Files**: `src/xoxo/syntax/nesting.py` (new), `tests/syntax/test_nesting.py` (new),
  `tests/test_layers.py`.
- **Start**: T9.2.
- **Done**:
  1. `plan(text, tokens) -> NestPlan` as A§8.1: logical lines between `NEWLINE` tokens,
     widths with tabs to 8, the stack of levels, the accept table, nest points, the
     decision-93 error, `NestPlan(nests, shifts, diagnostics)`.
  2. A test helper renders a plan as the rewritten skeleton (each `Shift` as `→`×depth at
     its line start, each `Nest` as a newline, `→`×depth and the indentation), so a row
     is one readable string. Rows: `if a: if b: x()⏎else: y()` →
     `if a:⏎→if b: x()⏎→else: y()`; the climb `…⏎else: y()⏎else: z()` (the second `else`
     at depth 0); `if a: with lock: n += 1⏎else: n -= 1` (depth 0); `if a: if b: x()⏎elif
     c: y()⏎else: z()` (both at depth 1); `if a: for x in y: f(x)⏎elif c: g()` (depth 0:
     `for` takes no `elif`); `try: if a: x()⏎except E: y()` (depth 0);
     `if a: try: x()⏎except E: y()⏎finally: z()` (depth 1); `with open(p) as fh: for
     line in fh:⏎    n += 1⏎    print(n)⏎done()` (block lines at depth 1, `done()` at
     0); `if a: for x in y:⏎    f(x)⏎else: z()` → the decision-93 error at `else`;
     `with f() as g: for x in g: h(x)⏎else: z()` (depth 1, no error: `with` takes no
     `else`); `for x in xs: if x: break⏎else: z()` (the `if`'s `else`, depth 1);
     `for x in xs: match x:⏎    case 1: f()⏎    case _: g()` (the cases at depth 1);
     `else: for f in fs: g(f)` after an `if a: x()` line; a nested line inside a
     `def` body (`    if a: for x in y: f(x)⏎    else: g()` → error; with `if b:` →
     depth 1 under the `def`); a tab-indented block; blank and comment-only lines between
     a nested line and its clause; a clause no header accepts (`with a: b()⏎else: c()`:
     depth 0, no diagnostic); a U statement in a nested body
     (`for f in fs: if f: $ rm @(f)`).
  3. Property: a text with no nest point has an empty plan (over the generators of the
     rule-1 property, seeds 1–6).
- **Refs**: A§8.1, S§2, decisions 91–93.
- **Pitfalls**: `NEWLINE` tokens are module-level line ends only (a newline in a form is a
  `SEMI`; check with a row holding a multi-line group and `$(…)`); the plan reads the
  parser's token list (no `CONT`), so indices must come from that list; the plan never
  decides a mode and never reports what Python reports (an unexpected indent, an
  inconsistent dedent, a clause with no header): only decision 93's error is its own.

### T9.4c Tests in parallel (`pytest-xdist`)

- **Concern**: the length of the test loop. Each task waits on two full suites of about
  135 s, seeds and `-m perf`. The author approved `pytest-xdist` on 2026-11-18 to shorten
  implementation sessions.
- **Files**: `pyproject.toml` (dev group), `uv.lock`, `tests/conftest.py` and any fixture
  that assumes one process, `TASKS.md` (Conventions), `.github/workflows/test.yml`,
  `tests/e2e/README.md` if it lists commands.
- **Start**: T9.4. It goes before T9.5, so that M9's remaining tasks profit from it.
- **Done**:
  1. `pytest-xdist` in the dev group. `uv run pytest -n auto` passes on 3.14 and 3.12
     with the same passed, skipped and xfailed counts as a serial run. Record the serial
     and parallel wall-clock times on both versions in the commit body.
  2. `-m perf` stays serial, because its budgets are timing-sensitive. Make that
     automatic: under xdist, the perf tests either run in one worker with nothing else
     or are refused with a clear message saying to run them serially. A
     `pytest -n auto -m perf` must never pass on noise.
  3. Fixtures shared by a session work per worker: the session-wide
     `tempfile.tempdir` fixture, the real-HOME guard `real_home_is_left_alone` (it
     checks once, in the controller or per worker, never racing), the hypothesis example
     database, and every test that counts `/tmp/xoxo-*` or reads `/proc` of its
     children.
  4. A test that is flaky only under xdist is fixed. If it cannot be fixed, it is pinned
     to one worker (`xdist_group` with `--dist loadgroup`) and the reason is written next
     to it. Run the parallel suite 3 times on 3.14 and once on 3.12, and report any
     failure.
  5. The Conventions give `uv run pytest -n auto` as the default, with the serial command
     kept for debugging; the seeds command uses `-n auto` too. The CI workflow uses
     `-n auto` for the suite and stays serial for perf.
- **Refs**: TASKS Conventions; `tests/conftest.py`; A§15.
- **Pitfalls**:
  - pty and agent-tui tests, and timing-sensitive e2e rows (^C, ^D, the jedi warm-up),
    may need `xdist_group`.
  - `--hypothesis-seed` must reach every worker.
  - Never let xdist hide a real failure behind `--reruns`; no rerun plugin.

### T9.5 Nested lines lowered

- **Concern**: the `Nest`/`Shift` pieces and their rewriting (A§6.2, A§9.2, decision 95).
- **Decisions**: 95; through T9.4, 92 and 93.
- **Files**: `src/xoxo/syntax/nodes.py`, `src/xoxo/syntax/parser.py`,
  `src/xoxo/syntax/sexpr.py`, `src/xoxo/compiler/prewrite.py`,
  `tests/syntax/test_parser.py`, `tests/compiler/test_prewrite.py`,
  `tests/compiler/test_lowering.py` (golden), `tests/compiler/test_nested.py` (new),
  `tests/compiler/test_positions.py`, `tests/compiler/test_checks.py`, `tests/cases.py`
  (the SPEC §14 lines of M9), `tests/shell/test_execute.py`, `tests/e2e/test_scripts.py`.
- **Start**: T9.3, T9.4.
- **Done**:
  1. `Nest(span, depth, indent)` and `Shift(span, depth)` pieces; `sexpr` renders them
     `(nest 1)`, `(shift 1)`.
  2. The parser computes `nesting.plan` once per module, raises its first diagnostic, and
     in the module region inserts a `Shift` before the token at each `shifts` index and,
     after a `HEADER_COLON` in `nests`, a `Nest` over the text up to the next statement
     marker (dropped from the `Text` pieces).
  3. `prewrite`: `Nest` → `"\n" + "\t" * depth + indent`, `Shift` → `"\t" * depth`, both
     through `posmap.replace`.
  4. Rows: parser s-expressions and prewrite texts for the lines of T9.4's table; golden
     lowering (`ast.unparse`) for `with open(p) as fh: for line in fh:
     print(line.rstrip())`; `if a: if b: x()⏎else: y()`; `for f in fs: if f.is_file():
     $ wc -l @(f)` (script: `O.check`); `if $ test -d build: for f in $(ls build) |>
     .split(): $ rm build/@(f)`; `def f(x): if x: return $ make`; `try: for h in hosts:
     $ ssh @(h) uptime⏎except Exception as e: print(e)`; a block after a nested line
     and a clause after that block; a nested line in a `def` body; a tab-indented source;
     the SPEC §14 lines of M9 (added to `tests/cases.py`).
  5. Property "no nest point, no change": for texts without a nest point (the existing
     golden table, and the rule-1 generators), `rewrite`'s text and map are those of
     T9.4's parent commit (compare with a copy of the old function in the test, or with
     the golden values).
  6. Collapse property (`test_nested.py`, hypothesis, seeds 1–6): generate a Python
     program with blocks (headers `if/elif/else`, `for/else`, `while`, `with`,
     `try/except/else/finally`, `def`, `class`; simple statements `f()`, `x = 1`,
     `pass`, `break` in loops; four-space indentation); join a header with its sole
     compound child onto one line wherever the parent's next clause, if any, cannot be
     taken by the child (and never so that decision 93 fires), moving the child's clause
     lines to the parent's indentation; the lowering of the joined text (no `__xoxo__`
     names in it) has the same `ast.dump(…, include_attributes=False)` as `ast.parse` of
     the original.
  7. Positions (`test_positions.py`): `for x in [1, 0]: if True: print(1 / x)` →
     `ZeroDivisionError` with carets under `1 / x` on line 1; a file holding `if a: for x
     in y:` and nothing more → "expected an indented block after 'for' statement on
     line 1"; `if a: for x in y:⏎    f(x)⏎  g()` → "unindent does not match any outer
     indentation level" on line 3; `with a: b()⏎else: c()` → Python's "invalid syntax"
     at `else`.
  8. Effect and failure rules in nested bodies (A§9.5): `if True: if True: ls` → the
     effect error at `ls`, in a script and at the prompt; `if True: for f in ["a"]: $
     false` raises `CommandError` at the prompt (FakeBackend, `test_execute.py`) and
     exits 1 in a script (`test_scripts.py`, real `false`).
  9. e2e (`test_scripts.py`): the three SPEC §14 lines of M9 with real commands in one
     `xoxo -c` run, in a temp directory holding `p` (two lines), `src/big.py` (over
     100 000 bytes) and `src/small.py`, made a git repository (`git init`, `git add`;
     skip the third line if `git` is missing); the `try: for h in hosts: …` row of item 4
     is a golden row only.
- **Refs**: A§6.2, A§8.1, A§9.2, A§9.5, A§11, S§2, decision 95.
- **Pitfalls**: a `Nest` replaces blanks (and a backslash-newline), never a comment or
  code; a `Shift` goes before the line's `INDENT`, outside a U statement's hole; the
  `@ ` of a statement after a nest point is dropped after the `Nest` piece (pieces stay
  in text order for the `PosMap`); a `Pipe` that spans a line end is not a line start
  (no `Shift`); a `Shift` is a `PosMap.replace` with an empty source span, the case the
  parentheses of an `expr` region already use; the interactive top level is the module
  body only (`_Substitution.visit_Module`), so a nested statement is never displayed.

### T9.6 Completion and highlighting after header colons

- **Concern**: rows that pin what M8's analysis and highlighting do after each colon
  (A§12.1, A§13.1); no code change is expected (fix what a row shows).
- **Decisions**: 91 (94 (a): the default after a colon is P).
- **Files**: `tests/completion/contexts.py`, `tests/completion/test_shadow.py`,
  `tests/syntax/test_highlight.py`, `tests/shell/test_lexer.py`; if a row fails,
  `src/xoxo/completion/analyze*.py` or `src/xoxo/syntax/highlight.py`.
- **Start**: T9.5.
- **Done**:
  1. Context rows: `if a: for f in fs: ¦` → `Py(Names)`; `if a: for f in fs: pri¦`;
     `if a: if b: $ gi¦` → `CmdName`; `for f in fs: if f: $ wc -l ¦` → `CmdArg`;
     `if $ test -d x: for f in $(ls ¦` → `CmdArg` in the capture; `else: for x in y: ¦`;
     `for f in fs: $ echo @(f); ec¦` → `CmdName` (decision 53); `for p in ps: p.na¦` →
     `Attr(("p",))` with its marker (T9.7 changes it); `with open(p) as fh: fh.re¦`.
  2. Shadow rows: the walk-back stops at a header colon: `if f(x).¦` vs `if a: f(x).¦`
     (source `f(x).`); `for f in xs |> sorted: f.¦` (the chain does not reach into the
     header).
  3. Highlighting rows: `with open(p) as fh: for line in fh: print(line)` (`p.keyword`
     for `with`, `as`, `for`, `in`); `for x in xs: match x:` (`p.keyword[match]`);
     `if a: match = 3` (`p.name[match]`); `if a: $ ls -la` (`sigil u.command[ls]
     u.word[-la]`); `if $ test -d x: $ cd x; make` (`u.command[make]`).
  4. Lexer row: a nested line of three headers is one window: `spans` runs once for the
     line (counted as in T9.0b's rows).
  5. P1, P8 and the cached-equals-uncached property with the nested fragments of T9.2.
- **Refs**: A§12.1, A§13.1, A§13.9, decisions 90, 91.
- **Pitfalls**: none expected to need code; if one does, it is a gap in M8, reported in
  the commit body.

### T9.7 jedi: the line's headers in the shadow (optional)

- **Concern**: names bound by a header of the same line (A§13.9, decision 96).
- **Decisions**: 96. Drop the task if the author answers (a), or if time is short.
- **Files**: `src/xoxo/completion/shadow.py`, `src/xoxo/completion/analyze_p.py`,
  `tests/completion/test_shadow.py`, `tests/completion/contexts.py`,
  `tests/completion/test_jedi.py`, `tests/completion/test_jedi_perf.py`.
- **Start**: T9.6.
- **Done**:
  1. `shadow_of` receives the statement's position on its logical line; when header
     colons precede the statement on the line, the shadow starts with those headers as
     A§13.9's new bullet says (each rendered with `_Render.range`; dummy openers for
     clause headers; a value pipe in a header rendered as T8.6's stage assignments before
     it), then the stage lines and the expression, one level deeper per header.
  2. Names bound by the headers are read with `ast` from the rendered headers followed by
     `pass` (`for` targets, `with`/`except` `as` names, parameters, `case` captures,
     `:=`) and are not free names; a header that does not parse gives no headers (the
     shadow as in M8).
  3. `analyze_p`: a plain chain whose first name a header of the line binds gets
     `Py(Expr(shadow))` instead of `Attr`. Other chains are unchanged (`for p in ps:
     os.pa¦` stays `Attr(("os",))`).
  4. Shadow rows: `for p in ps: p.na¦` → `for p in ps:⏎    p.na`, free `("ps",)`;
     `with open(f) as fh: for line in fh: print(line.st¦` → three lines, free
     `("open", "f")`; `try: x()⏎except OSError as e: e.er¦` (on the `except` line) →
     `try: pass⏎except OSError as e:⏎    e.er`; `def f(x: str): x.up¦`;
     `for i, s in enumerate(xs): if s: s.up¦`; `for f in $(ls) |> .split(): f.up¦` →
     stage assignments, then `for f in __xoxo_v1__:`.
  5. jedi rows (real jedi): `for p in ps: p.na¦` with `ps = [Path("x")]` → `name`;
     `with open(f) as fh: for line in fh: print(line.st¦` → `startswith`, `strip`;
     `def f(x: str): x.up¦` → `upper`; `for f in $(ls) |> .split(): f.up¦` → `upper`;
     `for t in traps: t.¦` over the P2 trap namespace fires nothing; `sys.modules`
     unchanged.
  6. F4 (`-m perf`): one header shape (`for p in ps: p.na`) within the warm p95 budget.
- **Refs**: A§13.3, A§13.9, completion study §4.4, criteria P1, P2, P8, decision 96.
- **Pitfalls**: only headers whose colon precedes the statement at the cursor, on its
  logical line (a statement after `;` in the same body counts); the route change is by
  shape (the name is bound by a header of the text), never by whether the static path
  found something; a header holding `@(…)` or another foreign form gives no headers (as
  `range` returns None).

### T9.4b U after a header colon at top level (only if decision 94 is answered U)

Outline, to detail then: `scan_p._header_colon` keeps the line's default (U for a top-level
line of a U file) instead of P; P2's target errors then apply after a colon; rows in
`test_statement_start.py`, `contexts.py` (`CmdName` after `for f in fs: ¦` at top
level), `test_highlight.py`, the golden table (`for f in fs: rm @(f)` runs `rm`); SPEC
§2 (a sentence on the mode after a colon, which T9.1 left out) and §14, decision 94's
row, XONSH.md §2. After T9.6.

### T9.8 M9 end to end

- **Concern**: the M9 exit check.
- **Files**: `tests/e2e/README.md`, `tests/e2e/test_repl.py`, `README.md` (one example of
  a nested line), `XONSH.md` (the §2 and §8 rows of the design note), `NOTES/STATUS.md`.
- **Start**: T9.7 (or T9.6 if T9.7 is dropped).
- **Done**: on 3.12 and 3.14: the suite, `-m perf`, seeds 1–6 of the three scanner
  properties, of the quoting round trip and of the collapse property; every manual
  scenario of `tests/e2e/README.md` with agent-tui and temp `HOME`/`XDG_*`/`TMPDIR`,
  each result in the commit body with the exact text seen. New scenarios: (22) at the
  prompt, `with open("/etc/hostname") as fh: for line in fh: print(line.rstrip())` ⏎
  prints the host name; `if True: for i in range(2):` ⏎ gives a line indented by four
  spaces, `print(i)` ⏎ ⏎ prints `0` and `1`; `if True: if False: print(1)` Alt+Enter
  `else: print(2)` ⏎ ⏎ prints `2`; `if a: else: b()` shows `else` in the error style
  while typing and, on Enter, "`else` starts its own line"; `if True: for f in fs: g(f)`
  Alt+Enter `else: y()` ⏎ ⏎ shows decision 93's error; (23, if T9.7) `from pathlib
  import Path` ⏎, `ps = [Path("x")]` ⏎, `for p in ps: p.na` Tab offers `name`. A few
  minutes of free use; what is found is fixed if small or listed in `NOTES/STATUS.md`
  for the M9 review. XONSH.md (T9.1 left its rows to this task, so that they describe
  what was built): §8's "One-line nested blocks" row and §2's "Command inside a block"
  row as in Q14 of `NOTES/2026-11-18_nested-blocks-design.md`, with the author's
  answers to decisions 93 and 94 if they have come. README: one nested line among the
  examples.
- **Refs**: M9 exit criteria, A§8.1, A§9.2, A§12, A§13.9, A§15.

### M9 review (outcome)

Accepted with fixes (T10.0a–c). Runs of the review (2026-11-18, `-n auto`, 8 cores):
Python 3.14, 4712 passed, 1 skipped, 4 xfailed, 1 failed (73 s); Python 3.12, 4702
passed, 9 skipped, 4 xfailed, 3 failed (75 s). The failures were flakes under load:
`test_carapace.py`'s two real-carapace rows (the 2 s keystroke timeout on carapace's
first `--list` in a fresh temp HOME, 0.4 s unloaded; also seeds 3 and 6) and
`test_ctrl_c_at_startup_is_a_silent_sigint_death[0.05]` (a real defect: T10.0b). The
review gave the carapace rows a 30 s timeout; after it, four parallel runs on 3.14
(4713 passed, 1 skipped, 4 xfailed each, 71–74 s) and one on 3.12 (4705 passed, 71 s)
were clean, and seeds 3 and 6 too. `-m perf` 40/40 on 3.14 (31 s) and on 3.12 (34 s);
hypothesis seeds 1–6 on `tests/syntax`, `tests/completion` and `tests/compiler`, 3797
passed each on 3.14 (but the carapace row, fixed) and 3789 passed each on 3.12; ruff,
ruff format and mypy strict clean; the runs left the count of `/tmp/xoxo-*` unchanged
(2544 empty ones from before 2026-11-18 01:21, older runs').

Tried by hand (HOME, XDG_* and TMPDIR in a scratch dir): `xoxo -c` with the SPEC §14
lines and twenty more nested lines (`for i in range(3): if i % 2: print("odd", i);
print("x")` runs both calls in the inner block; `def f(x): if x: return $(echo yes)`;
`class A: def f(self): return 1`; `async def f(): async for x in g(): print(x)`;
`while True: if True: break` ⏎ `else: …` (the `if`'s); f-string, slice, lambda, dict
and walrus colons in headers; a backslash after a colon); scripts (the traceback of
`1 / x` on line 3 under a nested header, `line 1, in f` inside a nested `def`, the
`SyntaxWarning` at its source line, a `TabError`); `--complete` after nested colons
(`CmdName` after `$ `, `line.st` through jedi with the `with` and `for` headers);
`--dump python`; the REPL through agent-tui (scenarios 22 and 23 again; `for f in
["a", "b"]: echo @(f)` gives the effect error with the `$ ` hint; a `;` after `$ echo`
in a nested body stays in the inner block); ^C at startup with 8 busy loops beside it.

The design held: Python reads every block and reports every indentation error; xoxo
decides only depths (`syntax.nesting` is pure, 240 lines); a text with no nest point
lowers exactly as before (a copy of the old `rewrite` in the test); the collapse
property compares with Python's own AST; the scanner gained two fields that a line
start resets, no checkpoint and no frame, so F1 and F8 did not move; the shadow's
headers are a function of the text (P1) and source only (P2).

Deviations accepted and recorded: T9.0a's P2 trap rows live in `test_jedi.py` and
`test_python_provider.py` (`test_properties.py` has no P2 property; its "P2" is rule
4's target); T9.0b's `window()` returns the end of the last token past the end; T9.0c's
`-m perf` at 29–34 s against a 25 s target (the cold first Tab's subprocess, about 4 s;
A§13.8); T9.2's `a;\⏎` is now `a;` and a continuation, as in bash; T9.3's `]` row cannot
reach Python (the scanner's "unexpected `]`" comes first; tested with `if`/`else`);
T9.6's `;` after a header colon is `p.operator` (a separator takes the line's mode, P
there); T9.7's `case` opener is tested by rendering (a `case` follows a `match` of an
earlier line) and its A§5.3 row; T9.8 did not rerun scenarios 3–12 and 14–21 by hand
(M9 changed nothing in `shell/` or `runtime/`). Not accepted: T9.5's "`@ if b:` after a
colon is no nest point" (S§2 says `@ ` is valid everywhere: T10.0a) and T9.4c's
"a ^C during the import of `xoxo.cli` is not covered" (T10.0b).

Turned into fixes (T10.0): `@ ` before a compound header gives no header (`@ if True:
$ echo hi` is "`$ ` is not allowed here", `@ if True:` is `COMPLETE` for `status()`,
`if a: @ if b: x()` is Python's "invalid syntax"); a ^C in `cli.py`'s imports prints a
traceback, and once was lost (status 0); a header's comprehension target or lambda
parameter counts as a name it binds (T9.7); decision 93's hint speaks of "the loop"
and "the `if`" for a `try` inside a `for`; the plan's error is raised before the
parser reads the module, so it hides an earlier error; two spellings of the clause
keywords, two computations of "the source line of rewritten line N", and a dead
assertion in the collapse property.

Not a fix, for the direction session (A§20): xonsh's builtins (`aliases`, `evalx`,
`execx`, `compilex`, `events`, `printx`, `print_color`, `XonshError`, …) are names of
every session and `@ ⇥` offers them.

Lessons: a sigil that "is valid everywhere" is a row at every new statement start (the
review found `@ ` before a header by trying it after a colon; it had been broken at
line start since the MVP). A guard against an early signal covers the imports before it
too: the first line that runs decides, and Python's own start is the only window left.
A test that calls a real tool with the keystroke timeout tests the machine's load, not
the code: real-tool rows get a long timeout, and the budget rows measure speed. Run
the uv commands of a manual check with the real HOME (only xoxo gets the temp one):
`uv run` under a temp HOME drops the user's `exclude-newer` and rewrites `uv.lock`.


## M10 — M9 review fixes, then the direction session's scope

- [x] T10.0a M9 review fixes: `@ ` before a compound header
- [x] T10.0b M9 review fixes: ^C before `main`'s guard
- [x] T10.0c M9 review fixes: tidying (names a header binds, decision 93's hint, the order of errors, duplicates)

The M9 review's fixes. M10 ends with them (its review, below); the next milestone is
the direction session's to plan (the author's post-MVP order ends with polish: A§18,
A§20, `NOTES/STATUS.md`). T9.4b (M9, only if decision 94 is answered U) is done first
when the answer comes: it changes what a statement after a header colon is.

Order: T10.0a → T10.0b → T10.0c (independent but for the files of T10.0c item 4, which
T10.0a also touches: `scan_p.py`). Run seeds 1–6 after T10.0a (scanner) and `-m perf`
after T10.0a and T10.0c (scanner, completion); the 3.12 suite in the last of them.

### T10.0a M9 review fixes: `@ ` before a compound header

- **Concern**: S§2 "`$ ` and `@ ` are valid everywhere" for a compound statement (A§7.3
  "`@ ` before a compound header", decision 91).
- **Files**: `src/xoxo/syntax/starts.py`, `src/xoxo/syntax/scan_module.py`,
  `src/xoxo/syntax/scan_p.py`, `tests/syntax/test_statement_start.py`,
  `tests/syntax/test_diagnostics.py`, `tests/syntax/test_status.py`,
  `tests/syntax/test_highlight.py`, `tests/syntax/test_nesting.py`,
  `tests/syntax/test_rule1.py` (`FRAGMENTS`), `tests/compiler/test_nested.py`
  (`REWRITTEN`), `tests/compiler/test_lowering.py`, `tests/completion/contexts.py`,
  `tests/e2e/test_scripts.py`.
- **Start**: M9 review.
- **Done**:
  1. `classify_statement`, rule 1's `@ ` branch: the first word after the sigil and its
     blanks goes through rule 5's `_keyword` (same `eof_is_eol`); a word of
     `HEADER_KEYWORDS` gives `Start(Mode.P, Tok.OPEN_P, pos + 1, header=word)`. `$ ` is
     unchanged (a U statement has no header). The statement's `PRegionFrame` is then
     `in_header`, and `scan_p._name`'s `async` rule sees the word after `async` as it
     does without the sigil.
  2. Every user of the header's start offset reads the keyword's, not the `@`'s
     (`scan_p._misplaced_header` matches `_IDENTIFIER` at `frame.start` today): `if a:
     @ else: b()` → "`else` starts its own line" at `else`; `x(); @ if a: y()` → "a
     compound statement cannot follow `;`" at `if`; `match x: @ f()` keeps its error at
     the `@` (any statement after `match …:`).
  3. Rows (`test_statement_start.py`): `@ if True: $ echo hi` → `STMT_P OPEN_P PY PY
     HEADER_COLON STMT_U …`; the modes of `@ for f in fs: $ echo @(f); echo x` (P, U,
     U); `@ async for x in g(): f(x)` (header `for`); `@ x: int = 1` and `@ ifx = 1` (no
     header); `@ ` alone at the end of the text as today. `test_status.py`:
     `@ if a:` `INCOMPLETE` with four spaces (today `COMPLETE`, so Enter runs it and
     Python says "expected an indented block"); `if a: @ else: b()` `INVALID`.
  4. Nesting and lowering: `if a: @ if b: x()` → skeleton `if a:⏎→if b: x()`
     (`test_nesting.py`) and rewritten `if a:\n\tif b: x()` (`REWRITTEN`); golden rows
     for `@ with open(p) as fh: for line in fh: print(line)` and `@ if a: $ ls`.
  5. e2e (`test_scripts.py`): `xoxo -c '@ if True: $ echo hi'` prints `hi`; `xoxo -c
     'if True: @ if True: print(1)'` prints `1`; `xoxo -c '@ for f in ["a"]: $ echo
     @(f)'` prints `a`.
  6. Highlighting and completion: `@ if a: $ ls` → `sigil p.keyword[if] p.name[a] …
     sigil u.command[ls]`; context `@ for f in fs: $ gi¦` → `CmdName`; `@ for p in ps:
     p.na¦` → the `Expr` shadow of T9.7 (`for p in ps:⏎    p.na`).
  7. `FRAGMENTS` gains `@ if a: ` and `@ for x in y: `; the rule-1, statement-start and
     scan-cache properties pass with seeds 1–6; `-m perf` (F1).
- **Refs**: S§2 (mode switches), A§7.3, A§8.1, decision 91.
- **Pitfalls**: a decorator `@name` is rule 3, untouched; `@ ` followed by a newline or
  the end of a prefix keeps today's behaviour; `syntax.nesting` and the parser already
  skip an `OPEN_P` before the keyword (`_keyword_token`, the `@ ` dropped after a
  `Nest`): check them with the rows of item 4 rather than changing them.

### T10.0b M9 review fixes: ^C before `main`'s guard

- **Concern**: decision 68 before `cli.main` runs (A§12 "Scripts").
- **Files**: `src/xoxo/__main__.py`, `src/xoxo/cli.py`, `pyproject.toml`
  (`[project.scripts]`), `tests/test_cli.py`, `tests/e2e/test_scripts.py`.
- **Start**: T10.0a.
- **Done**:
  1. `xoxo/__main__.py`: after the docstring, `import _signal` and
     `_signal.signal(_signal.SIGINT, _signal.SIG_DFL)` (a comment says why: a ^C before
     `main`'s guard is a silent death by SIGINT with nothing to clean; `_signal` is
     built in, `signal` imports `enum`); then `def run() -> None` that imports
     `xoxo.cli.main` and exits with its status, and `if __name__ == "__main__": run()`.
     `[project.scripts]` becomes `xoxo = "xoxo.__main__:run"`, so the console script
     takes the same first line (`uv sync` regenerates `.venv/bin/xoxo`).
  2. `cli.main`: the first statement inside its `try` puts Python's handler back,
     `signal.signal(signal.SIGINT, signal.default_int_handler)`; the rest as today
     (T9.0c's guard, `interrupted(None)`). `cli.py` does not change SIGINT at import
     (tests import it).
  3. Rows (`test_cli.py`): the first two statements of `xoxo/__main__.py` after its
     docstring are the `_signal` ones (read with `ast`, so a later edit cannot move
     them); `pyproject.toml`'s script is `xoxo.__main__:run`; `main(["--version"])`
     in-process leaves SIGINT's handler `signal.default_int_handler`. e2e: the ^C row's
     delays become 0.05, 0.1, 0.2 and 0.4 s (the review's traceback landed at 0.1 s in
     `import typing`), and the row also runs the console script next to
     `sys.executable` (skip if it is missing).
  4. In the commit body, not as a test: the review's stress check, 15 runs at each of
     0.02, 0.05 and 0.1 s with 8 busy loops (`python -c 'while 1: pass'`) beside it,
     SIGINT to the process group of `python -m xoxo -c 'sleep 5'` started with a temp
     `TMPDIR`; a failure is a status other than -2, any stderr, or a leftover in
     `TMPDIR`. Before: 3 of 45 (a traceback from `cli.py`'s `import argparse` at 0.05 s
     and from `import typing` at 0.1 s; once "Exception ignored while calling weakref
     callback … KeyboardInterrupt" and status 0, the ^C lost). After: the count, and
     where any failure landed; one in Python's own start (site, `.pth`, `runpy`, before
     `__main__`'s first line) is out of reach: report it, do not chase it.
- **Refs**: A§12 (Scripts), decision 68, T9.0c item 3, T9.4c.
- **Pitfalls**: never change SIGINT in a module that tests import (`xoxo.cli`,
  `xoxo.shell.*`); `--version` stays fast and needs no xonsh; the REPL's ^C at the
  prompt and `guarded`'s for scripts rely on `KeyboardInterrupt`, which item 2 brings
  back before either runs.

### T10.0c M9 review fixes: tidying (names a header binds, decision 93's hint, the order of errors, duplicates)

- **Concern**: small defects and duplicates of M9 (decisions 93, 96; A§8.1, A§9.1).
- **Files**: `src/xoxo/completion/shadow.py`, `src/xoxo/syntax/nesting.py`,
  `src/xoxo/syntax/parser.py`, `src/xoxo/syntax/scan_p.py`, `src/xoxo/syntax/keywords.py`,
  `src/xoxo/compiler/posmap.py`, `src/xoxo/compiler/lower.py`,
  `tests/completion/test_shadow.py`, `tests/completion/contexts.py`,
  `tests/syntax/test_nesting.py`, `tests/syntax/test_diagnostics.py`,
  `tests/compiler/test_nested.py`.
- **Start**: T10.0b.
- **Done**:
  1. Names a header binds (decision 96, A§13.9): `shadow._bound_names` walks the whole
     rendered header, so a comprehension's target and a lambda's parameters count:
     `header_names` of `if any(p.ok for p in ps): p.na` is `{"p"}` (the chain goes to
     jedi, which finds `p` undefined, instead of the session's `p`), and of `for x in
     map(lambda q: q, z): q.re` `{"q", "x"}`. Skip the subtrees of `ast.Lambda`,
     `ast.ListComp`, `ast.SetComp`, `ast.DictComp` and `ast.GeneratorExp`, but keep a
     `:=` target inside a comprehension (it binds in the enclosing scope, PEP 572).
     Rows (`test_shadow.py`, `contexts.py`): those two → `frozenset()` and `{"x"}`, and
     `p.na` keeps `Attr(("p",))`; `if any((y := p) for p in ps): y.¦` binds `y`; `for p
     in ps: p.na¦` unchanged.
  2. Decision 93's hint names the two headers. Today it is always "write the loop on its
     own line for its `else`, or the body of the `if` on the next lines", also for
     `for i in r: try: x()⏎except E: y()⏎else: z()` (a `try` inside a `for`). New:
     "write the `for` loop on its own line for its `else`, or the body of the `if` on
     the next lines", with the inner header named as in the message (`` `for` loop``,
     `` `while` loop``, `` `try` ``) and the outer by its keyword. Rows
     (`test_nesting.py`): the `if`/`for` row, the `for`/`try` row, a `while` inside an
     `if`. The message itself is unchanged.
  3. Errors in text order (A§8.1): `_Parser.__init__` raises the plan's first
     diagnostic before the module is read, so `> f⏎if a: for x in y: f(x)⏎else: z()`
     reports the `else` of line 3, not "missing command" on line 1. Read the module
     first; on a parser error raise whichever of it and the plan's diagnostic starts
     first; with none, raise the plan's. Rows (`test_diagnostics.py`): that text →
     "missing command"; the same with `> f` as a last line → decision 93's error;
     the decision-93 rows alone unchanged.
  4. One `CLAUSE_KEYWORDS = frozenset({"elif", "else", "except", "finally"})` in
     `syntax.keywords`, used by `scan_p` and `nesting` (each spells it now).
  5. "The source line of the start of rewritten line N" is computed by
     `posmap._source_line` and again in `lower._Lowering._warn_again` (T9.3): one
     public `posmap.source_line(line, posmap, rewritten, src) -> int`, called by both;
     the rows of `test_posmap.py` and `test_positions.py` unchanged.
  6. `test_nested.test_collapsed_blocks_read_as_the_original` asserts `"__xoxo__" not
     in text` on the joined source, which never holds one: remove it (the dump equality
     already says the lowering reads as Python's).
- **Refs**: A§8.1, A§9.1, A§9.2, A§13.9, decisions 93, 96.
- **Pitfalls**: item 1 stays a function of the header text (P1, no namespace lookup);
  the wording of item 2 is the interim's (decision 93 may later drop the error, not
  reword it); item 3 raises one error, the first of the text, and does not change
  which errors exist.

### M10 review (outcome)

Accepted; the review fixed its own findings (all small), so no fix task follows and the
next milestone is the direction session's. Runs of the review (2026-11-18, `-n auto`, 8
cores), before its fixes: Python 3.14, 4766 passed, 1 skipped, 4 xfailed (82 s); Python
3.12, 4758 passed, 9 skipped, 4 xfailed (85 s); `-m perf` 40/40 on 3.14 (30 s); seeds
1–6 on `tests/syntax`, `tests/completion` and `tests/compiler`, 3839 passed each (28–29
s). After them: 3.14, 4794 passed, 1 skipped, 4 xfailed (87 s, again 66 s); 3.12, 4786
passed, 9 skipped, 4 xfailed (66 s); `-m perf` 40/40 on 3.14 (29 s) and on 3.12 (31 s);
seeds 1–6, 3866 passed each (26–28 s); no flake (one run counted 6 warnings, the next
only `test_pty.py`'s `forkpty` DeprecationWarning, as before); ruff, ruff format and
mypy strict clean; the runs left the count of `/tmp/xoxo-*` unchanged (2544 empty
ones, older runs').

Tried by hand (HOME, XDG_* and TMPDIR in a scratch dir): `xoxo -c` with `@ ` before
each kind of header (`while`, `def`, `class`, `try`, `match`, `async def`, `with`;
several spaces or a tab after the `@`), `@ else:` as a clause line, `if True: @ for x in
[1]: print(x)` ⏎ `else: …` (decision 93's error with T10.0c's hint), a block on the
next lines after `@ if x:`, `for i in range(2): @ if i: print(i)` ⏎ `@ else: …` (the
inner `if`'s), the order of the scanner's, the parser's and the plan's errors in
scripts; `--complete` and `--dump tokens`/`python` after `@ ` headers; the REPL through
agent-tui (`@ if True: $ echo hi`; `@ for i in range(2):` ⏎ and its block; `if a: @
else: b()` underlined red while typing, then its error; `@ for p in ps: p.na` Tab →
`name`; ^C at the prompt and during `sleep 30`, then `<returncode=130>`; `if True: @ if
False: print(1)` Alt+Enter `@ else: print(2)` → `2`; ^D, no temp dir left). ^C at
startup: a harness of the e2e row, 720 runs at 0.05–0.5 s with 8 or 16 starts at once
on 8 cores (A§12 "Scripts").

The work held: T10.0a is a few lines in `starts.py` and a span shift in `scan_p.py`
(the parser and `syntax.nesting` needed nothing, as its pitfall said) plus the shadow's
`OPEN_P` skip, which the task had not foreseen (jedi was given `@ for …`); T10.0b
closes the window the M9 review saw (no failure in xoxo's code in the review's 720
runs); T10.0c is as specified.

Deviations accepted and recorded: T10.0a's nesting skeleton keeps the `@ ` (the test
helper prints source text; `REWRITTEN` shows that the parser drops it); T10.0a's change
to `completion/shadow.py`, outside its files but needed by its item 6; T10.0b's `#
type: ignore[import-not-found]` on `_signal` (no stub) and its entry-module row found
with `find_spec` (an import would set `SIG_DFL` in the test process); T10.0c's
ordering rows in `test_parser.py` (where the parser's errors are tested;
`test_diagnostics.py` holds rendering) and its `HEADER_NAMES` table in
`test_shadow.py`.

Found and fixed by the review (with rows):

- Highlighting: after `@ ` a soft keyword was a name (`@ match x:`, `match x:` ⏎ `@ case
  1: f()`, `@ type X = int` gave `p.name`): `highlight.spans` keeps the statement start
  across an `OPEN_P` (A§12.1; `test_highlight.py`). T10.0a asked only for `@ if a: $
  ls`, a hard keyword.
- `match: int = 1`, `x = 1; match: int = 2` and `if a: case: int = 1` are valid Python
  that M9 refused ("the cases of `match` go on the next lines", "a compound statement
  cannot follow `;`", "`case` starts its own line"): a `match` or `case` followed by `:`
  gives no header (`starts._header`, for rules 1 and 5; A§7.3, decision 91; rows in
  `test_statement_start.py`, `test_highlight.py`, `e2e/test_scripts.py`).
- `test_main_restores_pythons_sigint_handler` passed whatever `main` did (the test
  process already has `default_int_handler`): it starts from `SIG_IGN` now and restores
  the previous handler.
- Weak rows: `@ async for …` checked only that a header colon exists, `@ x: int = 1`
  and `@ ifx = 1` only the markers, which hold with or without a header: a `HEADERS`
  table asks `classify_statement` for the header (16 rows); `INDENTS` gains `@ if a:`
  and `if a: @ for b in c:` (T10.0a item 3's "four spaces").
- `shadow._collect` had a dead branch (a `:=` target outside a comprehension is also
  its `Name` child, already collected): removed.
- A flaky row: `test_ctrl_c_at_startup_is_a_silent_sigint_death` at 0.05 s dies in
  Python's own start on a loaded machine (29 of 96 runs with 16 starts at once on 8
  cores, in `site`, `os`, `runpy` or `abc`; none with 8 at once). That start is out of
  xoxo's reach (T10.0b), so the row tries again, up to five times, after a death whose
  traceback names no file of the package; a status 0 (a lost ^C) still fails it.

Not fixes, for the direction session (A§20 polish candidates): `@if a:` (no space) is
read as a xonsh decorator alias with the value-pipe hint; Enter on the still-empty
first line of a block indents eight spaces; SIGINT at its default action until the
session is created, not until `main` (the imports of `_run` are the last window where
CPython can drop a ^C; not seen since T10.0b). Accepted as is: the scanner's errors
come before an earlier parser error (`> f` ⏎ `echo "abc` reports the quote of line 2;
as since M2, A§8.1).

Lessons: a sigil that is valid everywhere is a row in every reader of a statement's
first word, not only in the scanner: the shadow (found by T10.0a's implementer) and the
highlighter (found here) had their own. A soft keyword is a keyword only with what
follows it: a header rule for `match` or `case` needs its subject. A row that asserts
the state the test process already has tests nothing: start it from another state. A
timing row promises only what the code controls, and excuses the rest by evidence
(the files of the traceback), not by a longer delay.


## M11 — Everyday use

- [x] T11.1 Enter: a whole input runs from anywhere on its last line
- [x] T11.2 Suggestions and history: Alt+Right, Ctrl+Right, Up with a prefix
- [x] T11.3 Completion: one candidate, smart case through carapace, xonsh's builtins
- [x] T11.4 Runtime names and two messages: `from xoxo import CommandError`, a bare `$(…)`, `@if`
- [x] T11.5 `source FILE` runs a xoxo file
- [x] T11.6 Tests: no `pty.fork` in a threaded process
- [x] T11.7 M11 end to end

Planned by the direction session after M10 (2026-11-18), from the author's notes of
that day (`NOTES/2026-11-18_author-notes.md`: notes 2 and 4 here, note 1 in M12, note
3 confirms decision 84), the polish candidates of A§20 and a session at the prompt
(agent-tui, temp HOME) that found T11.3's first two items. It changes no SPEC rule:
what it decides is recorded as decisions 97–100 (and 86 updated), "yes (light)". M10's
review left no fix, so there is no T11.0.

Order: T11.1 → T11.2 → T11.3 share `shell/keys.py` and go in this order; T11.4,
T11.5 and T11.6 are independent of them and of each other; T11.7 is last. Seeds 1–6
after T11.1 (`syntax/status.py`) and T11.4 (scanner); `-m perf` after T11.3
(completion) and T11.4 (scanner), and in T11.7; the 3.12 suite in T11.7.

From M10 for M11 implementers: prompt_toolkit is imported only by `shell` and
`completion/ptk.py`, xonsh only by `runtime/xonsh_backend.py`, and `runtime` imports
neither `shell` nor `compiler` (A§5.2; `tests/test_layers.py`); user-facing text comes
from xoxo's layers, not from the backend. Every manual run uses temp
`HOME`/`XDG_*`/`TMPDIR` (`tests/e2e/README.md`, Setup), given to xoxo only, never to
`uv` (NOTES/STATUS.md "Resuming"). Key bindings are checked with pipe input
(`tests/e2e/test_repl.py`, `send_later`) and with agent-tui, which can send
`Alt+ArrowRight` but not Ctrl+Right.

### T11.1 Enter: a whole input runs from anywhere on its last line

- **Concern**: the author's note 2 (decision 97): Enter with the cursor in the middle of
  a whole line splits it today (A§12 "Continuation": "Enter elsewhere … inserts a
  newline"); and Enter on the still-empty first line of a block indents eight spaces,
  not four (A§20, M10 review).
- **Files**: `src/xoxo/shell/keys.py`, `src/xoxo/syntax/status.py`,
  `tests/shell/test_keys.py`, `tests/syntax/test_status.py` (`INDENTS`),
  `tests/e2e/test_repl.py`, `tests/e2e/README.md` (scenario 13, new scenario 24),
  `README.md` ("History and completion"), `ARCHITECTURE.md` (§12 "Continuation").
- **Start**: M10 review.
- **Done**:
  1. `handle_enter`, after the menu case: when no line after the cursor's holds
     anything but blanks (the cursor is on the last line that has text, or on a blank
     line after it) and `status(text)` is not `INCOMPLETE`, the input is accepted
     (`validate_and_handle`) wherever the cursor is on that line. Otherwise as today:
     at the end of the text, a newline and `continuation_indent(text)`; elsewhere, a
     newline at the cursor (with text below the cursor, as when editing a recalled
     block: xonsh's and IPython's rule). `status` is computed once. Alt+Enter (always a
     newline) and Enter during ^R (decision 76) are unchanged.
  2. Rows (`test_keys.py`, a table `ELSEWHERE` of text, cursor, accepted, text after):
     `echo abc` at 6 and at 0 → accepted, text unchanged (the author's case); `if x:
     y()` at 3 → accepted; `echo $` at 2 → accepted (invalid: its error shows); `ls |`
     at 2 → `ls\n |`; `echo 'a b` at 7 → `echo 'a\n b`; `ls |\ngrep py` at 2 (text
     below) → `ls\n |\ngrep py`, and at 8 (on its last line) → accepted; `if x:\n
     y()\n    ` at 2 → a newline (text below), at 12 (inside `y()`, only blanks below)
     → accepted. `test_enter_elsewhere_inserts_a_newline` (`echo a` at 4) becomes a
     row with text below the cursor.
  3. `continuation_indent` adds its step only when the header colon is on the last
     line itself, so Enter on the still-empty first line of a block keeps that line's
     indentation: `for i in r:\n    ` → four spaces (eight today). Rows: `INDENTS`
     gains that text and `if a: for b in c:\n    ` → four spaces; its decision-91 rows
     (`if a: for b in c:` → four spaces, `@ if a:`) are unchanged; `AT_THE_END` gains
     `("if x:\n    ", False, "if x:\n    \n    ")`.
  4. e2e (`test_repl.py`): `test_enter_in_the_middle_of_the_text_inserts_a_newline`
     becomes "Enter in the middle of a whole line runs it": `echo abc`, Left, Left,
     Enter → `abc` printed, one input in the history; `ls |`, Left, Left, Enter runs
     nothing (an incomplete input: a newline at the cursor).
  5. Docs: scenario 13 says Enter on the empty first line keeps four spaces; a new
     scenario 24 ("Enter in the middle of a line": `echo abc`, ArrowLeft twice, Enter →
     `abc`; `echo a` Alt+Enter `echo b`, ArrowUp, Enter → a third line, nothing runs);
     `README.md`: "Enter runs the input when it is whole, wherever the cursor is on its
     last line; Alt+Enter always starts a new line."; A§12 "Continuation" (built).
- **Refs**: A§12 "Continuation", decisions 76, 91, 97; author's note 2.
- **Pitfalls**: the whole text decides (`status(text)`), not the text before the cursor
  (IPython's check for a multi-line input), since the whole input runs; the menu case
  stays first (T11.3 changes it for a menu of one candidate); the `INDENTS` rows of
  nested headers must not move; `syntax/` changed: seeds 1–6.

### T11.2 Suggestions and history: Alt+Right, Ctrl+Right, Up with a prefix

- **Concern**: the author's note 4 (decision 98). The grey suggestion
  (`AutoSuggestFromHistory`) is taken by Right, Ctrl+F and Ctrl+E (all of it) and Alt+F
  (a word): ptk's bindings, said only in the README. The author tried Tab, Up and
  Alt+Right; xonsh binds Alt+Right and Ctrl+Right to take a word of it, and its Up with
  text typed searches the history by that prefix (`enable_history_search=True` in
  `PromptToolkitShell`). Today Alt+Right does nothing and Up replaces the typed text
  with the previous entry, whatever it is.
- **Files**: `src/xoxo/shell/keys.py`, `src/xoxo/shell/repl.py`,
  `tests/e2e/test_repl.py`, `tests/shell/test_repl.py` (if the session's options are
  asserted there), `tests/e2e/README.md` (scenario 7), `README.md` ("History and
  completion"), `ARCHITECTURE.md` (§12 "History").
- **Start**: T11.1 (same files).
- **Done**:
  1. `Repl`'s `PromptSession(…, enable_history_search=True)`: Up and Down walk the
     entries that start with the text before the cursor (ptk's history search); on an
     empty line, every entry, as today. Rows (pipe input, as
     `test_right_arrow_accepts_the_history_suggestion`): with `echo one` then `ls -d /`
     in the history, `ec` Up Enter prints `one`; Up on the empty line, Enter runs `ls -d
     /`; `zz` Up leaves `zz`; a two-line entry `for i in range(1):⏎    print(i)` comes
     back whole from `for` Up and runs (`0`).
  2. `make_bindings`, with the condition of ptk's `load_auto_suggest_bindings` (a
     non-empty suggestion, the cursor at the end of the text): Alt+Right (`"escape",
     "right"`, which ptk reads from `\x1b[1;3C` and `\x1b\x1b[C`) and Ctrl+Right
     (`"c-right"`, `\x1b[1;5C`) insert the suggestion's next piece as ptk's Alt+F does:
     the first non-empty item of `re.split(r"([^\s/]+(?:\s+|/))", suggestion)`, a word
     with its blanks or a path component with its `/` (one helper). Without a
     suggestion, Ctrl+Right stays ptk's `forward-word` and Alt+Right does the same
     (Alt+F's). Right, Ctrl+F, Ctrl+E and Alt+F stay ptk's. Rows (pipe input, history
     `echo one two`): `ech` Alt+Right Enter runs `echo ` (an empty line); `ech`
     Alt+Right Alt+Right Enter prints `one`; the same with Ctrl+Right and with
     `\x1b\x1b[C`; history `cat /etc/hostname`: `cat` then Alt+Right three times gives
     `cat /etc/hostname` (` /`, `etc/`, `hostname`); `echo x` (no suggestion),
     Home, Alt+Right moves the cursor after `echo` (typing `y` there gives `echoy x`).
  3. Docs: README "History and completion": "Right (or Ctrl+E, Ctrl+F) takes the whole
     grey suggestion; Alt+Right, Ctrl+Right or Alt+F one word of it. Up and Down with
     text typed go through the entries that start with it." Scenario 7 gains
     `ec` Alt+Right and `ec` Up. A§12 "History" (built).
- **Refs**: A§12 "History", decisions 5, 98; author's note 4; xonsh 0.25's
  `shells/ptk_shell/key_bindings.py` (`create_alias([Keys.ControlRight], ["escape",
  "f"])`, `["escape", "right"]`) and `shells/ptk_shell/__init__.py`
  (`enable_history_search=True`).
- **Pitfalls**: with `enable_history_search` on, ptk turns `complete_while_typing` off
  (`PromptSession`: both cannot hold; it is off already, A§12); Up in a multi-line
  buffer still moves between its lines first (ptk's `auto_up`); with the completion
  menu open, Right, Alt+Right and Ctrl+Right do what they did before (no suggestion
  shows then: check it); Tab is unchanged (completion), as in xonsh and fish.

### T11.3 Completion: one candidate, smart case through carapace, xonsh's builtins

- **Concern**: three things an everyday user meets at Tab. (a) One candidate that
  rewrites the text before the cursor (quoting: `cd my⇥` → `cd 'my dir/`; smart case:
  `foo readm⇥` → `README.md `) is inserted with a one-line menu left open (ptk selects
  it when there is no common suffix to insert), so the next Enter only closes the menu
  and a second Enter runs the line (A§4 E6 says Tab inserts a single candidate). (b)
  Smart case (decision 86) stops at carapace, which matches by itself and exactly: `cat
  readm⇥` and `vim readm⇥` (every command carapace knows) offer nothing while the
  README says "`readme` finds `README.md`" (seen with carapace-bin 1.8.2 installed). (c)
  `@ ⇥` offers the names xonsh links into `builtins` for its own shell among Python's
  (A§20, M9 review).
- **Files**: `src/xoxo/shell/keys.py`, `src/xoxo/completion/providers/carapace.py`,
  `src/xoxo/completion/rank.py`, `src/xoxo/completion/results.py` (if a candidate needs
  its tier), `src/xoxo/completion/providers/python.py`, `src/xoxo/completion/sources.py`,
  `src/xoxo/shell/sources.py`, `src/xoxo/runtime/backend.py`,
  `src/xoxo/runtime/xonsh_backend.py`, `tests/fakes.py`,
  `tests/completion/fake_carapace.py`, `tests/completion/test_carapace.py`,
  `tests/completion/test_rank.py`, `tests/completion/test_smart_case.py`,
  `tests/completion/test_python_provider.py`, `tests/shell/test_keys.py`,
  `tests/backend/test_xonsh_compat.py`, `tests/e2e/test_repl.py`, `tests/e2e/README.md`
  (scenarios 4 and 21), `ARCHITECTURE.md` (§10.5, §13.4, §13.5, §13.6, decision 86).
- **Start**: T11.2 (`keys.py`).
- **Done**:
  1. One candidate. `handle_enter`: a menu that holds exactly one candidate (already in
     the text) is closed and Enter goes on as without a menu (T11.1's rule), so `cd
     my⇥⏎` runs `cd 'my dir/'`. A menu of several keeps today's rule (Enter takes the
     selected candidate; a second Enter runs). Rows (`test_keys.py`): a
     `CompletionState` of one completion, selected → accepted, `complete_state` None;
     of two, one selected → not accepted (today's row). e2e (pipe input, a directory
     with `my dir/`): `cd my`, Tab, Enter, then `pwd`, Enter prints `…/my dir`. If ptk
     offers a public hook to close that menu at Tab already (bash shows nothing after
     inserting the only match), use it as well; do not override `PromptSession`'s
     private methods for it.
  2. Smart case through carapace (decision 86, updated). When the prefix has no
     uppercase letter, `carapace.provide` runs carapace with `CARAPACE_MATCH=1` in the
     child's environment (carapace's case-insensitive matching: with carapace-bin
     1.8.2, `carapace cat export '' rea` gives no value and with the variable
     `README.md`, tag `files`). Of what comes back, a value whose case differs from the
     prefix is kept only when its tag is a file tag (`files…`, `directories…`, as
     `_FILE_TAGS`), and comes after the exact-case values (tier 1; carapace's order
     within each tier); options, branches and other values stay exact. `rank.rank(…,
     ordered=True)` gives such a value tier 1 instead of dropping it (one `rank`
     function; the provider says which values may match by case). A prefix with an
     uppercase letter: no variable, as today. Rows (`fake_carapace.py` honours
     `CARAPACE_MATCH` and returns tags): `cat rea` with `README.md` and `readme.txt` →
     `readme.txt`, then `README.md`; `cat REA` → exact matches only, and the variable
     not set; a fake flag answer with `-A` under a flag tag for the prefix `-a` →
     dropped; a real-carapace row (skipped without carapace, as `test_real_*`): `cat
     rea` in a temp directory with `README.md` → `README.md`. `test_smart_case.py`: the
     same through the engine. Scenario 21 runs with carapace present.
  3. xonsh's builtins. `XonshBackend.__init__` records the names `XSH.load` adds to
     `builtins` (a diff around the call), less `aliases` (the way to define an alias,
     decision 73's hint), as `runtime_builtins() -> frozenset[str]` (A§10.5);
     `Sources.runtime_builtins()` passes it on (`SessionSources`; `FakeSources`: empty
     by default); `python._names` skips them. They stay usable (`@ evalx("1")` still
     runs); only completion leaves them out. Rows: `test_python_provider.py` (sources
     with `{"evalx"}`: `@ eva` offers `eval`, not `evalx`); compat
     (`test_xonsh_compat.py`): after the backend is built, the set is `compilex`,
     `evalx`, `execx`, `events`, `printx`, `print_color`, `default_aliases`,
     `XonshError`, `XonshCalledProcessError`, `__xonsh__` (what xonsh 0.25 links;
     adjust to what the diff finds and list it in the commit), so an upgrade that adds
     one shows there.
  4. `-m perf` (F2, F3: Python names, carapace).
- **Refs**: A§4 E6, A§10.5, A§13.4–§13.6, decision 86, A§20; README "History and
  completion".
- **Pitfalls**: the variable goes into carapace's environment only (`_run`'s `env`),
  never into the session's; the file tags are the ones `_sorted_file_lists` already
  uses; `rank` stays a total order (its property rows); the tier does not change what
  ptk shows; `Backend` stays data-only (a set of names, no xonsh object); if xonsh is
  already loaded in the process when the backend is built (tests), the diff is empty:
  the compat row builds the backend the way the other compat rows do.

### T11.4 Runtime names and two messages: `from xoxo import CommandError`, a bare `$(…)`, `@if`

- **Concern**: (a) S§13 lists `CommandError(result)`, `Result` and `Job` as the
  runtime interface and XONSH.md says a failed `$(…)` raises `CommandError`, but no
  session can name them: `except CommandError` is a `NameError` and `from xoxo import
  CommandError` an `ImportError`; only `subprocess.CalledProcessError` (its base,
  decision 51) catches it (decision 99). (b) A bare `$(…)` statement where the effect
  rule applies (A§9.5, review C6) says "an expression statement must be a call" with
  the hint "prefix with `$ ` to run it as a command", which would make `$ $(cmd)` (the
  output run as a command). (c) `@if a: x()` (no space) says "xonsh decorator aliases
  are not supported" with the value-pipe hint (A§20, M10 review).
- **Files**: `src/xoxo/__init__.py`, `tests/test_layers.py`, `tests/test_cli.py` (or a
  new `tests/test_package.py`), `src/xoxo/compiler/checks.py`,
  `src/xoxo/compiler/lower.py`, `src/xoxo/syntax/starts.py`,
  `src/xoxo/syntax/scan_module.py`, `tests/compiler/test_checks.py`,
  `tests/compiler/test_lowering.py`, `tests/syntax/test_statement_start.py`
  (`ALIAS_ERRORS`), `tests/e2e/test_scripts.py`, `README.md` (the tour), `XONSH.md`
  (§4), `ARCHITECTURE.md` (§5.2 if the layer rule needs a line, §7.3 rule 3, §9.5,
  decision 99).
- **Start**: M10 review (independent of T11.1–T11.3).
- **Done**:
  1. `xoxo/__init__.py` exports `CommandError`, `Result` and `Job` of
     `xoxo.runtime.types` lazily (a module `__getattr__`, PEP 562, with `__all__` and
     `TYPE_CHECKING` imports for mypy), so `import xoxo` and `xoxo --version` import
     nothing more. `tests/test_layers.py`: the package module `xoxo` itself may import
     `xoxo.runtime.types` (an entry that matches `xoxo` only, placed so that no other
     module matches it: the first matching entry wins). The names are not bound in the
     session's namespace (decision 99, interim). Rows: in a subprocess, `import xoxo`
     leaves `xoxo.runtime` out of `sys.modules`; `xoxo.CommandError is
     xoxo.runtime.types.CommandError`; `xoxo -c` with `from xoxo import CommandError` ⏎
     `try:` ⏎ `    x = $(false)` ⏎ `except CommandError as e:` ⏎ `    print(e.returncode,
     e.result.returncode)` prints `1 1`; the same `except subprocess.CalledProcessError`
     still catches; `from xoxo import Result, Job` ⏎ `print(isinstance(![true], Result),
     isinstance(!(true), Job))` prints `True True`. README's tour: "a failed command is
     an error" gains "(`CommandError`: `from xoxo import CommandError` to catch it)";
     XONSH.md's exception-type row says the same.
  2. A bare `$(…)` statement where the effect rule applies: message "the output of
     `$(…)` is not used", hint "run it with `$ cmd`, or keep it: `x = $(cmd)`". Other
     expression statements keep today's message and hint. Rows (`test_checks.py` or
     `test_lowering.py`, where the effect rule's rows are): `if True:` ⏎ `    $(ls)`;
     `try: $(false)` ⏎ `except E: pass` (a one-line body); `if True:` ⏎ `    ls -la`
     keeps the old message; `$(ls)` at the interactive top level is still displayed.
  3. `@` directly followed by a Python hard keyword (`keyword.kwlist`: `@if a:`, `@for
     x in y: f(x)`, `@import os`) is never a decorator: message "`@ ` needs a space
     before `if`" (the keyword as typed), hint "`@ if …`", spanning the `@` and the
     keyword. Soft keywords are valid decorator names (`@match`, `@case`, `@type`):
     rule 3 and today's message. Rows next to `ALIAS_ERRORS`: those three; `@thread
     cmd` and `@json curl x` unchanged; `@match x:` unchanged; `@if` alone at the end
     of a text (a prefix, `eof_is_eol` as today's rule-3 rows). The rule-1,
     statement-start and scan-cache properties with seeds 1–6; `-m perf` (F1).
- **Refs**: S§2 (statements without effect; decorators), S§13, A§7.3 (rule 3), A§9.5,
  decisions 51, 58, 64, 99; XONSH.md §4.
- **Pitfalls**: `xoxo/__init__.py` keeps no import at module level (the console script
  and `--version` load it; F5); the new message is for a `$(…)` that is the whole
  statement, not `f($(a))` (a call) or `$(a) + $(b)`; a dotted name whose first part
  is a keyword (`@if.x`) gets the new message too (it is not valid Python either way).

### T11.5 `source FILE` runs a xoxo file

- **Concern**: S§13 and decision 56 (the author's, 2026-11-17): `source FILE` runs a
  xoxo file in the current session. Today `source` is xonsh's, which refuses a file
  that does not end in `.xsh` with xonsh's two lines (`Exception in {'cls':
  'ProcProxy', …}` and a `RuntimeError`): `source env.xo` fails, and so does a bash
  habit, `source .venv/bin/activate`, with nothing pointing to `source-bash`
  (which works, as `source-xonsh .venv/bin/activate.xsh` does).
- **Files**: `src/xoxo/runtime/backend.py`, `src/xoxo/runtime/xonsh_backend.py`,
  `tests/fakes.py`, `src/xoxo/shell/execute.py`, `src/xoxo/shell/startup.py`,
  `tests/shell/test_execute.py`, `tests/shell/test_startup.py`,
  `tests/backend/test_xonsh_backend.py`, `tests/e2e/test_scripts.py`,
  `tests/e2e/test_repl.py`, `tests/e2e/README.md` (new scenario 25), `README.md`
  ("Configuration"), `XONSH.md` (§9, the `source FILE` row), `ARCHITECTURE.md` (§10.5,
  §12 "`source`", decisions 56, 100).
- **Start**: M10 review (independent of T11.1–T11.4).
- **Done**:
  1. `Backend.define_source(run: Callable[[Sequence[str]], int]) -> None` (A§10.5):
     `XonshBackend` sets `XSH.aliases["source"]` to an `unthreadable` callable alias
     (as `_fg_alias`) returning `(None, None, run(args))` for `source ARGS…`; the text
     of every message comes from the runner (xoxo's layers, as since T8.0a), not from
     the backend. `source-xonsh` stays xonsh's `source` (the comment in `__init__`
     changes: `source` is xoxo's now); `source-bash` is unchanged. `FakeBackend` keeps
     the runner and calls it for a command named `source`.
  2. `shell.execute.source_file(session, args) -> int` (decision 100): `source` alone
     prints `source: filename argument required` on stderr and gives 2 (bash's words
     and status); else FILE is `args[0]` and ARGS the rest. Read with `open_script`
     (an unreadable file: its line, status 1); with ARGS, `sys.argv` is
     `[FILE, *ARGS]` while the file runs and is put back afterwards, also after an
     error (without ARGS it is left alone, as bash keeps the caller's positional
     parameters); the file runs as a script in the session's namespace (`run_source(…,
     interactive=False)`): a failed command stops it (decision 18), an error is
     reported at the file's positions, and its status is `source`'s, which the
     caller's failure rule then judges like any command's. A syntax error in a file
     whose name does not end in `.xo` gets one more line after the report: ``hint:
     `source-bash FILE` runs a bash file, `source-xonsh FILE` a xonsh one`` (FILE as
     typed). `exit N` in the file ends the shell or the script with N, as in bash.
     No `$PATH` search for a name without `/` (bash's `sourcepath`): the path is
     relative to the working directory.
  3. `start_session` calls `backend.define_source` with `source_file` bound to the
     session (`functools.partial`), for every session (scripts source too). The rc
     file is still run by `_run_rc`, not through `source`.
  4. Rows. `test_execute.py`: a file defining `Y = 3` (in the namespace afterwards);
     ARGS (`sys.argv` inside, and restored); a missing file (status 1, its line); a
     failing command in the file (its status; the rest of the file does not run); a
     bash file (`deactivate () {` …: the error, then the hint); a `.xo` file with a
     syntax error (no hint). e2e (`test_scripts.py`): `xoxo -c` with `source f.xo` ⏎
     `print(Y)` prints `3`; `source missing.xo` ⏎ `echo after` stops with status 1
     before `echo` (decision 18); `source` alone: status 2 and its line; `exit 4` in a
     sourced file: `xoxo -c` exits with 4. REPL (pipe input, `test_repl.py`): `source
     f.xo` then `@ Y` shows `3`; after sourcing a file whose last command fails, `@ $?`
     shows that status.
  5. Docs: README "Configuration" (`source FILE` runs a xoxo file in the session; for a
     virtualenv, `source-bash .venv/bin/activate`, or `source-xonsh
     .venv/bin/activate.xsh` when it has one, which also gives `deactivate`); XONSH.md
     §9's `source FILE` row (built); scenario 25 (`source f.xo`; `source
     .venv/bin/activate` → an error and the hint; `source-bash` it, then `which
     python`); A§12 "`source`".
- **Refs**: S§13, decisions 18, 37, 49, 56, 65, 100; A§5.2 (`runtime` imports neither
  `shell` nor `compiler`: the runner is passed in), A§10.5, A§12 (rc file, Scripts).
- **Pitfalls**: the alias runs on the main thread (`unthreadable`): the file uses the
  session, the signal handlers and the terminal; `exit` in the file raises
  `SystemExit` inside xonsh's alias call: check that it reaches the outer `start`
  (`take_exit`) as xonsh's own `exit` does, with the row above; `source` inside a
  capture or a pipeline (`$(source f.xo)`, `source f.xo | cat`) is not covered: the
  file's commands write to the shell's own descriptors, not to the file objects xonsh
  hands the alias; record what it does in A§12 as a limit, build nothing more; a ^C in
  a sourced file is a ^C at the prompt (back to the prompt, `$?` 130): check it once by
  hand; `--no-rc` and `_run_rc` are unchanged.

### T11.6 Tests: no `pty.fork` in a threaded process

- **Concern**: `tests/e2e/test_pty.py` (T9.0c) forks with `pty.fork()` in the pytest
  process, which has threads by then: Python 3.12+ warns ("This process … is
  multi-threaded, use of forkpty() may lead to deadlocks in the child") in every run's
  summary, and the child runs Python (`os.chdir`, `os.execve`) after that fork.
- **Files**: `tests/e2e/test_pty.py`, `pyproject.toml` (`[tool.pytest.ini_options]
  filterwarnings`).
- **Start**: M10 review (independent).
- **Done**:
  1. Start the shell without forking the test process: `os.openpty()` for the pair,
     then `os.posix_spawn` with `setsid=True` and file actions that open the slave by
     name (`os.ttyname(slave)`: `os.POSIX_SPAWN_OPEN` on fd 0 with `O_RDWR`, then
     `POSIX_SPAWN_DUP2` to 1 and 2), so the child is a session leader whose controlling
     terminal is the pty, as `pty.fork`'s child; the working directory through
     `/bin/sh -c 'cd "$1" && exec "$2" -m xoxo' sh DIR PYTHON` (Python's `posix_spawn`
     has no chdir action), or another way with no Python code in the child. The parent
     closes the slave. The row's behaviour and assertions are unchanged (^D 0.3 s after
     the prompt, status 0 within 10 s, no temp dir left).
  2. `pyproject.toml`: `filterwarnings` turns that warning (by its message, `use of
     forkpty\(\) may lead to deadlocks`) into an error, so it cannot come back unseen;
     a full run's warnings summary has nothing from the tests' own code (list in the
     commit body any third-party warning left).
  3. Once, by hand: the child's terminal is its controlling one (`@
     os.tcgetpgrp(0) == os.getpgrp()` typed into it shows `True`, or an equivalent
     check in the row); the row passes 20 times in a row beside a `-n auto` run (in
     the commit body, not a test).
- **Refs**: T9.0c item on ^D during the warm-up, A§15.
- **Pitfalls**: the session must exist before the slave is opened, or the pty is not
  the child's controlling terminal (glibc's `posix_spawn` applies `setsid` before the
  file actions); without a controlling terminal xonsh's `setup_interactive` has no job
  control and the row would still pass while testing less.

### T11.7 M11 end to end

- **Concern**: M11's exit criteria on Python 3.12 and 3.14.
- **Files**: `tests/e2e/README.md`, `README.md`, `TASKS.md`, `NOTES/STATUS.md`,
  `ARCHITECTURE.md` (§12, §13.8 if `-m perf` moved, §18).
- **Start**: T11.6 and every other T11 task.
- **Done**:
  1. The suite (`-n auto`), `-m perf` and seeds 1–6 on 3.14; the suite and `-m perf`
     on 3.12 (`UV_PROJECT_ENVIRONMENT=/tmp/xoxo-py312 uv run --python 3.12 …`); no
     DeprecationWarning from the tests' own code in either summary.
  2. By hand with agent-tui on 3.12, temp HOME/XDG_*/TMPDIR (Setup), with carapace on
     the `PATH` when it is installed: scenarios 4 (`cd my⇥⏎` runs at once), 7 (with
     `ec` Alt+Right and `ec` Up), 13, 15 (a `$(false)` in a block: the new message), 21
     (`cat readme⇥`), 24, 25, and 1, 2, 3, 22 (the keys M11 touched). Each scenario names
     the exact text to see; fix the scenario text where M11 changed it.
  3. README read against what M11 changed (keys, smart case, `from xoxo import
     CommandError`, `source`).
  4. TASKS.md (ticks, the M11 row "Met …" or what is missing), NOTES/STATUS.md (resume
     point: the M11 review), A§18 (M11 built).
- **Refs**: the M11 row of the milestone table; `tests/e2e/README.md` (Setup).
- **Pitfalls**: agent-tui cannot send Ctrl+Right: the pipe rows of T11.2 are its check;
  scenario 11 (the toolbar) stays the author's, in a real terminal.

### M11 review (outcome)

Accepted with fixes (T12.0a–b). Runs of the review (2026-11-18, `-n auto`, 8 cores),
before its fixes:

- Python 3.14: 4870 passed, 1 skipped, 4 xfailed (90 s).
- Python 3.12: 4862 passed, 9 skipped, 4 xfailed (76 s).
- `-m perf`: 40/40 on 3.14 (28 s).
- Seeds 1–6 on `tests/syntax`, `tests/completion` and `tests/compiler`: 3888 passed each
  (25–27 s).
- Neither suite printed a warnings summary.

After them:

- 3.14: 4872 passed, 1 skipped, 4 xfailed (90 s). The run before it hit the flake below:
  1 failed, 4871 passed.
- 3.12: 4864 passed, 9 skipped, 4 xfailed (93 s).
- `-m perf`: 40/40 on 3.14 (29 s).
- Seeds 1–6: 3890 passed each (25–27 s).
- ruff, ruff format and mypy strict are clean, and the runs left no `xoxo-*` in
  `/tmp` but the 3.12 venv.

The flake that T11.2 and T11.6 dismissed is a real defect. The review's own second run
on 3.14 hit it too (`test_statuses[commands2-statuses2]` got `(2, 0, 0)`, 1 failed, 4871
passed): in a pipeline, xonsh reaps the last process twice (T12.0a, with the
measurement). T11.7 reported "no flaky tests".

Tried by hand (HOME, XDG_* and TMPDIR in a scratch dir, Python 3.14, carapace-bin
1.8.2):

- REPL through agent-tui:
  - `cd my⇥⏎` with `my dir/`: a new line inside the open quote, nothing runs (T12.0b).
  - `echo abc`, Left twice, ⏎ runs it.
  - `ec` Up gives `echo abc`, Up again `echo other`.
  - `ech` Alt+Right twice gives `echo abc`, and ⏎ prints `abc`.
  - `cat readm⇥` offers `readme.txt` then `README.md`.
  - `for i in range(2):` ⏎ ⏎ keeps four spaces. The block runs; recalled with Up, one ⏎
    runs it again.
  - `source f.xo` then `@ Y`.
  - `source .venv/bin/activate` gives the error and the hint; `source-bash` on it, then
    `which python` names the venv's.
- `xoxo -c`:
  - `@if`, `@True`, `@import os` at a line start and `for x in [1]: @if x: …` (the
    review's fix).
  - A bare `$(false)` in a block, and `@ $(echo hi)` in a script.
  - `from xoxo import CommandError` catching a failed `$(false)`.
  - `source` of a file with a syntax error, of a failing file under
    `if $ source f1.xo:`, in `$(source f.xo)` and with ARGS.
- `--complete`: `@ eva` and `@ print` (no xonsh names), `@ alia` (`aliases` stays);
  `cd 'my dir/'⇥` and `cd my\ dir/⇥` (both `'my dir/sub/`).
- The pipeline stress of T12.0a, with a log of every `os.waitpid` of the last pid.

The work held. Enter (T11.1) decides on the whole text and the cursor's line, in a few
lines of `keys.py`. The history keys (T11.2) are ptk's own `enable_history_search` and
two bindings. Smart case through carapace (T11.3) is one variable in the child's
environment and one flag on `Candidate`. xonsh's builtins are data across the
`Backend` seam. `from xoxo import …` is lazy, and `test_layers` now checks the package
module. `source` (T11.5) is a runner passed across the seam, so `runtime` imports no
`shell`. The pty row (T11.6) forks nothing in the test process.

Deviations accepted and recorded:

- T11.1's `continuation_indent` rule (no step when the last line is already indented
  past the header's line, A§12) instead of "the colon on the last line", which broke
  the `if x:\n` row. Its incomplete-input e2e row sends `\x03` before ^D (a non-empty
  buffer ignores ^D).
- T11.2's `echo /etc/host` row for the task's `cat /etc/hostname`. Alt+Right without a
  suggestion is Alt+F's `forward-word`, as the task asked; ptk's own Alt+Right went to
  the next word's start.
- T11.3: no Tab-time hook to close a menu of one (ptk has no public one). Its compat
  row runs in a fresh process. Its e2e rows use a file and `subdir/`: accepted as rows,
  but not as the criterion's case, which is T12.0b.
- T11.4's `@ $(ls)` rows outside `EFFECTS` (refused in a script, shown at the prompt).
- T11.6's `posix_spawn(setsid=True)`, which exists only from Python 3.13. T11.7 found
  that with the 3.12 suite and spawns `/usr/bin/setsid --ctty` there (util-linux).
- T11.7 did not run scenario 13 by hand; the review did.

Not accepted:

- "`cd my⇥⏎` runs" (A§12, T11.3, T11.7). It does for a file and for a directory with
  no quoting. For the criterion's own case, a quoted directory, Enter continues the
  quote: T12.0b, decision 101.
- "A pipestatus race under load, not caused by these changes" (T11.2, T11.6). A failed
  last command reads as success: T12.0a.

Found and fixed by the review (with rows):

- `@if` after a header colon or a `;` (`for x in y: @if x: f(x)`, `x(); @import os`)
  said "a decorator starts its own line". `scan_module._misplaced` now leaves a
  `@keyword` to T11.4's message (A§7.3; two `AT_KEYWORDS` rows).
- The compat row of xonsh's builtins asked for the session fixture it does not use.
- Docs: A§12 said `cd my⇥⏎` ran; decision 98 still said "planned"; A§5.2 gains the
  package module's rule.

Not fixes, recorded in A§20:

- A script that catches a failed `$(…)` and ends with a Python statement exits with
  that command's status (a script's status is `$?`).
- A failing sourced file is reported twice.
- The bash-file hint names `source-xonsh FILE` for the same file (T11.5's wording).

Lessons:

- A flaky row is a measurement to make, not a verdict to give. Two implementers saw
  `(2, 0, 0)`, re-ran, and moved on, and it was a lost exit status. Run the case alone
  in a loop under load before you call it noise.
- An exit criterion's own example is the row. A task that swaps it for a case that
  passes (a file for the directory) hides the gap; say that the criterion is not met.
- Two readers of one process (xonsh's thread and its main thread) need one lock, and
  CPython's `Popen` has one: a status lost to ECHILD reads 0, not an error.


## M12 — Clause lines in Python's columns

- [x] T12.0a M11 review fixes: a pipeline's last status lost under load (xonsh reaps it twice)
- [x] T12.0b M11 review fixes: Tab closes a quote it opened after a directory (`cd my⇥⏎`)
- [x] T12.0c Python 3.14 only (the author's decision of 2026-11-18)
- [x] T12.1 Design: a clause on the next line lines up with its header (an Opus session, no code)
- [x] T12.2 Scanner: a clause after a statement, clause words in a nested command
- [x] T12.3 The nesting plan by columns, the rewriting with spaces
- [ ] T12.3b (only if the author answers decision 103 (a)): blocks shallower than their header's column
- [x] T12.4 REPL, highlighting and completion around clause lines
- [x] T12.5 M12 end to end

The author's note 1 of 2026-11-18 (`NOTES/2026-11-18_author-notes.md`, in French):
"although one-line nested Python blocks are allowed, when P text goes over a newline it
should be indented by Python's norms". Its examples: `if True: if False: ... else:
...` on one line ("else goes with innermost if"); `@ if ...: ...` ⏎ `else: ...` a
syntax error; `@ if ...: ...` ⏎ `  else: ...` valid "unless it adds lots of complexity
to the impl". Today (decision 92, built in M9) a clause on the next line binds to the
innermost header of the line that can take it, whatever its column; decision 93's
error covers the disputed `else`; `@ if a: x()` ⏎ `else: y()` runs `y()`, `  else:`
there is Python's "unexpected indent", and `if a: if b: x() else: y()` on one line is
"invalid syntax". It is a SPEC change (S§2 "One-line blocks") that the author asked
for, so it starts with a design task, as M9 did. The M11 review's fixes come first
(T12.0a–b, below).

Order: T12.0a and T12.0b are independent (no shared file but `ARCHITECTURE.md`), in
this order; then T12.1. `-m perf` after T12.0b (completion insertion, F2); the 3.12
suite in T12.0b, the last of them (M10's rule). No scanner change: no seeds. Every
manual run uses temp `HOME`/`XDG_*`/`TMPDIR`, given to xoxo only, never to `uv`
(NOTES/STATUS.md "Resuming").

From T12.1 (2026-11-19, `NOTES/2026-11-19_clause-columns-design.md`), for T12.2 and
later. The author also chose (2026-11-19, `NOTES/2026-11-19_author-notes.md`) that a
clause on the same line takes the innermost header that can take it (`if …: for …: …
else: …` is the loop's), which answers decision 93. One sentence carries the design: a
line of nested headers reads as if each header after a colon started a line of its own
at its column, and Python's indentation rules do the rest; xoxo decides only where a
same-line clause goes and the columns that `@ ` hides. Order: T12.2 → T12.3 → T12.4 →
T12.5. T12.3b only if the author answers decision 103 (a), after T12.3. Decision 103's
interim (b) refuses exactly what (a) would accept, so building it now changes no working
program later. The scanner gains no state that crosses a line (`line_colon` resets at a
line start): checkpoints and the highlighting window stay as they are. Seeds 1–6 of the
rule-1, statement-start and scan-cache properties after T12.2; `-m perf` after T12.2 and
T12.4 (F1, F8: highlighting; continuation indent is not budgeted). Python 3.14 only.
Meaning changes for M9's rows are expected and listed in T12.3: change the row and say
so in the commit body, never skip it.

### T12.0a M11 review fixes: a pipeline's last status lost under load (xonsh reaps it twice)

- **Concern**: in a pipeline of two or more commands, the last command's status can
  read 0 under load (A§10.6, M11 review). xonsh 0.25.0 reaps that process twice. The
  main thread's `xonsh.procs.jobs.wait_for_active_job` calls `proc_untraced_waitpid`
  (`os.waitpid(proc.pid, WUNTRACED)`, then `proc.returncode = WEXITSTATUS`), outside
  `Popen`'s lock. Meanwhile `xonsh.procs.pipelines.PrevProcCloser.run`, a thread that
  xonsh starts for every pipeline of more than one command, loops on `proc.poll()`.
  When the main thread reaps first, the poller's `waitpid` gets ECHILD, and CPython's
  `Popen._internal_poll` sets `returncode = 0` (its fallback when the status is
  gone). The review logged every `os.waitpid` of the last pid in each wrong run: the
  main thread got `(pid, 1280)` (exit 5), then `PrevProcCloser`'s `poll` got
  `ChildProcessError`. Through `XonshBackend`, `sh -c 'exit 2' | cat | sh -c 'exit 5'`
  400 times with 12 `python3 -c 'while 1: pass'` beside it on 8 cores gave `(2, 0, 0)`
  10 times, and never in 300 unloaded runs. So a failed last command reads as
  success: `$?`, the failure rules (decision 18) and `.pipestatus` are wrong. This is
  the flake of `tests/backend/test_xonsh_backend.py::test_statuses[commands2-statuses2]`
  that T11.2 and T11.6 saw and the review's own run hit. A single command starts no
  poller (`len(procs) == 1` returns at once) and is not affected.
- **Files**: `src/xoxo/runtime/xonsh_backend.py`, `tests/backend/test_xonsh_backend.py`,
  `tests/backend/test_xonsh_compat.py`, `ARCHITECTURE.md` (§10.6 the `XonshProc.wait`
  row, §19 risk 2).
- **Start**: M11 review.
- **Done**:
  1. `XonshBackend.__init__` installs, once per process (as `_install_silent_job_print`
     does), a wrapper of `xonsh.procs.jobs.proc_untraced_waitpid`. While the original
     runs, the wrapper holds the `Popen`'s own lock (`proc._waitpid_lock`, read with
     `getattr`). So the `waitpid` and the assignment of `returncode` are one step for
     every `poll()` and `wait()` of that process. A concurrent `poll()` (a non-blocking
     acquire) then returns `None`, and `PrevProcCloser` tries again after its sleep; a
     `wait()` waits for the lock. A proc without that lock (xonsh's `ProcProxy`,
     `PopenThread`, or `None`) goes through unchanged. The wrapper returns what xonsh
     returns and raises what it raises (`ChildProcessError` with
     `raise_child_process_error=True`). `wait_for_active_job` finds the function among
     the module's globals at each call (check it), so replacing the attribute of
     `xonsh.procs.jobs` covers it. A comment says why, with the measurement. If you find
     a simpler way that leaves one reaper per pid, use it and describe it in A§10.6.
  2. Rows (`test_xonsh_backend.py`), deterministic. Start `subprocess.Popen(["sh",
     "-c", "exit 5"])` and wait until it has exited without reaping it
     (`os.waitid(P_PID, pid, WEXITED | WNOWAIT)`). Monkeypatch `os.waitpid` with a
     version that reaps, then blocks on an `Event` before it returns. In a thread, call
     the installed `xonsh.procs.jobs.proc_untraced_waitpid(proc, hang=True)`. While it
     waits on the event, the test's `proc.poll()` returns `None`. After the event is set
     and the thread joined, `proc.returncode == 5`. Check by hand, once, that the same
     row with xonsh's original function gives `poll() == 0`, and say so in the commit
     body. A second row: `proc_untraced_waitpid(None, hang=False)` and a `ProcProxy`-like
     object without `_waitpid_lock` go through.
  3. Compat rows (`test_xonsh_compat.py`), so an xonsh upgrade shows here:
     `inspect.signature(xonsh.procs.jobs.proc_untraced_waitpid)` has the parameters
     `proc, hang, task, raise_child_process_error`; `subprocess.Popen` instances have
     `_waitpid_lock`; `PrevProcCloser.run`'s source still calls `proc.poll()`
     (`inspect.getsource`); after the backend is built, a 2-command pipeline through
     `XonshBackend.start` calls the wrapper (count its calls through a spy that wraps
     the installed one).
  4. In the commit body, not as a test: the review's stress before and after. Put the
     3-command pipeline above through `XonshBackend` 400 times in one process, with 12
     busy loops beside it, temp HOME and TMPDIR. Count the wrong statuses: 10 of 400
     before; expected 0 after. Then run `pytest -n auto tests/backend` 10 times in a
     row with no failure.
  5. A§10.6: the row says "(T12.0a, built)" and names the wrapper. §19 risk 2: the
     wrapped function and its compat row.
- **Refs**: A§10.5, A§10.6, A§19 risk 2; decisions 18, 30; CPython's
  `subprocess.Popen._internal_poll` (ECHILD gives 0, bpo-15756).
- **Pitfalls**: do not retry in `XonshProc.wait` instead. Once `returncode` is 0 the
  status is gone, and a retry only hides the bug. Hold the lock for the one call
  only. `hang=True` blocks in `waitpid` until the job ends or stops (^Z gives
  `WIFSTOPPED`), and a `with` block releases the lock on a `KeyboardInterrupt` there.
  Check that the job-control rows still pass: ^Z, `fg`, `bg`, `jobs`, `p &` and its
  notice, and the REPL's ^C rows. Install the wrapper once, not once per backend:
  tests build several backends in one process, and a wrapper of a wrapper would take
  the lock twice. The lock is not reentrant, so that deadlocks.

### T12.0b M11 review fixes: Tab closes a quote it opened after a directory (`cd my⇥⏎`)

- **Concern**: M11's exit criterion "`cd my⇥⏎` runs at once" still fails for its own
  case, a directory whose name needs quoting. Tab writes `cd 'my dir/` and leaves the
  quote open (A§13.6, study P7: "a directory keeps the quote open"). So the input is
  `INCOMPLETE`, and Enter (T11.1, T11.3) starts a new line inside the string. The M11
  review saw this at the prompt with agent-tui. T11.3's rows used a file and a
  directory without blanks instead, and A§12 said it ran. bash, zsh and fish write
  `my\ dir/`, and xonsh `'my dir/'`: in each the word is whole. Decision 101
  (interim): a quote that the insertion opened is closed after a directory or a
  `nospace` value too, with no space after it. A quote the user typed stays open after
  them, as zsh does (`cd 'my⇥` → `cd 'my dir/`). The next Tab still goes on: the
  engine writes a closed word again whole (`cd 'my dir/'⇥` →
  `'my dir/sub/`, checked with `--complete`).
- **Files**: `src/xoxo/completion/quoting.py` (`_finish`, the module docstring),
  `tests/completion/test_quoting.py`, `tests/completion/test_paths.py` or
  `test_engine.py` (wherever a directory's insertion goes through the engine),
  `tests/e2e/test_repl.py`, `tests/e2e/README.md` (scenario 4), `ARCHITECTURE.md`
  (§12 "Continuation", §13.6, decision 101).
- **Start**: T12.0a (independent of it).
- **Done**:
  1. `_finish(text, opener, cand, quote)`: with no typed quote (`quote` empty) and a
     quote opened by this insertion (`opener` is `'` or `"`), a directory or a
     `nospace` word gets the closing quote and no space. A typed quote stays open
     after them (today). A finished word gets the closer and one space (today). The
     substitution path (`raw`) calls `_finish` too: `ls $HOME/my⇥` → `ls $HOME/'my
     dir/'`. Python strings (`_python_string`) never close (A§13.6), unchanged.
  2. Rows in `test_quoting.py`'s table: `("ls ¦", dir_("my dir"), "ls 'my dir/'")`,
     `("ls sub/¦", dir_("my dir"), "ls 'sub/my dir/'")`, `("ls ~/¦", dir_("a b"),
     "ls ~/'a b/'")`, `("ls --prefix=~/¦", dir_("my dir"), "ls --prefix=~/'my dir/'")`,
     `("ls ¦", file("a b", nospace=True), "ls 'a b'")`, `("ls ~/Do¦", Candidate("~/Docs
     x/", "value", nospace=True), "ls ~/'Docs x/'")`, and a `raw` row with
     `$HOME/`. Unchanged: `("ls 'my d¦", dir_("my dir"), "ls 'my dir/")`, `('ls "my d¦',
     dir_("my dir"), 'ls "my dir/')`, `("ls 'x¦", file("y", nospace=True), "ls 'y")`,
     `("ls sr¦", dir_("src"), "ls src/")`, `("ls ¦", dir_("it's"), "ls it\\'s/")`. Change
     the section comment "directories keep the quote open" to say whose quote. The
     round-trip property `test_words_round_trip` passes unchanged: `close_quote` closes
     only what is still open. A next-Tab row: the context of `cd 'my dir/'¦` offers
     `'my dir/sub/'` for a directory `sub` (engine or `--complete` row).
  3. e2e (`test_repl.py`): add the row T11.3 meant next to
     `test_one_candidate_leaves_no_menu_so_enter_runs_the_line`. With a directory
     `my dir/`: `cd my`, Tab, Enter, then `pwd`, Enter prints `…/my dir`. A second row:
     `cd 'my`, Tab, Enter runs nothing (the user's quote stays open, the input
     continues), then `\x03` and ^D, as T11.1's incomplete row.
  4. Docs: scenario 4 (`ls my` Tab gives `ls 'my dir/'`; `cd my` Tab ⏎ goes there; `ls
     'my` Tab keeps the user's quote open); A§12 "Continuation" (T12.0b built: `cd
     my⇥⏎` runs); A§13.6 and decision 101 "(T12.0b, built)".
  5. `-m perf` (F2: the insertion of every candidate goes through `_finish`); the 3.12
     suite (`UV_PROJECT_ENVIRONMENT=/tmp/xoxo-py312 uv run --python 3.12 pytest -n
     auto`); by hand with agent-tui, temp HOME: `cd my⇥⏎` then `pwd`; `cd my⇥⇥`
     (`sub/` inside); `cd 'my⇥` then `'` and ⏎.
- **Refs**: A§12 "Continuation", A§13.6, decisions 86, 97, 101; completion study P7
  and §4.7 (left as written: A§13.6 records the change).
- **Pitfalls**: the highlighting of a closed word `'my dir/'` and its `status`
  (`COMPLETE`) need no change, but check both rows. ptk sees a candidate that rewrites
  the typed `my`, so it leaves a menu of one, and T11.3's Enter rule closes it: check
  that with the e2e row, not only the unit rows. Do not touch the ranking or the
  display text (`display` stays `my dir/`).

### T12.0c Python 3.14 only (the author's decision of 2026-11-18)

- **Concern**: the author dropped Python 3.12 and 3.13 (2026-11-18): xoxo follows xonsh,
  which is tested up to 3.14. One version to support and test removes the second suite,
  the 3.12-only workarounds and their flakes (`setsid --ctty` in `test_pty.py`; the
  ^C-at-startup rows that fail on 3.12 under `-n auto`, also on a clean HEAD; the
  collector pauses measured on 3.12, A§13.8–13.9). Decision 6 becomes `>=3.14`
  (answered by the author, no "Confirm").
- **Files**: `pyproject.toml` (`requires-python = ">=3.14"`; any ruff `target-version`
  or mypy `python_version`; classifiers if any), `uv.lock` (`uv lock`; check the diff
  holds only markers and the version bound), `.github/workflows/test.yml` (matrix
  `["3.14"]`; drop the 3.12 condition of line 32), `tests/e2e/test_pty.py` (keep only the
  `posix_spawn(setsid=True)` path; drop the `setsid --ctty` branch and its docstring
  lines), `tests/syntax/test_pylex.py` (`T_STRINGS` always true: remove the flag and its
  guards), `tests/completion/test_perf.py` (docstring at line 85, if it names 3.12 as a
  current concern), `src/xoxo/syntax/pylex.py` (docstring: 3.14's rules), `README.md`
  ("Python 3.14 or newer"), `XONSH.md` (the "Python versions" row), `tests/e2e/README.md`
  (drop the `/tmp/xoxo-py312` hint), `TASKS.md` (Conventions "Python versions": 3.14
  only, no second suite; the M12 row and its exit criteria), `ARCHITECTURE.md` (decision
  6; the lines that state the supported range today: around "Python ≥ 3.12" in §2 and
  §7's strings, "Build"/"CI" in the tooling section; §13.8/§13.9 and decision 88 keep
  their 3.12 measurements as history, with one sentence saying 3.12 is no longer
  supported), `NOTES/STATUS.md`.
- **Start**: T12.0b. Before T12.1.
- **Done**:
  1. `rg -n '3\.12|3\.13|py312' src tests pyproject.toml README.md XONSH.md .github`
     finds nothing left that states support or a branch; ARCHITECTURE and TASKS keep
     only history (measurements, past reviews, met criteria).
  2. Python 3.14 features may now be assumed where they simplify, but this task adds
     none beyond the removals above. `gc.freeze()` stays (decision 88: F2 18 → 50 ms
     p95 on 3.14 without it).
  3. On 3.14: the suite with `-n auto` (the count of passed rows unchanged but for the
     removed version guards; say which), `-m perf`, seeds 1–6 on tests/syntax,
     tests/completion and tests/compiler, ruff and mypy clean (a new mypy target may
     report new errors: fix them).
  4. Remove `/tmp/xoxo-py312` (an agent-made environment outside the repo).
  5. README "Install and run" (the author, 2026-11-18): the command becomes
     `uv tool install --managed-python .`, with a short paragraph:
     - Why: a shell's Python must survive system upgrades. A venv or pipx env points at
       the system interpreter and breaks when the distribution replaces it. A uv-managed
       Python lives in `~/.local/share/uv/python`, and the tool env links its minor
       version, so patch upgrades keep it working.
     - `--managed-python` cannot go in `pyproject.toml`: `uv tool install` reads only
       the user's uv config, not the project's (checked with uv 0.13.7). `requires-python`
       alone already selects 3.14, and uv downloads it if none is present.
     - Micromamba is an alternative: xonsh's install docs recommend it for the same reason.
     - xoxo brings its own xonsh (`xonsh==0.25.*`). Do not install it into an existing
       xonsh environment; the two coexist, and xoxo does not read xonsh's rc files.
     - Imports at the prompt come from xoxo's own environment. Two ways to add
       libraries: directly, `uv tool install --managed-python --with requests --with
       rich .`; or listed in an unversioned file, one requirement per line, at the
       conventional path `~/.config/xoxo/requirements.txt`, then `uv tool install
       --managed-python --with-requirements ~/.config/xoxo/requirements.txt .`. After
       editing the file, run the same command again: uv keeps the list it installed, not
       the file's path.
- **Refs**: decision 6, A§7 strings, the tooling section, Conventions.
- **Pitfalls**: do not edit history (review outcomes, met exit criteria, dated NOTES
  files). `uv lock` under a temp HOME once rewrote `uv.lock` wrongly: run it with the
  real uv cache and check the diff.

### T12.1 Design: a clause on the next line lines up with its header (an Opus session of its own, no code)

- Read the author's note 1, S§2 "One-line blocks", S§15 (the settled "`else` binds to
  the innermost header"), decisions 91–95 and their rows, A§7.3 (`@ ` before a compound
  header), A§8.1 (the nesting plan: levels, slots, the accept table, decision 93), A§9.2
  (the rewriting with tabs), A§12 (`status`, `continuation_indent` as T11.1 left it:
  its step only when the last line is not indented past the header's line; Enter
  away from the end, decision 97; Alt+Enter),
  A§12.1 and A§13.9 (what highlighting and the shadow read of nested lines),
  `NOTES/2026-11-18_nested-blocks-design.md` (§2, Q3, Q6) and Coconut's "Statement
  Nesting".
- Questions to settle, each with options, consequences and an interim:
  1. The column rule: a clause line binds to the header of the line above (or of an
     earlier line of its level) whose keyword starts at the clause keyword's column,
     as Python's `else` lines up with its `if`; what replaces decisions 92 and 93
     (`if a: for f in fs: g(f)` ⏎ `else:` at column 0 is the `if`'s, at the column of
     `for` the loop's, so 93's error may go); a clause at the column of no header (an
     error, its words); width with tabs (Python's rule, as A§8.1); headers written
     after `@ ` (the keyword's column, which the author's note asks for) and a clause
     written with `@ ` (`@ else:`, T10.0a).
  2. The block after a line that ends with a header colon (today the innermost
     header's, at any deeper indentation, decision 92): keep it, or ask it to be deeper
     than the innermost header's column, as Python's norm would.
  3. The same-line clause of the note's first example (`if a: if b: x() else: y()`):
     keep it an error (today), or allow a clause after a simple statement on its line,
     bound to the innermost header (a new place for `else:`; its interplay with Python's
     conditional expression `x if c else y`).
  4. The REPL: `status` and `continuation_indent` for a clause line (Alt+Enter after
     `@ if a: x()` gives column 0 today), highlighting and completion after such a
     line, errors at the right line and column.
  5. The cost: what the column rule changes in `syntax.nesting` (A§8.1's slots per
     width) and whether the `@ ` case is "lots of complexity"; what it changes for
     programs that work today (a clause at column 0 under a nested line now binds
     elsewhere or is an error: say which rows of M9 change).
- Output, as T9.1: `NOTES/<date>_clause-columns-design.md`; S§2 (allowed here: new rules
  tagged with their decision numbers, interims marked), XONSH.md §8's row, A§8.1, A§17
  (92, 93 rewritten; new rows), TASKS.md (T12.2 and later in the usual format, the last
  one end to end on 3.12; the M12 row's exit criteria), NOTES/STATUS.md (what the author
  is asked). Stop for the author only for what neither the note nor Python's rule
  answers; build the rest as interims.
- **Done (2026-11-19)**: `NOTES/2026-11-19_clause-columns-design.md`; S§2, S§10, S§15
  and the status line; XONSH.md §8's row; A§5, §6.2, §7.3, §8.1 (rewritten), §9.2, §11,
  §12, §13.9, §17 (92, 93, 95 rewritten; 102–105), §18, §19; T12.2–T12.5 below. Only
  decision 103 is the author's; everything is built with its interim. The end-to-end
  task runs on 3.14 only (T12.0c).

### T12.2 Scanner: a clause after a statement, clause words in a nested command

- **Concern**: a clause that follows a simple statement on a line with a header colon
  starts a statement of its own (S§2 "A clause on the same line", A§7.3 "A clause after a
  statement", decision 102); a clause keyword as a word of a command after a header
  colon is an error (A§7.3, decision 105).
- **Decisions**: 102, 105; 91 (its errors stay).
- **Files**: `src/xoxo/syntax/scan_state.py` (`line_colon`), `src/xoxo/syntax/scan_p.py`
  (`_name`, `_header_colon`), `src/xoxo/syntax/scan_module.py` (starting a statement with
  no separator; the reset at a line start), `src/xoxo/syntax/scan_u.py` (the word
  check), `src/xoxo/syntax/keywords.py` (the clause words), `tests/syntax/test_statement_start.py`,
  `tests/syntax/test_diagnostics.py`, `tests/syntax/test_status.py`,
  `tests/syntax/test_highlight.py`, `tests/syntax/test_rule1.py` (`FRAGMENTS`),
  `tests/syntax/test_scan_cache.py`.
- **Start**: T12.1.
- **Done**:
  1. `ScanState.line_colon`: set where a `HEADER_COLON` is emitted, reset where
     `after_stmt` is reset at a line start (not part of a checkpoint).
  2. In a P statement's region at its own bracket depth 0, outside a header before its
     colon and outside any form, while `line_colon` holds: a name `elif`, `except`,
     `finally`, or `else` followed by blanks (no newline) and `:`, closes the statement's
     frames and starts a statement at the keyword (`STMT_P`, no separator token); rule 5
     gives it its header and `in_header`, so its colon is a `HEADER_COLON`.
     `after_stmt` for it is `(Tok.STMT_P, "")`, so decision 91's errors do not fire.
  3. Unchanged errors: `if a: else: y()` ("`else` starts its own line"); `if a: x();
     else: y()` (same message; the hint becomes "drop the `;`, or start a new line").
     A clause on a line with no header colon before it stays Python's (`x() else: y()`
     at top level: `PY` tokens, "invalid syntax").
  4. Decision 105: while `line_colon` holds, an unquoted word of a U list that runs to
     the end of its statement (`STMT_U`, `$ ` open form, `|$` stage) equal to `else`,
     `elif`, `except`, `except*` or `finally`, with or without one trailing `:`, is an
     ERROR at the word: "a clause cannot follow a command on its line", hint "write the
     command as `![…]`, the clause on the next line, or quote the word". Not inside
     `$(…)`, `![…]`, `!(…)`, `@(…)` or a group; not before the line's first header colon
     (`if $ grep -q else f: x()` is a word).
  5. Rows (`test_statement_start.py`, tokens and modes): `if a: if b: x() else: y()` →
     `… STMT_P PY(x) PY_OPEN PY_CLOSE STMT_P PY(else) HEADER_COLON STMT_P PY(y) …`;
     `if a: v = 1 if c else 2 else: v = 0` (the first `else` a `PY` of the
     assignment); `try: x() except OSError as e: y() finally: z()`; `if a: x(); y()
     else: z()`; `if a: x() else: for f in fs: g(f)` (a nest after the clause);
     `if a: f = lambda: 0 else: g()`; `if a: d = {1: 2} else: g()`;
     `if a: x(a, b else: c)` (in brackets: not a clause); `if a: @ x() else: y()`.
     `test_diagnostics.py`: the rows of item 4 (`if a: $ make else: echo no` at
     `else:`; `if a: $ grep except f` at `except`; `if a: ls |$ wc else:`; not:
     `if a: $ echo 'else:'`, `if a: x = $(echo else:)`, `$ echo else:` with no header).
     `test_status.py`: `if a: x() else:` `INCOMPLETE`; `if a: x() else: y()`
     `COMPLETE`; `if a: $ make else: y()` `INVALID`. `test_highlight.py`: `if a: x()
     else: y()` gives `p.keyword[else]`; the U word gets `error`.
  6. `FRAGMENTS` gains ` else: `, ` except E: `, `if a: x() else: `; the rule-1,
     statement-start and scan-cache properties pass with seeds 1–6; `-m perf` (F1, F8).
- **Refs**: S§2, S§7, A§7.3, decisions 53, 91, 102, 105.
- **Pitfalls**: the look-ahead after `else` stays on its line (a checkpoint is a line
  start; never read past a newline). `match`/`case` are not clauses here. Do not make
  the scanner bind the clause: binding is the plan's (T12.3). A `case` after a
  statement stays Python's error.

### T12.3 The nesting plan by columns, the rewriting with spaces

- **Concern**: A§8.1 rewritten: one stack like Python's over the rewritten text; a nest
  point written as a newline and spaces up to the nested keyword's column; same-line
  clauses bound to the innermost acceptor of their line; clause lines bound to a `@ `
  header reindented; errors E1–E4; decision 93's error and M9's depths, slots and
  `Shift` removed (A§9.2, decisions 92, 95, 102–104).
- **Decisions**: 92, 93 (answered), 95, 102, 103 (interim (b)), 104.
- **Files**: `src/xoxo/syntax/nesting.py` (rewritten), `src/xoxo/syntax/nodes.py`
  (`Nest(span, indent)`, `Reindent`; `Shift` removed), `src/xoxo/syntax/parser.py`
  (the pieces: a `Nest` before a same-line clause's marker, a `Reindent` at a line's
  first token), `src/xoxo/syntax/sexpr.py`, `src/xoxo/compiler/prewrite.py`,
  `tests/syntax/test_nesting.py` (rewritten table), `tests/compiler/test_nested.py`
  (`REWRITTEN`, the collapse property), `tests/compiler/test_lowering.py` (golden rows
  at the nested examples), `tests/compiler/test_positions.py`,
  `tests/e2e/test_scripts.py`.
- **Start**: T12.2.
- **Done**:
  1. `plan(text, tokens) -> NestPlan(nests: Mapping[int, str], reindents: Mapping[int,
     str], diagnostics)` as A§8.1 says: columns (keyword after `OPEN_P`, tabs to 8 on
     its physical line), the stack entries (width, column, indent, statement, line), the
     head statement's three cases, the later statements (nest points, same-line
     clauses), the accept table, E1–E4 with A§8.1's wording, diagnostics only about
     nested or `@ ` headers. A text with no nest point, no same-line clause and no `@ `
     header followed by a clause line has an empty plan.
  2. Pieces and rewriting: `Nest(span, indent)` → `"\n" + indent`; `Reindent(span,
     indent)` → `indent` in place of the line's `INDENT` (an empty span when there is
     none). The parser emits a `Nest` at a nest point's colon (span: the blanks and any
     backslash-newline up to the next marker, as today) and before a same-line clause's
     marker (span: the blanks before it); `@ ` is still dropped, so the keyword lands at
     its column.
  3. `test_nesting.py`: the skeleton renders added spaces as `·`. Rows, each with its
     skeleton or its error: the table of the design note's §1; `if a: for f in fs:
     g(f)` ⏎ `      h()`; `if a: if b: x()` ⏎ `      elif c: y()` ⏎ `else: z()`;
     `def f():` ⏎ `    if a: if b: f(x)` ⏎ `          else: g()` (the inner `if`) and
     `    else: g()` (the outer); a clause line after blank and comment lines; `if a: x()
     else: y()` ⏎ `else: z()` (E2: has its `else`); `if a: with l: x()` ⏎ `      else:
     y()` (E2: takes no `else`); `if a:` ⏎ `    x() else: y()` (no header colon on the
     clause's line: no clause, Python's "invalid syntax"); `if a: x()` ⏎ `@ else: y()` (E1);
     `@ if a: x()` ⏎ `@ else: y()` (no piece); `@ if a:` ⏎ `    x()` ⏎ `  else:` ⏎ `    y()`
     (a `Reindent`); `@ if a:` ⏎ `  x()` (E3); `for x in xs: match x:` ⏎ 17 spaces `case
     1: f()` (runs) and ⏎ 4 spaces `case 1: f()` (E3); forms and groups with newlines
     stay one line (the two rows of today, re-read by column); `\tif a: if b: x()` ⏎
     `\t      else: y()` (tabs before, spaces after: runs). Remove decision 93's rows
     (`test_an_ambiguous_else_is_an_error` and its neighbours); keep "a text without a
     nest point has an empty plan" with the new condition.
  4. Meaning changes, each a changed row named in the commit body: the climb
     (`if a: if b: x()` ⏎ `else: y()` ⏎ `else: z()`: now `if a`'s, then E2), the M9
     ambiguous rows (now the `if`'s by column), `with … for line in fh:` ⏎ 4-space block
     (E3), every `REWRITTEN` row (spaces, not tabs), the tab-indented block row
     (`TabError` now, decision 95's limit), `@ if` with `else:` at column 0 (E1).
  5. `test_nested.py`: "no nest point, no change" keeps its old rewriting as the
     reference (without `Shift`); the collapse property becomes: for a header and its
     sole compound child written on the next line at exactly the column the child gets
     when joined (`header: ` + child), with the child's block and clauses aligned to
     that column, joining the two lines leaves the AST unchanged. Golden rows
     (`test_lowering.py`) for `if a: if b: x() else: y()`, `if a: for f in fs: g(f)` ⏎
     `else: y()`, `@ if a: x()` ⏎ `  else: y()`, `try: x() except OSError: y()`.
  6. Positions (`test_positions.py`): a traceback in a same-line clause's body points at
     its source line and columns; E1–E4 carets at their spans; Python's "unindent does
     not match" for `   else:` at line 2.
  7. e2e (`test_scripts.py`): `xoxo -c` of `if True: if False: print(1) else:
     print(2)` prints `2`; `if True: for f in []: pass else: print("for-else")`
     prints `for-else`; `if False: for f in [1]: pass` ⏎ `else: print("if-else")` prints
     `if-else`; `@ if False: print(1)` ⏎ `  else: print(2)` prints `2`; `@ if False:
     print(1)` ⏎ `else: print(2)` exits 1 with E1's message.
  8. Scanner, compiler and nesting suites; seeds 1–6 of the collapse property.
- **Refs**: S§2, A§8.1, A§9.2, A§11, decisions 91–95, 102–104; the design note's Q1,
  Q4, Q6.
- **Pitfalls**: the column of a keyword after a tab in the middle of a line counts the
  tab to the next multiple of 8. The indentation of a nest point starts with the line's
  rewritten indentation (after its own `Reindent`), then spaces. A same-line clause
  pops the entries pushed after the one it binds to, as a clause line does. Do not
  bind next-line clauses that Python can bind: the plan acts only for `@ ` headers and
  for its messages, so that Python's binding and the plan's never disagree (check: for
  every row without `@ `, the `Reindent` map is empty). Python's messages that name a
  line still go through `map_syntax_error`.

### T12.3b (only if the author answers decision 103 (a)): blocks shallower than their header's column

- **Concern**: decision 103 (a): the block after a line that ends with a header colon
  may be indented by any amount past the line (M9's rule), so `with open(p) as fh: for
  line in fh:` ⏎ `    n += 1` runs again.
- **Files**: `src/xoxo/syntax/nesting.py`, `src/xoxo/syntax/nodes.py` (a prefix piece),
  `src/xoxo/compiler/prewrite.py`, `src/xoxo/syntax/status.py`, the tests of T12.3 and
  T12.4, SPEC §2 and §10, A§8.1, §9.2, §12, decision 103.
- **Start**: T12.3 (and T12.4 if done).
- **Done**: E3 removed; every line of such a block (from its first line to the first
  line narrower than it) gets a prefix of (column + 1) tabs, plus the prefixes of the
  shallow blocks around it, so Python's widths and its consistency check both see it
  past its header (A§9.2 "Until T12.3"); `continuation_indent` back to the line's
  indentation plus four; the rows of E3 become runs; the collapse property and the
  golden rows pass; SPEC's `with … for line in fh:` example back to four spaces, with a
  sentence that a loop's `else` by column needs its block past the loop's column.

### T12.4 REPL, highlighting and completion around clause lines

- **Concern**: the prompt around the new rules: the continuation indent at a header's
  column (decision 103), a same-line clause in jedi's shadow (decision 102),
  highlighting and contexts after a same-line clause (A§12, A§12.1, A§13.9).
- **Decisions**: 96, 102, 103.
- **Files**: `src/xoxo/syntax/status.py` (`continuation_indent`), `src/xoxo/syntax/nesting.py`
  (a helper: the column of the header that owns a colon, on scanner tokens),
  `src/xoxo/completion/shadow.py` (`_headers`, `_render_headers`),
  `tests/syntax/test_status.py`, `tests/completion/test_shadow.py`,
  `tests/completion/contexts.py`, `tests/syntax/test_highlight.py`,
  `tests/e2e/test_repl.py`.
- **Start**: T12.3.
- **Done**:
  1. `continuation_indent`: after a last `HEADER_COLON`, the column of its header (its
     keyword after `@ `; for a same-line clause, the column of the header it binds to,
     from the T12.3 binding) plus four, unless the last line is already indented past
     it. Rows: `with open(p) as fh: for line in fh:` → 24 spaces; `@ if a:` → 6; `if a:
     for f in fs: g(f) else:` → 10; `if a: x() else:` → 4; `if a:` → 4 (today);
     `if a:` ⏎ `    x()` (unchanged: four, no step); a block's empty first line keeps
     its indentation (T11.1's rule).
  2. Shadow (A§13.9): `if a: x() else: p.na¦` and `for p in ps: g(p) else: p.na¦`
     render the clause at its header's level after a `pass` body; the headers it
     closes are dropped (`if a: for p in ps: g(p) else: p.na¦` keeps `if a:` and the
     loop, the `else` at the loop's level). Rows in `test_shadow.py`.
  3. Contexts (`contexts.py`): `if a: x() else: pri¦` → `Py(Names)`; `if a: x() else:
     $ gi¦` → `CmdName`; `try: x() except OSE¦` → the names context of an expression.
     Highlighting rows: `if a: x() else: y()`, `try: x() except E: y()`, the clause
     after `@ ` nested headers.
  4. e2e (`test_repl.py`): type `with open("/etc/hostname") as fh: for line in fh:` ⏎:
     the next line starts at column 24; `print(line.strip())` ⏎ ⏎ prints the hostname.
     `@ if False: print(1)`, Alt+Enter, `  else: print(2)` ⏎ ⏎ prints `2`.
  5. `-m perf` (F1, F8).
- **Refs**: A§12 "Continuation", A§12.1, A§13.1, A§13.9, decisions 96, 97, 102, 103.
- **Pitfalls**: `continuation_indent` runs on every Enter of an incomplete input: reuse
  the scan that `status` made if the code allows, but it has no latency budget. Do not
  add an auto-dedent for clause keywords (none today; not asked).

### T12.5 M12 end to end

- **Concern**: M12's exit criteria (the M12 row) and the docs.
- **Files**: `tests/e2e/README.md` (scenario 22), `README.md` if it shows a nested line,
  `examples/rc.xo` (only if it holds a nested line), `XONSH.md` (check the row folded by
  T12.1 against what was built), `ARCHITECTURE.md` (each "(T12.n, planned)" becomes
  "built"; §18 M12), `NOTES/STATUS.md`.
- **Start**: T12.4.
- **Done**:
  1. Scenario 22 rewritten: `if False: for f in []: pass` Alt+Enter `else:
     print("if")` ⏎ ⏎ prints `if` (the `if`'s `else`); `if True: for f in []: pass`
     Alt+Enter `      else: print("loop")` ⏎ ⏎ prints `loop`; `if True: if False: print(1) else: print(2)` ⏎ prints `2`; `@ if False:
     print(1)` Alt+Enter `else: print(2)` ⏎ ⏎ shows E1 ("`if` starts at column 2");
     `with open("/etc/hostname") as fh: for line in fh:` ⏎ indents to column 24.
  2. By hand with agent-tui, temp HOME (`echo $HOME` first): scenario 22, and 13 (a
     multi-line block, unchanged).
  3. The suite (`-n auto`), `-m perf`, seeds 1–6 of the scanner properties and the
     collapse property, ruff and mypy, on 3.14.
  4. Every S§2 example of "One-line blocks" run with `xoxo -c` (with `a`, `fs`, `g`, …
     bound) and checked against its comment; the one that is an error gives E1.
- **Refs**: the M12 row, S§2, decisions 92–105.

### M12 review (outcome)

Accepted (2026-11-19). One fix, in the tests (T13.0a). Runs of the review (`-n auto`, 8
cores, Python 3.14):

- Suite: 1 failed, 4995 passed, 1 skipped, 4 xfailed (80 s), and a warnings summary
  (two `HypothesisWarning`s: "The recursion limit will not be reset, since it was
  changed during test execution (from 2048 to 3000)", in
  `test_highlight.py::test_the_spans_of_a_line_are_those_of_the_whole_text_that_touch_it`).
  The failure: `tests/runtime/test_destination.py::test_no_descriptor_leaks`, `16 ==
  15`. Neither file was touched by M12; both have one cause (below, T13.0a).
- `-m perf`: 40/40 (30 s).
- Seeds 1–6 on `tests/syntax`, `tests/completion` and `tests/compiler`: 3992 passed
  each (27–28 s).
- ruff, ruff format and mypy strict are clean.

The flake, measured: in one process, a jedi job on `import xonsh.procs.specs as s` ⏎
`s.` running in the `xoxo-jedi` thread, sampled from the main thread about 370 times
until it ends: the open descriptors go from 4 to 5 and back, and
`sys.getrecursionlimit()` from 1000 to 3000 and back (jedi's
`higher_recursion_limit` sets it process-wide). 3 runs out of 3. A test whose jedi
answer times out (the default `completion_timeout`, a cold jedi under the suite's load)
returns while its job goes on, and the next test in the same xdist worker sees it. Which
test left the job in the failing run is not known (T13.0a's fixture will name it).

Tried by hand (HOME, XDG_* and TMPDIR in a scratch dir):

- `xoxo -c`: every row of the design note's §1 table and S§2's examples (same-line
  `if`/loop/`try`/`while` clauses, `try … except … else … finally` on one line both
  ways, an `elif` chain on one line, a conditional expression before a clause, clause
  lines by column inside a `def`, `match`/`case` at the column after a nested `for`);
  the errors E1 (`@ if` ⏎ `else:`, `if` ⏎ `@ else:`), E2 (`with` takes no `else`, an
  `if` with its `else`), E3 (`with open("/etc/hostname") as fh: for line in fh:` ⏎ a
  4-space block: "past its column 34", hint 38), E4 (a third same-line `else`); decision
  105 with `except*`, quoted `"else:"` passes, `![echo hi] else: …` runs both ways;
  a traceback in a same-line clause's body points at its columns. `--dump python` of
  `if a: if b: x() else: y()`, `@ if` with `  else:` and a statement at a nested
  header's column.
- `--complete`: `if a: x() else: pri`, `… else: $ gi`, `try: x() except OSE`, `for p
  in ["a"]: g(p) else: p.upp` and with an outer `if` (the shadow keeps `if a:` and puts
  the `else` at the loop's level).
- REPL through agent-tui (`echo $HOME` first: the temp home): scenario 22 as written,
  `for i in range(2): if i: print("odd", i) else:` ⏎ (indent at column 23, the inner
  `if`'s plus four) then the block, Tab after `if ps: for p in ps: pass else: p.na`
  (`name`), the decision-105 word underlined while typing. Session killed, no
  `xoxo-*` left in its TMPDIR.

The work held. The plan by columns is one stack like Python's, 370 lines with its
messages, and Python binds everything it can see: `Reindent` appears only for `@ `
headers, and the "no plan" property checks it. `continuation_indent` reuses the plan
(`open_header_column`), and the shadow reuses its accept table (`accepts`). The
scanner's change is two look-aheads that stay on their line, so checkpoints and the
highlighting window are unchanged (seeds 1–6, F1 and F8 within budget).

Deviations accepted and recorded:

- T12.4's and T12.5's numbers: the task text gave 24 columns for `with
  open("/etc/hostname") as fh: for line in fh:` and 6 spaces for the loop's `else`
  after `if True: `; the real columns are 38 and 9 (24 holds for `open(p)`, the exit
  criterion's own text). The rows and scenario 22 use the real ones.
- T12.2's decision-105 rows in `test_statement_start.py` (next to the misplaced-clause
  table) instead of `test_diagnostics.py`, which tests only rendering.
- T12.3 was finished and committed by the orchestrator (its session ran out of time
  before the checks), with the Opus trailer.
- The shadow's own copy of the same-line clause rule (`shadow._starts_clause`): the
  analysis drops the zero-width statement markers it would need. Equivalent on every
  row tried; recorded in A§20.

Not accepted:

- T12.4's and T12.5's "no flaky test" (full runs at T12.4's commit only). The review's
  run hit `test_no_descriptor_leaks` and a warnings summary that M11's runs did not
  have: T13.0a.

Found and fixed by the review:

- Scenario 22 said ⏎ ⏎ after a clause line; one ⏎ runs it (the second shows an empty
  prompt). A note says why.
- A§12 "Continuation" still said that the next line after `if a: for b in c:` gets
  four spaces more than the line (M9); it now points at T12.4's rule.

Lessons:

- A thread that a test starts and does not wait for is state shared with the next
  test. A timeout in a test is such a thread: the answer is late, not cancelled.
- A task's example numbers are checked against the program before they become rows:
  two of M12's were for a shorter line than the one written.


## M13 — atuin, and docs the author can read

- [x] T13.0a M12 review fixes: a jedi job outlives its test
- [x] T13.1 Command hooks: `config.before_command`, `config.after_command`
- [x] T13.2 atuin: `config.atuin` records each input; ^R is atuin's search
- [x] T13.3 The differences from xonsh as data: `docs/xonsh.toml`, `XONSH.md`, `docs/xonsh.html`
- [x] T13.4 `docs/`: five small pages, each section tagged
- [x] T13.5 A short README, a short STATUS, `--pending`
- [x] T13.6 M13 end to end

Planned by the direction session after M12 (2026-11-19) from the author's priorities of
that day, in their order (`NOTES/2026-11-19_author-notes.md`): atuin hooks; XONSH.md
sortable by domain and by reason; a small `docs/` whose aspects are tagged for the
author's approval; a trimmed README; a much simpler STATUS. A session at the prompt
(agent-tui, temp HOME: globs, pipes, `$(…)`, `cd`, `export`, `alias`) found nothing
new to fix: every stumble already has its hint. No SPEC change. What M13 decides is
recorded as decisions 106–108, "yes (light)"; the designs are A§12.2 (hooks, atuin) and
A§16.1 (docs, tags, generator, STATUS).

Order: T13.1 → T13.2 (T13.2 builds on the hooks). T13.3 → T13.4 → T13.5 (T13.4 uses
T13.3's generator and tags; T13.5 moves README text into T13.4's pages and adds
`--pending` over them). The two chains are independent. T13.6 is last. No scanner
change: no seeds. `-m perf` in T13.2 (it adds a binding in `shell/keys.py`'s chain) and
in T13.6.

For M13 implementers: prompt_toolkit is imported only by `shell` and
`completion/ptk.py`, xonsh only by `runtime/xonsh_backend.py` (A§5.2;
`tests/test_layers.py`). Tests never run the real `atuin` against the real home: the
rows use a fake `atuin` script on a temp `$PATH`; the one row with the real binary
(T13.6) runs under `isolated_home` and is skipped when atuin is absent. Every manual
run uses temp `HOME`/`XDG_*`/`TMPDIR` inside the agent-tui command (`tests/e2e/README.md`,
Setup), so atuin writes to `$T/d/atuin`, never to the author's database. The docs
tasks write for a reader, the author first: short sentences, one example rather than
three, no history of how a rule came to be (that stays in §17 and TASKS.md).

### T13.0a M12 review fixes: a jedi job outlives its test

- **Concern**: a jedi job keeps running in the `xoxo-jedi` thread after the test that
  started it when that test's wait timed out (the default `completion_timeout` with a
  cold jedi under the suite's load; `test_jedi.py` sets 30 s and waits, but other
  completion, shell and in-process tests may not). The next test in the same xdist worker then runs beside it. The review
  measured that a running job changes the process's open descriptors (4 → 5) and the
  process-wide recursion limit (jedi's `higher_recursion_limit`, 1000 → 3000), as seen
  from the main thread. So `tests/runtime/test_destination.py::test_no_descriptor_leaks`
  failed once (`16 == 15`), and Hypothesis warned "The recursion limit will not be
  reset" in `test_highlight.py`. Tests only: the REPL has one jedi thread on purpose.
- **Files**: `src/xoxo/completion/providers/jedi.py` (a function for tests, next to
  `reset`), `tests/conftest.py` (an autouse fixture), `tests/completion/test_jedi.py`
  (rows), `ARCHITECTURE.md` (§13.9, the worker's paragraph; §15 if it lists the
  fixtures).
- **Start**: M12 review.
- **Done**:
  1. `jedi.drain(timeout: float) -> bool` ("for tests", as `reset`): when a worker
     exists, submit a job that returns `()` and wait for its future up to `timeout`.
     The worker runs jobs in order, so the future ends after every earlier job. True
     when it ended in time (or there is no worker), False otherwise. Not under
     `_lock` while waiting.
  2. `tests/conftest.py`: an autouse function fixture that, after the test, calls
     `drain(30.0)` only if `xoxo.completion.providers.jedi` is already in
     `sys.modules` (import nothing for tests that never loaded it), and fails the test
     (`pytest.fail`, the message names the jedi job) when it returns False. Say in its
     docstring why (this task's measurement). While building it, log once which tests
     had a job still pending at teardown (then remove the log), and list them in the
     commit body.
  3. Rows in `test_jedi.py`: a job blocked on an `Event` (submit through `_infer` with
     a monkeypatched `_run`, or through `_worker.submit`): `drain(0.05)` is False; after
     `set()`, `drain(5.0)` is True. `drain` with no worker is True. Ruff and mypy.
  4. The measurement before and after, in the commit body: `pytest -n auto` 10 times
     in a row: no failure and no warnings summary (before: the review's one failure and
     two warnings in one run). If a run still fails, measure the failing test alone in
     a loop under load before anything else (M11's lesson); do not re-run and move on.
  5. `-m perf` (the fixture must not slow the perf rows: it does nothing when no job
     is pending).
- **Refs**: A§13.9 (the worker thread), A§15; M11 review lessons.
- **Pitfalls**: do not cancel or kill the job (jedi has no cancellation, and the
  worker must stay usable). Do not lower `completion_timeout` anywhere. Do not pin
  `test_no_descriptor_leaks` to an xdist group: the cause is the leftover job, not the
  order.

### T13.1 Command hooks: `config.before_command`, `config.after_command`

- **Concern**: A§12.2 "Hooks" (decision 106): the REPL calls hooks before and after
  each input, so that the rc file (and T13.2) can feed tools like atuin.
- **Files**: `src/xoxo/config.py` (two fields), `src/xoxo/shell/hooks.py` (new),
  `src/xoxo/shell/repl.py` (`_execute`), `tests/shell/test_hooks.py` (new; or the
  directory the REPL's in-process tests use), `tests/e2e/test_repl.py` (one row through
  a pty or pipe), `examples/rc.xo` (a commented example), `ARCHITECTURE.md` (§12.2:
  "planned" → "built", anything that differs; §5.3's row).
- **Start**: after T13.0a.
- **Done**:
  1. `Config.before_command: list[Callable[[str], object]]` and
     `Config.after_command: list[Callable[[str, int, float], object]]`, both
     `field(default_factory=list)`, with a docstring each (one line, "A§12.2").
  2. `shell.hooks.CommandHooks(session)`: `before(text)` and `after(text, status,
     seconds)` call the hooks of `config` in order, each with `session.last_result`
     saved and restored around it; an exception: one line `xoxo: before_command:
     <Type>: <message>` (or `after_command`) on stderr, then that hook is silent until
     it succeeds again (one flag per hook, keyed by `id(hook)`); `KeyboardInterrupt`
     stops the remaining hooks of that call, prints nothing and is not re-raised.
     The lists are read at each call (a hook added at the prompt counts from the next
     input).
  3. `Repl._execute`: `text` is the input without its last newline;
     `start = time.monotonic()`; `hooks.before(text)`; run it (as now); in a `finally`,
     `hooks.after(text, status, time.monotonic() - start)` where `status` is
     `run_source`'s return, 130 after ^C, and the exit status when `SystemExit`
     leaves (`exit_status(exit_)`; the `SystemExit` still propagates to `run`). A
     blank input calls nothing (it never reaches `_execute`).
  4. Rows (in-process, a `Repl` over pipe input as in the existing REPL tests, or
     `CommandHooks` alone): the order and arguments for `echo hi` (status 0),
     `false` (1), a syntax error (1, and `before` was called), `sleep 0.2` (seconds
     ≥ 0.2), `exit 3` (`after` with 3, then the shell ends with 3); `$?` after a hook
     that runs `false` is still the input's; a hook that raises: one line the first
     time, nothing the second, the line again after it once succeeded; two hooks,
     the first raises: the second still runs; a script (`xoxo -c`), `source f.xo`
     and the rc file call no hook (a hook added by the rc file is called for the
     first input at the prompt, not for the rc file itself).
  5. `examples/rc.xo`: a "Hooks" section with one commented example (a terminal
     title from `before_command`), and the atuin line pointing to T13.2's setting
     (written in T13.2).
  6. Ruff, mypy, the suite.
- **Refs**: A§12.2, A§12 "Prompt" (the same failure rule), decision 106.
- **Pitfalls**: do not use xonsh's `events.on_precommand`: xoxo's REPL is its own
  (decision 4), and `runtime` must not learn about the REPL. Do not call the hooks from
  `run_source` (scripts and `source` would call them). Do not swallow `SystemExit`
  from `after`'s `finally`.

### T13.2 atuin: `config.atuin` records each input; ^R is atuin's search

- **Concern**: A§12.2 "atuin" (decision 106): with `config.atuin = True`, atuin
  records every input with its status and duration, and ^R opens atuin's search,
  whose choice lands in the buffer (or runs).
- **Files**: `src/xoxo/config.py` (`atuin: bool = False`), `src/xoxo/shell/atuin.py`
  (new), `src/xoxo/shell/repl.py` (install it after the rc file, add its binding),
  `tests/shell/test_atuin.py` (new), `tests/conftest.py` or a local fixture (a fake
  `atuin`), `examples/rc.xo`, `ARCHITECTURE.md` (§12.2: "planned" → "built", the
  measurement, what differs), `tests/e2e/README.md` (scenario 26).
- **Start**: after T13.1.
- **Done**:
  1. Before building, measure with the real atuin under a temp HOME/XDG (as
     `tests/e2e/README.md` Setup, never the real home): the median of 20 `atuin
     history start --hook -- 'echo x'`; whether `ATUIN_SHELL=xonsh` and an unknown
     value (`xoxo`) are both accepted by `history start` and `search -i`, and what
     changes. Write the numbers and the choice in A§12.2. If `--hook` or the stderr
     protocol of `search -i` differs from A§12.2, stop and report.
  2. `shell.atuin.install(session)`: when `config.atuin` and `atuin` is on the
     session's `$PATH`: set `$ATUIN_SESSION` / `$ATUIN_SHLVL` as A§12.2 says (through
     the backend's environment), append its `before` and `after` to
     `config.before_command` / `config.after_command` (once, even if `install` runs
     twice), and return an object holding the current entry's id. Not found: one line
     `xoxo: atuin: not found on $PATH`, nothing installed. `config.atuin` False:
     `shell.atuin` is not imported (the REPL imports it only when the setting is on).
  3. `before`: `subprocess.run([atuin, "history", "start", "--hook", "--", text],
     stdout=PIPE, stderr=DEVNULL, env=…, timeout=2)`; the id is stdout stripped; any
     failure leaves no id, silently. `after`: with an id, `Popen([atuin, "history",
     "end", "--hook", "--exit", str(status), "--duration", str(nanos), "--", id],
     stdin/stdout/stderr=DEVNULL, start_new_session=True, env=…)`, then a daemon
     thread that `wait()`s for it; the id is cleared. The environment: the session's
     variables as strings (add a `Backend` method if none gives them, e.g.
     `env_strings() -> dict[str, str]` over xonsh's `detype`, with a row in the
     backend's tests) plus `ATUIN_SHELL`.
  4. ^R (`search_binding()`): A§12.2; through `run_in_terminal`; the three outcomes
     (empty, `__atuin_accept__:`, a plain choice). Added in `Repl.__init__` between
     xoxo's bindings and the user's `key_bindings`. Up is not bound.
  5. Rows with a fake `atuin` (a small executable script written to a temp dir put
     first on the session's `$PATH`; it appends its argv and `ATUIN_SESSION`,
     `ATUIN_SHELL` to a log file, prints an id for `history start`, and for `search`
     writes to stderr what the test sets in a file): `echo hi` then `false` log
     `start … echo hi`, `end --exit 0 … ID1`, `start … false`, `end --exit 1 … ID2`
     with a duration ≥ 0; a multi-line input is passed as one argument; a failing
     `start` (the fake exits 1): no `end`, no message; `$ATUIN_SESSION` is a 32-hex
     string and is kept when inherited with a matching `$ATUIN_SHLVL`, replaced
     otherwise; `config.atuin` False: no call and `xoxo.shell.atuin` not in
     `sys.modules`; atuin missing: the one line; ^R through pipe input (as the other
     key rows, `send_later`): the plain choice fills the buffer, the accept form
     runs it, empty leaves the typed text.
  6. `examples/rc.xo`: `config.atuin = False` with a two-line comment (what it does,
     that ^R becomes atuin's and Up stays xoxo's); replace the "not supported yet"
     lines. Scenario 26 in `tests/e2e/README.md`: with the real atuin in the temp
     home, `echo one`, `false`, then `atuin history list --cmd-only` shows both, and
     `atuin search --format '{exit} {command}' false` shows `1 false`; ^R, type `one`,
     Enter: `echo one` runs; Tab in atuin's search: it lands in the buffer.
  7. Ruff, mypy, the suite, `-m perf`.
- **Refs**: A§12.2, decision 106, decisions 5 and 98 (Up stays), `atuin init xonsh`
  (the model: read it with the real binary, `atuin init xonsh`).
- **Pitfalls**: never run the real `atuin` in a test or a manual check without the
  temp HOME/XDG variables: it would write the author's history database. Do not
  wait for `history end` (a slow atuin daemon would hold the prompt). Do not bind
  Up. `shell.atuin` stays in `shell`: `runtime` never imports it. atuin's search draws inline or
  full screen depending on its config: check both with agent-tui (`inline_height` in a
  temp `config.toml`).

### T13.3 The differences from xonsh as data: `docs/xonsh.toml`, `XONSH.md`, `docs/xonsh.html`

- **Concern**: A§16.1 "The differences from xonsh" (decision 107): the author wants
  to read the differences grouped by domain, as now, and also by reason category.
- **Files**: `docs/xonsh.toml` (new, from today's `XONSH.md`), `tools/gen_docs.py`
  (new), `XONSH.md` (generated), `docs/xonsh.html` (generated), `tests/test_docs.py`
  (new), `AGENTS.md` (the XONSH.md line: edit the TOML, then run the script),
  `pyproject.toml` (ruff covers `tools/`, if it does not already), `ARCHITECTURE.md`
  (§16.1 "planned" → "built", anything that differs).
- **Start**: after T13.0a; independent of T13.1–T13.2.
- **Done**:
  1. `docs/xonsh.toml`: every row of today's `XONSH.md` as a `[[row]]` with the fields
     of A§16.1. Reasons from today's "Why" column (need → `intent`, safety →
     `robustness`, bash, runtime), plus `python` and `simplicity` where the row's text
     gives that reason; several when it gives several. `tag` from the row's §17
     decision ("Confirm" column; "author" in the row or the decision → `[author]`);
     a row with no decision that only states xonsh's behaviour kept: no tag. Rows that
     say the same thing twice (e.g. a "things to unlearn" row and the domain row
     below it) become one row with `unlearn = true`. Keep the intro (what XONSH.md is)
     as a `[meta]` table: two or three sentences, not today's status paragraph
     (dates and task numbers go).
  2. `tools/gen_docs.py` (stdlib only, Python 3.14, typed, ruff-clean; run as
     `uv run python tools/gen_docs.py`): `xonsh` (default) writes `XONSH.md` and
     `docs/xonsh.html`; `--check` exits 1 and names the stale files instead of
     writing. `XONSH.md`: header (generated, do not edit, the command), the intro,
     the legend of reasons and tags, "Things to unlearn" (the `unlearn` rows), then
     one table per domain in the TOML's order: columns `xonsh`, `xoxo`, `why`
     (reasons, then `#decisions`), tag. `docs/xonsh.html`: A§16.1 (group by domain
     or reason, filters by status and tag, light/dark through
     `prefers-color-scheme`, no horizontal scroll at 375 px, inline CSS and JS, no
     network); code spans in cells keep their backticks rendered as `<code>`.
  3. `tests/test_docs.py`: the generated files are current (calls the script's
     functions, compares strings, the failure says `uv run python
     tools/gen_docs.py`); every row has the required fields and known values; the
     link check of A§16.1 for `README.md`, `docs/*.md` and `XONSH.md` (relative
     links and `#anchors`, GitHub's slug rule); the HTML parses (`html.parser`) and
     contains every row's `xoxo` text.
  4. Ruff, mypy (`src` only, as now), the suite.
- **Refs**: A§16.1, decision 107, the author's note ("soit un fichier genre toml qui
  est lu par une page html/js").
- **Pitfalls**: do not lose a row: the test of step 3 can count today's rows from
  `git show HEAD:XONSH.md` once while building (then drop that check). Do not add a
  dependency (no Jinja, no TOML writer: the TOML is written by hand once). Do not
  change what a row says about the language: only its form and tags.

### T13.4 `docs/`: five small pages, each section tagged

- **Concern**: A§16.1 "Pages" and "Tags" (decision 108): the author's notes: a docs
  directory like xonsh's but smaller, easy to browse, details by reference to SPEC,
  every aspect tagged so the author can approve or amend it.
- **Files**: `docs/README.md`, `docs/language.md`, `docs/interactive.md`,
  `docs/keys.md`, `docs/config.md` (new), `tests/test_docs.py` (tag rows),
  `ARCHITECTURE.md` (§17: the "Spec § / tag" column names the docs page for each
  decision a page covers; §16.1 "planned" → "built").
- **Start**: after T13.3 (the tags and the link check).
- **Done**:
  1. Read first: `../xonsh/docs/` (only the tutorial, keyboard shortcuts and
     customization pages, for the level of detail; xoxo's pages are much shorter),
     `README.md`, SPEC §1–§13 headings, A§12 and A§17. Write each page from what the
     shell does now (check a claim at the prompt or in the tests when unsure).
  2. Sizes, as targets: `language.md` ≤ 250 lines, `interactive.md` ≤ 120,
     `keys.md` one table, `config.md` ≤ 100, `docs/README.md` ≤ 30. Every section: a
     few lines and one example; the rules by link (`../SPEC.md#…`).
  3. Tags as A§16.1: each `###` section (or table row in `keys.md`) ends with its
     tag; the source is §17's "Confirm" column and the decision's text. `[open]`
     sections give the interim in one sentence and the §17 number. A section that
     only states ptk's or xonsh's behaviour that xoxo keeps has no tag.
  4. `keys.md`: every binding of `shell/keys.py`, ptk options xoxo sets
     (`enable_history_search`, the suggestion keys) and atuin's ^R (T13.2, or a
     "with `config.atuin`" row if T13.2 is not done yet), then one line for ptk's
     emacs keys that xoxo keeps.
  5. Leave out what a user meets without being told (the author's example: the Tab
     question on an empty command name), internal names, task numbers and dates.
  6. `tests/test_docs.py`: every `###` heading of `docs/*.md` ends with one known tag
     or none; a tag word outside the four is an error. The link check passes.
  7. Ruff, the suite.
- **Refs**: A§16.1, decision 108, the author's notes of 2026-11-19, SPEC.
- **Pitfalls**: do not copy SPEC's rules into the pages: one line and a link. Do not
  edit SPEC.md. Do not tag a section `[author]` without a §17 row or note that says the
  author chose it; when unsure, `[agent]` (the author can raise it, not the reverse).

### T13.5 A short README, a short STATUS, `--pending`

- **Concern**: A§16.1 "STATUS", "Tags", and the author's notes: the README keeps
  the pitch, an example, install and pointers; details (`config.style`, history and
  completion details, reserved names) move to T13.4's pages; STATUS is short and
  points to `--pending` for what waits on the author.
- **Files**: `README.md`, `tools/gen_docs.py` (`--pending`), `tests/test_docs.py`,
  `NOTES/STATUS.md` (rewritten), `AGENTS.md` (the document list: `docs/`, XONSH.md's
  source, STATUS's rule), `ARCHITECTURE.md` (§16.1 "planned" → "built").
- **Start**: after T13.4.
- **Done**:
  1. README ≤ 100 lines (today ~170): what xoxo is (the INTENT in three sentences),
     one short session showing both modes, install (the two ways of T12.0c, kept),
     running it, and a "Documentation" list pointing to `docs/`, `XONSH.md` /
     `docs/xonsh.html`, `SPEC.md`, `examples/rc.xo`. Everything else moves to the
     docs page that covers it (check it is there) or goes, as T13.4 step 5.
  2. `tools/gen_docs.py --pending`: prints, one per line, `page: heading [tag] (#N…)`
     for every `[agent]` and `[open]` section of `docs/*.md` and row of
     `docs/xonsh.toml`, `[open]` first, then a count. A row in `tests/test_docs.py`
     on a small fixture page.
  3. `NOTES/STATUS.md` rewritten to A§16.1's shape, ≤ 30 lines: the count from
     `--pending` and the command; the open questions that block work (today 103 and
     94) in ≤ 3 lines each; the manual scenario 11; the resume point. Its first line
     says the rule ("≤ 30 lines; rewritten, not appended"). Older content is in git.
  4. `AGENTS.md`: add `docs/` and `tools/gen_docs.py` to the key documents; the
     XONSH.md line says "generated from `docs/xonsh.toml`"; the STATUS line gives its
     rule. Nothing else in AGENTS.md changes.
  5. Ruff, the suite.
- **Refs**: A§16.1, decision 108.
- **Pitfalls**: do not drop install instructions or anything only the README says
  (move it first). Do not edit `.claude/workflows/xoxo-milestones.js` (the
  orchestrator's); report in the commit body if its STATUS wording now disagrees.

### T13.6 M13 end to end

- **Concern**: the exit criteria of M13, in the real shell and in the docs.
- **Files**: `tests/e2e/test_repl.py` (one row with the real atuin, skipped without
  it), `tests/e2e/README.md`, `TASKS.md` (the M13 row's "Met"), `NOTES/STATUS.md`
  (resume point, within its 30 lines).
- **Start**: after T13.2 and T13.5.
- **Done**:
  1. An e2e row under `isolated_home` with the real `atuin` (skip if absent): a
     session with `config.atuin = True` from an rc file in the temp config dir runs
     `echo one` and `false`; then `atuin search --format '{exit}\t{command}'` in the
     same temp environment lists `0\techo one` and `1\tfalse` (poll up to 5 s: `end`
     runs in the background).
  2. agent-tui with temp HOME/XDG (Setup; `echo $HOME` first): scenario 26 (T13.2),
     scenarios 1, 7 (xoxo's own ^R and suggestions with `config.atuin` off) and 24.
     Check that `$T/d/atuin` exists and the author's real atuin database was not
     touched (compare its mtime before and after: read only).
  3. `uv run python tools/gen_docs.py --check` passes; `--pending` runs and its count
     is in STATUS. Read `docs/README.md` → each page → back, following every link,
     once: nothing dangling, nothing repeated in more than two places (README and
     one page at most).
  4. The suite, `-m perf`, ruff, mypy. Kill every agent-tui session and remove `$T`.
- **Refs**: the M13 row.

### M13 review (outcome)

Accepted (2026-11-19). Two fixes, both in the tests (T14.0a–b). Runs of the review
(`-n auto`, 8 cores, Python 3.14):

- Suite: four runs, each 5071 passed, 1 skipped, 4 xfailed (96–150 s), no failure and
  no warnings summary (one ran beside an agent-tui session, one beside the review's
  loop of the ^C rows).
- `-m perf`: 40/40 (32 s).
- Seeds 1–6 on `tests/syntax`, `tests/completion` and `tests/compiler`: 3995 passed
  each (27–29 s).
- ruff, ruff format and mypy strict are clean; `tools/gen_docs.py --check` passes.

Tried by hand (HOME, XDG_* and TMPDIR in a scratch dir, `PATH` with the real atuin
18.24.6):

- `xoxo -c` and a script: README's "A short session" line by line (all run as their
  comments say), T13.0a's `@ if a:  ` ⏎ ` \` (the column error, no `IndexError`).
- REPL through agent-tui, the variables inside the command, `echo $HOME` first (the
  temp home), an rc file with `config.atuin = True` and a `before_command` hook that
  raises: the hook's one line (`xoxo: before_command: ValueError: bad echo $HOME`) and
  atuin's hook still ran; `echo one`, `false`; ^R, `one`, Enter: atuin's search, then
  `echo one` runs; `fa` Up: xoxo's prefix walk gives `false`; `exit 3`. In the temp
  database `atuin search --format '{exit}\t{command}'` lists `0 echo $HOME`, `0 echo
  one`, `1 false`, `3 exit 3`. Session killed.
- `tools/gen_docs.py --check` and `--pending` (67: 10 `[open]`, 57 `[agent]`); README
  58 lines, STATUS 30.

The work held. The hooks are one small class over `config`'s lists, called only from
`Repl._execute`, so scripts, `source` and the rc file call none (rows for each).
`shell.atuin` stays in `shell`, is imported only when `config.atuin` is on, never waits
for `history end`, and leaves Up alone. The xonsh differences are one TOML with two
generated views and a test that keeps them current; the docs pages are short and their
tags are checked.

Deviations accepted and recorded:

- T13.0a's three fixes beyond its files (each needed for its ten-run criterion): the
  waitpid compat row runs `sleep 0.3` instead of `true`; `nesting.check_block`'s token
  index clamped (a real M12 `IndexError` on `@ if a:  ` ⏎ ` \`, Hypothesis's saved
  example; a row in `test_nesting.py`); `died_in_pythons_start` excuses a ^C in
  `xoxo/__init__.py`, which imports only `typing`.
- T13.2: `search_binding()` a method of `AtuinHooks`; `install` marks its hooks so a
  second call replaces them; `Backend.env_strings()`; inline and full-screen atuin not
  compared (default config only; the review saw the inline one).
- T13.2's conftest change (`getattr(module, "drain", None)`): accepted as the right
  guard against a half-imported module, but it leaves the job of that warm-up unwaited
  (T14.0b).
- T13.3: rows gained `topic`, domains `parent`; notes follow the `xoxo` cell; E501
  ignored under `tools/`; four "unlearn" rows merged into their domain rows. The four
  rows tagged `[open]` with no decision are the old XONSH.md's `[open, notes]` rows,
  kept as written (A§20).
- T13.4: no `[author-via-agent]` section; `[author]` only where every decision is
  author-marked. The author re-tags as they read.
- T13.5: `--pending` finds decision numbers only in a section's own "decision N"
  text (A§20); the reserved compiler names left the README and are in no page.
- T13.6: the e2e row with the real atuin is in `test_pty.py` (it needs a pty), not
  `test_repl.py`.

Not accepted:

- T13.6's flake "within one re-run" (`test_ctrl_c_at_startup_is_a_silent_sigint_death
  [0.2-module]`, once in its first full run). M11's lesson says measure, not re-run.
  The review did not reproduce it (its 8 rows 6 times beside the review's own suite
  runs, and the suite runs above): T14.0a.
- T13.6's evidence that the author's atuin database was untouched (its mtime). The
  review measured that the agent's own Bash shell (the author's zsh, with atuin's hook)
  writes that database at each command, so its mtime moves either way. The evidence
  that holds is `echo $HOME` and the rows in the temp database; scenario 26 now says so.

Found and fixed by the review:

- Decision 106 in A§17 still said "(planned, T13.1–T13.2)": now "built".
- A§18 had no M13 entry; added.

Lessons:

- A check that a file was not touched must first be shown to fail when something
  else touches it: the agent's own shell writes the same atuin database.
- A guard added to a test fixture for one race (a half-imported module) can reopen the
  race the fixture was for; rerun the fixture's own criterion after changing it.


## M14 — Bash habits get a hint

- [x] T14.0a M13 review fixes: the ^C-at-startup row that failed once under load
- [x] T14.0b M13 review fixes: the jedi fixture waits for the warm-up thread
- [x] T14.1 Bash forms in a statement: one message and one hint after a syntax error
- [x] T14.2 Bash names and `$((…))`: hints on the not-found line
- [x] T14.3 M14 end to end

T14.0a and T14.0b came from the M13 review (tests only). The rest was planned by the
direction session after it (2026-11-19). The author's post-MVP priorities are done
(highlighting, jedi, one-line blocks in M8–M12, then M13's atuin and docs); what waits
on the author (decisions 87, 94, 103, the `--pending` list) is not taken. A session at
the prompt (agent-tui, temp HOME) and in `xoxo -c` tried what a bash or zsh user types
out of habit. `export`, `alias`, `unset`, `a=1`, `$1`, `e> f` and a Python name typed
alone already get a hint. The rest does not:

- `if [ -f x ]; then echo y; fi`: "invalid syntax. Perhaps you forgot a comma?";
  `for f in *; do echo $f; done` and `while true; do …; done`: "invalid syntax";
  `until …; do`, `select`, `function g() { … }`: "`(` inside a word" or a command
  `until` not found; `case $x in a) ;; esac`: "unmatched `)`"; `g() { echo hi; }`:
  "Perhaps you forgot a comma?".
- `echo $((1+2))`: runs a command named `1+2` (`$(` + a subshell group), so "1+2:
  command not found" with no word of why; `echo ${#HOME}`: "malformed `${…}`" with a
  hint for `${NAME:-default}`; ``echo `date` ``: "backquotes: not implemented yet" (the
  SPEC reserves them; `$(…)` is the form); `cat <<EOF`: "`<` needs a target" (SPEC
  §5.4: no heredocs, `<<<` with a triple-quoted string).
- `[[ -f x ]]`, `local a=1`, `declare`, `set -e`: "command not found" with no hint;
  `type ls`: "invalid syntax" (`type` is Python's soft keyword at a statement start,
  so decision 73's hint toward `which` never shows at the prompt); `d["a"]` at the
  prompt: "d[a]: command not found" (the hint for a Python name needs the bare name).

So M14 gives each a message and a hint (A§11 "Bash forms"). Every one is already an
error, or (`$((…))`) a command that fails; M14 changes only what is printed, never
what runs, so there is no SPEC change and no new decision. The hints are code and a
test table, not documentation (the author's note of 2026-11-19: what the user meets at
the point of use needs no page). Not taken, with the reason: marking a command that
does not exist in the highlighting (decision 84 is the author's: "lexical only"); a
default prompt with the directory (taste: the author's rc example uses starship);
`type` as a command (decision 87, the author's).

Order: T14.1 and T14.2 are independent (T14.1 in `compiler/`, T14.2 in
`runtime/notfound.py`); T14.3 is last. Nothing in `syntax/` changes: the rewriting of
diagnostics runs after the parser failed, so no seeds; `-m perf` in T14.3 only (no
per-keystroke path is touched).

For M14 implementers: the recognisers run only on an error path (a `XoxoSyntaxError`
already raised, a command already not found), so they cost nothing on valid input and
never on the completion or highlighting path. Each must leave a line alone when it does
not look like the bash form: a wrong hint is worse than none. Hints give the xoxo form
in one line, with the user's own words where cheap (`$((1+2))` → `@(1+2)`), never a
paragraph. `tests/test_layers.py` keeps `compiler` and `runtime` free of
prompt_toolkit and xonsh.

### T14.0a M13 review fixes: the ^C-at-startup row that failed once under load

- **Concern**: `tests/e2e/test_scripts.py::test_ctrl_c_at_startup_is_a_silent_sigint_death
  [0.2-module]` failed once in T13.6's first full run and passed on re-run; its output
  was not kept. The row retries up to five times when the ^C landed in Python's own
  start (`died_in_pythons_start`), so a failure is either five starts in a row slower
  than 0.2 s, or a ^C that landed in xoxo's code and was not a silent SIGINT death
  (decision 68: a real bug), or a wrong status/output. Which one is not known.
- **Files**: `tests/e2e/test_scripts.py`; `src/xoxo/__main__.py`, `src/xoxo/cli.py`
  (or wherever the failing frame is) only if step 2 finds a window in xoxo's code;
  `ARCHITECTURE.md` §12 "Scripts" if it does.
- **Start**: M13 review.
- **Done**:
  1. Make the row's failure self-explaining: the final assertion's message gives the
     attempt count, the status and the last `err` (the traceback's file names). No
     change to what passes.
  2. Reproduce under load before changing anything else: run the row's 8 cases in a
     loop of at least 30 rounds (`uv run pytest -n 8 tests/e2e/test_scripts.py -k
     ctrl_c_at_startup`) while `uv run pytest -n auto` runs beside it, twice. Record
     the number of failures and each failure's message in the commit body.
  3. By what step 2 shows: (a) five Python-start deaths in a row: raise the attempts
     only if the measured start under that load explains it, and say the numbers; (b) a
     ^C in a file of the package after `died_in_pythons_start`'s window: that is a
     lost-^C window of decision 68; fix it in `src/` (the handler or the import
     order), with a row that reproduces it if one can; (c) anything else: describe it
     and fix it. No failure in step 2's runs: keep step 1 only and say so (the next
     failure will name its cause).
  4. Ruff, mypy, the suite.
- **Refs**: decision 68, T9.0c, T10.0b, A§12 "Scripts"; M11 review lessons.
- **Pitfalls**: do not lower the delays or mark the row flaky or xfail. Do not
  excuse more frames in `died_in_pythons_start` without a measured reason.

### T14.0b M13 review fixes: the jedi fixture waits for the warm-up thread

- **Concern**: `tests/conftest.py::no_jedi_job_outlives_its_test` (T13.0a) drains the
  jedi worker after each test. T13.2 made it skip a module still being imported
  (`getattr(module, "drain", None)`), since a REPL's `xoxo-warm` thread
  (`shell/completer.py`, `LazyCompleter._warm_up`) can still be importing the provider
  at teardown. That warm-up then goes on into the next test: the provider's import
  ends, and its warm-up job (`jedi.warm_up`) runs beside the next test, which is the
  race T13.0a closed (descriptors, recursion limit). T13.0a's ten-run criterion was
  not re-run after the change.
- **Files**: `tests/conftest.py`, `ARCHITECTURE.md` (§13.9, the fixture's sentence).
- **Start**: M13 review.
- **Done**:
  1. In the fixture, after the test and before the drain: join every live thread
     named `xoxo-warm` (`threading.enumerate()`) with a 30 s timeout; one still alive:
     `pytest.fail` naming the warm-up. Then the drain as now (the module is fully
     imported once the warm-up thread ended, so `getattr` finds `drain`; keep the
     `getattr` for a module whose import failed). Docstring: why.
  2. Measure: count the tests whose teardown found a live `xoxo-warm` thread in one
     `pytest -n auto` run (a temporary log, then removed); the count and the longest
     wait in the commit body.
  3. `pytest -n auto` 10 times in a row: no failure and no warnings summary; `-m
     perf` (the fixture must not slow its rows: it does nothing when no thread or job
     is pending).
  4. Ruff, mypy.
- **Refs**: A§13.9; T13.0a; the M12 and M13 review lessons.
- **Pitfalls**: do not stop or skip the REPL's warm-up in tests (the REPL rows test
  it). Do not join threads other than `xoxo-warm` and the jedi worker (xonsh's own
  threads live for the process).

### T14.1 Bash forms in a statement: one message and one hint after a syntax error

- **Concern**: a bash compound statement or word typed out of habit gets Python's
  "invalid syntax" (`for f in *; do …; done`, `while true; do …`), a misleading one
  (`if [ -f x ]; then echo y; fi`: "Perhaps you forgot a comma?"; `cat <<EOF`: "`<`
  needs a target"; ``echo `date` ``: "not implemented yet", though the SPEC reserves
  backquotes) or a scanner message about something else (`case $x in a) ;; esac`:
  "unmatched `)`"; `function g() {`: "`(` inside a word"; `${#HOME}`). `type ls` is
  Python's soft keyword at a statement start, so it is "invalid syntax" and decision
  73's hint toward `which` never shows.
- **Files**: `src/xoxo/compiler/bash_forms.py` (new), `src/xoxo/compiler/__init__.py`
  (`compile_xoxo` passes its `XoxoSyntaxError` through it),
  `tests/compiler/test_bash_forms.py` (new), `ARCHITECTURE.md` (§11 "Bash forms":
  "planned" → built; §5's module map, one line).
- **Start**: after T14.0b.
- **Done**:
  1. `explain(error: XoxoSyntaxError) -> XoxoSyntaxError`: the compile-error rows of
     A§11 "Bash forms" (the first eight). It reads `error.src`, the line holding
     `error.diagnostic.span.start` and the text at the span; a row that matches
     returns a new error at the same span (or the span of the bash word: the
     backquote, the `<<WORD`, the `${#`) with the row's message and hint; otherwise
     `error` itself. Standard library only; no import of `syntax` internals beyond
     `Diagnostic`, `XoxoSyntaxError`, `SourceFile` (`tests/test_layers.py`).
  2. `compile_xoxo` wraps `lower_module(parse(src), …)`: `except XoxoSyntaxError as
     error: raise explain(error) from None`. Nothing else calls it; the REPL, `-c`,
     scripts and `source` all compile through `compile_xoxo`.
  3. Hints use the user's words where cheap: the loop name and the first command of
     the body (`for f in *; do echo $f; done` → `for f in …: $ echo @(f)`), the
     condition (`if [ -f x ]; then` → `if $ test -f x: …`, `[[ … ]]` likewise, `if
     grep -q a f; then` → `if $ grep -q a f: …`), the function name (`def g(): $ …`),
     the variable (`@(len($HOME))`), the command before the heredoc (`cat <<< """…"""`);
     a hint that would need more parsing falls back to the table's wording.
  4. `tests/compiler/test_bash_forms.py`: a table (input → message, hint) through
     `compile_xoxo` for each row, with at least two inputs per row (one at the prompt's
     interactive top level, one in a block or after `;`), and a table of near misses
     that keep their old report or compile: `for f in fs: $ echo do`, `$ echo for do
     done`, `echo '$((1+2))'`, `echo "a; then"`, `type X = int`, `x = 1; if x: $ echo
     then`, an unrelated Python error on a `for` line (`for f in : pass`: Python's
     message), a real `(` inside a word (`echo a(b`: the scanner's message).
  5. Ruff, mypy, the suite (the existing diagnostic rows must pass unchanged: a row
     that changes is a near miss the recogniser took; fix the recogniser, not the row).
- **Refs**: A§11 "Bash forms", decision 73, SPEC §5.4 (no heredocs), SPEC §3.2
  (backquotes reserved in U).
- **Pitfalls**: do not touch `syntax/` (the scanner's tokens, `status()` and the
  highlighting stay as they are: Enter must still accept these lines so their error
  shows). Do not turn any valid line into an error. Do not match on Python's message
  text ("invalid syntax" changes between Python versions): match the source line.

### T14.2 Bash names and `$((…))`: hints on the not-found line

- **Concern**: at the prompt, `until false; do …; done` prints three not-found lines
  and no hint; `[[ -f x ]]`, `local a=1`, `declare`, `set -e` the same. `echo
  $((1+2))` is `$(` + a subshell running a command named `1+2`, so "1+2: command not
  found" with no word of arithmetic. `d["a"]` typed alone is the command `d[a]`, and
  decision 73's hint for a Python name needs the bare name.
- **Files**: `src/xoxo/runtime/notfound.py`, `tests/runtime/test_notfound.py`,
  `ARCHITECTURE.md` (decision 73's row in §17: the added names, one clause).
- **Start**: after T14.0b; independent of T14.1.
- **Done**:
  1. `_HINTS` gains the not-found rows of A§11 "Bash forms": `until`, `function`,
     `[[`, `local`, `declare`, `typeset`, `set`. No hint for `do`, `done`, `then`,
     `fi`, `esac`, `}`.
  2. A name that `ast.parse(name, mode="eval")` reads as a tree of `BinOp`/`UnaryOp`
     over numbers and names, with at least one number: the hint "arithmetic is
     Python's: `@(NAME)`" (`1+2` → `@(1+2)`). `docker-compose`, `git-lfs`, `x-y`, `7z`,
     `2to3`, `my-cmd2` get none; a name with `/` is never parsed.
  3. A name whose leading identifier is bound in the namespace and is followed by `[`
     or `.` (`d[a]`, `d.x`): "`d` is a Python name: `@ ` before the line for its value".
     The bare-name rule keeps its wording; the namespace is still only tested for keys.
  4. Rows in `test_notfound.py` for each, and the near misses of step 2; one row
     through `xoxo -c 'echo $((1+2))'` (`tests/e2e/test_scripts.py` or the CLI tests)
     showing the hint before the capture's `exit status 127`.
  5. Ruff, mypy, the suite.
- **Refs**: A§11 "Bash forms", decisions 70, 73.
- **Pitfalls**: the not-found line is on every failed lookup: no import beyond `ast`
  (already in the standard library) and no work for a name with no operator character.
  Do not change what runs (`$((…))` stays a capture of a subshell; making it an error
  is a SPEC change for the author).

### T14.3 M14 end to end

- **Concern**: the exit criteria of M14, at the prompt and in scripts.
- **Files**: `tests/e2e/test_pty.py` (two rows), `tests/e2e/README.md` (scenario 27),
  `TASKS.md` (the M14 row's "Met"), `NOTES/STATUS.md` (resume point, ≤ 30 lines),
  `ARCHITECTURE.md` (§18's M14 bullet: built).
- **Start**: after T14.1 and T14.2.
- **Done**:
  1. Two pty rows: `if [ -f x ]; then echo y; fi` ⏎ shows the T14.1 message and `hint:
     if $ test -f x: …`, and the next prompt comes; `echo $((1+2))` ⏎ shows the
     arithmetic hint.
  2. Scenario 27 "Bash habits" in `tests/e2e/README.md`: five lines to type (the `for`,
     `if [`, heredoc, `$((…))` and `d["a"]` rows) and what each prints. Run it with
     agent-tui in a temp home (Setup; `echo $HOME` first), and scenarios 1 and 7.
  3. Every row of A§11's table in `xoxo -c` by hand once (temp home): message and hint
     as the table says; the near misses of T14.1 step 4 run as before.
  4. The suite, `-m perf`, ruff, mypy; ten runs of `pytest -n auto` in a row with no
     failure and no warnings summary (the M14 row's criterion, for T14.0a–b). Kill
     every agent-tui session and remove `$T`.
- **Refs**: the M14 row.

### M14 review (outcome)

Accepted (2026-11-19). Five fixes: three where a bash habit still gets the old report
(T15.0a–c), two in the tests (T15.0d–e). Runs of the review (`-n auto`, 8 cores,
Python 3.14):

- Suite: 5147 passed, 1 skipped, 4 xfailed (106 s), no failure and no warnings
  summary; again with `-W default::ResourceWarning`: the same, and 6 ResourceWarnings
  (below, T15.0e).
- `-m perf`: 40/40 (31 s).
- Seeds 1–6 on `tests/syntax`, `tests/completion` and `tests/compiler`: 4034 passed
  each (28–30 s).
- ruff, ruff format and mypy strict are clean; `tools/gen_docs.py --check` passes.

Tried by hand (HOME, XDG_* and TMPDIR in a scratch dir):

- `xoxo -c`: every row of A§11's table (message and hint as the table says), T14.1's
  near misses (unchanged), and 30 more lines a bash user types: `cat << EOF`, `cat
  <<'EOF'`, `f(){ echo hi; }`, `type -a ls`, `while read line; do …; done < f`, `if
  test -f x; then …; else …; fi`, `echo hi; if true; then …` (all get their row);
  `docker-compose`, `2to3`, `x-y` (no hint); the misses below.
- REPL through agent-tui, the variables inside the command, `echo $HOME` first (the
  temp home): scenario 27's lines, `echo for do done`, `echo '$((1+2))'`, `for f in *;
  do` and `while true; do` alone (each its message and hint, the next prompt comes).
  Session killed; the author's history file unchanged (mtime of 2026-11-18).

The work held. `explain` is one pure module on the error path of `compile_xoxo`,
standard library and `xoxo.syntax` only; it reads the source line, never Python's
message, and its near-miss table keeps valid lines valid. The not-found additions cost
nothing for a name with no operator character. T14.0a found and closed a real lost-^C
window in a script's start (measured before and after), and T14.0b's join made the
fixture's race measurable (59 tests of 5072 left a warm-up running).

Deviations accepted and recorded (A§11):

- T14.1: `function g { … }` compiles, so its hint is the not-found line's (as the
  table says). Spans: the error's own, but the bash word for heredocs, `${#NAME}` and
  `type`. The hints' wording, one line each.
- T14.1: a multi-line `case` keeps the scanner's "unmatched `)`" (only the error line
  is read). Accepted as reported, and taken with bash's other two-line forms by
  T15.0a.
- T14.2: the arithmetic shape exactly as the table says (`7z`, `2to3`, `my-cmd2` none).
- T14.0a: SIGINT stays `SIG_DFL` until `start_session` has returned, for scripts; the
  REPL restores Python's handler before `start_session` (its rc file may create the
  temp dir), so a ^C during the REPL's own xonsh load can still be lost; the REPL then
  starts, which is harmless (A§20).
- T14.0b's commit body says the waits were "under 0.01 s"; its report corrects it (58
  of 59 over 0.01 s). Commits are not amended; recorded here.

Found by the review (fixes in M15):

- Bash's other layout is as common in scripts as `; do`: `for f in *` ⏎ `do` ⏎ `echo
  $f` ⏎ `done` gives "invalid syntax", `if [ -f x ]` ⏎ `then` "Perhaps you forgot a
  comma?" (the message M14 meant to retire), `while read l` ⏎ `do` "expected ':'",
  `case $x in` ⏎ `  fast) ls;;` "unmatched `)`" (T15.0a).
- `echo $(( 1 + 2 ))` (blanks: bash's usual style) gives `1: command not found` and no
  hint; `$(( i + 1 ))` with `i` bound gives "`i` is a Python name", which points away
  from the arithmetic (T15.0b). `$((x * 2))` cannot be helped from the words (`*` is a
  glob): A§20.
- `for (( i=0; i<3; i++ )); do` gives Python's "Maybe you meant '=='"; `select x in a
  b; do` a bare not-found line (the M14 plan named `select`; the table did not) (T15.0c).
- `tests/e2e/test_pty.py`: T14.3's `_typed` copies `_drive`'s loop, and the pty rows
  copy the same temp-home setup three times (T15.0d).
- T14.3 saw 6 ResourceWarnings under `-W default` and left them. The review traced
  them: all from tests (an open `in.xo` in the ^C row, an fd wrapper in the signal
  row, a `Popen(["true"])` never waited in the waitpid compat row) or from xonsh's
  own refusal path (`/dev/null` left open when it refuses two stdin redirections),
  none from `src/` (T15.0e).

Lessons:

- A table of forms planned from one-line examples tests one layout; try each form the
  way scripts write it too (one keyword per line), and with the spacing people use
  (`$(( 1 + 2 ))`).
- A warning seen once under another flag is a finding, not a footnote: trace it in
  the same session.


## M15 — Next (the direction session's)

- [ ] T15.0a M14 review fixes: bash forms over two lines, and a multi-line `case`
- [ ] T15.0b M14 review fixes: `$(( 1 + 2 ))` with blanks gets the arithmetic hint
- [ ] T15.0c M14 review fixes: `for ((…))` and `select`
- [ ] T15.0d M14 review fixes: one pty driver in `tests/e2e/test_pty.py`
- [ ] T15.0e M14 review fixes: ResourceWarnings show, and the six are gone
- [ ] T15.1 Brace expansion (decision 109)

The direction session after this review plans the rest of M15. T15.0a and T15.0c touch
`compiler/bash_forms.py` (do them in this order, one session); T15.0b and T15.0c touch
`runtime/notfound.py` (T15.0c after T15.0b); T15.0d and T15.0e are tests only and
independent. No task touches `syntax/` or a budgeted path: no seeds, `-m perf` in the
last task of the session only. A§11 "Bash forms" holds the rules; its "Left by M14"
paragraph lists these gaps, and each task turns its sentence into "built".

### T15.0a M14 review fixes: bash forms over two lines, and a multi-line `case`

- **Concern**: `compiler.bash_forms.explain` reads only the line that holds the error,
  so bash's other layout keeps Python's message: `for f in *` ⏎ `do` ⏎ `echo $f` ⏎
  `done` ("invalid syntax", at the end of line 1), `if [ -f x ]` ⏎ `then` ⏎ `echo y` ⏎
  `fi` ("invalid syntax. Perhaps you forgot a comma?"), `while read l` ⏎ `do` …
  ("expected ':'"); and `case $x in` ⏎ `  fast) ls;;` ⏎ `esac` keeps the scanner's
  "unmatched `)`" on line 2. At the prompt, `if [ -f x ]` ⏎ alone gets the "comma"
  message too.
- **Files**: `src/xoxo/compiler/bash_forms.py`, `tests/compiler/test_bash_forms.py`,
  `ARCHITECTURE.md` (§11 "Bash forms": the "Left by M14" sentence on two lines and
  `case` becomes built; the table's `for`/`while`/`if`/`case` rows name the layout).
- **Start**: M14 review.
- **Done**:
  1. Next line. When the error's line is a `for NAME in …`, `while …`, `if …` or `elif
     …` header with no top-level header colon (`_header_colon`) and no `; do`/`; then`,
     and the next non-blank line of `error.src` (stripped) is `do`/`then`, or starts
     with `do `/`then ` or `do;`/`then;`: the same message as the one-line row. Hint as
     the one-line row: `for` takes its first command from the rest of the `do` line, or
     `…` when that rest is empty; `while`/`if`/`elif` take the condition of the header
     line (`_condition`). The error's span is kept. Only the one next non-blank line is
     read; a `for`/`while` with `do` farther down is left alone.
  2. `if`/`elif`/`while` alone: a header line whose condition is `[ … ]` or `[[ … ]]`
     (the shape `_condition` already reads: the bracket, a blank, …, a blank, the
     bracket; nothing after it but blanks) with no top-level colon: the `if`/`while`
     row's message and hint, with no `then`/`do` needed (the prompt's case). `if [a,
     b]:`, `if [x]` and `while [ x ] :` stay Python's (a colon, or no blanks inside).
  3. `case` above. When the error's line, stripped, starts with a pattern
     (`_case`'s pattern regex: an optional `(`, a word, `)`), and a line above it in
     `error.src` starts (stripped) with `case WORD in` with no line between them that is
     `esac` (stripped): the `case` row's message, at the error's span, with that line's
     word and this line's pattern as the hint's label. At most 50 lines up.
  4. Rows in `test_bash_forms.py`, two inputs each (a script's top level, and inside a
     block or after another statement): `for f in *` ⏎ `do` ⏎ `  echo $f` ⏎ `done`
     (hint `for f in …: $ …`), `for f in *` ⏎ `do echo $f; done` (hint `for f in …: $
     echo @(f)`), `while read l` ⏎ `do`, `if [ -f x ]` ⏎ `then`, `if grep -q a f` ⏎
     `then`, `if [ -f x ]` alone, `while [[ -n $x ]]` alone, the multi-line `case`.
     Near misses (keep their report): `for f in fs` ⏎ `x = 1` (Python's "expected
     ':'"), `if [a, b]` alone (Python's), `if x` ⏎ `thence()` (Python's: `thence` is
     not `then`), a `print(1))` line under a `case … esac` that is closed above it (the scanner's
     message). The existing rows unchanged.
  5. Every new row once by hand in `xoxo -c` (temp home). Ruff, mypy, the suite.
- **Refs**: A§11 "Bash forms"; T14.1; the M14 review.
- **Pitfalls**: read only `error.src`, never the scanner or Python's message. Do not
  touch `syntax/`. A valid line never reaches `explain`; a wrong hint is worse than
  none, so a look-ahead or look-back that finds anything else returns `error`.

### T15.0b M14 review fixes: `$(( 1 + 2 ))` with blanks gets the arithmetic hint

- **Concern**: `echo $(( 1 + 2 ))` runs a command `1` with arguments `+ 2`, so the
  not-found line says `1: command not found` with no hint; `$(( i + 1 ))` with `i`
  bound says "`i` is a Python name: `@ i` for its value". `runtime.notfound` sees only
  the command's name (`Ops._report_not_found` passes `argv[0]`).
- **Files**: `src/xoxo/runtime/notfound.py`, `src/xoxo/runtime/ops.py`
  (`_report_not_found`), `tests/runtime/test_notfound.py`, `tests/e2e/test_scripts.py`
  (one row), `ARCHITECTURE.md` (§11's `$((…))` row and its "Left by M14" sentence;
  decision 73's row in §17, one clause).
- **Start**: M14 review; before T15.0c.
- **Done**:
  1. `not_found_message(name, namespace, args: Sequence[str] = ())`; `Ops` passes the
     not-found command's `argv[1:]`.
  2. Before every other rule of `_hint`: when one of `args` is exactly `+`, `-` or `%`
     (an operator standing alone, as bash's spacing writes it) and `_is_arithmetic` of
     `" ".join([name, *args])` holds: "arithmetic is Python's: `@(1 + 2)`" with that
     joined text. Nothing else changes (`1+2` keeps its row; `/` stays out).
  3. Rows: `1` `+` `2` → `@(1 + 2)`; `i` `+` `1` with `i` in the namespace → the
     arithmetic hint; `2` `%` `x` with no `x` bound → `@(2 % x)`. Near misses: `foo -1` (no lone operator: none), `nosuch - x` (no number: none),
     `grep -v x` (`-v` is not alone: none), `x` with no args bound (the bare-name hint
     unchanged). One `xoxo -c 'echo $(( 1 + 2 ))'` row: the hint before `exit status
     127`.
  4. Ruff, mypy, the suite.
- **Refs**: A§11 "Bash forms", decision 73, T14.2.
- **Pitfalls**: no change to what runs. No work for a name whose args hold no lone
  operator (the not-found line is on every failed lookup). `$((x * 2))` is out of
  reach (`*` is a glob): do not try.

### T15.0c M14 review fixes: `for ((…))` and `select`

- **Concern**: `for (( i=0; i<3; i++ )); do echo $i; done` gets Python's "invalid
  syntax. Maybe you meant '==' or ':=' instead of '='?"; `select x in a b; do …; done`
  gets `select: command not found` with no hint. The M14 plan named `select`; A§11's
  table has neither.
- **Files**: `src/xoxo/compiler/bash_forms.py`, `src/xoxo/runtime/notfound.py`, their
  two test files, `ARCHITECTURE.md` (§11's table: two rows).
- **Start**: after T15.0a and T15.0b.
- **Done**:
  1. `bash_forms`: a statement starting `for ((` (blanks allowed) whose line has a
     top-level `; do` after the closing `))`, or whose next non-blank line is `do`
     (T15.0a's rule): the `for` row's message, hint `for NAME in range(…): …` with the
     name from `(( NAME=` (else `i`).
  2. `notfound._HINTS["select"]`: "no `select`: print the choices, then `input()`".
  3. Rows (two inputs for the `for ((`; one not-found row), and near misses: `for (x)
     in y: pass` (Python's), a command named `select` bound in the namespace (the
     bare-name rule wins, as for `export`).
  4. Ruff, mypy, the suite; by hand in `xoxo -c` once.
- **Refs**: A§11 "Bash forms".
- **Pitfalls**: as T15.0a.

### T15.0d M14 review fixes: one pty driver in `tests/e2e/test_pty.py`

- **Concern**: T14.3's `_typed` re-implements `_drive`'s loop (wait for a prompt, quiet
  for 0.5 s, answer the cursor request, send the next step) with a quiet-after-^D end,
  and the pty rows build the same temp home (`state`, `temp`, `STATE_VARS`, `HOME`,
  `TMPDIR`, `TERM`) three times.
- **Files**: `tests/e2e/test_pty.py`.
- **Start**: M14 review; independent.
- **Done**:
  1. One `_pty_env(tmp_path) -> tuple[Path, dict[str, str]]` (the home and the env)
     used by every row that builds that env.
  2. `_drive(fd, steps, *, drain_after: float = 0.0) -> str` returns everything shown,
     ANSI removed; with `drain_after` it then reads until the terminal has been quiet
     that long (the `_typed` end). `_typed` becomes `_pty_env`, spawn, `_drive(…,
     drain_after=1.0)` and the cleanup; the atuin row keeps its own wait for `atuin`.
  3. The pty rows pass ten times in a row (a shell loop of `uv run pytest -n 4
     tests/e2e/test_pty.py`), and the suite.
  4. Ruff, mypy.
- **Refs**: the M14 review; Conventions ("When a change does not fit the current
  structure, restructure").
- **Pitfalls**: no change to what a row asserts; no new sleep.

### T15.0e M14 review fixes: ResourceWarnings show, and the six are gone

- **Concern**: Python hides `ResourceWarning` by default, so "no warnings summary"
  says nothing about leaks. Under `-W default::ResourceWarning` the suite shows six:
  `tests/e2e/test_scripts.py` `test_ctrl_c_kills_the_script_with_sigint_and_leaves_no_temp_dir[stdin]`
  (`in.xo` opened and never closed), `test_a_script_killed_by_a_signal_leaves_no_temp_dir[TERM-15]`
  and `[HUP-1]` (`shell.stderr`, a `PIPE`, read and never closed), `tests/backend/test_xonsh_compat.py`
  `test_proc_untraced_waitpid_signature_and_lock` (`subprocess.Popen(["true"])` never
  waited), and two rows of `test_xonsh_refuses_what_the_parser_refuses` (xonsh opens
  `/dev/null` and then refuses the command: xonsh's leak).
- **Files**: `pyproject.toml` (`filterwarnings`), the two test files.
- **Start**: M14 review; independent.
- **Done**:
  1. `filterwarnings` gains `"default::ResourceWarning"`, so a leak shows in the
     warnings summary that every ten-run criterion already forbids. (Not `error`: a
     leak found by the garbage collector is reported away from its test.)
  2. Close the file and `shell.stderr` in the two `test_scripts.py` rows (`with`, or
     in the `finally`), and wait for the `Popen` in the compat row. The two xonsh
     rows: `@pytest.mark.filterwarnings("ignore::ResourceWarning")` with a comment
     naming xonsh's refusal path (it is xonsh's file, not xoxo's; the row is there to
     see xonsh refuse).
  3. The suite: no warnings summary. A ResourceWarning that then shows from `src/`
     (`PYTHONTRACEMALLOC=20` names the opener): stop and report.
  4. Ruff, mypy.
- **Refs**: the M14 review.
- **Pitfalls**: do not filter `ResourceWarning` globally beyond the two xonsh rows.

### T15.1 Brace expansion (decision 109)

- **Concern**: S§5.3's brace expansion (bash's rules, decision 109) replaces the error
  "brace expansion: not implemented yet". The author asked for it on 2026-11-20.
- **Files**: `src/xoxo/syntax/braces.py` (new), `syntax/nodes.py`, `syntax/parser.py`,
  `syntax/scan_u.py`, `compiler/lower_u.py`, `runtime/expand.py`; their tests; docs.
- **Start**: independent of T15.0a–e (they touch neither `syntax/` nor `expand.py`).
- **Design** (A§17 decision 109; stop and report if it does not fit):
  1. Scanner: brace text stays `W_TEXT`; no new token. Drop `_BRACE_PATTERN` and its
     error. The `{ …; }` grouping error at a command start stays.
  2. Nodes: two new `WordPart`s, `Brace(span, alternatives: tuple[tuple[WordPart, ...],
     ...])` and `BraceSeq(span, first, last, step, width)` (or the fields you find
     simplest; the parser validates, the runtime generates). A word-level `has_glob`
     that looks inside alternatives replaces the uses of `Lit.has_glob` on whole words.
  3. `syntax/braces.py`: a pure function from a word's parts to its parts with braces,
     called by `Parser._word` only when an unquoted `Lit` holds `{` (a word without
     `{` costs one `in` test: the parser is on per-keystroke paths). Only `{`, `,`,
     `..`, `}` in unquoted `Lit`s count; quoted `Lit`s, `Var`, `Capture`, `PySubst`
     are opaque and may sit in alternatives. Bash's algorithm: a `{`, its matching `}`
     at its level, the top-level commas; with a comma it is a `Brace`; without, a
     content that is one unquoted text of the form `X..Y` or `X..Y..S` (`[^.]+` each)
     is a `BraceSeq` when valid (integers with an optional `-`; or two letters of the
     same case; `S` a non-zero integer) and an error otherwise ("invalid brace
     sequence", hint: quote it for the literal text); any other `{` is literal and the
     scan goes on after it (`{x{a,b}}` → `{xa} {xb}`); an unmatched `{` or `}` is
     literal. Sub-spans: an unquoted `Lit`'s text is its source slice (check it,
     `_add` merges neighbours). Errors carry the span of the brace.
  4. Parser checks: a `Brace`/`BraceSeq` in the command name: "brace expansion cannot
     be a command name" (as the glob row); in a redirection target (every op, `<<<`
     too): "a redirection target is one word; brace expansion gives several"; the
     value of a `NAME=value` prefix is not brace-parsed (literal, as bash).
  5. Lowering (A§9.4, add the rows): `("brace", alt, alt, …)` where each `alt` is a
     tuple of part tuples, and `("seq", …)`; `_constant` returns None for such words.
  6. Runtime, `expand_word`: first the brace product, left to right, nested, giving
     part lists; in each, merge neighbouring parts of the same kind (`bare`+`bare`,
     `lit`+`lit`) so that tilde sees `{~,/tmp}/x` and `--prefix={~/a,b}`; then the
     existing steps on each list alone, globbing a list only when it holds a glob, and
     concatenate. Sequences: inclusive, direction from X to Y, step `abs(S)`; width:
     when X or Y has a leading zero (`0` then a digit, after an optional `-`), every
     number is zero-padded to the longer of X and Y (`f"{n:0{w}d}"`).
  7. Completion and highlighting: unchanged (brace completion stays later, study
     §4.9). Completion row 52's note becomes "later: brace completion".
- **Done**:
  1. A parse table (`tests/syntax/test_braces.py`, text → parts shown compactly) and
     an expansion table (`tests/runtime/test_expand.py`, parts → words): every example
     of S§5.3, plus `{a,'b,c'}` → `a b,c`, `\{a,b}` and `"{a,b}"` literal, `{a,b`,
     `a}b`, `{}`, `{x}`, `HEAD@{1}`, `find . -exec rm {} \;` unchanged, `{$X,y}`,
     `@(xs){a,b}` (a list value times the alternatives), `~/{a,b}`, `{~,/tmp}/x`,
     `--prefix={~/a,b}`, `{*.py,README}` with no `README` file (`README` passed as
     is), `*.{py,md}` with no `.md` (the no-match error), `{01..10}`, `{10..1..3}`,
     `{-2..2}`, `{-01..1}`, `{a..e}`, `{e..a..2}`; errors `{1..a}`, `{a..zz}`,
     `{a..E}`, `{1..5..0}`; parser error rows for the command name (`{ls,echo} x`),
     `> {a,b}`, `<<< {a,b}`; `X={a,b} env` passes `{a,b}`.
  2. The rows that tested the "not implemented yet" path with a brace
     (`tests/syntax/test_scanner_words.py` `BRACES`, `tests/syntax/test_parser.py`
     row `ls {a,b}`, `tests/test_cli.py`, `tests/e2e/test_scripts.py`,
     `tests/shell/test_execute.py`): the scanner rows expect `W_TEXT`; the others keep
     testing their path (a "not implemented yet" diagnostic, a script error) with
     another construct still unimplemented (`{ a; }` grouping), not deleted.
  3. `uv run xoxo -c 'echo f{,.bak} {1..3} {a,b}{1,2}; x = $(echo {a,b}); print(x)'`
     prints `f f.bak 1 2 3 a1 a2 b1 b2` then `a b`.
  4. Docs: A§7.5's brace bullet, A§9.4's rows and the module list of A§5 (`braces.py`);
     `docs/xonsh.toml` row "Brace expansion" (`xoxo`: "as bash (S§5.3); an invalid
     sequence or a brace in command position is an error", status `mvp`), then
     `uv run python tools/gen_docs.py`; one sentence in `docs/language.md` "Words and
     quotes"; in `docs/differences_from_bash.md` (the author's file) only the `{a,b}`
     row: "same, but `{1..a}`, a brace command name and `*.{py,md}` without a match are
     errors". SPEC §5.3 is written (do not change it; report a contradiction).
  5. Ruff, mypy, the suite, seeds 1–6 (the scanner changed), `-m perf`.
- **Refs**: S§5.1, S§5.3; A§17 decisions 31, 32, 109; A§9.4; `NOTES/2026-11-16_spec-review-fable.md` G8.
- **Pitfalls**: no new token, no completion change; `${` is a `VAR_BRACED` token, never
  a brace; keep the per-word cost nil without `{`; `tests/test_layers.py` import rules
  (`syntax/braces.py` imports only `syntax/`).
