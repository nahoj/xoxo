# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done: git keeps it. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: `ARCHITECTURE.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number (T24.8). `SPEC.md` is gone (T24.7): its content is in `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

- M1–M23 are done and reviewed; their task texts are gone (git: `git show 3f93ab2:project/TASKS.md` for M1–M22, `git show cd8a542:project/TASKS.md` for M23).
- M24 (how the project documents itself after the MVP, the PO's `project/past_mvp.md`, 2026-11-23) is reviewed and fixed, T24.1–T24.8 done (git: `git show da90b91:project/TASKS.md`). Left of it: T24.9 (skipped for now) and T24.10 (the PO has yet to read the pages). M25 (REPL start-up) is planned and independent.

## Conventions for implementers

DO NOT use the workflow before it is updated in T24.9.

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

## M24: one home per fact

The PO's `project/past_mvp.md` (2026-11-23) and AGENTS.md "Where each kind of fact lives". Goal: each fact about xoxo is written once, in its home; `SPEC.md` is gone (done) and `ARCHITECTURE.md` is short. One commit per task, `T24.n: <title>`; ruff, mypy and the suite as usual (most tasks touch no code). The PO's choices for this milestone: no compiler templates; the "Python equivalents" live in the runtime, as the code that runs; a long decisions log is fine; no executable blocks in the user docs, but more examples.

- [ ] T24.9 The process: the milestones workflow, STATUS.md, the skills
- [ ] T24.10 More examples in the user docs

### [SKIP FOR NOW] T24.9 The process: the milestones workflow, STATUS.md, the skills

- **Concern**: `.claude/workflows/xoxo-milestones.js` encodes the build-phase process: ARCHITECTURE as "the reference", §17 rows with "Confirm" values, "decisions waiting for the author", `--pending`.
- **Do**: update its prompts to AGENTS.md: decisions as entries with "By:" and "Options:"; nothing waits for the PO by default, only questions that are the PO's go to STATUS.md; a review deletes the texts of done tasks once their fixes are done; a new behaviour goes to docs + case files + code, not to SPEC/ARCHITECTURE. Audit `project/skills/*` and drop what restates behaviour (keep how-to-work notes).
- **Done**: no prompt or skill mentions `--pending`, tags, "Confirm" or SPEC.md as a place to write.

### T24.10 More examples in the user docs

- **Concern**: the PO: the docs could use more examples. Rules in `docs/*.md` often have none, or one.
- **Do**: per page, an example for each rule that has none, typed as at the prompt, with what it prints when that helps. Prefer examples from real use (the PO's `examples/rc.xo`, the e2e rows). Keep pages readable: an example replaces a sentence where it can.
- **Done**: the PO has read the pages.

## M25: REPL start-up, two easy wins

The PO, 2026-11-24, after a measurement of the REPL's start (first prompt in a pty, median of 8, temp HOME: about 300 ms, with or without rc): imports about 250 ms (xoxo 100, of which 73 dataclasses for 41 ms; stdlib 95; prompt_toolkit 40; xonsh 30; pygments 20; wcwidth 15), `start_session` about 75 ms (`XSH.load` 55, of which xonsh's `Env()` about 50; `XonshStyle()` 14), `Repl()` 9. Independent of M24; either order. Start-up matters "to an extent" (ARCHITECTURE.md, Principles, 6): each task keeps its change small and states the gain measured the same way before and after (the method above: a pty, time to the first prompt, median of 8 after one cold run; and the phase alone with `time.perf_counter`). The dataclasses stay (the PO, 2026-11-24: none of the ways to precompile them is worth 40 ms; mypyc would be a study of its own, for speed in general).

- [x] T25.1 xonsh's colour style built on first use
- [x] T25.2 xonsh's variable patterns not scanned for every variable
- [x] T25.3 p-strings

### T25.1 xonsh's colour style built on first use

- **Concern**: `runtime/xonsh_shell.py` builds `XonshStyle(XSH.env.get("XONSH_COLOR_STYLE"))` in `_Frontend.__init__`, at `install` (from `XonshBackend.set_color_printer`, at every start): about 14 ms (pygments' style). It is read only when xonsh prints colour itself (`print_color`, `styler.styles` for `trace`, `xontrib list`, a traceback).
- **Do**: build the styler on first use (a property, or in `_styles()`), with the same result for every caller, `styler` included (xonsh code may read `XSH.shell.shell.styler` directly: check with `rg 'shell\.styler|\.styler\b'` in xonsh).
- **Done**: no `XonshStyle` before the first prompt (a row: a session started, no `xonsh.pyghooks.XonshStyle` instance created, or the import-time check if the module itself is no longer loaded); `trace` and `xontrib list` still print in colour (their existing rows pass); the gain measured.

### T25.2 xonsh's variable patterns not scanned for every variable

- **Concern**: xonsh's `Env._find_var_pattern(key)` (`xonsh/environ.py`, xonsh 0.25) scans every default variable (159) for a `VarPattern` default (2 of them), and the values in `_d`, each time a variable outside `DEFAULT_VARS` is set or typed (validator, converter, detyper: several calls per set). `Env()` does it for each inherited variable: about 50 ms with 123 variables in `os.environ`. Decision 145 met the same cost on every write (`$ARGS` swaps in callable aliases).
- **Options** (choose, say which and why in a decision entry):
  - (a) a fix in xonsh: keep the names of the pattern variables (defaults with a `VarPattern`, and values of `_d` that are one) up to date where `_vars` and `_d` change, and scan only those; a pull request upstream, and xoxo pins the version that has it.
  - (b) a patch in xoxo's backend (`runtime/xonsh_backend.py` or a `runtime/xonsh_*` module of its own, under `tests/test_layers.py`'s rule): replace `Env._find_var_pattern` with a version that scans a cached list of pattern variables, invalidated when `_vars` or a `VarPattern` value of `_d` changes; a compat row in `tests/backend/test_xonsh_compat.py` fails when xonsh's method changes (its source hash, or a behaviour row), so an upgrade sees it.
  - (c) both: (b) now, removed when (a) is released.
- **Constraints**: the same answers as xonsh's method for every key (a row with the two default patterns, a user-set `VarPattern`, one set to `None` to disable it); the threads that read `XSH.env` (`_detyped` in `xonsh_backend.py`, the completion threads) see no stale cache.
- **Done**: `Env()` at start-up and a write of a variable outside `DEFAULT_VARS` measured before and after (the start-up as above; decision 145's 300 `alias` lines through `source-xoxo` as a second measure); the suite passes on 3.13 and 3.14; `-m perf` passes.

### T25.3 p-strings

PO: I want p"..." strings in P code, working like /home/jg/perso/soft/xonsh-stuff/xonsh/docs/strings.rst.

Opus design, then either directly implement or separate sonnet session.

- **Concern**: in P, `p"/tmp"` is the name `p` then a string today: Python's "invalid syntax". In a U word, `echo p"x"` prints `px` (bash), while decision 14 ("a string prefix glued to a quote is an error") and the row "`r"…"`, `f"…"`, `p"…"` in a command" of `docs/differences_from_xonsh.toml` say it is an error: the code and the docs disagree, and this task makes the code follow the docs. Decisions 148 and 150 list path literals as left out: this task supersedes that part.
- **What xonsh does** (0.25, checked in `../xonsh`): its tokenizer (`StringPrefix`, `parsers/tokenize.py`) takes `p`, `pr`, `pR`, `rp`, `Rp`, `pf`, `pF`, `fp`, `Fp`, `frp`, `fRp`, `Frp`, `FRp`: `p` lowercase only, never with `b`, `u` or `t`; `rfp`, `prf`, `pfr` are refused, an accident of the regex. The parser (`p_string_literal`, `parsers/base.py` and `v313.py`) drops the `p`, reads the rest as a Python literal and wraps it: `__xonsh__.path_literal(s)`, which is `XonshPathLiteral(expand_path(s))` (`built_ins.py`, `tools.py`).
  - `expand_path` runs on the finished string, so after the fields of a `pf`. `$NAME` and `${'NAME'}` are replaced when set (not `${NAME}`), an unset name stays as typed (`p"$NOPE/a"` is `$NOPE/a`), only while `$EXPAND_ENV_VARS` (default on). `~` and `~user` at the start, and after the first `=` and each `:` after it (`p"a=~/x:~/y"`), while `$XONSH_SUBPROC_ARG_EXPANDUSER` (default on). `pr"\d"` keeps its backslash and still expands. The table of strings.rst is these rules.
  - `XonshPathLiteral` is a `pathlib.Path` with `.cd()` (a context manager that calls `os.chdir`) and `mkdir`, `chmod`, `touch` that return the path.
  - Juxtaposed literals: `p"a" p"b"` is `p"ab"`; `p"a" "b"` is an error ("cannot mix literals of different types").
- **Design** (agent's choices, recorded as decision 152):
  - Prefixes: one lowercase `p` with a Python `r`, `f`, `rf` or `fr` in any letter case and any order: `p`, `pr`, `rp`, `pf`, `fp`, `prf`, `frp`, `Rp`, `pF`, …. That is every prefix xonsh takes, plus the orders its regex forgets. `P`, `pb`, `pu`, `pt`, `pp` are not prefixes (a name, then a string, as today). No valid Python changes meaning: a name glued to a quote is always a syntax error in Python.
  - Value: `pathlib.Path(s)`, where `s` is the literal's value (after its fields, for `pf`) expanded by xonsh's own `expand_path`, called through the backend: the same expansion as xonsh by construction, `$EXPAND_ENV_VARS` and `$XONSH_SUBPROC_ARG_EXPANDUSER` included. A plain `pathlib.Path`, not xonsh's subclass: the backend gives data only ("No runtime object reaches generated code or users", `runtime/backend.py`), and a `.cd()` would have to go through the backend's `chdir` to keep `$PWD` right. A row of the differences.
  - Lowering: `p"/x"` → `O.path('/x')`; `pf"{x}/y"` → `O.path(f'{x}/y')`; `pr"a\b"` → `O.path(r'a\b')`; forms in fields as in any f-string, `pf"{$HOME}/x"` → `O.path(f"{O.env['HOME']}/x")`. A p-string in an f-string's field (`f"{p'~'}"`) works: such a field is scanned like one that holds a form.
  - Juxtaposition: a p-string next to another string literal, with only blanks between them on one line (`p"a" "b"`, `"a" p"b"`, `p"a" p"b"`), is a scanner error "a p-string cannot be joined to another string", hint "write one p-string, or join paths with `/`". Elsewhere (across lines in brackets, after a comment) Python's "invalid syntax" on the rewritten `O.path(…) "b"` reports it. xonsh joins two p-strings: in the differences row.
  - U words: a p prefix glued to a quote at a word's start is decision 14's error, with the hint ``use `@(p"…")` for a path`` (the other prefixes keep ``use `@(f"…")` for a Python string``). `@(p"~/x")` in a word works already: a `PathLike` is an argument (`runtime/convert.py`).
  - Highlighting: the prefix is part of the string (`p.string`), no new class; the LSP's semantic tokens follow the classes.
  - Completion: inside a p-string, paths as in any Python string, but a `~` at its start is the home directory; after a closed p-string, `.` completes the attributes of `pathlib.Path` through jedi's shadow, as `$(…).` completes `str`'s.
- **Do** (one Sonnet session, four steps in this order; one commit `T25.3: p-strings`, or one per step `T25.3 (n/4): …`):
  1. Syntax and lowering.
     - `syntax/pylex.py`: `PATH_PREFIXES`, built from the rule above in one place; `string_start` takes them (up to three prefix letters); `StringScan.path` (the prefix has a `p`); the module docstring says the p prefixes are xonsh's, and P's only.
     - `syntax/tokens.py`: `PATH_OPEN` (the prefix letters; `value` is the prefix without its `p`) and `PATH_CLOSE` (zero width, where the literal ends).
     - `syntax/scan_p.py`: `_string` emits `PATH_OPEN`, then the literal from its quote as today (one `PY_STR`, or a `PStringFrame` whose pieces start at the quote), then `PATH_CLOSE` where the literal closes (in `scan_p_str` when it pops); the frame is touched as for any string, so `frame.after` reads as after a string. `_FORM` (or a second test next to it) also finds a p-string in a field. The juxtaposition error.
     - Readers that ask whether the token before ends an atom take `PATH_CLOSE` as a string's end, or skip zero-width tokens: `parser._is_call`, `completion/analyze_p._FINISHED`, `completion/shadow._ATOM_TOKENS` (check each with a row rather than by reading).
     - `syntax/scan_u.py`: the glued-prefix check takes `PREFIXES | PATH_PREFIXES`, with the hint by prefix.
     - `syntax/nodes.py`, `syntax/parser.py`: pieces `PathOpen(span, prefix)` and `PathClose(span)`, added to the region like `Session`. `compiler/prewrite.py`: `PathOpen` → `__xoxo__.path(` and the prefix, `PathClose` → `)`, mapped in the `PosMap` (its docstring's list). `compiler/abi.py`: `PATH = "path"` in `METHODS`.
     - Rows: `tests/syntax/test_pylex.py` (prefixes; not prefixes: `P"x"`, `pb"x"`, `xp"x"`, `pp"x"`); scanner rows (the tokens, an unclosed `p"""` that goes on to the next line, the juxtaposition errors); `GLUED_PREFIXES` in `tests/syntax/test_scanner_words.py` gets `p`, `pf`, `rp` with their hint; lowering cases in a new `tests/cases/strings.xo` (each prefix family, case variants, a field form, a p-string in a field, `p"x".exists()` at the top level as P since its first word holds `(`). Rule-1, statement-start and scan-cache properties with seeds 1–6.
  2. Runtime.
     - `runtime/backend.py`: `Backend.expand_path(text: str) -> str`, "as xonsh's p-strings expand"; `runtime/xonsh_backend.py`: `xonsh.tools.expand_path(text)`; `tests/fakes.py`: the fake's version (`$NAME` from its env and a leading `~`, enough for its rows).
     - `runtime/semantics.py`: `path(session, text) -> pathlib.Path`; `runtime/ops.py`: `Ops.path`, calling it (`tests/compiler/test_abi.py` then passes).
     - `tests/backend/test_xonsh_compat.py`: a row that pins `expand_path` on strings.rst's table, `${HOME}`, an unset name, `~`, `a=~/x:~/y`, and `$EXPAND_ENV_VARS = False`, so that a xonsh upgrade that changes it is seen.
     - Run cases in `tests/cases/strings.xo`: strings.rst's table for `p`, `pr`, `pf` (`$EVAR = "1"`, `var = 2`); `type(p"x").__name__` is `PosixPath`; `p"~/x" == Path($HOME) / "x"`; an unset variable stays as typed; `p"a" "b"` and `echo p"x"` exit 1.
  3. Highlighting and completion.
     - `syntax/highlight.py`: `PATH_OPEN` → `p.string`; rows in `tests/syntax/test_highlight.py` (`x = p"/tmp"`, `pf"{x}/y"`, `pf"{$HOME}"`).
     - `completion/contexts.PyStrPath` gets a flag for a p-string, set in `analyze_p._string` and read by `providers/paths._tilde_is_real`.
     - `completion/shadow.py`: a p-string is a primary with a placeholder of type `Path` (closer `PATH_CLOSE`; the preamble imports `Path`); `analyze_p._FORM_TYPES` (or its reader) gives `Typed(pathlib.Path)` for `p"…" |> .`.
     - Rows: `p"/us⇥`, `p"~/⇥`, `p"/tmp".exi⇥` (where the jedi rows live). `-m perf`: the scanner, the lexer and completion are budgeted.
  4. Docs and decision.
     - `docs/language_reference.md`: a subsection "Path strings" in "The Python side" (prefixes, value, expansion as xonsh's with its two variables, `pathlib.Path`, the juxtaposition error, an example of each family); `p"…"` out of "Not included"; in Words → Strings, the glued-prefix error with both hints.
     - `docs/language.md`, "Python side": one example (`for f in p"~/notes".glob("*.md"): print(f.stem)`). `docs/glossary.md`: **p-string** (a new term goes there first, AGENTS.md).
     - `docs/differences_from_xonsh.toml`: the row "Path literals `p"…"`" becomes what still differs (a plain `pathlib.Path`, no `.cd()`; `p"a" p"b"` is an error; more prefix orders taken), with its status; the row of `r"…"`, `f"…"`, `p"…"` in a command gives both hints. Then `uv run python tools/gen_docs.py`.
     - `project/architecture/decisions.md`: entry 152, "p-strings in P" (the design above; Options: the PO's question below, a `.cd()` subclass of xoxo's own; By: an agent; Refs: T25.3, the PO 2026-11-24). In 148 and 150: "Path literals: superseded by decision 152". In 14: that the rule now covers the p prefixes, so `echo p"x"` is an error.
- **For the PO** (an interim stands; the implementer writes it in STATUS.md): `$` and `~` in a p-string follow xonsh, not xoxo's words, so `${NAME}` stays as typed (xonsh takes only `${'NAME'}`), and an unset `$NAME` stays as typed where a U word fails. Options: (a) xonsh's expansion, through its `expand_path` (interim: what "like strings.rst" asks); (b) xoxo's word rules (`$NAME` and `${NAME}`, unset is an error, `~` as in a word), a function of xoxo's runtime in place of the backend call. (b) changes only step 2 and the docs.
- **Files**: `src/xoxo/syntax/{pylex,tokens,scan_p,scan_u,nodes,parser,highlight}.py`, `src/xoxo/compiler/{prewrite,abi}.py`, `src/xoxo/runtime/{backend,xonsh_backend,semantics,ops}.py`, `src/xoxo/completion/{contexts,analyze_p,shadow}.py`, `src/xoxo/completion/providers/paths.py`, `tests/fakes.py`, `tests/cases/strings.xo` (new), `tests/syntax/{test_pylex,test_scanner_words,test_highlight}.py` and a scanner test file, `tests/backend/test_xonsh_compat.py`, the completion tests, `docs/{language_reference,language,glossary}.md`, `docs/differences_from_xonsh.toml` and its generated files, `project/architecture/decisions.md`. No new import between layers (`tests/test_layers.py`): xonsh's `expand_path` is imported in `runtime/xonsh_backend.py` only.
- **Done**: strings.rst's table gives the same values in xoxo (run cases); every prefix spelling above lowers to `O.path(…)` and the refused ones stay a name then a string; `echo p"x"` and `p"a" "b"` are errors with their hints; `p"…"` is one string colour; `p"~/⇥` and `p"/tmp".exi⇥` complete; ruff, mypy, the suite on 3.13 and 3.14, seeds 1–6 and `-m perf` pass; the docs and decision 152 are written and the PO's question is in STATUS.md.

## Later

Wishes not yet planned (the future of the former ARCHITECTURE.md, moved here by T24.8).

- **Own runtime**: a possibility, not a plan (PO, 2026-11-17). Nothing is deferred to it. `Backend` would be implemented in pure Python (`os.posix_spawn`, or fork and exec, process groups, terminal hand-off), with Oils' `core/process.py` as the reference design.
- **Highlighting**: mark a command name that does not exist (fish's red), from the completion index when it is warm (runtime state, so not one of the lexical classes).
- **tree-sitter grammar** for editors without LSP support, checked against the completion context table and the scanner tests as a conformance suite. Not before such an editor is asked for: editors get xoxo through the language server (decision 123), which JetBrains IDEs (LSP4IJ), VS Code, Neovim and Helix speak.
- **Language server**: hover, definition and references through jedi on a whole-file shadow (decision 96 (c): every P region rendered, every U statement a typed placeholder, a position map back; xonsh-language-server's `jedi.Script` over its preprocessed file is the model); document symbols from the parser's AST; signature help; semantic tokens `range` for large files (VS Code); pull diagnostics; a `SyntaxWarning` of `compile()` as a Warning diagnostic (`warnings.catch_warnings` is process-wide and the check runs beside completion's threads).
- **Completion**: fish and bash persistent coprocesses; a static-tree cache for carapace; a narrowing cache; complete-while-typing (off; in-process kinds only if ever); keyword arguments and signatures from jedi in the meta column; jedi in a helper process (decision 88); the headers of earlier lines that enclose the cursor in jedi's shadow (decision 96 (c): `for p in ps:⏎    p.na⇥` needs the block structure of the buffer); the union of paths after a closed brace group (`{a,b}/fo⇥` gives a marker today); expanding a command alias for carapace.
- **Language**: streaming through `Job` (decision 57), splitting capture and `$=NAME`, a word-list form in P, arrow lambdas (decision 39), a `.xo` import hook, none-aware and composition operators.
- **Polish candidates**: `type` (decision 87, for the PO); a login shell; a hint for `@if a:` without the space (read as a xonsh decorator alias with the value-pipe hint); Enter on the still-empty first line of a block indents eight spaces, not four (`status.continuation_indent`); a ^C during xonsh's load at the REPL's start can still be lost (harmless); xonsh's two-line exception when one of its own aliases fails (`source-xonsh` of a missing file); xonsh's builtins are names of every session, so `@ ⇥` offers `aliases`, `events`, `printx`, `print_color`, `default_aliases`, `XonshError` among Python's; `$x{a,b}` reads `$x` then the braces (bash expands the braces first; `docs/differences_from_bash.md` says so); `for i in {1..3}` alone keeps Python's report; `$((x * 2))` cannot get the arithmetic hint (`*` is a glob before the command runs); a bash-form hint translates the condition word for word.
- **Known, not planned**: `xoxo FILE` prints a `RecursionError` traceback for about 200 nested `(` in mode U; an alias text that xoxo refuses (`alias e='emacs &'`) fails its line of a `source-xoxo` file, so the rest of the file is not run (decision 136); `kill %1` is the program `kill` (no job specs); the `alias` listing holds `xpip` and `xpython` with this venv's paths (xonsh's defaults); a script that catches a failed `$(…)` and ends with a Python statement exits with that command's status (a script's status is `$?`, decisions 30 and 49); a sourced file whose command fails is reported twice (its own error, then `source FILE: exit status N`); a block indented with tabs under a nested header is Python's `TabError`.
- **The shadow's copy of the clause rule**: `completion.shadow._starts_clause` finds a same-line clause again from the token text, because the analysis drops the scanner's zero-width statement markers; passing the statement starts to the shadow would remove the copy.
