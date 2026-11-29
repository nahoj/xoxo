# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done: git keeps it. Wishes not yet planned: `backlog/nahoj.md` (the PO's) and `backlog/agent-proposed.md`. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: `ARCHITECTURE.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

Milestone T30 (the language server: jedi on a whole-file shadow, symbols, signature help, tokens by range, pull diagnostics, warnings) planned below; T30.1–T30.10 built. The last closed unit, T-cond and T-arith: `git show ee9ecab:project/TASKS.md`.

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


## Language server: jedi, symbols, diagnostics (T30)

The features noted after the server's first version (decision 124's "later"). Decisions 167–173 hold the choices and their options; nothing waits for the PO. In order: T30.1–T30.2 build the shadow every jedi feature reads, T30.3–T30.7 the features, T30.8–T30.10 are independent of them (T30.10 after T30.9, last of the milestone).

The design, by example. For this file:

    import os
    def greet(name: str, n=1):
        """Say hello."""
        $ echo hello @(name)
        out = $(git status)
        return out.splitlines()
    r = ![make]

the shadow (decision 167) is a preamble, then the compiler's rewriting with nested regions as call arguments:

    import xoxo.runtime.types as __xoxo_types__
    …
    def __xh0__(*_: object) -> __xoxo_types__.Result: ...
    …
    import os
    def greet(name: str, n=1):
        """Say hello."""
        __xh0__((__xh1__((name))))
        out = __xh2__((__xh3__))
        return out.splitlines()
    r = __xh4__((__xh5__))

so hover on `out` says `out: str`, on `greet` its signature and docstring, on `r` `r: Result`; definition on the `name` inside `@(name)` goes to the parameter; references of `name` find both. Measured on a 10 kB file of such blocks: parse 30 ms, rewriting 1 ms, jedi's first names 70 ms then 5 ms, references 2 ms. The questions:

- What jedi reads: the compiler's rewriting, not a token walk (167). A value pipe stays untyped: `files = g"*.md" |> sorted` gives `files` no type (backlog).
- A file that does not parse: the last shadow that did, with the changed text spliced in (168).
- Where jedi runs: the completion's worker, through a `submit` (169); references in the file only (170).
- Symbols: from the shadow's AST, not jedi (171).
- Diagnostics: pulled when the client pulls (172); warnings collected per thread, which also fixes a race the server has today (173: `compiler/lower.py` swaps `catch_warnings` "on the main thread", but the server's checks run in pygls's pool).

### [x] T30.1 The file shadow and its position map

One long session, one commit. Decision 167.

- **Concern**: no whole-file Python text for jedi. `compiler.prewrite.rewrite` already renders a module with placeholders and a `PosMap` (rewritten → source), but drops the P regions inside holes and has no map from the source.
- **Do**:
  - `syntax/nodes.py`: `regions_in(node) -> list[PRegion]`: the `PRegion`s directly under a node (walk the dataclass fields and tuples; do not enter a `PRegion`), sorted by `span.start`.
  - `compiler/prewrite.py`: `rewrite(region, names, *, nested=False)`. The loop moves into a small writer that holds the `PosMap` and the parts, so that one map covers nested regions. With `nested`, a hole whose node has regions is written `NAME(`, each region (rewritten by the same writer, an `expr` region keeps its parentheses), `, ` between them, `)`: `NAME(` replaces the source from the hole's start to the first region's start, each `, ` the source between two regions, `)` from the last region's end to the hole's end. Every hole, inner ones included, is in `Rewritten.holes`. Without `nested`, the output is unchanged (the lowering rows prove it).
  - `compiler/posmap.py`: `PosMap.from_source(offset) -> int | None`: the rewritten offset of a source offset inside a copied piece, None otherwise (a second index of the copied pieces by `src_start`; pieces are in source order).
  - `compiler/file_shadow.py` (new; docstring: what the shadow is, decision 167, and that nothing runs): `file_shadow(module, src, is_sequence=lambda name: False) -> FileShadow`. The preamble, in this order: `import pathlib as __xoxo_pathlib__`, `import xoxo.runtime.at_session as __xoxo_at_session__`, `import xoxo.runtime.ops as __xoxo_ops__`, `import xoxo.runtime.types as __xoxo_types__`, `__xoxo__: __xoxo_ops__.Ops`, `__xoxo_at__: __xoxo_at_session__.AtSession`, then one line per placeholder in number order: `NAME: T` for a bare one, `def NAME(*_: object) -> T: ...` for one written as a call. `T` by node: `UList`, `UPipeline`, `UPipeRHS`, `ResultForm`, `StatusRef` `__xoxo_types__.Result`; `Capture` `str`; `JobForm` `__xoxo_types__.Job`; `EnvRef` `list[str]` when `is_sequence(name)`, else `str`; `GlobString` `list[str]`, `list[__xoxo_pathlib__.Path]` with `paths`. The names come from `abi` (`OPS`, `SESSION`); the type names are text (the compiler imports no runtime).
  - `FileShadow` (frozen): `source` (the xoxo text), `text` (preamble and body); `to_shadow(offset) -> int | None`; `to_source(offset) -> int | None` (None in the preamble and in text that stands for a form); `span_to_source(start, end) -> Span | None` (a replaced piece counts as its whole source, as `PosMap.to_source` does with `end`; None when `start` is in the preamble); `splice(text) -> FileShadow` (decision 168): with `changed(old, new) -> tuple[int, int, int]` (the common prefix's length, and where the middle ends in the old and in the new text; prefix and suffix do not overlap), the old middle is widened to whole pieces when an end falls strictly inside a replaced piece; the new shadow is the old one up to the middle, the new middle copied, the old one after it, with the map to match. `changed` is public: T30.6 moves symbols with it.
- **Tests**: `tests/compiler/test_file_shadow.py`, a table of (source, body after the preamble, declarations). The expected texts follow the rule above; where the code differs, check the rule before the row.
  - `import os\nls -l | wc -l\n` → `import os\n__xh0__((__xh1__))\n`, `def __xh0__(…) -> …Result`, `__xh1__: …Result`
  - `out = $(git status)` → `out = __xh0__((__xh1__))`, `__xh0__` returns `str`
  - `make && echo ok` → `__xh0__((__xh1__), (__xh2__))`
  - `make && @ notify("built")` → `__xh0__((__xh1__), (notify("built")))`
  - `def f(name):\n    $ echo hello @(name)\n` → `def f(name):\n    __xh0__((__xh1__((name))))\n`
  - `ls |> len` → `__xh0__((__xh1__ | __xoxo_vp__ | len))`
  - `x = $PATH` with `is_sequence` true for `PATH` → `x = __xh0__`, `__xh0__: list[str]`; `x = $HOME` → `str`; `$X = "a"` → `__xh0__ = "a"`
  - `for f in g"*.md": print(f)` → `__xh0__: list[str]`; `gp"*.md"` → `list[__xoxo_pathlib__.Path]`
  - `p = p"~/a"` → `p = __xoxo__.path("~/a")`; `j = !(make)` → `Job`; `r = ![make]`, `r = $[make]`, `s = $?` → `Result`
  - `if a: for b in c: print(b)` (nested headers, decision 95) → the indented lines the lowering parses
  - maps, on `def f(name):\n    $ echo hello @(name)\n`: `to_shadow` of the `name` inside `@(name)` is that `name` in the shadow, and `to_source` brings it back; `echo` → None; offset 0 of the shadow → None; `span_to_source` of the whole `__xh0__(…)` line is the statement's span.
  - splice rows (old source, new source → new body): `a = 1\nb = a\n` → `a = 1\nb = a.up\n` gives `a = 1\nb = a.up\n`; `f(1)\n` → `f(1, \n` gives `f(1, \n`; `ls -l\n` → `lss -l\n` gives `__xh0__((lss -l))\n` (widened to the word's piece); `x = $(ls)\n` → `x = $(ls)\ny = x\n` gives `x = __xh0__((__xh1__))\ny = x\n`; after a splice, `to_shadow`/`to_source` round trip in the prefix, the middle and the suffix.
  - a property row: every source of `tests.programs.ALL` and of `tests.xocases.all_cases()` that `parse` accepts gives a shadow that `ast.parse` reads, and every offset of a `Text` piece round trips through `to_shadow` and `to_source`.
- **Done**: the rows pass; the lowering and position rows unchanged; ruff, mypy, the suite.
- **Files**: `src/xoxo/syntax/nodes.py`, `src/xoxo/compiler/{prewrite,posmap,file_shadow}.py`, `tests/compiler/test_file_shadow.py`.

### [x] T30.2 The server keeps a shadow per document

One short session, one commit. After T30.1.

- **Concern**: the shadow must exist off the loop (a 10 kB parse is 30 ms) and outlive an edit that breaks the file (decision 168).
- **Do**:
  - `compiler/__init__.py`: `analyse(src) -> Checked` (frozen: `error: XoxoSyntaxError | None`, `module: Module | None`, the parse when it succeeded); `check(src)` is `analyse(src).error`, unchanged for its callers. One parse for both.
  - `lsp/diagnostics.py`: `compile_check` becomes `analyse_document(document) -> Analysis` (`compiled: Diagnostic | None`, `shadow: FileShadow | None`, built from `Checked.module` with `EditorSources(None).env_is_sequence`). `CheckScheduler._run` stores the shadow on the document even when the document moved on (it is valid for its own text), unless the document holds one of a later version; it publishes as today, for the current version only.
  - `lsp/documents.py`: `Document.shadow: FileShadow | None` and its version; `Document.current_shadow() -> FileShadow | None`: the stored one when its source is the text, else its `splice(text)` (cached per text); None when there is none. `Document.path`: the file path for a `file:` URI, else None (jedi's `path`).
  - `project/ARCHITECTURE.md`, Processes and threads, the language server: the compile check also builds the document's shadow (decision 167).
- **Tests**: `tests/lsp/test_diagnostics.py`: after the check of a valid document, `shadow.source` is its text; after an edit that does not parse and its check, the shadow is the previous one and `current_shadow()` is its splice; a check that ends after a later check keeps the later shadow; `check` rows unchanged.
- **Done**: the rows pass; ruff, mypy, the suite.
- **Files**: `src/xoxo/compiler/__init__.py`, `src/xoxo/lsp/{diagnostics,documents}.py`, `project/ARCHITECTURE.md`, `tests/lsp/test_diagnostics.py`.

### [x] T30.3 Hover

One session, one commit. After T30.2. Decision 169.

- **Concern**: no hover.
- **Do**:
  - `completion/providers/jedi.py`: `submit(job: Callable[[Any, Any], T]) -> Future[T] | None`: None when `config.jedi` is off or jedi cannot be imported; else `job(jedi, environment)` on the worker (not through the one-entry cache). Docstring: the server's queries use it (decision 169).
  - `lsp/python.py` (new; docstring: jedi's queries over a file shadow, decisions 167–169; jedi comes from `submit`, never imported here): `hover(shadow, offset, path) -> str | None`. `at = shadow.to_shadow(offset)`, None → None; line and column of `at` in the shadow text; the job runs `jedi.Script(shadow.text, path=path, environment=env)`, then `infer`, else `goto`, and keeps the first name. Markdown: a `python` code block with, for a function or class, `def ` or `class ` and `name.get_signatures()[0].to_string()`; for a module, `module NAME`; else `WORD: TYPE` (the word at the cursor, the inferred name's `name`); then a blank line and `docstring(raw=True)` when not empty. Waits `config.completion_timeout`, then None; an exception from jedi is logged (warning) and gives None. Never `get_type_hint()`: it raises in jedi 0.20 (`os.path.join`).
  - `lsp/server.py`: `TEXT_DOCUMENT_HOVER` in a thread (`@server.thread()`): `current_shadow()`, the offset by `to_offset`, `Hover(MarkupContent(Markdown, …))` or None.
  - `tests/programs.py`: `file_text(size)`: the block of the example above with numbered names (`greet_0`, …), repeated; it parses.
  - Budget L3 in `tests/lsp/test_lsp_perf.py` and ARCHITECTURE.md, Latency budgets: hover in a 10 kB `file_text`, warm, at most 150 ms p95 (F4's; threshold 450 ms). `tests/test_layers.py`'s docstring and ARCHITECTURE.md, Processes and threads: the server's jedi queries run on the jedi worker.
  - Docs: `docs/xoxo-lsp.md`, What it does: a Hover item (type and documentation of a Python name, in `@(…)` too); Not yet loses hover; What it does not know: the result of a value pipe has no type.
- **Tests**: `tests/lsp/test_python.py`, real jedi, `config.completion_timeout` raised to 30 s (a cold jedi), a table of (text with the cursor marked `¦`, expected or None), the shadow from `file_shadow(parse(…))`:
  - `out = $(git status)\nou¦t` → contains `out: str`
  - `def greet(name: str, n=1):\n    """Say hello."""\n    return name\ngr¦eet("a")` → the code block `def greet(name: str, n=1)`, then `Say hello.`
  - `import os\no¦s` → starts with the block `module os`
  - `r = ![make]\nr¦` → `r: Result`; `p = p"~/a"\np¦` → `p: Path`; `for f in g"*.md":\n    f¦` → `f: str`; `x = $PATH\nx¦` with `is_sequence` true for `PATH` → `x: list`
  - `def f(name: str):\n    $ echo @(na¦me)` → `name: str`
  - `l¦s -l` → None; `x = $(l¦s)` → None; with `config.jedi = False` → None
  - stale: the shadow of `a = 1\nb = a\n`, the text `a = 1\nb = a\nc = (\n`, the cursor on the second `a` → `a: int`
  - P2: a temp directory with `trap.py` that writes a file when imported, the document's path in it: `import trap\ntra¦p` answers, and the file does not exist.
  - `tests/e2e/test_lsp.py`: one hover over stdio, `out = $(git status)\nout` → `out: str`.
- **Done**: the rows pass; `-m perf`; ruff, mypy, the suite.
- **Files**: `src/xoxo/completion/providers/jedi.py`, `src/xoxo/lsp/{python,server}.py`, `tests/programs.py`, `tests/lsp/{test_python,test_lsp_perf}.py`, `tests/e2e/test_lsp.py`, `tests/test_layers.py`, `project/ARCHITECTURE.md`, `docs/xoxo-lsp.md`.

### [x] T30.4 Go to definition

One short session, one commit. After T30.3.

- **Concern**: no definition.
- **Do**:
  - `lsp/python.py`: `definition(shadow, offset, path) -> list[Here | There]`: `goto(line, column, follow_imports=True)`; a name in this file (`module_path` equal to `path`, or None when `path` is None and the name is not `in_builtin_module()`) is `Here(span)` (source offsets, the name's start and end through `to_source`; dropped when None: the preamble); another file is `There(path, line, column, length)` as jedi gives them (line from 1, column in code points); a builtin with no file is dropped.
  - `lsp/server.py`: `TEXT_DOCUMENT_DEFINITION` in a thread: `Here` in the negotiated encoding; `There` with its line read by `linecache.getline` to convert the column (unreadable: the code points as they are).
  - Docs: `docs/xoxo-lsp.md`: Definition item; Not yet.
- **Tests**: `tests/lsp/test_python.py`, the same table style: `def f(): pass\nf¦()` → `Here` at the `f` of `def`; `x = $(ls)\nx¦` → the first `x`; `x = 1\n$ echo @(x¦)` → the first `x`; `import os\nos.path.jo¦in` → `There` in a file whose name ends `path.py`; `pri¦nt` → `There` in a `builtins.pyi`; `l¦s` → []; `x = $PATH\nx¦` → the `x` of line 1, not the preamble. `tests/e2e/test_lsp.py`: one definition over stdio.
- **Done**: the rows pass; ruff, mypy, the suite.
- **Files**: `src/xoxo/lsp/{python,server}.py`, `tests/lsp/test_python.py`, `tests/e2e/test_lsp.py`, `docs/xoxo-lsp.md`.

### [x] T30.5 References

One short session, one commit. After T30.4. Decision 170.

- **Do**: `lsp/python.py`: `references(shadow, offset, path, include_declaration) -> list[Span]`: `get_references(line, column, scope="file", include_builtins=False)`, the names of this file mapped as in T30.4, without `is_definition()` ones unless `include_declaration`. `lsp/server.py`: `TEXT_DOCUMENT_REFERENCES` in a thread. `docs/xoxo-lsp.md`: References item (in this file only); Not yet.
- **Tests**: `tests/lsp/test_python.py`: `x = 1\nprint(x¦)\n$ echo @(x)\ny = x` → 4 spans, 3 without the declaration; a parameter used in a `$ ` line of its function; a `for` target; a name in the spliced middle of a stale shadow. `tests/e2e/test_lsp.py`: one row.
- **Done**: the rows pass; ruff, mypy, the suite.
- **Files**: `src/xoxo/lsp/{python,server}.py`, `tests/lsp/test_python.py`, `tests/e2e/test_lsp.py`, `docs/xoxo-lsp.md`.

### [x] T30.6 Document symbols

One session, one commit. After T30.2 (no jedi). Decision 171.

- **Concern**: no outline.
- **Do**:
  - `lsp/symbols.py` (new; docstring: decision 171): `symbols(shadow) -> list[Symbol]` (`name`, `kind` among function, method, class, variable, `span`, `name_span`, `children`), from `ast.parse(shadow.text)` (cached on the shadow; a `SyntaxError` gives []). `def`/`async def` (method in a class), `class`, and the `Name` targets of `=`, annotated and augmented assignments, at module level and class level, through `if`, `for`, `while`, `with`, `try` and `match` bodies; a name once per scope (its first assignment); names that start with `__xh` or `__xoxo` are not symbols; a function's children are its nested `def`s and `class`es. `span`: from the first decorator to the node's end, through `span_to_source`; `name_span`: the name after `def`/`class` in the source, or the target.
  - Stale: the symbols of the stored shadow, moved to the current text with `changed`: a symbol whose `name_span` is in the changed middle is dropped; offsets after it shift.
  - `lsp/server.py`: `TEXT_DOCUMENT_DOCUMENT_SYMBOL` in a thread, hierarchical `DocumentSymbol`s (`Function`, `Method`, `Class`, `Variable`).
  - Docs: `docs/xoxo-lsp.md`: Symbols item; Not yet.
- **Tests**: `tests/lsp/test_symbols.py`, (text → names, kinds and nesting): `def f(): pass\nclass C:\n    x = 1\n    def m(self): pass\ny = 2\n` → `f`, `C` [`x`, `m` method], `y`; `if a: def g(): pass` → `g` at its column; `$X = 1\nls\n` → []; `x = 1\nx = 2` → one `x`; `def f():\n    y = 1\n` → `f` alone; `a, b = 1, 2` → `a`, `b`; `@deco\ndef h(): pass` → `span` from `@`; `def f():\n    $ make\n` → `span` ends at the end of `make`; stale: the shadow of `def f(): pass\ndef g(): pass\n` with the text `def f(): pass\nde\ndef g(): pass\n` → `f`, and `g` 3 later. `tests/e2e/test_lsp.py`: one row.
- **Done**: the rows pass; ruff, mypy, the suite.
- **Files**: `src/xoxo/lsp/{symbols,server}.py`, `tests/lsp/test_symbols.py`, `tests/e2e/test_lsp.py`, `docs/xoxo-lsp.md`.

### [x] T30.7 Signature help

One short session, one commit. After T30.3.

- **Do**: `lsp/python.py`: `signature(shadow, offset, path) -> Signatures | None`: `get_signatures(line, column)`; each `label` `to_string()`, parameters `p.to_string()` (the name when it is not a substring of the label), `docstring(raw=True)`; the active signature and parameter from `index` (none: omitted). `lsp/server.py`: `TEXT_DOCUMENT_SIGNATURE_HELP` with `SignatureHelpOptions(trigger_characters=["(", ","], retrigger_characters=[")"])`, in a thread, on `current_shadow()` (a call being typed does not parse: decision 168). `docs/xoxo-lsp.md`: item; Not yet.
- **Tests**: `tests/lsp/test_python.py`: `def greet(name: str, n=1):\n    """Say hello."""\n\ngreet("a", ¦)` → `greet(name: str, n=1)`, parameter 1, `Say hello.`; the same with the text cut after `greet("a", ` and the shadow of the full text → the same; `$ echo @(len(¦))` → a label that starts with `len(`; `x = 1¦` → None; `ls -l¦` → None. `tests/e2e/test_lsp.py`: one row.
- **Done**: the rows pass; ruff, mypy, the suite.
- **Files**: `src/xoxo/lsp/{python,server}.py`, `tests/lsp/test_python.py`, `tests/e2e/test_lsp.py`, `docs/xoxo-lsp.md`.

### [x] T30.8 Semantic tokens by range

One short session, one commit. Independent.

- **Concern**: VS Code asks `semanticTokens/range` for a large file; the server has `full` only (a 50 kB file costs about 65 ms).
- **Do**: `lsp/server.py`: `semantic_range_data(document, start, end, enc) -> list[int]`: `encode(document.src, spans(document.text, document.scan(), start, end), enc)` (encoded from the document's start, as LSP says); `TEXT_DOCUMENT_SEMANTIC_TOKENS_RANGE` with the legend; check that `initialize` then advertises `full` and `range`. Budget L1c in `tests/lsp/test_lsp_perf.py` and ARCHITECTURE.md, Latency budgets: lines 400–460 of a 50 kB `mixed_text` after a one-character edit at its end, at most 20 ms p95 (threshold 60). `docs/xoxo-lsp.md`, Colors: also by range.
- **Tests**: `tests/lsp/test_tokens.py`: for `mixed_text(2000)` and the ranges lines 10–20, the whole text, an empty range, a range that starts inside a bracketed statement of several lines: the range's tokens are the full tokens that touch the range, re-encoded from the start (decode both to absolute positions to compare). `tests/e2e/test_lsp.py`: `initialize` advertises `range`; one range request.
- **Done**: the rows pass; `-m perf`; ruff, mypy, the suite.
- **Files**: `src/xoxo/lsp/server.py`, `tests/lsp/{test_tokens,test_lsp_perf}.py`, `tests/e2e/test_lsp.py`, `project/ARCHITECTURE.md`, `docs/xoxo-lsp.md`.

### [x] T30.9 Pull diagnostics

One session, one commit. After T30.2. Decision 172.

- **Do**:
  - `lsp/server.py`: at `initialize`, `server.pulls` is whether the client's `text_document.diagnostic` is set. `TEXT_DOCUMENT_DIAGNOSTIC` with `DiagnosticOptions(identifier="xoxo", inter_file_dependencies=False, workspace_diagnostics=False)`, in a thread: `pull_report(document, previous_result_id)`. With `pulls`, `did_open`, `did_change` and `did_save` publish nothing and start no check; `did_close` clears nothing.
  - `lsp/diagnostics.py`: `pull_report(document, previous) -> report`: a snapshot of the document; when `previous == str(version)` and its analysis is of that version, an unchanged report; else `analyse_document` (it stores the shadow, as the scheduler does), merged with the scanner's, a full report with `result_id=str(version)`. The analysis of a version is kept on the document so the unchanged answer needs no check.
  - `docs/xoxo-lsp.md`, Diagnostics: pulled by clients that pull (IntelliJ, VS Code), pushed to the others.
- **Tests**: `tests/lsp/test_diagnostics.py`: `pull_report` on a valid document (full, empty, id `"1"`), a scanner error, a compile error, the same id twice (unchanged), a newer version (full). `tests/e2e/test_lsp.py`: a client whose capabilities have `text_document.diagnostic` gets no `publishDiagnostics` after open and change, and its pull returns the compile error; the existing push rows (no such capability) unchanged.
- **Done**: the rows pass; ruff, mypy, the suite.
- **Files**: `src/xoxo/lsp/{server,diagnostics,documents}.py`, `tests/lsp/test_diagnostics.py`, `tests/e2e/test_lsp.py`, `docs/xoxo-lsp.md`.

### [x] T30.10 SyntaxWarnings as Warning diagnostics

One session, one commit. After T30.9; the last of the milestone. Decision 173.

- **Concern**: Python's `SyntaxWarning`s of the check go to the server's stderr; and `_Lowering._parse` swaps `warnings.catch_warnings` in pygls's pool, where two checks can overlap (its comment says "on the main thread").
- **Do**:
  - `compiler/pywarnings.py` (new, stdlib; docstring: decision 173): `install()` (once; idempotent): `warnings.showwarning` becomes a function that, when the calling thread has a collector, appends a `SyntaxWarning`'s `(message, filename, lineno)` to it and returns, and else calls the previous `showwarning`; `collecting()`, a context manager that gives the thread a new list and puts the previous one back (nesting works); `active() -> bool`. The filters are not changed.
  - `compiler/lower.py`, `_parse`: when `pywarnings.active()`, `with pywarnings.collecting() as caught:` instead of `catch_warnings`, then `_warn_again` as today (its `warn_explicit` reaches the outer collector with the source name and line). The comment says both cases.
  - `compiler/__init__.py`: `analyse(src, *, warnings=False)`: with it (requires `install()`; an assertion), the build runs inside `collecting()` and `Checked.warnings` holds a `Diagnostic` per collected warning whose filename is `src.name`: the span of its line, from the first non-blank character to the line's end, the message as Python wrote it.
  - `lsp/diagnostics.py`: `Analysis.warnings`; `kept` also for warnings (each kept while it ends before the edit); push and pull carry them. `lsp/server.py`: `lsp_diagnostics` takes the warnings with severity `Warning`; `start()` calls `pywarnings.install()` before `start_io`.
  - Docs: `docs/xoxo-lsp.md`, Diagnostics: Python's warnings (`"\d"`, `x is 1`) as warnings. `docs/differences_from_xonsh.toml`, row "editor support": hover, definition, references, symbols and signature help through jedi; decisions 167–173 added; `uv run python tools/gen_docs.py`.
- **Tests**:
  - `tests/compiler/test_pywarnings.py` (each test restores `warnings.showwarning`, e.g. by `monkeypatch.setattr` before `install()`): `analyse(…, warnings=True)` on `x = "\d"` → one warning, line 1; `if x is 1: pass` (a warning of `compile()`) → one; `$ echo @("\d")` (an `expr` region) → line 1; `if a: x = "\d"` as the third line of a file → line 3 (a nested line: its rewritten line differs); the same text twice → one each time; two threads, 50 analyses each, of a text with a warning and one without → each gets its own only (loop it under load, Conventions); `warnings.warn("w", SyntaxWarning)` in a thread that does not collect reaches the previous `showwarning` (a recorder); `warnings.filters` is unchanged after all of these.
  - `tests/compiler/test_positions.py`: the existing warning rows (the REPL's path) unchanged.
  - `tests/lsp/test_diagnostics.py`: a document `x = "\d"` → one Warning and no Error; an edit after it keeps it, an edit before drops it. `tests/e2e/test_lsp.py`: a pushed diagnostic with severity 2.
- **Done**: the rows pass; the milestone's last task: `-m perf` and the suite on 3.13 (Conventions); ruff, mypy, the suite.
- **Files**: `src/xoxo/compiler/{pywarnings,lower,__init__}.py`, `src/xoxo/lsp/{diagnostics,server}.py`, `tests/compiler/{test_pywarnings,test_positions}.py`, `tests/lsp/test_diagnostics.py`, `tests/e2e/test_lsp.py`, `docs/xoxo-lsp.md`, `docs/differences_from_xonsh.toml` and its generated files.
