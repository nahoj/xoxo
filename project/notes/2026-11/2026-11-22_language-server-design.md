# The language server: design (T20.1)

Written 2026-11-22 by the T20.1 design session (Opus). No code changed. Sources: the PO's decisions of 2026-11-22 as T20.1's text records them ("Settled"), A§5, A§11, A§12.1, A§13, A§15, A§16, A§20, `2026-11-16_completion-study.md` §3.3, the reference server `../../xonsh-tooling/xonsh-language-server` (MIT, pygls 2.0), LSP4IJ's `docs/UserDefinedLanguageServer.md`, `docs/LSPSupport.md` and `docs/UserGuide.md` and its `ClientCapabilitiesFactory.java` (`../../xonsh-tooling/lsp4ij`), the PO's `xonsh-jetbrains` plugin (`plugin.xml`), pygls 2.0/2.1 sources, and probes of xoxo at `19376d0` (appendix).

Decisions: **123** (the PO's, recorded) and **124–132**. Three need the PO's look, all light: **124** (what M20 builds and what waits), **125** (which LSP token type each highlighting class gets, so which colours the IDE draws) and **127** (what the server offers without a session: the IDE's environment, the workspace as the current directory, carapace on). Everything is safe to build with the interims: each is one table or one function.

The design itself is A§21; this note keeps the examples, the options and the reasons.


## 1. Summary and examples

`xoxo-lsp` is a pygls server in `../../../src/xoxo/lsp`. It holds the open documents, scans each one with the REPL's scanner, and answers four things from code that exists today: semantic tokens from `syntax.highlight.spans`, diagnostics from the scanner and from the compiler (never run), and completion from `completion.engine` over `EditorSources`, a `Sources` with no session behind it. It never builds a session, never reads the rc file and never runs user code.

A file `build.xo` open in IntelliJ with LSP4IJ:

```
@@
import json
def tag(): return $(git describe --tags).strip()
for f in $(ls *.json).split(): $ jq . @(f) > out/@(f)
echo "$HOME/x" ${USER:-me} && make -j8 || echo failed
```

- `@@`, `$ `: `keyword` (IntelliJ's KEYWORD); `def`, `return`, `for`, `in`, `import`: `keyword`; `$(`, `@(` and their `)`: `macro` (KEYWORD too); `git`, `jq`, `echo`, `make`: `function` (FUNCTION_CALL); `"$HOME/x"`: `string` with `$HOME` as `property`; `${USER:-me}`: `property`; `>`, `&&`, `||`: `operator`; `.strip`, `json`, `f`: no token (the editor's default text colour, as in the REPL's default style).
- Diagnostics: none. Change the last line to `if x == 1; then echo y; fi` and, as soon as it is typed, nothing; 0.25 s later the compile check publishes the bash-form error with its hint (`hint: …` on the message's second line), as `xoxo build.xo` would print it. Type `ls >` and the scanner's "`>` needs a target" shows at once.
- Completion: `jq . @(f) > ou⇥` lists `out/`; `$HO⇥` lists `HOME` (the IDE's environment); `$(ls).spl⇥` lists `split`; `json.du⇥` gives nothing and the LSP console's log says "python: `json` is not defined, so its attributes are unknown": the server has no namespace (Q4).

- `initialize`: utf-16 positions (LSP4IJ offers no other), incremental sync, semantic tokens (full), completion (`.`, `/`, `$` trigger it). `lsp.server`.
- `didOpen`, `didChange`: the scanner's diagnostics at once; the compile check after 0.25 s without a change. `syntax.scanner`, `compiler.check` (new).
- `semanticTokens/full`: `spans` of the whole text, through A§21's table, split at line ends. `syntax.highlight`.
- `completion`: the engine's items, best first, with their text edits. `completion.engine`.
- hover, definition, references, symbols, signature help: not in M20 (Q1).


## 2. The questions

### Q1. M20's features (decision 124)

- (a) **The proposal of T20.1**: `initialize`, document sync, semantic tokens, diagnostics, completion. Each reuses built code: the server is glue, position conversion and one item mapping.
- (b) (a) plus hover and definition through jedi. jedi needs the whole file as Python to resolve a name defined three lines up (A§20, decision 96 (c)). xoxo has no such shadow: `completion.shadow` renders one expression and the headers of its own line. A whole-file shadow (every P region rendered, every U statement a typed placeholder, a position map back) is a design of its own, with the same P2 questions as §13.9. xonsh-language-server does it with `jedi.Script` on its preprocessed file; that is the model when it comes.
- (c) (a) plus document symbols from the parser's AST. Cheap for `def` and `class` at the top level; LSP4IJ shows symbols for the `TEXT` and `textmate` languages (LSPSupport.md, "Document Symbol"), which a file mapped by a name pattern keeps, so it would work. It is still a feature the PO did not list for M20.

Within (a):

- Sync: incremental. pygls applies the edits and gives the whole text; `ScanCache.scan(text)` finds the changed prefix itself, so incremental or full sync costs the scan the same. Incremental only saves the transfer.
- Semantic tokens: `full` only. LSP4IJ asks only `textDocument/semanticTokens/full` (LSPSupport.md, "Semantic Tokens"); `delta` saves the transfer of an unchanged prefix, not the computation (spans are recomputed). `range` helps VS Code on large files; later, with a measured need.
- Diagnostics: pushed (`publishDiagnostics`), which every client supports; pull diagnostics (3.17) later if a client needs them.

**Recommended: (a)** (decision 124, yes (light): the PO sees what waits).

### Q2. The token legend (decision 125)

The REPL's classes (A§12.1) are xoxo's; the editor knows only LSP's standard token types, coloured by the theme. LSP4IJ maps them to IntelliJ's keys (LSPSupport.md, `DefaultSemanticTokensColorsProvider`); VS Code and Neovim to their theme scopes.

| xoxo class | LSP type, modifiers | LSP4IJ's key (IntelliJ default it inherits) |
|---|---|---|
| `u.command` | `function` | FUNCTION (FUNCTION_CALL) |
| `p.keyword`, `sigil` | `keyword` | KEYWORD |
| `p.builtin` | `function`, `defaultLibrary` | DEFAULT_LIBRARY_FUNCTION (STATIC_METHOD) |
| `u.string`, `p.string` | `string` | STRING |
| `u.escape` | `regexp` | REGEXP (VALID_STRING_ESCAPE) |
| `p.number` | `number` | NUMBER |
| `u.variable`, `p.variable`, `u.assign` | `property` | PROPERTY (INSTANCE_FIELD) |
| `u.operator`, `p.operator`, `u.redirect`, `pipe` | `operator` | OPERATOR (OPERATION_SIGN) |
| `form` | `macro` | MACRO (KEYWORD) |
| `comment` | `comment` | COMMENT (LINE_COMMENT) |
| `u.word`, `p.name`, `error` | none | the default text; errors are diagnostics |

The choices that are not obvious:

- Environment variables. `variable` is the natural type, but LSP4IJ maps a bare `variable` to REASSIGNED_LOCAL_VARIABLE (IntelliJ draws reassigned locals underlined), and `variable` + `readonly` to LOCAL_VARIABLE (plain). `property` gives IntelliJ's field colour and VS Code's property colour: visible, and not wrong (a property of the environment). Alternatives: `parameter` (plain in most themes), `variable` + `static` (a static field: purple italic in Darcula).
- Escapes. No standard type means "escape"; `regexp` is the one LSP4IJ draws with IntelliJ's string-escape key. In VS Code it takes the regexp colour, near the escape colour in the default themes.
- `True`, `False`, `None` are `p.builtin` in the REPL (A§12.1), so here they are library functions. Splitting them needs a new class in `syntax.highlight`, which the REPL's style would see too; not done.
- Arguments (`u.word`) and Python names (`p.name`) get no token, as they have no style in the REPL's default. `parameter` for arguments would colour most of every command line.
- Forms: `macro` rather than `operator`, so `$(`, `@(`, `![` stand apart from `|` and `&&`, as in the REPL (cyan against blue).

Options: (a) **this table**; (b) a custom legend with xoxo's own names (`xoxoCommand`, …) and a colour settings page: needs an IntelliJ plugin (LSP4IJ's `semanticTokensColorsProvider` extension point) or a VS Code extension, both excluded by decision 123.

**Recommended: (a)** (decision 125, yes (light): it decides the colours the PO sees). The table is one dict in `lsp.tokens`.

### Q3. Diagnostics (decision 126)

What `xoxo FILE` reports, at the moment it can be known:

- **The scanner's** (live): the diagnostics of the scan the tokens already need, published on every `didOpen` and `didChange`. They are the REPL's red underlines.
- **The compile check** (debounced): `parse`, `lower_module(interactive=False)` and `compile()`, never `exec`, with `explain`'s bash-form hints (T14.1, T20.0a), in a new `compiler.check(src) -> XoxoSyntaxError | None` that shares `compile_xoxo`'s path but registers nothing in `linecache` or `_SOURCES` (a long-lived server would keep every version). It costs 72 ms median for a valid 10 kB file (appendix), too slow for each keystroke on the event loop: it runs in a worker thread 0.25 s after the last change (at once on `didOpen` and `didSave`), and its result is published only if the document's version has not moved.
- The parser stops at its first error, so a file shows every scanner error and at most one compile error, the first: what `xoxo FILE` prints. The compile error is dropped when a scanner diagnostic has the same span and message (the parser re-raises the scanner's first one). An unclosed quote at the end of the text is not a scanner diagnostic (it is a frame left on the stack, which the parser reports), so it shows after the debounce.
- LSP `Diagnostic`: the span's range (an empty span stays empty), severity Error (xoxo has no warnings), source `xoxo`, the message, and `hint: …` as its second line when there is one.

Options: (a) **as above**; (b) compile on save only: cheaper, but an error then shows only after a save, while the REPL shows it at Enter; (c) compile on every change on the loop: 72 ms of stall per keystroke on 10 kB.

**Recommended: (a)** (decision 126, no).

### Q4. `Sources` without a session (decision 127)

`SessionSources` reads a live session: xonsh's commands cache and aliases, its environment, the user namespace. The server must not build one (it runs the rc file, P2, and imports xonsh). `EditorSources` answers each method from what the server can read without running code:

- `commands()`: the executables of the server's `$PATH` (`os.scandir` of each directory, files with `X_OK`; refreshed when `$PATH` or a directory's mtime changes) as `executable`, plus `SESSION_COMMANDS`, the 33 aliases every session has without an rc file (xoxo's builtins and xonsh's default aliases: `cd`, `source`, `shopt`, `jobs`, `xontrib`, …), as `alias`.
  - Not available: the rc file's aliases, only known by running it.
- `env_names`, `env_str`, `child_env`: the server's own `os.environ`, what the IDE gives its child (LSP4IJ: `EnvironmentUtil.getEnvironmentMap()`, the login shell's on macOS, plus the server's "Environment variables" field).
  - Alternatives: (b) none; (c) a login shell's `env`, which runs the user's profile: no.
- `env_doc`: None (xonsh's documentation would import xonsh).
- `env_is_sequence`: xonsh's patterns for `EnvPath`, a name matching `\w*PATH$` or `\w*DIRS$`, except `JUPYTER_PLATFORM_DIRS` (`xonsh/environ.py`, 0.25).
- `namespace()`: empty. Python names are `builtins` and the keywords; `x.⇥` on a name the file defines gives the marker "`x` is not defined".
  - Alternative: the file's top-level names. But the static path needs objects, and jedi needs a whole-file shadow (Q1 (b)).
- `runtime_builtins()`: empty (no xonsh in the server's `builtins`).
- `cwd()`: the workspace folder that holds the document; else the document's directory; else the server's directory.
  - Alternative: the document's directory first (a script run from its own folder).
- users: `pwd.getpwall()`, unchanged.
- carapace: on, as in the REPL: the child environment above, `config.completion_timeout`, the same markers. Alternative: off in the server.
- jedi: on, as in the REPL: the shadow with typed placeholders (§13.9 design B); free names are undeclared, so "cannot be inferred".

carapace starts processes that run completers (bridged bash or zsh completers run their completion scripts), not the document's code: the REPL already does it, and P2 is about user code. `import ⇥` lists the modules of the server's `sys.path`, which is the tool's venv, as at the xoxo prompt (the shell runs from the same venv).

`initializationOptions` `{"carapace": false, "jedi": false}` set `config.carapace` and `config.jedi` (the server reads no rc file, so the client is the only place to say it); other keys are ignored.

**Recommended: as the table** (decision 127, yes (light): the environment and the directory are the IDE's, not the shell's).

### Q5. Positions (decision 128)

LSP positions are (line, character) with characters in UTF-16 code units unless the client offers `general.positionEncodings` (3.17) and the server picks one. LSP4IJ offers only `utf-16` (`ClientCapabilitiesFactory`); Neovim and Helix offer `utf-8` too. pygls 2 negotiates (`choose_position_encoding`: the client's first of utf-8, utf-16, utf-32).

- (a) **Offsets inside, conversion at the boundary**: the server keeps xoxo's offsets (Python string indices, the `SourceFile`'s) and one stdlib module, `lsp.positions`, converts offset ↔ position in the negotiated encoding, from the `SourceFile`'s lines (split at `\n` only; its lines are 1-based, LSP's 0-based). Semantic token lengths use the same units.
- (b) pygls's `TextDocument.offset_at_position` and `PositionCodec`. Its `lines` are `source.splitlines(True)`, which also splits at `\r`, `\x0b`, `\x0c`, `\x1c`–`\x1e`, `\x85`, ` ` and ` `: a form feed in a comment moves every later line by one against xoxo's lines. LSP's own terminators are `\n`, `\r\n` and `\r`.
- (c) Columns in UTF-8 in `syntax.source` (it has `utf8_col` for Python's AST): it would make `syntax` know LSP's encodings, for one client.

A `\r` before `\n` is a character of the line for xoxo (`echo a\r` prints `a\r`, appendix), and LSP's line numbers agree with xoxo's at `\r\n`. A lone `\r` (LSP: a line end; xoxo: a character) shifts the client's lines against the server's: such files are rare, and `xoxo FILE` reads them as one line. A position past the end of its line clamps to the line's end, as LSP says.

**Recommended: (a)** (decision 128, no). pygls still applies the incremental edits to its text (its own line splitting there is its business); the server reads `document.source` whole after each change.

### Q6. Which files (decision 129)

In LSP the client decides which documents a server gets; the server reads every document it is sent as a xoxo file, whatever its `languageId` and name: default mode U, `@@` on the first statement line as in a script (S§2, `OPEN-F`), `interactive=False` for the compile check (what `xoxo FILE` and the rc file use). The name in diagnostics and in the `SourceFile` is the URI's path (`file:`), else the URI.

The client side, for `../../../docs/xoxo-lsp.md`:

- LSP4IJ: a user-defined server with command `xoxo-lsp` and, on the Mappings tab, the file name pattern `*.xo` with Language ID `xoxo` (as the PO's `xonsh-jetbrains` plugin maps `*.xsh;.xonshrc;xonshrc`). `rc.xo` matches. A file name pattern keeps IntelliJ's own file type (TEXT or a TextMate one), which LSP4IJ prefers to a custom file type (UserDefinedLanguageServer.md, the TypeScript note). A script without an extension has no pattern to match on content: the user adds its name as a pattern.
- Neovim: `vim.filetype.add` with `extension = { xo = "xoxo" }` and a `pattern` whose function reads the first line for a `xoxo` shebang.
- Helix: `[[language]]` with `file-types = ["xo"]` and `shebangs = ["xoxo"]`.
- VS Code: a language and its client are declared by an extension; xoxo ships none (decision 123).

**Recommended: as above** (decision 129, no).

### Q7. Threads and latency (decision 130)

pygls runs an asyncio loop on the main thread and handles messages in order. The scanner is synchronous (about 1 µs per character, A§13.8); jedi is slow and cannot be cancelled (its own worker, A§13.9).

- On the loop: sync, the scan (through the document's `ScanCache`), the scanner's diagnostics, semantic tokens. A 10 kB document after a one-character edit at its end: cached scan and `spans` 8.8 ms median, encoding 2.5 ms (appendix); from scratch 20 ms and 2.5 ms.
- In pygls's thread pool: the compile check (Q3) and completion (`@server.thread()`), since a jedi request waits up to `config.completion_timeout`. One completion at a time (a lock, as ptk runs one at a time, A§13.7); a request that waited while its document changed returns an empty list marked incomplete, so the client asks again. The GIL: a compile of 10 kB (72 ms) shares the interpreter with the loop in 5 ms slices; accepted.
- Two scan caches per document: the full text's (tokens, diagnostics) and the engine's (`analyze` scans `text[:cursor]` with `stop`, which would replace the full scan's snapshot; the REPL shares one because both scans end near the cursor there).
- Warm-up: after `initialized`, `Engine.warm_up()` in one daemon thread (as the REPL's `xoxo-warm`): the `$PATH` index, carapace's list, the module list, jedi's shapes.
- Budgets, new `-m perf` rows measured on the handler functions in process (10 kB of `tests.cases.mixed_text`): **L1** semantic tokens after a one-character edit at the end ≤ 20 ms p95; **L1b** from a new document ≤ 40 ms p95; **L2** completion of in-process kinds with the cursor at the end of the 10 kB document ≤ 30 ms p95 (F2 through the server). F4 (jedi) and F3 (carapace) apply unchanged. No budget for the compile check (off the loop, debounced) or for the start: the probe answered `initialize` 0.43 s after spawning its server; pygls and lsprotocol import in 0.34–0.37 s on 3.14, 0.49 s on 3.13.
- 50 kB costs five times as much (appendix: tokens about 65 ms); `range` requests would bound it for VS Code, later.

**Recommended: as above** (decision 130, no).

### Q8. Tests and the dev install (decision 131)

- (a) **Logic in plain functions, a thin pygls layer, a few stdio rows**: `lsp.positions` and `lsp.tokens` are stdlib only and tested by tables and a Hypothesis round trip; `lsp.diagnostics`, `lsp.sources` and `lsp.items` by tables over `Document`s; the server over stdio in `../../../tests/e2e/test_lsp.py` with pygls's own `LanguageClient` under `asyncio.run` (checked by the probe: `start_io`, `initialize_async`, `text_document_semantic_tokens_full_async`, `shutdown_async`). No new test dependency.
- (b) pytest-lsp (a pytest plugin over pygls's client, with pytest-asyncio): one more dependency and an async test style the suite does not use.
- (c) Handlers called with fake `LanguageServer` objects, as xonsh-language-server's `test_server.py` does with `SimpleNamespace` and `AsyncMock`: tests the mocks more than the server.

A row starts a subprocess that imports `xoxo.lsp.server`, exercises tokens, diagnostics and completion (jedi included), and checks that `xonsh`, `prompt_toolkit`, `xoxo.interpreter`, `xoxo.repl` and `xoxo.runtime.xonsh_backend` are not in `sys.modules` (`test_layers.py` checks the import statements, this row what is loaded). `xoxo.runtime.ops` and the other stdlib modules of `runtime` are loaded through `xoxo/runtime/__init__.py` when `runtime.types` is imported; they import no xonsh, so the row does not list them.

The `dev` group lists `xoxo[lsp]` (uv accepts the self-reference: checked in a scratch project), so `uv sync`, CI and the 3.13 venv install pygls and the suite always covers the server.

**Recommended: (a)** (decision 131, no).

### Q9. User documentation (decision 132)

`../../../docs/xoxo-lsp.md`, tagged `[agent]` per section: install (`uv tool install 'xoxo[lsp]'`), LSP4IJ (command, mapping, the colour page `Editor / Color Scheme / Language Server`, the class → colour table), VS Code (one line: no extension), Neovim and Helix (a snippet each; Helix does not ask for semantic tokens in its releases up to 25.07 as far as this session knows, to check when the page is written), what the server does not know (the rc file, its aliases, the shell's environment), the initialization options. One row in `docs/differences_from_xonsh.toml` (domain `shell`): xonsh's editor support is the third-party xonsh-language-server with a TextMate grammar or tree-sitter for colours; xoxo's is `xoxo-lsp`, in its own distribution, with semantic tokens on.

**Recommended: as above** (decision 132, no).

### Q10. What comes from xonsh-language-server

Read, not copied: the shape of the stdio entry point and of the `--stdio` flag that clients add, logging at WARNING to stderr (Neovim shows a server's stderr as errors), the delta encoding of semantic tokens (twenty lines, written anew from LSP 3.17 §semanticTokens), the legend-in-capabilities pattern. Not taken: its tree-sitter parser, preprocessing and diagnostics (the scanner, `compiler` and `posmap` are xoxo's), its jedi backend (xoxo's provider runs on shadow Python, design B; its `jedi.Script` over the whole preprocessed file is the model for Q1 (b) later), its proxy to pyright or ty (it needs a whole-file Python translation with a position map), its xonsh builtins tables. Nothing is copied, so no attribution is due; a later task that copies code names the file and its MIT licence in the module docstring.


## 3. SPEC text

None. The server reads the language as `xoxo FILE` does and changes no rule; T20.1's text lists no SPEC change, and S§11's table already says what completion offers where.


## 4. ARCHITECTURE changes

- A§21 (new): the language server, as designed here.
- A§5.1: `lsp/` in the tree. A§5.2: the rules for `xoxo.lsp` and `pygls`/`lsprotocol`. A§5.3: rows for the `lsp` modules and `compiler.check`.
- A§13.8: rows L1, L1b, L2.
- A§16: the `lsp` extra, the `dev` group's `xoxo[lsp]`, the `xoxo-lsp` entry point.
- A§20: the tree-sitter bullet waits for editors without LSP support (decision 123); the later LSP features.
- The status line and the reading guide name §21.


## 5. Decisions for §17

123 (the PO's) to 132, in `../../decisions.md`. Confirm: 124, 125, 127 (light).


## 6. Safe to build before the PO answers

All of T20.2–T20.6. Decision 124's answer can only add features (new tasks), 125's changes one dict, 127's one method of `EditorSources` or a default.


## 7. Tasks

T20.2–T20.6 in `../../TASKS.md`, for three sessions: T20.2 and T20.3 (the package, the layers, positions and semantic tokens), T20.4 and T20.5 (diagnostics, completion), T20.6 (the user's page and the milestone's end).


## Appendix: probes (2026-11-22, this machine, Python 3.14, `19376d0`)

- `--dump tokens -c 'for f in *.py: $ wc -l @(f) | head  # é'`: `STMT_P`, `PY` × 6, `HEADER_COLON`, `STMT_U`, `OPEN_U`, `W_TEXT` × 2, `PSUBST_OPEN`, `PY`, `CLOSE`, `PIPE`, `W_TEXT`, `COMMENT` (36–39, `# é`): offsets are characters, so `é` counts one.
- `spans` of `é𝄞 echo 'hi' | wc` ⏎ `if x: print('a')`: `u.command` 0–2, `u.word`, `u.string`, `u.operator`, `u.command`, `p.keyword`, `p.name`, `p.operator`, `p.builtin`, `p.operator`, `p.string`, `p.operator`. Through a scratch pygls server (legend of four types) and pygls's `LanguageClient` over stdio with a client offering utf-16: `initialize` answered in 431 ms with `positionEncoding` utf-16; the string `'hi'` came at UTF-16 column 9 with length 4 (`é` one unit, `𝄞` two), the command `é𝄞` with length 3.
- `tests.cases.mixed_text(10_000)` (4053 tokens, 14 scanner diagnostics): `scan` 12.9 ms median / 16.7 p95; `spans` of the whole text 8.0 / 10.1; both 20.1 / 23.3; after a one-character edit at the end, through a `ScanCache`, scan and `spans` 8.8 / 10.6; a one-character edit in the middle, scan alone, 6.3. 50 kB: 66.8, 61.2, 123.9 and 62.0 ms. Encoding 3154 spans into 2217 tokens (UTF-16 columns, per-line split): 2.5 ms median, 4.7 p95.
- `parse`, `lower_module`, `compile()` of a valid 9.8 kB file (eight statement kinds repeated): 71.6 ms median, 94.0 p95; `parse` alone 23.5 ms.
- `printf 'echo a\r\nx = 1\r\nprint(x)\r\n'` as a file: `echo a` prints `a\r`, `print(x)` prints `1`: a `\r` is part of its line.
- pygls 2.1.1 (lsprotocol 2025.0.0, cattrs 26.2.1) installs on 3.14 and 3.13; `import pygls.lsp.server, lsprotocol.types` 339–372 ms on 3.14, 487 ms on 3.13 (warm disk).
- A scratch project with `[project.optional-dependencies] lsp = ["pygls>=2.1,<3"]` and `[dependency-groups] dev = ["selfref[lsp]"]`: `uv sync` installed pygls; `../../../uv.lock` records the extra.
- A session without rc (`start_session(interactive=False, rc=False)`): 5264 commands, 33 of them aliases: `EOF bg cd command dirs disown egrep exec exit fg fgrep grep jobs ls popd pushd quit shopt showcmd source source-bash source-foreign source-sh source-xonsh source-xoxo source-zsh trace which xcontext xexec xontrib xpip xpython`.
- LSP4IJ (`../../xonsh-tooling/lsp4ij`): `ClientCapabilitiesFactory` sets `positionEncodings` to `[UTF16]`; `LSPSemanticTokensHighlightVisitor.suitableForFile` accepts any file a server is mapped to; semantic tokens use `full` only.
