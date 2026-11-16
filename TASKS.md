# xoxo build plan (MVP)

Reference: `ARCHITECTURE.md` (cited as "A§n"). Language: `SPEC.md` (cited as "S§n").
Milestones M1 and M2 are detailed; M3–M7 are outlined and will be detailed after the
previous milestone is built.


## Conventions for implementers

- **Commands** (from the repo root):
  - `uv sync`: create or refresh `.venv`
  - `uv run pytest`: tests (excludes `perf`); `uv run pytest -m perf`: latency budgets
  - `uv run ruff check --fix && uv run ruff format`: lint and format
  - `uv run mypy src`: type check (strict)
  - all four must pass before a commit.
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
- **Tests first-class.** Table-driven, one row per behaviour (A§15). No test may touch
  the user's xonsh or xoxo configuration: the xonsh session fixture sets
  `XONSH_CONFIG_DIR`, `XONSH_DATA_DIR` and `HOME`-independent paths to a temp dir.


## Milestones

| | Milestone | Goal | Exit criteria |
|---|---|---|---|
| M1 | Walking skeleton | The whole pipeline end to end for literal commands and `\|` pipelines. | `uv run xoxo -c 'ls -la \| grep py'` prints the matching lines; the REPL runs the same line; scaffold, lint, types, layers and xonsh compat tests green. |
| M2 | Scanner, input status, completion contexts | The full mode scanner of A§7, `status()` with multiline REPL input, and table-driven `text\|cursor → context` analysis. | Scanner tables, rule-1 property and `status` tables pass; the completion context table (A§13.1, study §3.2) passes for every MVP row; REPL accepts `ls \|⏎ grep py`; analyze ≤ 1 ms p99 on 2 kB. |
| M3 | Unix words, redirections, stdin values | Every U word form and redirection of S§5 runs on xonsh, with temp-file wiring. | SPEC §14 lines that are pure U run in `xoxo -c`; expansion tables pass; `Ops.run` captures and stdin values pass with FakeBackend and real processes. |
| M4 | Completion engine | Candidates in the REPL: commands, paths, env vars, `~user`, carapace arguments, xoxo quoting. | `xoxo --complete` works; Tab works in the REPL; routing, ranking, quoting round-trip and properties pass; budgets F1–F3, F5–F7 met. |
| M5 | Python side | Python statements and blocks, P regions with holes, `$ L`, `?(L)`, `$(L)`, `@(X)`, `$NAME`, `$?`, errors at xoxo positions. | Lowering golden table for these forms; tracebacks and syntax errors point at xoxo spans; Python static completion. |
| M6 | Chains and semantics | Value pipes, `&&`/`\|\|`, `!`, groups, subshells, destination, captures, background, failure and display rules. | All SPEC §14 lines in the MVP run; failure-rule and display tables pass. |
| M7 | Shell complete | History, prompt, rc file, job control polish, error reporting, scripts, release checks. | Manual agent-tui scenarios pass; e2e suite green; CI with perf step green. |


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
- [ ] T2.4 U word parts
- [ ] T2.5 U operators, redirections and captures
- [ ] T2.6 Mode switches between U and P
- [ ] T2.7 Rule-1 property and scanner benchmark
- [ ] T2.8 `status()`
- [ ] T2.9 Multiline REPL input
- [ ] T2.10 Completion contexts for U positions
- [ ] T2.11 Completion contexts for P positions and the full table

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


## M3 — Unix words, redirections, stdin values (outline)

- Parser: every U word part, env assigns, redirections, `|&`, `!`, `@(list)` command
  position (parser accepts `@(…)` only after M5; until then "not implemented yet").
- `runtime.convert` (§8 tables), `runtime.expand` (A§10.2: tilde, `$NAME`, `${…}`, `$?`,
  globbing with `glob.escape` of non-bare parts, `://` rule, errors).
- Lowering of words (`O.word` part kinds, constant fast path), redirections (`O.redir`),
  env assigns (A§9.4).
- `Ops.run` complete: `capture`, `stdin`, `bang`, `|&` as dup, `<<<` via temp file
  (A§10.1); `streams.TempDir`, `temp_path`.
- XonshBackend: every `Redirect` form (A§10.6 table); `RedirectError`.
- Exit: expansion and conversion tables; `Ops.run` capture/stdin tests over FakeBackend
  and real processes; pure-U SPEC §14 lines run in `xoxo -c`; compat test covers each
  redirect tuple form.
- Pitfall: redirect targets must be **paths**, never int fds (E2); `2>` capture appends
  (`2>>`) the same temp file on every command.

## M4 — Completion engine (outline)

- `completion.sources` + shell implementation over session/backend; `FakeSources`.
- Providers: commands (+ statement keywords), paths, env, users; routes table and
  `arg_route` cache (`cd`/`pushd` → dirs, carapace, paths).
- carapace provider (subprocess `export`, JSON, `messages`, `nospace`, timeout marker;
  `carapace --list` at warm-up).
- `rank`, `quoting` (A§13.6) with the hypothesis round-trip test against M3 expansion.
- `engine` (warm-up thread, timeouts, markers), `completion.ptk.XoxoCompleter`, REPL
  hookup (`complete_in_thread=True`), `xoxo --complete TEXT [--cursor N]` JSON.
- Exit: Tab works in the REPL; property tests (runtime independence, no-exec traps,
  stable order); budgets F1–F3, F5–F7 (A§13.8) pass under `-m perf`.

## M5 — Python side (outline)

- Parser: module `PRegion` with holes for U statements and P-embedded forms; `$ L`,
  `?(L)`, `$(L)`, `@(X)`, `$NAME`, `$?`, `@ ` statements.
- `compiler.posmap`, `compiler.prewrite` (A§9.2), `ast.parse` per region, hole
  substitution, position remapping, `SyntaxError` mapping and sentinel stripping.
- Lowering of `$NAME` as `O.env[...]` subscripts, `$?`, `@(X)` parts, `?(L)`/`$ L`
  values, `$(L)` (needs `capture` → `streams.destination` + `runtime.subshell`).
- `compiler.checks`: effect rule, `await`/`yield`/`:=` errors; statement-level P display
  at the interactive top level.
- `shell.errors`: tracebacks trimmed, carets from `co_positions()` (A§11).
- Python static completion provider (A§13.5).
- Exit: golden lowering rows for these forms; position tests (E5 scenario); `@ x = 1`,
  blocks with `$ cmd`, `n = $(git rev-list --count HEAD)` run; Py completion rows pass.

## M6 — Chains and semantics (outline)

- Value pipes `|>` (three function-side forms, free `it`), `<|` (P and U left), `|$ `
  (A§9.3); paren guards; continuation newline rewrite.
- Lists `&&`/`||` with bash precedence and the O-IJ checks; `!`; `@ X` last operand.
- Groups and `O.subshell` with redirections (fd swap triple), `exit` inside.
- Captures `>`, `2>`, `&>` where delivered; `p &`, `?(p &)`, `Job.wait`.
- Failure rules (A§9.5, decision 18): `check` wrapping in scripts/blocks, `text`,
  `capture` raising; display rule (decision 21).
- Exit: all MVP lines of SPEC §14 run in `xoxo -c` (e2e); failure-rule and display
  tables; destination tests with real children.

## M7 — Shell complete (outline)

- History (`FileHistory`, auto-suggest), `config` and `rc.xo`, prompt callable (starship
  example), background job notifications, `$?` for ^C, one-line `CommandError` reports.
- `xoxo FILE` script semantics (`check` everywhere), `--no-rc`, temp dir cleanup.
- README usage; `tests/e2e/README` with the manual agent-tui scenarios (Tab menus,
  ^Z/`fg`, `less`, multiline blocks).
- Exit: manual scenarios pass; full CI green including the perf step.
