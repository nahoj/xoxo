# xoxo build plan

The history of done tasks and milestone reviews is in git. Lessons learned are in `project/skills/`.

Reference: `ARCHITECTURE.md` (cited as "A§n"). Language: `SPEC.md` (cited as "S§n").

## State

- M1–M20 are done and reviewed (M20, the language server, accepted by its review of 2026-11-22, with fixes T21.0a–c).
- Next: M21's fixes T21.0a–c, in one session (each is small; T21.0b and T21.0c both touch `lsp/diagnostics.py`: in that order). M21's scope after them is the direction session's.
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
- **Flaky tests.** A fix for a flaky row is checked by running that row (or its file) in a loop under load, for example `for i in $(seq 20); do uv run tools/test.py -n auto tests/…::row || break; done` with a full `tools/test.py -n auto` started beside it. Repeated full runs on a quiet machine are not an exit criterion: M19's sixteen found nothing, while M18's failure showed only under a load of 16–18 (PO, 2026-11-22). Otherwise one full run, plus the warnings summary check, is enough.
- **Tests first-class.** Table-driven, one row per behaviour (A§15). No test may touch the user's xonsh or xoxo configuration: the autouse session fixture `isolated_home` sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a test starts, and a session check fails the run if the real home's xoxo directories changed.


## Milestones

| | Milestone | Goal | Exit criteria |
|---|---|---|---|
| M18 (met, reviewed 2026-11-22) | atuin through xonsh's events | atuin's own `atuin init xonsh` runs in xoxo; no atuin code in xoxo | T18.1 done; the suite, `-m perf` and 3.13 pass |
| M19 (met, reviewed 2026-11-22) | The M18 fixes, then the package split | T19.0a (the jedi marker row of `test_complete.py` does not depend on the 2 s deadline), T19.0b (a row for the order of `on_ptk_create`'s bindings), T19.0c (the incomplete ^R choice row names its error), T19.0d (the indented code blocks joined by commit 243204e restored). T19.1: `xoxo.shell` split into `xoxo.interpreter` and `xoxo.repl`, no behaviour change. | The T19.0 rows pass; `README.md`'s "A short session" shows one line per command; no `xoxo.shell` left (T19.1 Done 1); ten runs of `tools/test.py -n auto` in a row with no failure and no warnings summary; `-m perf` passes; the suite on 3.13. |
| M20 (met, reviewed 2026-11-22) | A language server | `xoxo-lsp` (stdio, in this repository, extra `lsp`) gives editors xoxo's own highlighting (semantic tokens), diagnostics and completion, from the scanner, the compiler and the completion engine; JetBrains IDEs through LSP4IJ's user-defined server, no plugin. T20.0a first (the M19 review's fix: a command in a block gets the `$ ` hint instead of Python's bare "invalid syntax"). T20.1 designs it and writes T20.2+. | T20.0a's rows pass and `xoxo -c 'for i in range(2): echo hi'` prints the hint; T20.1's section and decisions written, the PO's confirmations listed in STATUS.md; T20.2+ done; a scripted LSP client checks each feature over stdio; the server imports neither `interpreter` nor `repl` (`test_layers.py`); `-m perf` (its new rows included); the suite on 3.13. |

| M21 | The M20 fixes; scope after them: the direction session | T21.0a (a truncated jedi parse cache is cleared and the job retried), T21.0b (the compile error stays in the at-once list while it lies before the edit), T21.0c (a compile check that raises is logged and counts as none) | The T21.0 rows pass; the suite on 3.14 with no warnings summary, the 3.13 suite; `-m perf` (T21.0a touches the jedi provider). |

## Open, waiting on a PO decision

- Bash glob classes that Python's `fnmatch` does not know (found 2026-11-22, decision 134): `[^a]` (fnmatch reads `^` as a member; bash, as `[!a]`) and `[[:alpha:]]` (fnmatch reads the class `[[:alph]` then a `]`) match silently otherwise than in bash. Options: an error with a hint (`[!a]`; spell the class out), or translate them before `glob`.
- `x = f(![a )])`: the `)` ends the `![` without a word and closes `f(`; the error falls on the `]` ("unmatched `]`"). Since decision 134 a `)` inside `{ L }`/`${ L }` is "unexpected `)`" at the `)`; the same for `![` would point at the right character.

## M21

- [x] T21.0a M20 review fixes: a truncated jedi parse cache is cleared and the job retried
- [x] T21.0b M20 review fixes: the compile error stays in the at-once list while it lies before the edit
- [x] T21.0c M20 review fixes: a compile check that raises is logged and counts as no error

### T21.0a M20 review fixes: a truncated jedi parse cache is cleared and the job retried

- **Concern**: jedi's parse cache lives in `cache_directory()` (`$XDG_CACHE_HOME/xoxo/jedi`, `completion/providers/jedi.py`), shared by the REPL and `xoxo-lsp`. parso writes each pickle in place (`parso.cache._save_to_file_system`) and its loader catches only `FileNotFoundError`. A process that exits while its warm-up writes (an editor that stops the server, a REPL closed at once) leaves a truncated file that stays newer than its source, so every later jedi job that reads it raises `pickle.UnpicklingError` ("pickle data was truncated") or `EOFError`, and the engine's marker is `completion failed: UnpicklingError: …` on every request, until the user deletes the file. The M20 review reproduced it: one `.pkl` of 30 kB truncated to 100 bytes, then `"a b".upper().spl` gave no item, 15 requests in a row. T20.5 only hid it from the tests (`private_jedi_cache` in `tests/e2e/test_lsp.py`).
- **Files**: `src/xoxo/completion/providers/jedi.py` (`_Worker._run`), `tests/completion/test_jedi.py` (one new row), `project/ARCHITECTURE.md` §13.9 ("The parse cache on disk": "planned" removed) and §14's jedi row.
- **Start**: first task of M21.
- **Done**:
  1. In `_Worker._run`, when `job()` raises `EOFError` or `pickle.UnpicklingError`, the worker removes `cache_directory()` (`shutil.rmtree(…, ignore_errors=True)`), then runs the same job once more; the second outcome (result or exception) goes to the future as today. Any other exception is reported as today, with no retry. parso's in-memory cache needs nothing: a failed load stores nothing.
  2. Row: in a temp `XDG_CACHE_HOME` (monkeypatch; `cache_directory()` reads it at `_load`, so the row runs in a subprocess, `sys.executable -c`, as the inference row of `tests/e2e/test_complete.py` does since T19.0a, with a 30 s deadline), a first process completes `"a b".upper().spl` (waiting until the answer has `split`, as T19.0a's row waits), every `.pkl` under the directory is truncated to 100 bytes, and a second process gets `split` for the same request, with no `completion failed` marker. The row fails without item 1 (check it by removing the retry).
  3. `private_jedi_cache` in `tests/e2e/test_lsp.py` stays (each test's servers keep their own cache), its docstring says the defect is handled by the worker and the fixture only isolates the tests.
  4. Ruff, mypy, the suite, `-m perf` (the provider is a budgeted path).
- **Refs**: A§13.9, A§20 "From the M20 review"; `parso/cache.py` (`_load_from_file_system`, `_save_to_file_system`), read only.
- **Pitfalls**: do not patch parso to write atomically: a file truncated by an older xoxo, or by a kill, must be recovered too. Do not catch `Exception` for the retry: a job that fails for another reason would run twice. `rmtree` runs on the jedi worker thread, the only one that uses the directory.

### T21.0b M20 review fixes: the compile error stays in the at-once list while it lies before the edit

- **Concern**: decision 126 as built: each `didChange` publishes the scanner's diagnostics at once, which drops the compile error, and the check publishes it again 0.25 s after the last change. A file with one compile error (`print(a b)` on line 1) and the user typing on line 40: the squiggle on line 1 goes off at each keystroke and comes back at each pause. The error's offsets are unchanged when it ends before the first character the change touched, so it can stay in the at-once list.
- **Files**: `src/xoxo/lsp/diagnostics.py`, `src/xoxo/lsp/documents.py` (one field), `src/xoxo/lsp/server.py` (`did_change`), `tests/lsp/test_diagnostics.py`, one row in `tests/e2e/test_lsp.py`, `project/ARCHITECTURE.md` §21 "Diagnostics" ("Planned by the M20 review: T21.0b" becomes the rule), `project/architecture/decisions.md` 126 (one clause).
- **Start**: after T21.0a.
- **Done**:
  1. `Document` gets `compiled: Diagnostic | None = None`: the compile error last published for it. `CheckScheduler._run` sets `current.compiled = compiled` just before it publishes (only when it publishes: a stale check changes nothing).
  2. `lsp.diagnostics.kept(compiled, old, new) -> Diagnostic | None`: `compiled` when it is not None and `compiled.span.end < first`, where `first = len(os.path.commonprefix([old, new]))`; else None. Rows (table): an error at 0–5 and an edit at offset 20 is kept; an edit at offset 5 (the error's end) is not; an edit at offset 2 is not; an empty span at the old text's end, then text appended, is not; `old == new` keeps it; None gives None.
  3. `did_change` takes the document's text before `server.refresh`, then publishes `merged(scanner_diagnostics(scan), kept(document.compiled, old, document.text))` and sets `document.compiled` to that `kept` result; the timer starts as before. `did_open` is unchanged (`compiled` is None then).
  4. e2e row: open `print(a b)\nls\n`, wait for the publication that holds `invalid syntax`; a `didChange` that inserts `x` at line 1, character 2: the first publication after it (version 2) already holds the `invalid syntax` diagnostic at line 0; a second `didChange` that inserts `y` at line 0, character 0: its first publication (version 3) does not, and the one after the check (version 3) does, at line 0, characters 7–10.
  5. Ruff, mypy, the suite.
- **Refs**: A§21 "Diagnostics", decision 126; `tests/e2e/test_lsp.py` (`diagnostics_session`).
- **Pitfalls**: `commonprefix` is linear in the text: 10 kB is a few microseconds, no budget changes (L1 measures the tokens, not this). The scanner's own errors are always the new scan's: only the compile error is kept. Do not shift a kept error's offsets by the edit's length: an error after the edit waits for the check.

### T21.0c M20 review fixes: a compile check that raises is logged and counts as no error

- **Concern**: `compiler.check` raises anything other than `XoxoSyntaxError` (the parser's `RecursionError` at about 200 nested `(` in mode U: `'(' * 200 + ')' * 200`, found by the M20 review; any later compiler bug), so the check's task in `CheckScheduler._run` ends with an exception that asyncio reports only as "Task exception was never retrieved", and the document keeps whatever was published before.
- **Files**: `src/xoxo/lsp/diagnostics.py` (`CheckScheduler._run`), `tests/lsp/test_diagnostics.py`, `project/ARCHITECTURE.md` §21 "Diagnostics" ("planned" removed for T21.0c).
- **Start**: after T21.0b (same function).
- **Done**:
  1. `_run` catches `Exception` around the executor call: one `logging.getLogger(__name__).warning("compile check of %s failed: %s: %s", uri, type(error).__name__, error)` (stderr, A§21 "Package and install"), and the check's result is None; the version test and the publication then run as for a valid file (the scanner's list; T21.0b's `compiled` becomes None).
  2. Row (the `Probe` of `test_diagnostics.py`): `compile_check` monkeypatched to raise `RecursionError`; after `start(URI, 0)` and the wait, `published == [(1, [the scanner's diagnostics of the text])]` and `caplog` has one WARNING record naming `RecursionError`. One row through the real `check` with `'(' * 200 + ')' * 200 + '\n'`: one publication, no exception left on the loop (`loop.set_exception_handler` records none).
  3. Ruff, mypy, the suite. The parser's own limit is not this task (A§20 "From the M20 review": `xoxo FILE` prints the traceback too; left for a syntax task).
- **Refs**: A§21 "Diagnostics", A§20 "From the M20 review".
- **Pitfalls**: catch `Exception`, not `BaseException` (`CancelledError` must cancel the task at shutdown). Log the error's type and message, not a traceback per keystroke.

## M20

- [x] T20.0a M19 review fixes: a command in a block gets the `$ ` hint instead of Python's bare "invalid syntax"
- [x] T20.1 Design: the language server
- [x] T20.2 The `lsp` extra, `xoxo-lsp` and its layers
- [x] T20.3 Positions and semantic tokens
- [x] T20.4 Diagnostics
- [x] T20.5 Completion with `EditorSources`
- [x] T20.6 `../docs/xoxo-lsp.md`, and M20's end

### T20.0a M19 review fixes: a command in a block gets the `$ ` hint instead of Python's bare "invalid syntax"

- **Concern**: inside a block the default mode is P (S§2), so a command needs `$ `. When the command is also a Python expression statement, the effect rule says so: `for i in range(2): ls -la` gives "an expression statement must be a call" and "hint: prefix with `$ ` to run it as a command" (`compiler/checks.py`). When it is not valid Python, the user gets Python's message alone: the M19 review typed `for i in range(2): echo hi`, `for i in range(2): echo $HOME` and `for i in range(2): git status` with `xoxo -c`, in a script with the body on its own line, and at the REPL, and each gave `xoxo: invalid syntax` with the carets on the second word and no hint. It is the first mistake of anyone who writes a loop around a command, and the hint that fixes it already exists.
- **Files**: `src/xoxo/compiler/bash_forms.py` (`explain` and one new recogniser), `src/xoxo/compiler/checks.py` (only to share the hint's text), `tests/compiler/test_bash_forms.py`, one row in `tests/e2e/test_scripts.py`, `project/ARCHITECTURE.md` §9.5 "Effect rule" (drop "(T20.0a, planned)").
- **Start**: after T19.1 (both touch `tests/e2e/test_scripts.py`; the rename goes first, in a clean tree); before T20.1.
- **Done**:
  1. `explain` tries the new recogniser after the bash forms (`_anchored`, `_statement`, `_case_pattern_line`), so a bash form keeps its own message. It matches when all of these hold:
     - the diagnostic's message starts with `invalid syntax` (Python's, including "invalid syntax. Perhaps you forgot a comma?"), and no other message;
     - on the error's line, a statement start is followed by a command-like word W (`[\w./~+-]+`, not one of the fixed keywords of S§2: `syntax/keywords.py`), and either (a) W is followed by a blank and the text from W's end to the error's column holds only blanks and the same characters `[\w./~+-]` (no `=`, bracket, `,`, `:` or quote before the error), or (b) the error's column is the statement start itself and W starts with `./`, `../`, `~/` or `/` (a program's path). Python puts the error on a later word when the first ones are an expression: `grep -r foo .` at `foo`, `mkdir -p out` at `out`, `cd ..` at the second dot, `./run.sh x` at the first `.` (checked by the M19 review). A statement start is the line's first non-blank character, the word after a top-level `;` (`_starts`), or the word after a top-level `:` followed by a blank when the line's first word is a compound header or clause word (`if elif else for while with try except finally def class async match case`);
     - the source before the line has no unclosed bracket outside quotes (a small helper that counts depth with `_top_level`'s quote rules), and the previous line does not end with a backslash: `f(a,` then `  b c)` is a continuation line, not a statement start.
  2. When it matches, the error keeps its span and its message, and gets the hint "prefix with `$ ` to run it as a command": one constant shared with `checks.py`, not a second copy of the string.
  3. Rows in `test_bash_forms.py`, through `compile_xoxo` like the file's other rows. With the hint: `for i in range(2): echo hi`; `for i in range(2):` then `    echo $HOME`; `if x:` then `    git status`; `def f():` then `    apt-get install x`; `@@` then `echo hi` (a P top level); `for i in range(2): a = 1; cd ..`; `for d in ds: grep -r foo .`; `for d in ds: rm -rf build`; `for d in ds: ./run.sh x`. Python's message and no hint: `x = foo bar`; `print(a b)`; `f(a,` then `  b c)`; `d = {1: foo bar}`; `lambda: foo bar` (`lambda` is not a header word). A bash form keeps its row: `for f in *; do echo $f; done` still gives the `for … do … done` message.
  4. One e2e row: `xoxo -c 'for i in range(2): echo hi'` exits 1, and its stderr holds `invalid syntax` and ``hint: prefix with `$ ` to run it as a command``.
  5. Ruff, mypy, the suite, seeds 1–6 (the rows go through the compiler), the 3.13 suite. `explain` runs only on the error path, so `-m perf` is not required.
- **Refs**: S§2 ("The default mode is U at top level and P inside a block"; "Statements without effect"), A§9.5 (effect rule), A§11 "Bash forms" (`explain`: pure, standard library only), `src/xoxo/compiler/checks.py`.
- **Pitfalls**: only what is printed changes, never what runs, as in M14: no SPEC change, no decision. Do not look the word up on `$PATH` or in aliases: `explain` is pure, and two words side by side are never valid Python, so the hint is right whether or not the word is a command. The scanner, `status()` and highlighting are untouched: the line is valid xoxo text until Python compiles it.

### T20.1 Design: the language server

- **Concern**: the PO's decisions of 2026-11-22, made in a conversation with the orchestrator; this task records them as decision 123 (122 went to the pre-commit hook during T19.1). Editor support goes through a language server, and nothing else for now: no editor plugin, no TextMate grammar, no tree-sitter grammar (A§20's tree-sitter bullet stays a future item for Neovim, Helix and Zed). The reasons:
  - the server reuses the scanner, the compiler and the completion engine, so its highlighting and its errors are exactly those of the REPL and the compiler, with no second grammar;
  - as far as the orchestrator knows, JetBrains IDEs do not use tree-sitter grammars for third-party languages, and LSP4IJ (Red Hat, in every JetBrains IDE including Community) runs a user-defined server without a plugin;
  - the same server works in VS Code, Neovim and Helix.

  The PO maintains a xonsh plugin for JetBrains that combines a TextMate grammar with xonsh-language-server through LSP4IJ (`../../xonsh-tooling/xonsh-jetbrains`), so the client side is known. This task is a design session: it writes the architecture section and the implementation tasks, and no code.
- **Settled (do not reopen)**:
  - Same repository, same distribution: a `src/xoxo/lsp/` package, an optional dependency group `[project.optional-dependencies] lsp = ["pygls…"]`, and a console script `xoxo-lsp` over stdio, installed with `uv tool install 'xoxo[lsp]'`. pygls is imported only in `xoxo.lsp`, so the shell's startup (F5) does not change and a user without the extra does not get pygls. Why not a separate repository: the server calls internal modules (`syntax.highlight`, `compiler.posmap`, `completion.engine`, `completion.shadow`) that change every milestone. A separate repository would freeze them into a versioned public API, and the server must read exactly the language of the installed xoxo.
  - Layers: `xoxo.lsp` may import `syntax`, `compiler`, `completion`, `runtime.types`, `runtime.at_session`, `config` and pygls/lsprotocol. It never imports `interpreter`, `repl`, the rest of `runtime`, xonsh or prompt_toolkit, and nothing imports `xoxo.lsp`. The server never runs user code: completion's P2 applies to the whole server. `tests/test_layers.py` gets rows for this.
  - Semantic tokens are on by default, built from `syntax.highlight.spans`. xonsh-language-server has them off because an editor grammar already colours the file; here they are the only colouring.
  - The reference implementation to read is `../../xonsh-tooling/xonsh-language-server` (MIT): a pygls server, `jedi_backend.py`, `lsp_proxy_backend.py` (a proxy to pyright or ty), the semantic token legend and encoding in `server.py`, and the xonsh→Python column mapping in `preprocessing.py`. Its tree-sitter parts (`parser.py`, `preprocessing.py`, `diagnostics.py`) have their equivalents in xoxo: the scanner, and `compiler` with `posmap`. Decide what is taken from it, with attribution if code is copied, and what is written anew.
- **To decide** (in the A§ section, one decision row each, marked "Confirm" where the PO must look):
  1. The first milestone's features. Proposed:
     - `initialize` and its capabilities;
     - document sync, full or incremental (with `ScanCache`);
     - semantic tokens, full first (delta later?), with a legend that maps each `syntax.highlight` class (`u.command`, `p.keyword`, `sigil`, `form`, `pipe`, `error`, …) to standard LSP token types and modifiers, so that the default themes of IntelliJ and VS Code colour them sensibly;
     - diagnostics: the scanner's (live) and the compile errors (`parse`, `lower_module`, `compile`, never exec), with their xoxo spans;
     - completion through `completion.engine`.

     Later: hover, definition and references through jedi on the shadow Python (this needs the whole file as context: A§20, decision 96 (c)), document symbols, signature help.
  2. `Sources` without a session. The REPL's `SessionSources` reads a live session (aliases, functions, the namespace, xonsh's environment). The server has no session and must not build one, since that would run the rc file. Decide what it offers for:
     - commands: `PATH` and xoxo's builtins;
     - environment variable names: the server's own environment? The user's login environment can differ from the IDE's;
     - namespace names: the file's own top-level names, from the compiler's AST?;
     - users;
     - carapace: it spawns processes; is that allowed? It runs completers, not user code;
     - jedi.
  3. Positions: LSP counts UTF-16 code units by default (`positionEncoding` can negotiate `utf-8` or `utf-32`), while `SourceFile` has offsets and UTF-8 columns. Decide where the conversion lives.
  4. Which files: `.xo`, `rc.xo`, and a script with a `#!/usr/bin/env xoxo` shebang and no extension (the client picks the language: say what LSP4IJ's mapping needs). The scanner reads a file's default mode (`@@` on the first line, OPEN-F) as it does today.
  5. Threads and latency: pygls's event loop against the scanner (synchronous, about 1 µs per character) and jedi (slow, cannot be cancelled, in its own worker today, A§13.9); debouncing diagnostics; which budgets apply (semantic tokens of a 10 kB file; F2 for completion?) and the new `-m perf` rows.
  6. Tests: in-process tests (pygls's test utilities, or `lsprotocol` messages sent through the server's handlers), plus one e2e row that starts `xoxo-lsp` over stdio and sends `initialize`, `didOpen`, `semanticTokens/full`, `completion` and `shutdown`. Also how the extra is installed in the dev environment (an `lsp` dependency group included in `dev`?), so that the suite always covers the server.
  7. User documentation: a `../docs/xoxo-lsp.md` page, tagged `[agent]`: installation, LSP4IJ's settings for a user-defined server (command `xoxo-lsp`, file name patterns, language id), and a few lines each for VS Code, Neovim and Helix.
- **Files**: `project/ARCHITECTURE.md`: a new section (the design picks its number), the §5.1–§5.3 rows for `xoxo.lsp`, and §20, where the tree-sitter bullet says it waits for editors without LSP support; `project/architecture/decisions.md` (123 and the design's decisions); `project/TASKS.md` (T20.2 and later, in this file's format, with Done rows, sized for sessions of 2–4 tasks); `project/STATUS.md` (what the PO must confirm).
- **Start**: after T19.1, since the layers it names come from T19.1.
- **Done**: the section, the decisions and the tasks are written; nothing changes in `src/`. Everything the PO must confirm is listed in STATUS.md. Tasks that do not depend on a confirmation are startable.
- **Refs**: this task's text; `project/notes/2026-11-16_completion-study.md` §3.3 (why a hand-written scanner rather than tree-sitter); A§12.1 (the highlighting classes); A§13 (completion, P2, jedi); A§20; the LSP 3.17 specification (semantic tokens, `positionEncoding`); LSP4IJ's `docs/UserDefinedLanguageServer.md` (`../../xonsh-tooling/lsp4ij`).
- **Pitfalls**: do not design an IntelliJ plugin, a TextMate grammar or a tree-sitter grammar (the PO's decision). The server must not import `xoxo.interpreter`, not even just for `SessionSources`: that path starts xonsh and runs the rc file.
- **Outcome** (2026-11-22): `project/notes/2026-11-22_language-server-design.md`, A§21, decisions 123–132 (124, 125, 127 for the PO, light), T20.2–T20.6 below. No SPEC change: the server reads the language as `xoxo FILE` does.

### T20.2 The `lsp` extra, `xoxo-lsp` and its layers

- **Concern**: decisions 123 and 131 (A§21 "Package and install", "Layers"): the package, the extra, the console script, a server that answers `initialize` and keeps the open documents, and the import rules. Nothing that reads the documents yet.
- **Files**: `pyproject.toml` (`[project.optional-dependencies] lsp`, `[project.scripts] xoxo-lsp`, `"xoxo[lsp]"` in the `dev` group), `uv.lock` (`uv lock`), `src/xoxo/lsp/__init__.py`, `__main__.py`, `server.py`, `documents.py`, `tests/test_layers.py`, `tests/lsp/__init__.py`, `tests/e2e/test_lsp.py` (new), `project/ARCHITECTURE.md` (§5.1, §5.2, §5.3, §16, §21: "planned" becomes "built" for what this task builds).
- **Start**: after T20.1; first task of M20's build.
- **Done**:
  1. `lsp = ["pygls>=2.1,<3"]`; `xoxo-lsp = "xoxo.lsp.__main__:run"`; the `dev` group gains `"xoxo[lsp]"` (uv accepts the self-reference: T20.1 checked it on a scratch project); `uv lock`, then `uv sync` installs pygls 2.1.x. `uv run mypy src` passes in strict mode over the new modules (pygls and lsprotocol ship `py.typed`; an override like jedi's only if mypy cannot read them, with the reason in a comment).
  2. `xoxo/lsp/__init__.py` holds a docstring and imports nothing. `run()` imports pygls inside a `try`; on `ImportError` it prints `xoxo-lsp: the language server needs the lsp extra: uv tool install 'xoxo[lsp]'` on stderr and exits 1. `--version` prints `xoxo-lsp <xoxo.__version__>`; `--stdio` is accepted and changes nothing; any other argument is argparse's usage error (status 2). Then `server.start_io()`. `python -m xoxo.lsp` runs `run()` too.
  3. `lsp.server`: `XoxoLanguageServer(LanguageServer)`, name `xoxo-lsp`, version `xoxo.__version__`, text sync incremental; `didOpen`, `didChange`, `didClose` keep a `Document(uri, name, text, version)` per URI (`lsp.documents`; `name` is the URI's path for `file:`, else the URI; the text is pygls's `document.source` after each change). `logging` at WARNING on stderr. Nothing writes to stdout.
  4. `tests/test_layers.py`: `INTERNAL["xoxo.lsp"]` = `xoxo.lsp`, `xoxo.syntax`, `xoxo.compiler`, `xoxo.completion`, `xoxo.runtime.types`, `xoxo.runtime.at_session`, `xoxo.config`; `THIRD_PARTY` entries `pygls` and `lsprotocol` → `("xoxo.lsp",)`; a rule that no module outside `xoxo.lsp` imports it (`RESTRICTED`, or the file's own way if its matching is by exact name); `xoxo.lsp.positions` and `xoxo.lsp.tokens` import no third-party module. `BAD_MODULES` rows: `lsp.server` importing `xoxo.interpreter.startup`, `xoxo.repl.loop`, `xoxo.runtime.ops`, `xonsh`, `prompt_toolkit` (each a violation); `completion.engine` importing `xoxo.lsp.server` (a violation); `lsp.server` importing `pygls` (none).
  5. `tests/e2e/test_lsp.py` (pygls's `LanguageClient` under `asyncio.run`, no pytest-asyncio): start the server with `sys.executable -m xoxo.lsp`; `initialize` with a client that offers only utf-16 gives `positionEncoding` utf-16, `serverInfo.name` `xoxo-lsp` and incremental sync; with `["utf-8", "utf-16"]` it gives utf-8; `shutdown` then `exit`, and the process ends with status 0 within 5 s. One row: `run()` without pygls (a subprocess `-c` that sets `sys.modules["pygls"] = None` before calling it) prints the line and exits 1.
  6. Ruff, mypy, the suite.
- **Refs**: A§21, A§5, A§16; the T20.1 note §Q8 and its probe (`start_io`, `initialize_async`, `shutdown_async`); `../../xonsh-tooling/xonsh-language-server/src/xonsh_lsp/server.py` (`main`, read only).
- **Pitfalls**: pygls's server exits on `exit`; a row that does not send it leaves a process: stop the client in a `finally`. A test module that imports pygls at the top fails the whole collection when the extra is missing; the `dev` group makes that a broken setup, which should fail loudly, so no `importorskip`.

### T20.3 Positions and semantic tokens

- **Concern**: decisions 125 and 128 (A§21 "Positions", "Semantic tokens"): offsets ↔ LSP positions in the negotiated encoding, the legend, and `textDocument/semanticTokens/full`.
- **Files**: `src/xoxo/lsp/positions.py`, `tokens.py`, `documents.py` (the scan), `server.py` (the feature); `tests/lsp/test_positions.py`, `test_tokens.py`, `test_lsp_perf.py` (new); one row in `tests/e2e/test_lsp.py`; `project/ARCHITECTURE.md` §13.8 and §21.
- **Start**: after T20.2.
- **Done**:
  1. `lsp.positions` (stdlib and `syntax.source` only): `Encoding` (`UTF8`, `UTF16`, `UTF32`, from LSP's strings), `units(text, enc)`, `to_position(src, offset, enc) -> tuple[int, int]` (0-based line), `to_offset(src, line, character, enc) -> int` (a character past the line's end clamps to it; a line past the last gives the text's end; a character inside a surrogate pair or a UTF-8 sequence gives that character's offset). Lines split at `\n` only. Rows: ASCII, `é`, `𝄞` (2 UTF-16 units, 4 UTF-8 bytes), `a\r\nb` (the `\r` is a character of line 0), `a\x0cb` (one line), the end of the text, an empty text. A Hypothesis property over texts of those characters: `to_offset(to_position(o)) == o` for every offset and encoding.
  2. `lsp.tokens` (stdlib, `syntax.highlight`, `positions`): `TOKEN_TYPES`, `TOKEN_MODIFIERS`, `CLASSES` and `UNMAPPED` as A§21's list; `encode(src, styled, enc) -> list[int]`: tokens sorted, split at line ends, zero-length pieces dropped, delta-encoded (line, start, length, type index, modifier bits). Rows: every class that `spans` gives over `tests.cases.mixed_text(20_000)` is in `CLASSES` or `UNMAPPED`, and `UNMAPPED` is exactly `{"u.word", "p.name", "error"}`; `ls -la | grep py # c` decodes to the commands, `|` and the comment with their columns; a triple-quoted string over three lines gives three tokens; `é𝄞 'hi'` gives the string at UTF-16 column 4 (UTF-8: 7) with length 4.
  3. `Document.scan()`: `ScanCache.scan(text)` on its own cache, once per version (kept with the version). The server registers `textDocument/semanticTokens/full` with the legend (`full` true, `range` false, no `delta`) and answers `encode` of `spans(text, scan)`.
  4. e2e row: `didOpen` of a three-line file, then `semanticTokens/full`: the data equal `encode` of the same text in process; after a `didChange` (an incremental edit), the data of the new text.
  5. `tests/lsp/test_lsp_perf.py` (marker `perf`): L1, 10 kB of `mixed_text` in a `Document`, one-character edit at the end, the tokens' function ≤ 20 ms p95; L1b, a new `Document` of the same text, ≤ 40 ms p95 (the project's 3× thresholds as in the other perf files). A§13.8 gets the measured medians.
  6. Ruff, mypy, the suite, `-m perf`. Seeds are not needed (the scanner does not change).
- **Refs**: A§21, A§12.1, A§13.8; LSP 3.17 "Semantic Tokens" and `PositionEncodingKind`; the T20.1 note's appendix (the costs, the UTF-16 probe).
- **Pitfalls**: `SourceFile.line_col` gives 1-based lines. Do not use pygls's `offset_at_position` or `PositionCodec` on the document (A§21 says why); the negotiated encoding is in `server.server_capabilities.position_encoding` (check the attribute in pygls 2.1). The token handler runs on the loop: keep it free of imports of `completion` (F5 has no LSP equivalent, but the first request should not pay jedi's import).

### T20.4 Diagnostics

- **Concern**: decision 126 (A§21 "Diagnostics"): the scanner's diagnostics at each change, the compile check debounced in a thread, published for the current version only.
- **Files**: `src/xoxo/compiler/__init__.py` (`check`), `src/xoxo/lsp/diagnostics.py`, `server.py`; `tests/compiler/test_check.py` (new), `tests/lsp/test_diagnostics.py` (new); rows in `tests/e2e/test_lsp.py`; `project/ARCHITECTURE.md` §5.3, §21.
- **Start**: after T20.3 (it uses `Document.scan` and `lsp.positions`).
- **Done**:
  1. `compiler.check(src) -> XoxoSyntaxError | None`: what `compile_xoxo(src, interactive=False)` raises (`explain`'s hints included), with no `linecache` entry and nothing in `_SOURCES`. `compile_xoxo` and `check` share one function that returns the code object, so the two cannot drift. Rows: a valid file gives None; `ls >` gives "`>` needs a target"; `for f in *; do echo $f; done` gives `explain`'s message; `return 1` at the top level gives `compile()`'s error at its line; `for i in range(2): echo hi` gives the T20.0a hint; after `check`, `linecache.cache` has no entry for the name and `source_of(name)` is None.
  2. `lsp.diagnostics`: `scanner_diagnostics(result) -> list[Diagnostic]`; `merged(scanner, compiled)`: the compile error is added unless a scanner diagnostic has its span and message. The server makes each an LSP `Diagnostic`: range from `lsp.positions`, severity Error, source `xoxo`, message with `\nhint: …` when there is a hint.
  3. Server: `didOpen` publishes the scanner's diagnostics and starts the compile check at once; `didChange` publishes the scanner's at once and (re)starts a 0.25 s timer for the check; `didSave` starts the check at once; the check runs in pygls's thread pool and its list is published only if the document's version is the one it checked; `didClose` cancels the timer and publishes an empty list. The delay is a module constant that tests can lower.
  4. Rows (in process, the publishing function replaced by a list): two changes 0.1 s apart start one check; a check of version 3 that ends after a change to version 4 publishes nothing; `merged` drops the duplicate of the scanner's first error.
  5. e2e rows: open `ls >` ⏎: one diagnostic, line 0, characters 3–4, "`>` needs a target"; open `for i in range(2): echo hi`: after the check, one diagnostic whose message holds the hint's text (wait for the notification with a timeout of 10 s); a `didChange` to `for i in range(2): $ echo hi`: an empty list.
  6. Ruff, mypy, the suite.
- **Refs**: A§21, A§11, A§9.1; `src/xoxo/compiler/__init__.py`; T14.1, T20.0a (`explain`).
- **Pitfalls**: never `exec`. A span may be empty or at the very end of the text (`to_position` of `len(text)` is valid). The timer lives on the loop (`asyncio`), the check in the pool: hand the result back to the loop to publish (pygls's notification methods are not documented as thread-safe).

### T20.5 Completion with `EditorSources`

- **Concern**: decisions 127 and 130 (A§21 "Completion", "`EditorSources`", "Threads and latency"): `textDocument/completion` through `completion.engine`, over a `Sources` with no session.
- **Files**: `src/xoxo/lsp/sources.py`, `items.py`, `documents.py` (the engine and its cache), `server.py`; `tests/lsp/test_sources.py`, `test_items.py` (new), `test_lsp_perf.py` (L2); rows in `tests/e2e/test_lsp.py`; `project/ARCHITECTURE.md` §13.8, §21.
- **Start**: after T20.4 (both change `server.py`).
- **Done**:
  1. `EditorSources(root: str | None, environ: Mapping[str, str] = os.environ)` as A§21's list. `SESSION_COMMANDS`: the 33 names of the T20.1 note's appendix, a `frozenset`. The `$PATH` index is kept with the `$PATH` string and each directory's mtime, and rebuilt when one changes.
  2. Rows: an executable in a temp directory on `PATH` is a command, a non-executable file is not; a new executable shows after its directory's mtime changes; `SESSION_COMMANDS` equals the `alias` names of `start_session(interactive=False, rc=False).backend.command_names()` (the test imports `xoxo.interpreter`, the module does not; the failure message says to update the constant); `env_is_sequence` is true for `PATH`, `XDG_DATA_DIRS`, `MANPATH`, false for `HOME` and `JUPYTER_PLATFORM_DIRS`; `namespace()` is empty; `cwd()` for a document inside a workspace folder, outside every folder, and with no file path.
  3. `lsp.items.to_items(completions, src, cursor, enc)` as A§21 (label, `textEdit`, `filterText`, `sortText` five digits, `detail`; an item whose range crosses a line or leaves out the cursor is dropped). Rows: a plain name; a quoted path (`cd my⇥` with `my dir/`: the edit replaces `my` with `'my dir/'`); a brace alternative (the range is the alternative only); a multi-line range dropped.
  4. Server: `completionProvider` with the trigger characters `.`, `/`, `$`; the handler in `@server.thread()`, behind one lock; a document whose version moved while waiting gives an empty list with `isIncomplete` true; each marker is sent with `window/logMessage` (type Log). After `initialized`, `Engine.warm_up()` in a daemon thread named `xoxo-lsp-warm`. `initializationOptions` `carapace` and `jedi` (booleans) set `config.carapace` and `config.jedi`; other keys are ignored.
  5. e2e rows (the server's `PATH` holds a temp directory with an executable `xoxo-lsp-probe`; `carapace` false unless the row needs it): `xoxo-lsp-pr` at the end of a line gives `xoxo-lsp-probe`; `echo $HO` gives `HOME`; `$(ls).spl` gives `split` (the static path); `import o` gives `os`; `"a b".upper().spl` gives `split` through jedi (the row asks again until the log has no `python: jedi timed out` for its request, up to 30 s, as T19.0a's deadline does); `json.du` after `import json` gives no item and a log message naming "`json` is not defined".
  6. A subprocess row: import `xoxo.lsp.server`, build a `Document`, run its tokens, `compiler.check`, a completion of `ls -` (carapace off) and of `"a".upper().spl` (jedi, waited for), then assert that none of `xonsh`, `prompt_toolkit`, `xoxo.interpreter`, `xoxo.repl`, `xoxo.runtime.xonsh_backend` is in `sys.modules`.
  7. L2 in `tests/lsp/test_lsp_perf.py`: through the handler's function, cursor at the end of a 10 kB `mixed_text` document followed by a command name with a prefix, with F2's synthetic 5k command index given to `EditorSources` (a temp `PATH` directory, or the F2 rows' fake index if `EditorSources` takes one): ≤ 30 ms p95. A§13.8 gets the measured median.
  8. Ruff, mypy, the suite, `-m perf`.
- **Refs**: A§21, A§13.2–§13.9; `src/xoxo/interpreter/sources.py` (the session's `Sources`, for comparison); `tests/completion/` (F2's fixtures, the fake carapace).
- **Pitfalls**: `config` is a process global: in-process rows restore `carapace` and `jedi`. `tests/conftest.py` drains jedi after each test (A§13.9); a server subprocess has its own jedi and needs no drain, only its `exit`. carapace on a developer machine answers real completers: e2e rows set it off unless they use `tests/completion/fake_carapace.py`.

### T20.6 `../docs/xoxo-lsp.md`, and M20's end

- **Concern**: decision 132: the user's page, and the milestone's closing runs.
- **Files**: `../docs/xoxo-lsp.md` (new), `docs/README.md` (one line), `README.md` (one install line), `docs/differences_from_xonsh.toml` (one row) and the generated pages (`uv run python tools/gen_docs.py`), `project/ARCHITECTURE.md` §21 ("planned" removed), `project/STATUS.md`.
- **Start**: after T20.5 (the page describes what is built).
- **Done**:
  1. `../docs/xoxo-lsp.md`, one `[agent]` tag per section, the PO's two Markdown rules (no wide tables, no hard wrap): install (`uv tool install 'xoxo[lsp]'`, `xoxo-lsp --version`); JetBrains with LSP4IJ (a user-defined server: command `xoxo-lsp`; Mappings, file name pattern `*.xo`, language id `xoxo`; a script without an extension by its name; the colours in `Editor / Color Scheme / Language Server`; A§21's class list as a bullet list); VS Code (it starts a server only from an extension; xoxo has none, decision 123); Neovim (`vim.filetype.add` for `.xo` and the `xoxo` shebang, `vim.lsp.config` and `vim.lsp.enable` of 0.11); Helix (`languages.toml`: `[language-server.xoxo-lsp]`, `[[language]]` with `file-types = ["xo"]`, `shebangs = ["xoxo"]`; whether the current Helix release asks for semantic tokens, from its documentation, and if not, that Helix shows no colours for xoxo); what the server does not know (the rc file and its aliases, the shell's environment: it has the editor's, the names a file defines); the two initialization options.
  2. The Neovim and Helix snippets are run when the tools are installed (`nvim --headless` with the snippet and a `.xo` file, `:lua print(#vim.lsp.get_clients())` after a second; `hx --health xoxo`); else the commit message says they were not run. LSP4IJ is the PO's by hand (STATUS).
  3. The `docs/differences_from_xonsh.toml` row (domain `shell`): xonsh's editor support is the third-party xonsh-language-server, with a TextMate grammar or tree-sitter for colours; xoxo's is `xoxo-lsp`, in its own distribution, colouring through semantic tokens; reasons `intent`, decisions 123–125. `gen_docs.py` written pages; `tests/test_docs.py` passes (links, rows).
  4. M20's end: `tools/test.py -n auto` on 3.14 (no warnings summary), `-m perf` with L1, L1b and L2, the 3.13 suite in the sandbox (`.venv-py313` gets pygls through the `dev` group). The commit message gives the counts.
- **Refs**: A§21, A§16.1; LSP4IJ's `docs/UserDefinedLanguageServer.md`; the PO's `xonsh-jetbrains` `plugin.xml` (its mapping of `*.xsh`); AGENTS.md (documentation format).
- **Pitfalls**: do not write VS Code or IntelliJ settings that were not tried as if they were; say what was checked. Do not run `tools/unwrap_md.py` (STATUS: it joins indented code blocks).

## M19

- [x] T19.0a M18 review fixes: the jedi marker row of `test_complete.py` does not depend on the 2 s deadline
- [x] T19.0b M18 review fixes: a row for the order of the bindings `on_ptk_create` handlers add
- [x] T19.0c M18 review fixes: the incomplete ^R choice row names its error
- [x] T19.0d M18 review fixes: the indented code blocks that `unwrap markdown paragraphs` joined are restored
- [x] T19.1 `shell` becomes `interpreter`, and the REPL moves to `repl`

### T19.0a M18 review fixes: the jedi marker row of `test_complete.py` does not depend on the 2 s deadline

- **Concern**: `tests/e2e/test_complete.py::test_an_expression_that_needs_inference_is_its_shadow` failed in both of the review's first two runs of `tools/test.py -n auto` on 3.14 (load average 16–18 on 8 cores, an IDE indexing beside the suite), with `['python: jedi timed out'] != ['python: `f` cannot be inferred']`; alone it passes (0.9 s) and `xoxo --complete '@ f($(ls)).na'` answers in 0.8 s. The row starts `python -m xoxo --complete`, a fresh process whose jedi is cold, under `config.completion_timeout` (2.0 s): under load the answer comes late and the marker is the timed-out one. Same class as T17.0g, which an in-process `monkeypatch` could fix; here the deadline is in a child process.
- **Files**: `tests/e2e/test_complete.py` only.
- **Start**: M18 review; independent.
- **Done**:
  1. The row's marker check runs with a 30 s deadline, the context check as today. The way: the `complete` fixture's `run` takes an optional `timeout: float | None`; when given, it runs `python -c "import sys; from xoxo.config import config; config.completion_timeout = float(sys.argv[1]); from xoxo.cli import main; sys.exit(main(sys.argv[2:]))" 30 --complete TEXT …` instead of `python -m xoxo …` (same env, cwd and 60 s subprocess timeout). No product change: no new option or variable in `src/`.
  2. The row asserts `"python: jedi timed out" not in document["markers"]` before the marker equality, with the message "jedi did not answer in 30 s", as T17.0g's row does.
  3. Check the other `test_complete.py` rows whose markers come from jedi (grep `python:` in the file) and give them the same `timeout` when they assert an inference result; a row about the timed-out marker itself keeps the default.
  4. Ruff, mypy; `tools/test.py -n auto` five times in a row with a load beside it (`uv run tools/test.py -n auto` started twice at once is enough), the row passing every time; the commit message gives the counts.
- **Refs**: T17.0g (`tests/completion/test_jedi_compat.py`), A§13.9, `src/xoxo/completion/providers/jedi.py` (`TIMED_OUT`).
- **Pitfalls**: `-c` with `cli.main` skips `__main__.py`'s SIGINT setup, which this row does not need. Do not raise `config.completion_timeout`'s default: F4's budget and the marker depend on it.

### T19.0b M18 review fixes: a row for the order of the bindings `on_ptk_create` handlers add

- **Concern**: T18.1's Done 3 says the bindings a handler adds come after xoxo's own and before `config.prompt_toolkit["key_bindings"]` ("the user's still win"). `test_hooks.py::test_a_binding_added_by_an_on_ptk_create_handler_works` binds ^X, which nothing else binds, so it checks that the binding applies, not its place; the ^R rows of `test_atuin.py` show that a handler's key beats ptk's default ^R, not xoxo's own keys or the user's.
- **Files**: `tests/shell/test_hooks.py` only.
- **Start**: M18 review; independent.
- **Done**:
  1. A row (real xonsh backend, `xonsh_session`, as the ^X row): a handler binds `tab` (bound by xoxo itself in `shell/keys.py`, `filter=~Condition(lambda: question.pending)`, on in a fresh prompt) to append `"event"`; typed `ab`, Tab, then ^C ^D: the list is `["event"]` and the buffer text at ^C was still `ab` (xoxo's Tab handler did not run: it would complete or ask).
  2. A row: the handler binds ^X to append `"event"`, and `config.prompt_toolkit["key_bindings"]` holds a `KeyBindings` that binds ^X to append `"user"` (restore `config.prompt_toolkit` after, as `tests/e2e/test_repl.py`'s row at line 956 does): ^X gives `["user"]`.
  3. Both rows discard their handler in a `finally`, as the ^X row does.
  4. Ruff, mypy, `tools/test.py -n auto tests/shell/test_hooks.py` three times.
- **Refs**: A§12.2 ("xonsh's events"), T18.1 Done 3, `src/xoxo/shell/repl.py` (`event_bindings`).

### T19.0c M18 review fixes: the incomplete ^R choice row names its error

- **Concern**: `tests/shell/test_atuin.py::test_an_accepted_incomplete_choice_is_run_and_its_error_shows` asserts only `capfd.readouterr().err.strip() != ""`: any text on stderr passes it (a warning, a handler's report), so it does not show that the input `if x:` ran and gave its compile error.
- **Files**: `tests/shell/test_atuin.py` only.
- **Start**: M18 review; independent.
- **Done**:
  1. The row asserts the text xoxo prints for `if x:` as an input (find it with `uv run env HOME=… xoxo -c 'if x:'` and the REPL, temp HOME/XDG; the REPL's text is the reference) with a substring that names the error, e.g. the expected-block message, not only a non-empty stderr; and that stderr has no `Exception raised in event handler`.
  2. Ruff, mypy, `tools/test.py -n auto tests/shell/test_atuin.py` three times.
- **Refs**: T18.1 Done 6 (the PO, 2026-11-22: `validate_and_handle` is fine).

### T19.0d M18 review fixes: the indented code blocks that `unwrap markdown paragraphs` joined are restored

- **Concern**: commit 243204e ("unwrap markdown paragraphs", the PO's, made with `tools/unwrap_md.py`, which is not tracked) joined the lines of 4-space indented code blocks, which Markdown renders as code: `README.md`'s "A short session" is now one line, `ls -la | grep py # Unix: … x = 5 # an assignment …`, and so are the `shopt` examples of `docs/builtin_unix_commands.md` and most examples of `docs/language.md`. The tool's docstring says the rendering does not change; for indented code it does. The review counted, in 243204e^, the blocks of two lines or more whose lines are missing after it: `README.md` 3, `docs/builtin_unix_commands.md` 1, `docs/config.md` 3, `docs/interactive.md` 2, `docs/language.md` 16, `tests/e2e/README.md` 2.
- **Files**: those six files only. Not `tools/unwrap_md.py` (the PO's, untracked: STATUS tells them).
- **Start**: M18 review; independent.
- **Done**:
  1. A throwaway script (not committed) lists, per file, the indented code blocks of `git show 243204e^:FILE` (lines starting with 4 spaces after a blank line, outside fences and list items) with two lines or more, and finds the HEAD line that holds each joined block (its first line's text is a prefix of it). Each such HEAD line is replaced by the block's original lines. A block that was edited since 243204e (T18.1 rewrote `docs/interactive.md`'s atuin block, which is fine at HEAD) is left as HEAD has it; list those in the commit message.
  2. Prose paragraphs stay unwrapped (the PO's rule of 2026-11-22): only code blocks change. `git diff --stat` shows only the six files; `git diff` removes only joined lines.
  3. `uv run python tools/gen_docs.py` (the generated docs must not change; if they do, say why) and `uv run python tools/gen_docs.py --pending` give the same count as before.
  4. The commit message lists the blocks restored per file.
- **Refs**: AGENTS.md (the two Markdown rules), commit 243204e.
- **Pitfalls**: do not run `tools/unwrap_md.py` on a file with an indented code block until the PO fixes it. A 4-space line inside a list item is a continuation, not code: leave those.

### T19.1 `shell` becomes `interpreter`, and the REPL moves to `repl`

- **Concern**: the PO's decision of 2026-11-22: the word "shell" means too many things. `xoxo.shell` holds two concerns. One is building a session and running source in it: scripts, `-c`, stdin, the rc file, `source`, `shopt`, `--complete`, `--dump`, error reports. The other is the interactive REPL. Six of its modules belong to the REPL only: `repl.py` is the only importer of `keys`, `lexer`, `prompt`, `completer` and `hooks`. Split the package into `xoxo.interpreter` and `xoxo.repl`. Oils makes the same cut: `core/shell.py` ("assemble the shell interpreter", used in every mode) and `core/comp_ui.py` (interactive). `runtime` stays a top-level package: `completion` imports `runtime.types` and `runtime.at_session`, the shadow Python given to jedi names `xoxo.runtime.types`, and generated code calls `runtime.ops`. `syntax`, `compiler` and `completion` stay flat: Python's nesting enforces nothing, `tests/test_layers.py` does. The split prepares M20: the language server will import `syntax`, `compiler` and `completion`, never `interpreter` or `repl`. No behaviour change.
- **Moves** (`git mv`, so that history follows):
  - `xoxo.repl`: `shell/repl.py` becomes `repl/loop.py` (no `xoxo.repl.repl`). `keys.py`, `lexer.py`, `prompt.py` and `hooks.py` move to `repl/`. `shell/completer.py` moves to `repl/completer.py`, and `completion/ptk.py` (`XoxoCompleter`, 60 lines, used only by the REPL's completer and by tests) is merged into it, so `completion` no longer imports prompt_toolkit.
  - `xoxo.interpreter`: `startup.py`, `execute.py`, `errors.py`, `source_language.py`, `shopt.py`, `colors.py`, `sources.py`, `complete.py`, `dump.py`.
  - Tests: `tests/shell/` is split the same way into `tests/interpreter/` and `tests/repl/`, by the module each file tests. `test_completion.py` tests `XoxoCompleter`, so it goes to `repl`; `test_sources.py` goes to `interpreter`; `test_atuin.py` drives the REPL, so it goes to `repl`.
- **Files**: the moves above; `src/xoxo/cli.py`; `src/xoxo/runtime/xonsh_backend.py` (the docstring that names `xoxo.shell.colors`); every test that imports or monkeypatches `xoxo.shell.…` or `xoxo.completion.ptk` (`tests/e2e/test_repl.py` has 66 such lines, `tests/e2e/test_scripts.py` 24); `tests/test_layers.py`; `project/ARCHITECTURE.md`: the §5.1 tree (which also lacks `shopt.py`, `source_language.py` and `colors.py`), §5.2, the §5.3 rows, and every `shell.x` in the text (`rg -n "shell\.[a-z_]+" project/ARCHITECTURE.md`, about 37 lines; leave `XSH.shell` and `xonsh_shell` alone); `project/skills/`; `project/architecture/decisions.md` (a new decision 121; older rows keep the names they had then).
- **Start**: after T19.0d. Both touch tests, and the rename should happen in a clean tree.
- **Done**:
  1. `rg "xoxo\.shell|xoxo/shell|tests/shell|completion\.ptk" src tests project/ARCHITECTURE.md project/skills docs examples AGENTS.md` finds nothing. `project/notes/` and the older decision rows are history: leave them.
  2. The layer rules, the same in `tests/test_layers.py` and A§5.2:
     - `xoxo.interpreter` may import `interpreter`, `syntax`, `compiler`, `runtime`, `completion` and `config`, never `repl`.
     - `xoxo.repl` may import `repl`, `interpreter`, `syntax`, `completion`, `runtime` and `config`.
     - `xoxo.cli` may import `interpreter`, `repl`, `compiler` and `syntax`.
     - `completion`: unchanged, minus the `completion.ptk` entry.
     - `prompt_toolkit` is imported only by `xoxo.repl` and `xoxo.interpreter.colors` (`print_formatted_text` for xonsh's coloured output, A§5.2 `runtime.xonsh_shell`).
     - `RESTRICTED`: `runtime.xonsh_backend` is reserved to `xoxo.interpreter.startup`.
     - `BAD_MODULES`: the `xoxo.shell.*` rows are renamed, and these rows are added: `interpreter.execute` importing `xoxo.repl.loop` (a violation), `interpreter.execute` importing `prompt_toolkit` (a violation), `interpreter.colors` importing `prompt_toolkit` (none), `completion.engine` importing `xoxo.repl` (a violation).
  3. Imports stay lazy where they are today (F5: `cli.py` imports the REPL only to run it, and `repl/completer.py` imports `completion` on first use). The `-m perf` rows for startup and the lexer give the same numbers, within noise.
  4. Decision 121 (PO, 2026-11-22): `shell` is split into `interpreter` and `repl`. Rejected options: `repl` for the whole package (wrong for scripts); `session` (xonsh's `XonshSession`, but a POSIX session is `setsid`'s, which job control touches); `interp`. `runtime` is not moved under `interpreter`, and there is no `language` package over `syntax`, `compiler` and `completion` (the reasons are in Concern; `completion` also reads the system and spawns processes, so it is not part of the language).
  5. Ruff, mypy, the suite, `-m perf` (the lexer and the completer moved). The seeds are not needed: the scanner does not change.
- **Refs**: A§5; Oils `core/shell.py`, `core/main_loop.py`, `core/comp_ui.py`.
- **Pitfalls**: `errors.report` trims traceback frames by the package directory (`_PACKAGE_DIR`), not by subpackage name, so nothing changes there, but check one traceback by hand. A monkeypatch target given as a string (`monkeypatch.setattr("xoxo.shell.repl.run_source", …)`) fails only when the test runs: run the whole suite, not only the moved files. Each new tests directory needs its `__init__.py`, as `tests/shell/` has. Do not rename functions or classes in the same commit (`Repl` and `start_session` keep their names). Moving and editing a file in one commit is fine as long as git still detects the rename (`git diff --cached -M --stat` shows `=>`).

## M18

- [x] T18.0a M17 review fixes: an environment read from another thread uses xonsh's copy when it has one
- [x] T18.0b M17 review fixes: the modifyOtherKeys rows run a command and use a real pipe
- [x] T18.1 The REPL fires xonsh's command and ptk events; atuin's own script replaces `shell.atuin`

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
